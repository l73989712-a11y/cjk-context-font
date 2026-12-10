# Changelog

## 1.3.0

- 网页右键菜单新增“查看当前文字识别结果”：一键在页面内以浮层提示展示当前元素的识别语言、置信度、判定依据、字体样式，或明确说明受保护/未触发原因。
- 新增当前网站快速开关快捷键（默认 `Alt+Shift+C`，可在 `chrome://extensions/shortcuts` 自定义，无需额外权限），一键切换当前站点的启用/停用状态并即时恢复或重扫页面。
- 扩充严格简体特有字表（新增 65 个严格排除 Big5 与 Shift_JIS 的高频中文网页字）与繁体特有字表（`錄歷戶檔`），修正旧表中的 `钟`→`鍾`，显著提升纯汉字中文界面短词的识别率且对日文汉字零误判。

## 1.2.0

- 识别引擎新增 76 个严格排除 GB2312（简体）与 Big5（繁体）的日文特有新字体特征（`JAPANESE_SHINJITAI_HINTS`），使「東京駅」「図書館」「経済新聞」「発売予定」等纯汉字日文词条在均衡模式下即可准确识别，同时对简繁中文零误判。
- 设置页新增个人词典条目内联语言切换（无需删改重建）、词典/规则/站点偏好实时条目计数徽章，以及底部“有未保存更改”状态提示。
- 扩充黄金语料库、单元测试（50 项）与真实浏览器 UI E2E 回归（13 项）。

## 1.1.0

- 设置页新增 4 套跨平台一键字体预设（Windows 推荐、Noto/思源黑体、macOS 推荐、衬线阅读）及基于本地 Canvas 基线测量的实时已安装字体命中提示。
- 设置页新增个人词典与站点规则即时筛选、回车快捷添加以及跨标签页 `chrome.storage.onChanged` 实时同步。
- 扩展弹窗新增折叠式“快速添加词典”面板与开关切换后的语言统计实时刷新；修复独立弹窗窗口下无法定位当前网页标签页的问题。
- 新增 X/Twitter（`x.com` / `twitter.com`）、GitHub（`github.com`）与 Pixiv（`pixiv.net`）站点适配器。
- 加固设置页站点规则导入：统一接入 2 MB 体积限制与严格数据清洗（`parseRulesImport` + `mergeLocalData`）。
- 强化本地 E2E 测试基础设施（规避 Chromium `ERR_UNSAFE_PORT` 临时端口冲突），新增 `v11_ui_features.py` 端到端回归测试。

## 1.0.0

- 减少动态文本识别结果不变时重复写入网页属性，保留语言变化与关闭恢复路径。
- 新增 Gemini、Claude、DeepSeek 流式对话站点适配器；扩展弹窗新增当前页面已应用语言统计。
- 强化右键手动纠错保护边界（跳过代码、ruby、编辑器和忽略区域），修复清除临时选区标记时残留包装节点及删除站点规则后的即时恢复问题。
- 修复打包时删除其他 ZIP 的问题；源码包限定 Git 已跟踪或暂存的文件，避免意外收录本地未跟踪文件。
- 增加配置备份导入导出、设置数据清理、上限和合并。
- 增加完整图标集及 popup/options 发布界面和文档包装。
- 从已验证的 Chromium 安装成品重建完整源码树。
- 保留默认稳定 DOM 模式，改进含换行机会元素的文本容器处理、动态更新后的旧字体清理及装饰性假名的中文识别。
- 修复可选 open Shadow DOM 的宿主发现、保护边界、观察器生命周期及关闭恢复；默认仍关闭。
- 修复 popup 打开设置后的关闭行为，并允许失败时重试。
- 增加实际字体 CDP、公开网页配对、视口、手动纠错、120 秒流式对话压测以及 Chrome Stable 开发者模式加载与工具栏弹窗验证。

## 0.6.0

- 增加保守、均衡、积极三档识别策略。
- 引入标题语境权重，降低宽泛纯汉字词在正文中的误判。
- 增加中日混合整句的中文上下文保护。
- 增加文字系统密度、决策差值和识别来源。
- 增加字体实时预览和结构化误判报告。
- 扩充黄金语料和识别单元测试。
- 合并 0.5.0 发布后的 GitHub Actions E2E 修复。

## 0.5.0

- Introduced modular `src/` source layout and reproducible flat Chromium build.
- Added bounded LRU classification cache and cache diagnostics.
- Added declarative site adapter framework for Bilibili, YouTube, ChatGPT, Niconico and Wikipedia.
- Added optional numeric-only developer diagnostics overlay.
- Added real unpacked-extension Playwright test and benchmark script.
- Added tag-triggered GitHub Release workflow.
- Preserved safe DOM defaults and ruby/annotation-script protection.

## 0.4.0

- 增加全局和网站级个人词典。
- 增加完全/包含匹配和右键快捷操作。
- 增加识别试验台与可解释数据属性。
- 增加黄金语料、发布安全检查和开源仓库模板。
- 保持 0.2.2 起的稳定 DOM 默认值。

## 0.3.0

- 抽出无 DOM 依赖的 `core.js` 识别模块。
- 为识别理由与评分增加单元测试。
- 增加当前标签页运行诊断和可复制报告。
- 增加动态 DOM、稳定模式和 ruby 兼容的浏览器回归测试。
- 增加静态检查、测试和打包脚本。
- 保持 0.2.2 稳定 DOM 模式为默认行为。
- 修正升级迁移：只有从 0.2.2 之前版本升级时才强制安全设置。

## 0.2.2

- 默认稳定模式，不再自动改写文本节点结构。
- 跳过 ruby 与片假名注音脚本生成节点。
- 合并动态 Mutation，修复页面卡顿与脚本冲突。
