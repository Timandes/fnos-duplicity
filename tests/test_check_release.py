"""Exercise the version boundary before a release can access signing material."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ReleaseChecks(unittest.TestCase):
    def check(self, tag, manifest="appname=cn.timandes.fnos.duplicity\nversion=0.1.0\n"):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "manifest"
            path.write_text(manifest)
            return subprocess.run(
                [sys.executable, "-m", "scripts.check_release", tag, "--manifest", str(path)],
                cwd=ROOT, capture_output=True, text=True,
            )

    def test_matching_stable_tag_is_accepted(self):
        result = self.check("v0.1.0")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_mismatched_tag_is_rejected(self):
        result = self.check("v0.1.1")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("tag", result.stderr)

    def test_noncanonical_tags_are_rejected(self):
        for tag in ("0.1.0", "v0.1.0-rc.1", "v0.1.0+build", "v01.1.0", "v0.1.0\n"):
            with self.subTest(tag=tag):
                result = self.check(tag)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("tag", result.stderr)

    def test_missing_or_duplicate_version_is_rejected(self):
        for content in ("appname=test\n", "version=0.1.0\nversion=0.1.0\n"):
            with self.subTest(content=content):
                result = self.check("v0.1.0", content)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("version", result.stderr)

    def test_noncanonical_manifest_versions_are_rejected(self):
        for version in ("01.1.0", "0.1", "0.1.0-rc.1", "0.1.0+build", ""):
            with self.subTest(version=version):
                result = self.check(f"v{version}", f"version={version}\n")
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("version", result.stderr)


if __name__ == "__main__":
    unittest.main()
