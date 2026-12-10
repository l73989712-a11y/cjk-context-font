from pathlib import Path
import json, subprocess, sys, zipfile

ROOT = Path(__file__).resolve().parents[1]
subprocess.run([sys.executable, str(ROOT / "scripts" / "build.py")], check=True)
manifest = json.loads((ROOT / "src" / "manifest.json").read_text(encoding="utf-8"))
version = manifest["version"]
DIST = ROOT / "dist"
RUNTIME = DIST / "chromium"

runtime_zip = DIST / f"cjk-context-font-{version}-chromium.zip"
source_zip = DIST / f"cjk-context-font-{version}-source.zip"

FIXED_DATE = (2020, 1, 1, 0, 0, 0)

def add_file(archive: zipfile.ZipFile, path: Path, arcname: Path) -> None:
    info = zipfile.ZipInfo(arcname.as_posix(), FIXED_DATE)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.create_system = 3
    info.external_attr = 0o100644 << 16
    archive.writestr(info, path.read_bytes())

with zipfile.ZipFile(runtime_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
    for path in sorted((p for p in RUNTIME.rglob("*") if p.is_file()), key=lambda p: p.relative_to(RUNTIME).as_posix()):
        add_file(archive, path, path.relative_to(RUNTIME))

exclude_parts = {
    ".git", ".tmp-playwright-profile", "__pycache__", "dist", "node_modules",
    ".pytest_cache", "evidence", ".tmp-r1-venv",
}
exclude_suffixes = {".zip", ".pyc"}
top = Path(f"cjk-context-font-{version}")
files = subprocess.check_output(
    ["git", "-C", str(ROOT), "ls-files", "-z", "--cached"]
).decode("utf-8").split("\0")
with zipfile.ZipFile(source_zip, "w", zipfile.ZIP_DEFLATED) as archive:
    for name in sorted(set(filter(None, files))):
        relative = Path(name)
        path = ROOT / relative
        if (not path.is_file() or path.is_symlink() or any(part in exclude_parts for part in relative.parts)
                or path.suffix.lower() in exclude_suffixes):
            continue
        add_file(archive, path, top / relative)
print(runtime_zip); print(source_zip)
