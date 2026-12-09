"""Reject release tags that do not identify the manifest's stable version."""
import argparse
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
STABLE_VERSION = r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)"


def check_release(tag, manifest):
    versions = []
    for line in manifest.read_text().splitlines():
        key, sep, value = line.partition("=")
        if sep and key.strip() == "version":
            versions.append(value.strip())
    if len(versions) != 1 or not re.fullmatch(STABLE_VERSION, versions[0]):
        raise ValueError("manifest must contain exactly one stable version (x.y.z)")
    if tag != f"v{versions[0]}":
        raise ValueError(f"release tag must match manifest version: v{versions[0]}")
    return versions[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag")
    parser.add_argument("--manifest", type=Path, default=ROOT / "packages/cli/manifest")
    args = parser.parse_args()
    try:
        version = check_release(args.tag, args.manifest)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f"Release tag and manifest agree: v{version}")


if __name__ == "__main__":
    main()
