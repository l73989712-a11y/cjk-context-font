# CJK Context Font 1.0.0

[English](README.en.md)

一个按局部语言语境为中文、日文、繁体中文和韩文选择本地字体的 Chromium 扩展。

- 完全本地识别，无遥测、广告或远程代码；
- 默认使用稳定 DOM 模式，不拆分或替换网页文本节点；
- 支持动态页面、个人词典、站点元素规则和站点级默认语言；
- 跳过 `ruby`、`rt`、`rp` 与片假名注释脚本生成区域；
- 提供可解释识别试验台、字体实时预览、完整配置备份和页面诊断；
- CI 自动执行单元测试、动态页面回归测试、安装级测试、安全检查与打包。

## 安装

1. 从 GitHub Releases 下载 `cjk-context-font-1.0.0-chromium.zip`；
2. 完整解压；
3. 打开 `chrome://extensions` 并启用开发者模式；
4. 点击“加载未打包的扩展程序”；
5. 选择直接包含 `manifest.json` 的解压目录。

## 为什么需要它

同一 Unicode 汉字在简体中文、繁体中文、日文和韩文字体中可能具有不同字形。网页若没有准确标记局部语言，浏览器通常只能使用页面级或系统级默认字体。本扩展在本地分析文字系统、上下文、标题语境、`lang`、个人词典和站点规则，再选择对应字体。

## 安全设计

正式版默认值：

```text
稳定 DOM 模式          开启
连续文本节点拆分       关闭
自动写入 lang          关闭
开放式 Shadow DOM      关闭
注入所有 iframe        关闭
```

识别证据不足时，扩展可以保持不处理。纯汉字短串不可能总是被可靠地区分，因此个人词典和站点规则是正式设计的一部分，而不是临时补丁。

## 开发

```bash
npm run check
npm test
npm run build
npm run test:e2e
npm run test:extension
npm run benchmark
npm run release:check
npm run package
```

- [架构](docs/architecture.md)
- [识别模型](docs/detection.md)
- [性能](docs/performance.md)
- [测试](docs/testing.md)
- [权限说明](docs/permissions.md)
- [正式发布清单](docs/release-checklist.md)
- [商店文案草案](docs/store-listing.md)
- [隐私政策](PRIVACY.md)
- [支持与问题报告](SUPPORT.md)

## 开源许可

MIT License。参见 [LICENSE](LICENSE)。
