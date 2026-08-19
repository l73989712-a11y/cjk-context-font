from pathlib import Path
import json, shutil

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
DEST = ROOT / "dist" / "chromium"
if DEST.exists(): shutil.rmtree(DEST)
DEST.mkdir(parents=True)

MAPPING = {
    "manifest.json": "manifest.json",
    "background/background.js": "background.js",
    "content/core.js": "core.js",
    "content/diagnostics.js": "diagnostics.js",
    "content/site-adapters.js": "site-adapters.js",
    "content/text-engine.js": "text-engine.js",
    "content/dev-overlay.js": "dev-overlay.js",
    "content/content.js": "content.js",
    "styles/content.css": "content.css",
    "options/options.html": "options.html",
    "options/options.js": "options.js",
    "options/config.js": "config.js",
    "popup/popup.html": "popup.html",
    "popup/popup.js": "popup.js",
    "styles/ui.css": "ui.css",
}

def copy_text(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(source.read_bytes().replace(b"\r\n", b"\n"))

for source, target in MAPPING.items():
    path = SRC / source
    if not path.is_file(): raise FileNotFoundError(path)
    copy_text(path, DEST / target)
for name in ["README.md", "PRIVACY.md", "LICENSE"]:
    copy_text(ROOT / name, DEST / name)
for name in ["README.en.md", "SUPPORT.md", "SECURITY.md", "CHANGELOG.md"]:
    copy_text(ROOT / name, DEST / name)
for name in [
    "architecture.md", "detection.md", "performance.md", "testing.md",
    "permissions.md", "release-checklist.md", "store-listing.md",
]:
    copy_text(ROOT / "docs" / name, DEST / "docs" / name)
(DEST / "icons").mkdir()
for name in ["icon16.png", "icon32.png", "icon48.png", "icon128.png"]:
    shutil.copy2(SRC / "icons" / name, DEST / "icons" / name)
manifest = json.loads((DEST / "manifest.json").read_text(encoding="utf-8"))
print(f"Built Chromium extension {manifest['version']} at {DEST}")
