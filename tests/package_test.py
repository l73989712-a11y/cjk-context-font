from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import unittest
import zipfile
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"


class PackageTest(unittest.TestCase):
    def package(self) -> tuple[Path, Path, dict[str, str]]:
        subprocess.run([sys.executable, str(ROOT / "scripts" / "package.py")], cwd=ROOT, check=True)
        manifest = json.loads((ROOT / "src" / "manifest.json").read_text(encoding="utf-8"))
        paths = (
            DIST / f"cjk-context-font-{manifest['version']}-chromium.zip",
            DIST / f"cjk-context-font-{manifest['version']}-source.zip",
        )
        return (*paths, {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths})

    def git_status(self) -> str:
        return subprocess.run(
            ["git", "status", "--porcelain"], cwd=ROOT, check=True,
            capture_output=True, text=True,
        ).stdout

    def inspect(self, path: Path) -> list[str]:
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            for name in names:
                self.assertFalse(name.startswith("/"))
                self.assertNotIn("\\", name)
                self.assertFalse(any(part in ("", ".", "..") for part in Path(name).parts))
                self.assertFalse(any(bad in name.split("/") for bad in (
                    ".git", "dist", "node_modules", "__pycache__", "evidence", ".tmp-r1-venv",
                )))
                self.assertFalse(name.endswith((".pyc", ".zip")))
            return names

    def test_formal_archives_are_safe_and_deterministic(self):
        before = self.git_status()
        runtime, source, first = self.package()
        self.assertEqual(runtime.parent, DIST)
        self.assertEqual(source.parent, DIST)
        self.assertTrue(runtime.is_file() and source.is_file())
        runtime_names = self.inspect(runtime)
        source_names = self.inspect(source)
        self.assertIn("manifest.json", runtime_names)
        for required in ("README.md", "README.en.md", "PRIVACY.md", "SUPPORT.md", "SECURITY.md", "CHANGELOG.md", "docs/permissions.md"):
            self.assertIn(required, runtime_names)
        version = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))["version"]
        prefix = f"cjk-context-font-{version}/"
        self.assertTrue(source_names)
        self.assertTrue(all(name.startswith(prefix) for name in source_names))
        self.assertNotIn("dist/", "\n".join(source_names))
        _, _, second = self.package()
        self.assertEqual(first, second)
        self.assertEqual(before, self.git_status())
        self.assertFalse((ROOT.parent / f"cjk-context-font-{version}.zip").exists())
        self.assertFalse((ROOT.parent / f"cjk-context-font-{version}-source.zip").exists())

    def test_preserves_other_archives_and_excludes_ignored_files(self):
        token = uuid.uuid4().hex
        ignored = ROOT / f".env.cjkcf-package-test-{token}"
        untracked = ROOT / f"cjkcf-package-private-{token}.txt"
        unrelated = DIST / f"unrelated-{token}.zip"
        DIST.mkdir(exist_ok=True)
        try:
            ignored.write_text("private fixture", encoding="utf-8")
            untracked.write_text("untracked fixture", encoding="utf-8")
            unrelated.write_bytes(b"unrelated archive")
            _, source, _ = self.package()
            self.assertEqual(unrelated.read_bytes(), b"unrelated archive")
            with zipfile.ZipFile(source) as archive:
                self.assertFalse(any(ignored.name in name for name in archive.namelist()))
                self.assertFalse(any(untracked.name in name for name in archive.namelist()))
        finally:
            ignored.unlink(missing_ok=True)
            untracked.unlink(missing_ok=True)
            unrelated.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
