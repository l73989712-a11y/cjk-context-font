import { existsSync, readFileSync, readdirSync } from "node:fs";
import { dirname, resolve } from "node:path";

const root = process.cwd();
const files = [];
function collectMarkdown(directory) {
  for (const entry of readdirSync(directory, { withFileTypes: true })) {
    if ([".git", "dist", "node_modules", "__pycache__", "evidence", ".tmp-r1-venv"].includes(entry.name)) continue;
    const full = resolve(directory, entry.name);
    if (entry.isDirectory()) collectMarkdown(full);
    else if (entry.isFile() && entry.name.endsWith(".md")) files.push(full);
  }
}
collectMarkdown(root);
const linkPattern = /!?(?:\[[^\]]*\])\(([^)\s]+)(?:\s+[^)]*)?\)/g;
const errors = [];

for (const file of files) {
  const source = readFileSync(file, "utf8");
  let match;
  while ((match = linkPattern.exec(source))) {
    const target = match[1].replace(/^<|>$/g, "");
    if (/^(?:https?:|mailto:|#)/i.test(target)) continue;
    const clean = target.split("#", 1)[0];
    if (!clean || clean.includes("\\") || clean.startsWith("/")) {
      errors.push(`${file}: unsafe link ${target}`);
      continue;
    }
    const resolved = resolve(dirname(resolve(root, file)), clean);
    if (resolved !== root && !resolved.startsWith(`${root}/`) && !resolved.startsWith(`${root}\\`)) {
      errors.push(`${file}: path escapes repository ${target}`);
    } else if (!existsSync(resolved)) {
      errors.push(`${file}: missing link target ${target}`);
    }
  }
}

const changelog = readFileSync(resolve(root, "CHANGELOG.md"), "utf8");
if ((changelog.match(/^# Changelog$/gm) || []).length !== 1) {
  errors.push("CHANGELOG.md: expected exactly one '# Changelog' heading");
}
const manifest = JSON.parse(readFileSync(resolve(root, "src/manifest.json"), "utf8"));
const pkg = JSON.parse(readFileSync(resolve(root, "package.json"), "utf8"));
if (manifest.version !== pkg.version) errors.push("manifest/package version mismatch");
if (errors.length) {
  console.error(errors.join("\n"));
  process.exit(1);
}
console.log(`Documentation checks passed for ${manifest.version}`);
