# R2 自动化质量门禁

R2 在 R1 harness 的基础上增加了真正的质量状态和本地动态断言。执行环境仍然是临时持久化 profile，不读取日常浏览器 Cookie 或登录状态。

## 入口

```powershell
$env:CHROMIUM_PATH = "$env:LOCALAPPDATA\ms-playwright\chromium-1243\chrome-win64\chrome.exe"
python tests/e2e/r2_quality_harness.py --local --output evidence/r2/local-final
python tests/e2e/r2_quality_harness.py --public --only youtube-watch bilibili-video --output evidence/r2/public-video-deep
python tests/e2e/r2_quality_gate_test.py
```

公开案例可以单独运行，不需要每次重跑完整站点矩阵。R2 深测案例包括 YouTube 搜索和公开视频、Bilibili 搜索和公开视频、Niconico 搜索，以及 Wikipedia 中文/日文页面。

## 多维状态

每个案例分别记录：

- `execution`：导航和采集流程是否运行；
- `extension`：扩展是否启用并实际产生处理标记；
- `content`：目标业务内容是否存在；
- `L1`：语言分类是否有明确真值；
- `L2`：计算 CSS 是否有字体结果；
- `L3`：CDP 平台字体是否返回非空 glyph 信息；
- `L4`：截图是否取得，并不把截图成功当作视觉正确；
- `stability`：wrapper、Ruby 保护和动态处理是否保持稳定。

公开页面只要出现 `UNKNOWN`，质量结果就会是 `PARTIAL`；wrapper 或明确断言失败会是 `FAIL`。这样 HTTP 200 或 DOM 采集成功不能单独产生完整 PASS。

## 本地动态断言

本地测试真实加载扩展后会：

1. 检查简体、繁体、日文和 Ruby 保护；
2. 截取扩展关闭和开启的全页及局部截图；
3. 调用 `addDynamicItems(120)`；
4. 等待至少 100 个新增元素被应用；
5. 修改第一条动态文本；
6. 删除最后 20 条；
7. 检查 MutationObserver 计数、缓存命中、wrapper 和队列状态。

R2 当前本地结果为全部 PASS：120 条插入中最终保留并处理 100 条，`mutationRecords=22`，`generatedWrappers=0`，Ruby wrapper 为 0。

## 覆盖率

覆盖率以可见 CJK 文本节点为分母，排除脚本、样式、Ruby、隐藏、编辑器和 iframe 等不应处理区域。报告同时保存候选文本、可见候选、已覆盖文本节点和字符数，不能将 `[data-cjkcf-applied]` 数量直接当作覆盖率。

真实页面的覆盖率只代表本次页面状态和采样范围，不代表整站覆盖率。
