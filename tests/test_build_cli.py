"""Checks the boundaries where downloaded archives become an installed app."""
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def tar_bytes(entries):
    output = io.BytesIO()
    with tarfile.open(fileobj=output, mode="w:gz") as archive:
        for name, data, kind in entries:
            info = tarfile.TarInfo(name)
            if kind == "symlink":
                info.type, info.linkname = tarfile.SYMTYPE, data
                archive.addfile(info)
            else:
                data = data.encode()
                info.size = len(data)
                archive.addfile(info, io.BytesIO(data))
    return output.getvalue()


class BuildTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name)

    def cli(self, *args):
        return subprocess.run([sys.executable, "-m", "scripts.build_cli", *map(str, args)],
                              cwd=ROOT, capture_output=True, text=True)

    def test_cli_has_offline_staging_and_verification_commands(self):
        result = self.cli("--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("stage", result.stdout)
        self.assertIn("verify", result.stdout)

    def test_bad_hash_is_rejected_before_staging(self):
        inputs = self.work / "inputs"
        inputs.mkdir()
        (inputs / "bad.whl").write_bytes(b"not the locked wheel")
        lock = self.work / "lock.json"
        lock.write_text(json.dumps({"artifacts": [{"filename": "bad.whl", "sha256": "0" * 64,
                                                   "kind": "wheel"}]}))
        dest = self.work / "stage"
        result = self.cli("stage", "--lock", lock, "--inputs", inputs, "--destination", dest)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SHA-256", result.stderr)
        self.assertFalse(dest.exists())

    def test_existing_destination_is_preserved(self):
        dest = self.work / "stage"
        dest.mkdir()
        (dest / "keep").write_text("user data")
        result = self.cli("stage", "--inputs", self.work, "--destination", dest)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("exists", result.stderr)
        self.assertEqual((dest / "keep").read_text(), "user data")

    def test_tar_traversal_and_link_ancestors_are_rejected(self):
        from scripts.build_cli import BuildError, extract_tar
        for entries in [
            [("../escape", "bad", "file")],
            [("/escape", "bad", "file")],
            [("link", "../../outside", "symlink"), ("link/payload", "bad", "file")],
        ]:
            with self.subTest(entries=entries):
                with self.assertRaises(BuildError):
                    extract_tar(tar_bytes(entries), self.work / "root")
        self.assertFalse((self.work / "escape").exists())

    def test_debian_absolute_symlink_is_relocated_inside_runtime(self):
        from scripts.build_cli import extract_tar
        dest = self.work / "runtime"
        extract_tar(tar_bytes([("usr/lib/real", "library", "file"),
                               ("lib/alias", "/usr/lib/real", "symlink")]), dest)
        self.assertFalse((dest / "lib/alias").readlink().is_absolute())
        self.assertEqual((dest / "lib/alias").read_text(), "library")

    def test_wheel_traversal_is_rejected(self):
        from scripts.build_cli import BuildError, extract_wheel
        wheel = self.work / "evil.whl"
        with zipfile.ZipFile(wheel, "w") as archive:
            archive.writestr("../escape", "bad")
        with self.assertRaises(BuildError):
            extract_wheel(wheel, self.work / "site")
        self.assertFalse((self.work / "escape").exists())

    def test_verify_rejects_missing_payload(self):
        result = self.cli("verify", "--fpk", self.work / "missing.fpk", "--stage", self.work)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("FPK", result.stderr)

    def test_runtime_launcher_resolves_symlinks_and_preserves_arguments(self):
        import shutil
        app = self.work / "application with spaces"
        shutil.copytree(ROOT / "packages/cli/app", app)
        loader = app / "runtime/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2"
        loader.parent.mkdir(parents=True)
        # A process-boundary probe replaces the Linux ELF loader on macOS.
        loader.write_text('#!' + sys.executable + ' -E\nimport json,os,sys\n'
                          'print(json.dumps({"args":sys.argv[1:],"env":dict(os.environ)}))\n'
                          'sys.exit(37)\n')
        loader.chmod(0o755)
        (app / "bin/duplicity").chmod(0o755)
        link = self.work / "duplicity"
        link.symlink_to(app / "bin/duplicity")
        env = dict(os.environ, GNUPGHOME="/user/key directory", PYTHONPATH="/untrusted",
                   LD_LIBRARY_PATH="/untrusted", LD_PRELOAD="", HOME=str(self.work))
        result = subprocess.run([str(link), "--name", "a b", "$(touch BAD)", ""],
                                env=env, text=True, capture_output=True)
        self.assertEqual(result.returncode, 37, result.stderr)
        output = json.loads(result.stdout)
        self.assertEqual(output["args"][3:], ["-P", "-s", "-m", "duplicity", "--name", "a b", "$(touch BAD)", ""])
        self.assertEqual(output["env"]["PYTHONHOME"], str(app.resolve() / "runtime/usr"))
        self.assertEqual(output["env"]["GNUPGHOME"], "/user/key directory")
        self.assertNotIn("LD_LIBRARY_PATH", output["env"])
        self.assertNotIn("LD_PRELOAD", output["env"])
        self.assertFalse((ROOT / "BAD").exists())

    def test_tar_hard_link_cannot_reference_host_file(self):
        from scripts.build_cli import BuildError, extract_tar
        stream = io.BytesIO()
        with tarfile.open(fileobj=stream, mode="w:gz") as archive:
            member = tarfile.TarInfo("hardlink")
            member.type, member.linkname = tarfile.LNKTYPE, "../outside"
            archive.addfile(member)
        with self.assertRaises(BuildError):
            extract_tar(stream.getvalue(), self.work / "root")

    def test_fpk_roundtrip_and_modified_payload(self):
        from scripts.build_cli import BuildError, verify_fpk
        import shutil
        stage = self.work / "stage"
        shutil.copytree(ROOT / "packages/cli", stage)
        (stage / "app/data.txt").write_text("upstream payload")

        def create_fpk(override=None):
            app = io.BytesIO()
            with tarfile.open(fileobj=app, mode="w:gz") as archive:
                for path in sorted((stage / "app").rglob("*")):
                    archive.add(path, arcname=str(path.relative_to(stage / "app")), recursive=False)
                # Official fnpack 1.3.4 also places config inside app.tgz.
                archive.add(stage / "config", arcname="config")
                if override:
                    info = tarfile.TarInfo("injected.txt")
                    info.size = 4
                    archive.addfile(info, io.BytesIO(b"evil"))
            manifest = (stage / "manifest").read_text() + "checksum=" + hashlib.md5(app.getvalue()).hexdigest() + "\n"
            manifest = "\n".join(f"{key:23} = {value}" for key, value in
                                 (line.split("=", 1) for line in manifest.splitlines())) + "\n"
            fpk = self.work / "package.fpk"
            with tarfile.open(fpk, "w:gz") as archive:
                for name, data in (("app.tgz", app.getvalue()), ("manifest", manifest.encode())):
                    info = tarfile.TarInfo(name)
                    info.size = len(data)
                    archive.addfile(info, io.BytesIO(data))
                for name in ("config", "cmd", "ICON.PNG", "ICON_256.PNG"):
                    archive.add(stage / name, arcname=name)
            return fpk

        verify_fpk(create_fpk(), stage)
        with self.assertRaisesRegex(BuildError, "payload differs"):
            verify_fpk(create_fpk(True), stage)
        with self.assertRaisesRegex(BuildError, "signature record"):
            verify_fpk(create_fpk(), stage, signed=True)
        (stage / "app/unsupported:name").write_text("matches staging but cannot install")
        with self.assertRaisesRegex(BuildError, "fnOS-incompatible package path"):
            verify_fpk(create_fpk(), stage)

    def test_failed_pack_does_not_leave_an_unverified_fpk(self):
        from scripts.build_cli import BuildError, pack
        stage = self.work / "stage"
        stage.mkdir()
        tool = self.work / "fnpack"
        tool.write_text('#!/bin/sh\nprintf invalid > cn.timandes.fnos.duplicity.fpk\nexit 0\n')
        tool.chmod(0o755)
        output = self.work / "output"
        with self.assertRaises((BuildError, tarfile.TarError)):
            pack(stage, output, tool, nosign=True)
        self.assertFalse((output / "cn.timandes.fnos.duplicity.fpk").exists())

    def test_pack_requires_explicit_signing_mode(self):
        from scripts.build_cli import BuildError, pack
        with self.assertRaisesRegex(BuildError, "choose --nosign"):
            pack(self.work, self.work / "out", self.work / "unused-tool")

    def runtime_fixture(self):
        root = self.work / "runtime"
        for name in ("usr/share/ca-certificates", "usr/share/zoneinfo/Etc", "usr/lib/ssl", "etc"):
            (root / name).mkdir(parents=True, exist_ok=True)
        (root / "usr/share/ca-certificates/test.crt").write_bytes(b"test CA\n")
        (root / "usr/share/zoneinfo/Etc/UTC").write_bytes(b"TZif-test")
        (root / "usr/lib/ssl/cert.pem").symlink_to("../../../etc/ssl/certs/ca-certificates.crt")
        (root / "usr/share/zoneinfo/localtime").symlink_to("../../../etc/localtime")
        (root / "etc/rmt").symlink_to("../usr/sbin/rmt")
        return root

    def test_runtime_finalization_resolves_debian_generated_file_links(self):
        from scripts.build_cli import finalize_runtime
        root = self.runtime_fixture()
        (root / "usr/share/utc-alias").symlink_to("zoneinfo/Etc", target_is_directory=True)
        finalize_runtime(root)
        self.assertEqual((root / "usr/lib/ssl/cert.pem").read_bytes(), b"test CA\n")
        self.assertEqual((root / "usr/share/zoneinfo/localtime").read_bytes(), b"TZif-test")
        self.assertFalse((root / "etc/rmt").is_symlink())
        self.assertTrue(all(path.exists() for path in root.rglob("*") if path.is_symlink()))
        self.assertEqual((root / "usr/share/utc-alias/UTC").read_bytes(), b"TZif-test")

    def test_runtime_finalization_rejects_unexpected_dangling_links(self):
        from scripts.build_cli import BuildError, finalize_runtime
        root = self.runtime_fixture()
        (root / "etc/unexpected").symlink_to("missing-file")
        with self.assertRaisesRegex(BuildError, "dangling runtime symlink"):
            finalize_runtime(root)

    def test_runtime_omits_incompatible_manual_pages_and_preserves_notices(self):
        from scripts.build_cli import finalize_runtime
        root = self.runtime_fixture()
        manual = root / "usr/share/man/man3/File::Find::Rule.3pm.gz"
        manual.parent.mkdir(parents=True)
        manual.write_bytes(b"optional manual")
        notice = root / "usr/share/doc/example/copyright"
        notice.parent.mkdir(parents=True)
        notice.write_bytes(b"upstream copyright notice")
        finalize_runtime(root)
        self.assertFalse((root / "usr/share/man").exists())
        self.assertEqual(notice.read_bytes(), b"upstream copyright notice")

    def test_runtime_rejects_incompatible_names_outside_optional_manuals(self):
        from scripts.build_cli import BuildError, finalize_runtime
        root = self.runtime_fixture()
        (root / "etc/unsafe:name").write_bytes(b"not safe for fnOS installer")
        with self.assertRaisesRegex(BuildError, "fnOS-incompatible package path"):
            finalize_runtime(root)


if __name__ == "__main__":
    unittest.main()
