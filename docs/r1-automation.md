# R1 自动化验收

R1 建立了一条与日常浏览器隔离的扩展验收路径。它把语言识别、CSS 应用、平台字体和视觉截图分开记录，避免把“网页被拦截”或“截图失败”误判成扩展代码失败。

## 运行环境

在 Windows 上准备 Python Playwright 和一个 Chromium 可执行文件，然后设置：

```powershell
$env:CHROMIUM_PATH = "C:\Path\to\chrome.exe"
python tests/e2e/r1_harness.py
python tests/e2e/r1_harness.py --public
```

R1 实际使用的是一个临时持久化 profile，并通过 `--disable-extensions-except` 和 `--load-extension` 加载 `dist/chromium`。它不会读取日常 Chrome profile、Cookie 或登录状态。

R2 的负向质量门禁可以通过 `npm run test:r2:gates` 运行。它验证缺少业务内容、空 CDP 字体数组、导航阻塞和 wrapper 都不能被报告为完整 PASS。

## 本地验收

本地页面 `tests/fixtures/dynamic.html` 覆盖日文、简体中文、繁体中文、纯汉字歧义、嵌套 DOM、Ruby 和动态内容。访问 URL 会带 `cjkcf_test=1`，扩展只在 loopback 页面上发布诊断计数器。报告同时记录：

- 处理节点和跳过节点；
- 生成包装节点数量；
- 扩展类名和计算 `font-family`；
- `document.fonts.check()` 的结果；
- `CSS.getPlatformFontsForNode` 返回的 `familyName`、PostScript 名称和 glyphCount；
- 控制台、页面错误和请求失败；
- 截图和页面状态。

## 公开网站 smoke test

公开测试只访问不需要登录的首页或公开入口，当前包括 YouTube、Bilibili、Wikipedia 中文、Wikipedia 日文和 Niconico。可以用 `--only` 只复跑一个案例：

```powershell
python tests/e2e/r1_harness.py --public --no-local --only wikipedia-zh wikipedia-ja
```

测试结果区分以下状态：

- `PASS`：导航完成，并取得 DOM/CSS/CDP 证据；
- `FAIL`：扩展或测试流程在可访问页面上出现错误；
- `BLOCKED`：网络、站点限制或导航阻塞；
- `visualEvidence=BLOCKED`：页面证据已取得，但截图阶段被浏览器字体等待或其他渲染限制阻塞；
- `contentEvidence=DEGRADED`：页面可以打开，但公开页面没有足够可比的文字内容。

网站自己的控制台错误、广告请求失败和网络取消请求会原样保存在 `events`，不能单独当作扩展缺陷。

## 证据位置

本轮证据保存在 `evidence/r1/`。正式源码 ZIP 排除该目录和本地 `.tmp-r1-venv`，避免临时日志、截图、虚拟环境和用户环境信息进入发布包。
