"""Assemble a hash-locked, private Linux runtime without installing packages."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import tarfile
import tempfile
import urllib.parse
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / "upstream/runtime-amd64.lock.json"
APP_ID = "cn.timandes.fnos.duplicity"


class BuildError(Exception):
    pass


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def verify_file(path, expected):
    if not re.fullmatch(r"[0-9a-f]{64}", expected or ""):
        raise BuildError("invalid locked SHA-256")
    if not path.is_file() or path.is_symlink() or digest(path) != expected:
        raise BuildError(f"SHA-256 mismatch or missing input: {path}")


def relative_name(name):
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or "\\" in name or "\0" in name:
        raise BuildError(f"unsafe archive path: {name}")
    return Path(*path.parts)


def output_path(root, name):
    path = root / relative_name(name)
    current = root
    for part in path.relative_to(root).parts:
        current = current / part
        if current.is_symlink():
            raise BuildError(f"symlink archive ancestor or duplicate: {name}")
    return path


def extract_tar(data, destination):
    """Extract regular data only; relocate absolute Debian links inside root."""
    destination.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:*") as archive:
        for member in archive:
            path = output_path(destination, member.name)
            if member.isdir():
                path.mkdir(parents=True, exist_ok=True)
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            if member.issym():
                target = member.linkname
                # Debian absolute links describe the package's root, not the host.
                target_path = (destination / target.lstrip("/") if target.startswith("/")
                               else path.parent / target)
                normalized = Path(os.path.normpath(target_path))
                try:
                    normalized.relative_to(destination)
                except ValueError:
                    raise BuildError(f"unsafe symlink: {member.name} -> {target}")
                path.symlink_to(os.path.relpath(normalized, path.parent))
            elif member.islnk():
                target = output_path(destination, member.linkname)
                if not target.is_file():
                    raise BuildError(f"invalid hard link: {member.name}")
                shutil.copyfile(target, path)
                path.chmod(member.mode & 0o755)
            elif member.isfile():
                with archive.extractfile(member) as source:
                    contents = source.read()
                if path.exists() and (not path.is_file() or path.read_bytes() != contents):
                    raise BuildError(f"conflicting archive file: {member.name}")
                path.write_bytes(contents)
                path.chmod(member.mode & 0o755)
            else:
                raise BuildError(f"unsupported archive entry: {member.name}")


def extract_deb(path, destination):
    """Read the ar container and only unpack data.tar; never run control scripts."""
    data = path.read_bytes()
    if not data.startswith(b"!<arch>\n"):
        raise BuildError(f"invalid Debian archive: {path}")
    offset, payload = 8, None
    while offset < len(data):
        header = data[offset:offset + 60]
        if len(header) != 60 or header[58:60] != b"`\n":
            raise BuildError("invalid Debian ar header")
        name = header[:16].decode("ascii").strip().rstrip("/")
        size = int(header[48:58])
        content = data[offset + 60:offset + 60 + size]
        if len(content) != size or size < 0:
            raise BuildError("truncated Debian archive")
        if name.startswith("data.tar"):
            if payload is not None:
                raise BuildError("duplicate Debian data archive")
            payload = content
        offset += 60 + size + size % 2
    if payload is None:
        raise BuildError("Debian data archive is missing")
    extract_tar(payload, destination)


def extract_wheel(path, destination):
    destination.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path) as archive:
        for member in archive.infolist():
            target = output_path(destination, member.filename)
            if stat.S_ISLNK(member.external_attr >> 16):
                raise BuildError("wheel symlinks are not supported")
            if member.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(archive.read(member))
                target.chmod(0o644)


def load_lock(path):
    lock = json.loads(path.read_text())
    seen = set()
    for artifact in lock["artifacts"]:
        name = artifact["filename"]
        if name != Path(name).name or name in seen or not name or name in (".", ".."):
            raise BuildError("invalid or duplicate locked filename")
        if artifact.get("name") == "rclone" or "rclone" in name.lower():
            raise BuildError("rclone must remain an optional external command")
        seen.add(name)
    return lock


def download(artifact, inputs):
    target = inputs / artifact["filename"]
    if target.exists():
        verify_file(target, artifact["sha256"])
        return
    url = artifact["url"]
    allowed = {"deb.debian.org", "security.debian.org", "files.pythonhosted.org", "static2.fnnas.com"}
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname not in allowed:
        raise BuildError(f"unexpected download origin: {url}")
    temporary = target.with_name(target.name + ".part")
    try:
        with urllib.request.urlopen(url, timeout=120) as response, temporary.open("wb") as output:
            final = urllib.parse.urlsplit(response.url)
            if final.scheme != "https" or final.hostname not in allowed:
                raise BuildError("unexpected download redirect")
            shutil.copyfileobj(response, output)
        verify_file(temporary, artifact["sha256"])
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)


def fetch(lock_path, inputs):
    lock = load_lock(lock_path)
    inputs.mkdir(parents=True, exist_ok=True)
    # Each download owns a distinct file. Fail rather than replace mismatched caches.
    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(lambda item: download(item, inputs), lock["artifacts"]))
    print(f"Verified {len(lock['artifacts'])} upstream inputs in {inputs}")


def finalize_runtime(runtime):
    """Supply data normally generated by Debian postinst, without running it."""
    certificates = sorted((runtime / "usr/share/ca-certificates").rglob("*.crt"))
    if not certificates:
        raise BuildError("bundled CA certificates are missing")
    bundle = b"\n".join(path.read_bytes() for path in certificates)
    (runtime / "ca-bundle.crt").write_bytes(bundle)
    ca_target = runtime / "etc/ssl/certs/ca-certificates.crt"
    ca_target.parent.mkdir(parents=True, exist_ok=True)
    ca_target.write_bytes(bundle)
    # This resolves the package's zoneinfo/localtime data link. The process still
    # inherits TZ and uses the host's timezone through the ordinary glibc rules.
    shutil.copyfile(runtime / "usr/share/zoneinfo/Etc/UTC", runtime / "etc/localtime")
    rmt = runtime / "etc/rmt"
    if rmt.is_symlink() and not rmt.exists():
        rmt.unlink()  # Optional tar remote-tape helper is not part of this CLI.
    for path in runtime.rglob("*"):
        if path.is_symlink():
            if not path.exists():
                raise BuildError(f"dangling runtime symlink: {path.relative_to(runtime)}")
            try:
                path.resolve().relative_to(runtime.resolve())
            except ValueError:
                raise BuildError(f"runtime symlink escapes bundle: {path.relative_to(runtime)}")
    materialize_runtime(runtime)


def materialize_runtime(runtime):
    """Deliver regular entries so fnOS need not recreate Debian link topology."""
    boundary = runtime.resolve()

    def copy_entry(source, destination, ancestors):
        target = source.resolve(strict=True)
        try:
            target.relative_to(boundary)
        except ValueError:
            raise BuildError(f"runtime symlink escapes bundle: {source}")
        if target.is_dir():
            if target in ancestors:
                raise BuildError(f"recursive runtime directory: {source}")
            destination.mkdir()
            for child in sorted(target.iterdir()):
                copy_entry(child, destination / child.name, ancestors | {target})
            destination.chmod(stat.S_IMODE(target.stat().st_mode))
        elif target.is_file():
            shutil.copyfile(target, destination)
            destination.chmod(stat.S_IMODE(target.stat().st_mode))
        else:
            raise BuildError(f"unsupported runtime entry: {source}")

    with tempfile.TemporaryDirectory(prefix=".runtime-copy-", dir=runtime.parent) as work:
        copied = Path(work) / "runtime"
        copy_entry(runtime, copied, set())
        shutil.rmtree(runtime)
        copied.rename(runtime)


def stage(lock_path, inputs, destination):
    if destination.exists() or destination.is_symlink():
        raise BuildError(f"destination already exists: {destination}")
    lock = load_lock(lock_path)
    for item in lock["artifacts"]:
        verify_file(inputs / item["filename"], item["sha256"])
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".duplicity-stage-", dir=destination.parent) as work:
        staged = Path(work) / "stage"
        shutil.copytree(ROOT / "packages/cli", staged)
        runtime = staged / "app/runtime"
        site = runtime / "usr/lib/python3/dist-packages"
        for item in lock["artifacts"]:
            source = inputs / item["filename"]
            if item["kind"] == "deb":
                extract_deb(source, runtime)
            elif item["kind"] == "wheel":
                extract_wheel(source, site)
            else:
                raise BuildError(f"unexpected runtime artifact kind: {item['kind']}")
        for name in ("usr/bin/python3.11", "usr/bin/gpg", "usr/bin/gpg-agent",
                     "lib/x86_64-linux-gnu/ld-linux-x86-64.so.2"):
            data = (runtime / name).read_bytes()
            if data[:6] != b"\x7fELF\x02\x01" or data[18:20] != b"\x3e\x00":
                raise BuildError(f"runtime is not Linux x86-64 ELF: {name}")
        for path in (staged / "cmd").iterdir():
            path.chmod(0o755)
        for path in (staged / "app/bin").iterdir():
            path.chmod(0o755)
        for path in (staged / "app/libexec").iterdir():
            path.chmod(0o755)
        finalize_runtime(runtime)
        notices = staged / "app/third-party"
        notices.mkdir()
        (notices / "upstream.json").write_text(json.dumps(lock, indent=2, ensure_ascii=False) + "\n")
        shutil.copyfile(ROOT / "LICENSE", notices / "packaging-LICENSE")
        staged.rename(destination)
    print(f"Prepared offline application: {destination}")
    return destination


def tree_records(root):
    records = {}
    for path in sorted(root.rglob("*")):
        name = path.relative_to(root).as_posix()
        if path.is_symlink():
            records[name] = ("symlink", os.readlink(path))
        elif path.is_file():
            records[name] = ("file", digest(path), stat.S_IMODE(path.stat().st_mode))
    return records


def verify_fpk(fpk, staged, signed=False):
    if not fpk.is_file() or fpk.is_symlink():
        raise BuildError(f"FPK is missing: {fpk}")
    with tempfile.TemporaryDirectory(prefix="duplicity-verify-") as work:
        outer = Path(work) / "outer"
        extract_tar(fpk.read_bytes(), outer)
        app_tar = outer / "app.tgz"
        if not app_tar.is_file() or app_tar.is_symlink():
            raise BuildError("FPK app.tgz is missing")
        payload = Path(work) / "app"
        extract_tar(app_tar.read_bytes(), payload)
        expected_payload = tree_records(staged / "app")
        expected_payload.update({"config/" + name: value
                                 for name, value in tree_records(staged / "config").items()})
        if tree_records(payload) != expected_payload:
            raise BuildError("FPK application payload differs from staging")
        for name in ("config/resource", "config/privilege", "ICON.PNG", "ICON_256.PNG"):
            if (outer / name).read_bytes() != (staged / name).read_bytes():
                raise BuildError(f"FPK metadata differs: {name}")
        if tree_records(outer / "cmd") != tree_records(staged / "cmd"):
            raise BuildError("FPK lifecycle scripts differ")
        manifest = dict(tuple(part.strip() for part in line.split("=", 1)) for line in (outer / "manifest").read_text().splitlines()
                        if "=" in line)
        expected = dict(tuple(part.strip() for part in line.split("=", 1)) for line in (staged / "manifest").read_text().splitlines()
                        if "=" in line)
        if any(manifest.get(key) != value for key, value in expected.items()):
            raise BuildError("FPK manifest differs")
        if hashlib.md5(app_tar.read_bytes()).hexdigest() != manifest.get("checksum"):
            raise BuildError("FPK manifest checksum differs")
        resource = json.loads((outer / "config/resource").read_text())
        if resource != {"usr-local-linker": {"bin": ["bin/duplicity"]}}:
            raise BuildError("FPK must expose only the duplicity command")
        if any(p.name == "rclone" for p in payload.rglob("*")):
            raise BuildError("rclone must not be bundled")
        if signed:
            for name in ("signature.json", "checksums.json", "developer.crt"):
                record = outer / "META-INF" / name
                if not record.is_file() or record.is_symlink() or not record.stat().st_size:
                    raise BuildError(f"FPK signature record missing: {name}")
    print(f"Verified FPK payload, metadata and checksum: {fpk}")


def pack(staged, output, fnpack, nosign=False, key=None, cert=None):
    if nosign == bool(key and cert) or bool(key) != bool(cert):
        raise BuildError("choose --nosign or both --key and --cert")
    output.mkdir(parents=True, exist_ok=True)
    final = output / f"{APP_ID}.fpk"
    if final.exists() or final.is_symlink():
        raise BuildError(f"output already exists: {final}")
    command = [str(fnpack.resolve()), "build", "--directory", str(staged.resolve())]
    if nosign:
        command.append("--nosign")
    else:
        command.extend(["--key", str(key.resolve()), "--cert", str(cert.resolve())])
    generated = staged / f"{APP_ID}.fpk"
    if generated.exists() or generated.is_symlink():
        raise BuildError(f"stale generated FPK exists: {generated}")
    with tempfile.TemporaryDirectory(prefix=".fnpack-", dir=output) as work:
        try:
            subprocess.run(command, check=True, cwd=work)
            # fnpack can report errors with status 0; inspect before exposing output.
            candidate = Path(work) / f"{APP_ID}.fpk"
            if not candidate.is_file():
                candidate = generated
            verify_fpk(candidate, staged, signed=not nosign)
            shutil.move(candidate, final)
        finally:
            generated.unlink(missing_ok=True)
    final.with_suffix(".fpk.sha256").write_text(f"{digest(final)}  {final.name}\n")
    return final


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("fetch", "stage"):
        command = commands.add_parser(name)
        command.add_argument("--lock", type=Path, default=LOCK)
        command.add_argument("--inputs", type=Path, default=ROOT / "inputs")
        if name == "stage":
            command.add_argument("--destination", type=Path, required=True)
    command = commands.add_parser("pack")
    command.add_argument("--stage", type=Path, required=True)
    command.add_argument("--output", type=Path, required=True)
    command.add_argument("--fnpack", type=Path, required=True)
    command.add_argument("--nosign", action="store_true")
    command.add_argument("--key", type=Path)
    command.add_argument("--cert", type=Path)
    command = commands.add_parser("verify")
    command.add_argument("--fpk", type=Path, required=True)
    command.add_argument("--stage", type=Path, required=True)
    command.add_argument("--signed", action="store_true")
    args = parser.parse_args()
    try:
        if args.command == "fetch":
            fetch(args.lock, args.inputs)
        elif args.command == "stage":
            stage(args.lock, args.inputs, args.destination)
        elif args.command == "pack":
            pack(args.stage, args.output, args.fnpack, args.nosign, args.key, args.cert)
        else:
            verify_fpk(args.fpk, args.stage, args.signed)
    except (BuildError, OSError, ValueError, KeyError, tarfile.TarError, zipfile.BadZipFile,
            subprocess.CalledProcessError) as error:
        parser.exit(1, f"Build failed: {error}\n")


if __name__ == "__main__":
    main()
