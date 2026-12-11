# CJK Context Font 1.6.0

[English](README.en.md)

一个按局部语言语境为简体中文、繁体中文、日文和韩文选择本地字体的 Chromium Manifest V3 扩展。

- 完全本地识别，无遥测、广告或远程代码；
- 默认使用稳定 DOM 模式，不拆分或替换网页文本节点；
- 支持动态页面、个人词典、站点元素规则和站点级默认语言；
- 跳过 `ruby`、`rt`、`rp` 与片假名注释脚本生成区域；
- 提供可解释识别试验台、字体实时预览、完整配置备份和页面诊断。

## 安装

**从源码目录直接加载（开发者最方便）**：运行 `npm run build`（或 `npm run package`）后，在 `chrome://extensions` 启用开发者模式，点击“加载未打包的扩展程序”，选择仓库内的 `dist/chromium` 目录。之后每次重新构建，只需在扩展页点击刷新按钮。

**从发行包安装**：

1. 从 GitHub Releases 下载 `cjk-context-font-1.6.0-chromium.zip`；
2. 完整解压；
3. 打开 `chrome://extensions` 并启用开发者模式；
4. 点击“加载未打包的扩展程序”；
5. 选择直接包含 `manifest.json` 的解压目录。

## 日常使用

- **工具栏弹窗**：全局/当前网站开关、此站纯汉字默认语言、当前页面已应用语言统计、配置字体缺失提示、快速添加个人词典；
- **网页右键菜单**：临时指定或记住某元素的语言、加入全局/本站词典、**查看当前文字识别结果**（语言、置信度、依据、实际命中的本机字体）；
- **快捷键** `Alt+Shift+C`：一键启用/停用当前网站（可在 `chrome://extensions/shortcuts` 修改）；
- **设置页**：一键字体预设（Windows / Noto·思源 / macOS / 衬线）与已安装字体检测、个人词典与站点规则筛选和编辑、识别试验台、完整备份与恢复；
- **嵌入式内容**：评论组件、播放器等 iframe 中的文字也会按上下文识别；关闭当前网站时，其嵌入框架也会恢复。

## 为什么需要它

同一 Unicode 汉字在简体中文、繁体中文、日文和韩文字体中可能具有不同字形。网页若没有准确标记局部语言，浏览器通常只能使用页面级或系统级默认字体。本扩展在本地分析文字系统、上下文、标题语境、`lang`、个人词典和站点规则，再选择对应字体。纯汉字短串缺少足够证据时不能保证百分之百识别；个人词典和站点规则是正式的纠错机制。

## 安全设计

正式版默认值：

```text
稳定 DOM 模式          开启
连续文本节点拆分       关闭
自动写入 lang          关闭
开放式 Shadow DOM      关闭
注入所有 iframe        开启（仅应用字体，不额外请求任何权限）
```

识别证据不足时，扩展可以保持不处理。纯汉字短串不可能总是被可靠地区分，因此个人词典和站点规则是正式设计的一部分，而不是临时补丁。

## 开发

```bash
npm run check
npm run docs:check
npm test
npm run build
npm run test:e2e
npm run test:extension
npm run test:r1:local
# 公开网站 smoke test（需要明确启用）
npm run test:r1:public
npm run benchmark
npm run release:check
npm run test:package
npm run package
```

`npm run package` 在 `dist/` 生成运行包和源码包，不删除其他 ZIP。源码包只包含 Git 已跟踪或已暂存的文件（内容取自当前工作区），新文件须先用 `git add` 纳入；未跟踪文件和测试证据不会打包。请在发布前检查包内容及源码状态，包括已跟踪的敏感文件。

- [架构](docs/architecture.md)
- [识别模型](docs/detection.md)
- [性能](docs/performance.md)
- [测试](docs/testing.md)
- [R1 自动化验收](docs/r1-automation.md)
- [R2 自动化质量门禁](docs/r2-quality-gates.md)
- [权限说明](docs/permissions.md)
- [正式发布清单](docs/release-checklist.md)
- [商店文案草案](docs/store-listing.md)
- [隐私政策](PRIVACY.md)
- [支持与问题报告](SUPPORT.md)

## 开源许可

MIT License。参见 [LICENSE](LICENSE)。
