import { existsSync, readFileSync } from "node:fs";
const manifest = JSON.parse(readFileSync("src/manifest.json", "utf8"));
const core = readFileSync("src/content/core.js", "utf8");
const content = readFileSync("src/content/content.js", "utf8");
const defaultsMatch = core.match(/const DEFAULTS = Object\.freeze\(\{([\s\S]*?)\n  \}\);/u);
if (!defaultsMatch) throw new Error("无法读取 DEFAULTS");
const defaults = defaultsMatch[1];
for (const expected of [
  "safeDomMode: true", "segmentMixedText: false", "recognitionMode: \"balanced\"", "processOpenShadowRoots: false",
  "applyLangAttribute: false", "developerOverlay: false"
]) {
  if (!defaults.includes(expected)) throw new Error(`危险默认值检查失败：${expected}`);
}
if (!content.includes('"RUBY", "RT", "RP"')) throw new Error("ruby 保护缺失");
if (!content.includes('[data-kt-generated="true"]')) throw new Error("片假名脚本保护缺失");
if (manifest.content_scripts?.[0]?.all_frames !== false) throw new Error("all_frames 必须保持 false");
if (!manifest.content_scripts?.[0]?.js?.includes("text-engine.js")) throw new Error("文本引擎模块未加载");
if (!existsSync("src/options/config.js")) throw new Error("v1.0.0 配置模块缺失");
for (const size of ["16", "32", "48", "128"]) {
  const icon = manifest.icons?.[size];
  if (icon !== `icons/icon${size}.png` || !existsSync(`src/${icon}`)) {
    throw new Error(`v1.0.0 图标声明错误：${size}`);
  }
}
console.log(`Release safety checks passed for ${manifest.version}`);
