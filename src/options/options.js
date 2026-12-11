"use strict";

const DEFAULTS = {
  enabled: true,
  ambiguousHan: "inherit",
  recognitionMode: "balanced",
  observeDynamic: true,
  processOpenShadowRoots: false,
  safeDomMode: true,
  segmentMixedText: false,
  acgTitleHeuristics: true,
  applyLangAttribute: false,
  developerOverlay: false,
  minimumTextLength: 1,
  maximumTextLength: 5000,
  ignoreSelectors:
    '[contenteditable="true"],[contenteditable="plaintext-only"],.CodeMirror,.monaco-editor,.ace_editor',
  jaSans:
    '"Noto Sans JP","Noto Sans CJK JP","Yu Gothic UI","Yu Gothic","Meiryo",sans-serif',
  jaSerif:
    '"Noto Serif JP","Noto Serif CJK JP","Yu Mincho","MS PMincho",serif',
  zhHansSans:
    '"Microsoft YaHei UI","Microsoft YaHei","Noto Sans CJK SC","Source Han Sans SC",sans-serif',
  zhHansSerif:
    '"Noto Serif CJK SC","Source Han Serif SC","SimSun",serif',
  zhHantSans:
    '"Microsoft JhengHei UI","Microsoft JhengHei","Noto Sans CJK TC","Source Han Sans TC",sans-serif',
  zhHantSerif:
    '"Noto Serif CJK TC","Source Han Serif TC","PMingLiU",serif',
  koSans:
    '"Noto Sans KR","Noto Sans CJK KR","Malgun Gothic",sans-serif',
  koSerif:
    '"Noto Serif KR","Noto Serif CJK KR","Batang",serif'
};

const LANGUAGE_NAMES = {
  ja: "日文",
  "zh-Hans": "简体中文",
  "zh-Hant": "繁体中文",
  ko: "韩文",
  auto: "自动判断"
};

const IDS = Object.keys(DEFAULTS);
let localState = { siteRules: [], siteConfigs: {}, dictionaryEntries: [] };
let lastPlaygroundReport = null;
const Core = globalThis.CJKCFCore;
const Config = globalThis.CJKCFConfig;

function setStatus(message) {
  const status = document.getElementById("status");
  status.textContent = message;
  window.clearTimeout(setStatus.timeout);
  setStatus.timeout = window.setTimeout(() => { status.textContent = ""; }, 3500);
}

function initializeVersionLabels() {
  const version = chrome.runtime.getManifest().version;
  document.getElementById("versionBadge").textContent = `v${version}`;
  document.getElementById("aboutVersion").textContent = version;
}

function downloadJson(payload, filename) {
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function setForm(values) {
  for (const id of IDS) {
    const element = document.getElementById(id);
    if (!element) continue;
    if (element.type === "checkbox") element.checked = Boolean(values[id]);
    else element.value = values[id];
  }
}

function readForm() {
  const values = {};
  for (const id of IDS) {
    const element = document.getElementById(id);
    if (!element) continue;
    if (element.type === "checkbox") values[id] = element.checked;
    else if (element.type === "number") values[id] = Number(element.value);
    else values[id] = element.value.trim();
  }
  return values;
}

function createEmpty(message) {
  const empty = document.createElement("p");
  empty.className = "empty-state";
  empty.textContent = message;
  return empty;
}

function createDeleteButton(onClick) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "danger small-button";
  button.textContent = "删除";
  button.addEventListener("click", onClick);
  return button;
}

function updateCountBadge(id, count) {
  const badge = document.getElementById(id);
  if (badge) badge.textContent = String(count);
}

let hasUnsavedChanges = false;
function setDirty(isDirty) {
  hasUnsavedChanges = Boolean(isDirty);
  const badge = document.getElementById("dirtyBadge");
  if (badge) badge.hidden = !hasUnsavedChanges;
}

window.addEventListener("beforeunload", event => {
  if (!hasUnsavedChanges) return;
  event.preventDefault();
  event.returnValue = "";
});

function renderRules() {
  const container = document.getElementById("rulesList");
  container.replaceChildren();
  const query = String(document.getElementById("rulesFilter")?.value ?? "").trim().toLowerCase();

  const allRules = [...localState.siteRules].sort((a, b) =>
    String(a.host).localeCompare(String(b.host)) || Number(b.createdAt) - Number(a.createdAt)
  );
  updateCountBadge("rulesCount", allRules.length);

  if (allRules.length === 0) {
    container.append(createEmpty("尚未保存站点规则。"));
    return;
  }

  const rules = query
    ? allRules.filter(rule => {
      const langLabel = LANGUAGE_NAMES[rule.language] ?? rule.language;
      return `${rule.host} ${rule.selector} ${rule.sample ?? ""} ${langLabel}`.toLowerCase().includes(query);
    })
    : allRules;

  if (rules.length === 0) {
    container.append(createEmpty("没有匹配筛选条件的站点规则。"));
    return;
  }

  for (const rule of rules) {
    const item = document.createElement("article");
    item.className = "rule-item";

    const main = document.createElement("div");
    const heading = document.createElement("strong");
    heading.textContent = `${rule.host} · ${LANGUAGE_NAMES[rule.language] ?? rule.language}`;
    const selector = document.createElement("code");
    selector.textContent = rule.selector;
    const sample = document.createElement("p");
    sample.className = "rule-sample";
    sample.textContent = rule.sample ? `示例：${rule.sample}` : "无文本示例";
    main.append(heading, selector, sample);

    item.append(main, createDeleteButton(async () => {
      localState.siteRules = localState.siteRules.filter(item => item.id !== rule.id);
      await chrome.storage.local.set({ siteRules: localState.siteRules });
      renderRules();
      setStatus("已删除站点规则。刷新对应网页后生效。");
    }));
    container.append(item);
  }
}


function renderDictionary() {
  const container = document.getElementById("dictionaryList");
  container.replaceChildren();
  const query = String(document.getElementById("dictionaryFilter")?.value ?? "").trim().toLowerCase();
  const allEntries = [...localState.dictionaryEntries].sort((a, b) =>
    String(a.host ?? "").localeCompare(String(b.host ?? "")) ||
    String(a.term ?? "").localeCompare(String(b.term ?? ""))
  );
  updateCountBadge("dictionaryCount", allEntries.length);
  if (allEntries.length === 0) {
    container.append(createEmpty("个人词典为空。可以使用上方表单或网页右键菜单添加。"));
    return;
  }
  const entries = query
    ? allEntries.filter(entry => {
      const langLabel = LANGUAGE_NAMES[entry.language] ?? entry.language;
      return `${entry.term} ${entry.host || "所有网站"} ${langLabel}`.toLowerCase().includes(query);
    })
    : allEntries;
  if (entries.length === 0) {
    container.append(createEmpty("没有匹配筛选条件的词典项。"));
    return;
  }
  for (const entry of entries) {
    const item = document.createElement("article");
    item.className = "rule-item";
    const main = document.createElement("div");
    const heading = document.createElement("strong");
    heading.textContent = `${entry.term} · ${LANGUAGE_NAMES[entry.language] ?? entry.language}`;
    const details = document.createElement("p");
    details.className = "rule-sample";
    details.textContent = `${entry.matchMode === "contains" ? "包含匹配" : "完全匹配"} · ${entry.host || "所有网站"}`;
    main.append(heading, details);
    const controls = document.createElement("div");
    controls.className = "item-controls";
    const langSelect = document.createElement("select");
    langSelect.className = "inline-select";
    langSelect.setAttribute("aria-label", `${entry.term} 的目标语言`);
    for (const [code, label] of [["ja", "日文"], ["zh-Hans", "简体中文"], ["zh-Hant", "繁体中文"], ["ko", "韩文"]]) {
      const opt = document.createElement("option");
      opt.value = code;
      opt.textContent = label;
      if (entry.language === code) opt.selected = true;
      langSelect.append(opt);
    }
    langSelect.addEventListener("change", async () => {
      localState.dictionaryEntries = localState.dictionaryEntries.map(item =>
        item.id === entry.id ? { ...item, language: langSelect.value } : item
      );
      await chrome.storage.local.set({ dictionaryEntries: localState.dictionaryEntries });
      renderDictionary();
      setStatus(`已将“${entry.term}”更新为${LANGUAGE_NAMES[langSelect.value] ?? langSelect.value}。`);
    });
    controls.append(langSelect, createDeleteButton(async () => {
      localState.dictionaryEntries = localState.dictionaryEntries.filter(item => item.id !== entry.id);
      await chrome.storage.local.set({ dictionaryEntries: localState.dictionaryEntries });
      renderDictionary();
      setStatus("已删除词典项。已打开的页面会自动重新扫描。");
    }));
    item.append(main, controls);
    container.append(item);
  }
}

async function addDictionaryEntry() {
  const term = Core.normalizeDictionaryTerm(document.getElementById("dictionaryTerm").value);
  const language = document.getElementById("dictionaryLanguage").value;
  const matchMode = document.getElementById("dictionaryMatchMode").value;
  const host = document.getElementById("dictionaryHost").value.trim().toLowerCase().replace(/^https?:\/\//u, "").split("/")[0];
  if (!term || term.length > 160) {
    setStatus("请输入 1–160 个字符的词语或标题。");
    return;
  }
  const entry = {
    id: crypto.randomUUID(), term, language,
    matchMode: matchMode === "contains" ? "contains" : "exact",
    host, createdAt: Date.now()
  };
  localState.dictionaryEntries = localState.dictionaryEntries.filter(item => !(
    item.term === entry.term && item.host === entry.host && item.matchMode === entry.matchMode
  ));
  localState.dictionaryEntries.push(entry);
  await chrome.storage.local.set({ dictionaryEntries: localState.dictionaryEntries });
  document.getElementById("dictionaryTerm").value = "";
  renderDictionary();
  setStatus("已添加词典项。");
}

async function addBulkDictionaryEntries() {
  const textarea = document.getElementById("bulkDictionaryText");
  const entries = Config.parseBulkDictionaryLines(textarea?.value ?? "", {
    language: document.getElementById("bulkDictionaryLanguage")?.value ?? "ja",
    matchMode: document.getElementById("bulkDictionaryMatchMode")?.value ?? "exact",
    host: document.getElementById("bulkDictionaryHost")?.value ?? ""
  });
  if (entries.length === 0) {
    setStatus("请在文本框中每行输入至少一个有效词条。");
    return;
  }
  localState = Config.mergeLocalData(localState, { dictionaryEntries: entries });
  await chrome.storage.local.set({ dictionaryEntries: localState.dictionaryEntries });
  if (textarea) textarea.value = "";
  renderDictionary();
  setStatus(`已批量添加 ${entries.length} 条词典项。`);
}

function playgroundContext() {
  const text = document.getElementById("playgroundText").value;
  const host = document.getElementById("playgroundHost").value.trim().toLowerCase();
  const fallback = document.getElementById("playgroundFallback").value;
  const role = document.getElementById("playgroundRole").value;
  const dictionary = Core.findDictionaryMatch(text, localState.dictionaryEntries, host);
  return {
    text,
    host,
    context: {
      minimumTextLength: 1,
      maximumTextLength: 5000,
      inheritedLanguage: null,
      inheritedDistance: Infinity,
      locationLanguage: null,
      siteDefaultLanguage: "auto",
      ambiguousHan: fallback,
      browserLanguage: fallback === "inherit" ? "zh-Hans" : null,
      acgTitleHeuristics: document.getElementById("acgTitleHeuristics").checked,
      recognitionMode: document.getElementById("recognitionMode").value,
      textRole: role,
      titleLikelihood: role === "title" ? 1 : role === "body" ? 0 : 0.25,
      dictionaryLanguage: dictionary?.language ?? null,
      dictionaryEvidence: dictionary
    }
  };
}

function runPlayground() {
  const { text, host, context } = playgroundContext();
  const analysis = Core.analyzeText(text, context);
  lastPlaygroundReport = {
    format: "cjk-context-font-misclassification-report",
    version: 1,
    extensionVersion: chrome.runtime.getManifest().version,
    generatedAt: new Date().toISOString(),
    text,
    simulatedHost: host,
    settings: {
      recognitionMode: context.recognitionMode,
      fallback: context.ambiguousHan,
      role: context.textRole,
      acgTitleHeuristics: context.acgTitleHeuristics
    },
    analysis
  };
  document.getElementById("playgroundResult").textContent = JSON.stringify(analysis, null, 2);
  document.getElementById("copyPlaygroundReport").disabled = false;
}

async function addPlaygroundTextToDictionary() {
  const term = Core.normalizeDictionaryTerm(document.getElementById("playgroundText")?.value ?? "");
  if (!term || term.length > 160) {
    setStatus("请先在测试文本中输入 1–160 个字符的词语或标题。");
    return;
  }
  const language = document.getElementById("playgroundFixLanguage")?.value || "ja";
  const host = String(document.getElementById("playgroundHost")?.value ?? "")
    .trim().toLowerCase().replace(/^https?:\/\//u, "").split("/")[0].replace(/^\.+|\.+$/gu, "");
  const entry = {
    id: crypto.randomUUID(),
    term,
    language,
    matchMode: "exact",
    host,
    createdAt: Date.now()
  };
  localState = Config.mergeLocalData(localState, { dictionaryEntries: [entry] });
  await chrome.storage.local.set({ dictionaryEntries: localState.dictionaryEntries });
  renderDictionary();
  runPlayground();
  setStatus(`已将“${term.slice(0, 32)}”加入个人词典并重新运行识别。`);
}

async function copyPlaygroundReport() {
  if (!lastPlaygroundReport) runPlayground();
  try {
    await navigator.clipboard.writeText(JSON.stringify(lastPlaygroundReport, null, 2));
    setStatus("已复制误判报告。报告只包含试验台中主动输入的文字。");
  } catch (error) {
    setStatus(`复制失败：${error.message}`);
  }
}

const fontProbe = Core.createCanvasFontProbe?.() ?? null;

function detectInstalledFont(fontFamily) {
  if (!fontProbe) return { supported: false, matched: null };
  const { families, matched } = fontProbe.probe(fontFamily);
  return { supported: families.length > 0, matched: matched ?? null };
}

function updateFontPreviews() {
  const customText = String(document.getElementById("customPreviewText")?.value ?? "").trim();
  for (const preview of document.querySelectorAll("[data-preview-font]")) {
    if (!preview.dataset.defaultText) preview.dataset.defaultText = preview.textContent ?? "";
    preview.textContent = customText || preview.dataset.defaultText;
    const key = preview.dataset.previewFont;
    const input = document.getElementById(key);
    if (!input) continue;
    preview.style.fontFamily = input.value;
    const badge = document.querySelector(`[data-font-status="${key}"]`);
    if (!badge) continue;
    const probe = detectInstalledFont(input.value);
    if (!probe.supported) {
      badge.textContent = "";
      badge.className = "font-status";
    } else if (probe.matched) {
      badge.textContent = `✓ 已命中：${probe.matched}`;
      badge.className = "font-status font-status--ok";
    } else {
      badge.textContent = "⚠ 未检测到列表中字体（将回退系统默认）";
      badge.className = "font-status font-status--warn";
    }
  }
}

function applyFontPreset(presetId) {
  const preset = Config.FONT_PRESETS?.[presetId];
  if (!preset) return;
  for (const key of ["jaSans", "jaSerif", "zhHansSans", "zhHansSerif", "zhHantSans", "zhHantSerif", "koSans", "koSerif"]) {
    const input = document.getElementById(key);
    if (input && preset[key]) input.value = preset[key];
  }
  updateFontPreviews();
  setDirty(true);
  setStatus(`已载入“${preset.label}”预设，点击“保存设置”后生效。`);
}

function renderSiteConfigs() {
  const container = document.getElementById("siteConfigsList");
  container.replaceChildren();
  const entries = Object.entries(localState.siteConfigs)
    .sort(([a], [b]) => a.localeCompare(b));
  updateCountBadge("siteConfigsCount", entries.length);

  if (entries.length === 0) {
    container.append(createEmpty("尚未设置站点偏好。"));
    return;
  }

  for (const [host, config] of entries) {
    const item = document.createElement("article");
    item.className = "rule-item";
    const main = document.createElement("div");
    const heading = document.createElement("strong");
    heading.textContent = host;
    const details = document.createElement("p");
    details.className = "rule-sample";
    details.textContent = `${config.enabled === false ? "已停用" : "已启用"} · 纯汉字：${LANGUAGE_NAMES[config.defaultLanguage ?? "auto"] ?? "自动判断"}`;
    main.append(heading, details);

    const controls = document.createElement("div");
    controls.className = "item-controls";
    const enabledSelect = document.createElement("select");
    enabledSelect.className = "inline-select";
    enabledSelect.setAttribute("aria-label", `${host} 启用状态`);
    for (const [val, label] of [["true", "已启用"], ["false", "已停用"]]) {
      const opt = document.createElement("option");
      opt.value = val;
      opt.textContent = label;
      if ((config.enabled !== false ? "true" : "false") === val) opt.selected = true;
      enabledSelect.append(opt);
    }
    enabledSelect.addEventListener("change", async () => {
      localState.siteConfigs[host] = { ...config, enabled: enabledSelect.value !== "false" };
      await chrome.storage.local.set({ siteConfigs: localState.siteConfigs });
      renderSiteConfigs();
      setStatus(`已更新 ${host} 的站点偏好。`);
    });

    const langSelect = document.createElement("select");
    langSelect.className = "inline-select";
    langSelect.setAttribute("aria-label", `${host} 纯汉字默认语言`);
    for (const [code, label] of [["auto", "自动判断"], ["ja", "日文"], ["zh-Hans", "简体中文"], ["zh-Hant", "繁体中文"], ["ko", "韩文"]]) {
      const opt = document.createElement("option");
      opt.value = code;
      opt.textContent = label;
      if ((config.defaultLanguage ?? "auto") === code) opt.selected = true;
      langSelect.append(opt);
    }
    langSelect.addEventListener("change", async () => {
      localState.siteConfigs[host] = { ...config, defaultLanguage: langSelect.value };
      await chrome.storage.local.set({ siteConfigs: localState.siteConfigs });
      renderSiteConfigs();
      setStatus(`已更新 ${host} 的纯汉字默认语言。`);
    });

    controls.append(enabledSelect, langSelect, createDeleteButton(async () => {
      delete localState.siteConfigs[host];
      await chrome.storage.local.set({ siteConfigs: localState.siteConfigs });
      renderSiteConfigs();
      setStatus("已删除站点偏好。");
    }));
    item.append(main, controls);
    container.append(item);
  }
}

async function addSiteConfigEntry() {
  const hostInput = document.getElementById("siteConfigHost");
  const rawHost = String(hostInput?.value ?? "").trim().toLowerCase().replace(/^https?:\/\//u, "").split("/")[0].replace(/^\.+|\.+$/gu, "");
  if (!rawHost || rawHost.length > 253) {
    setStatus("请输入有效的网站域名，例如 www.bilibili.com。");
    return;
  }
  const enabledVal = document.getElementById("siteConfigEnabled")?.value !== "false";
  const defaultLanguage = document.getElementById("siteConfigLanguage")?.value ?? "auto";
  localState.siteConfigs[rawHost] = { enabled: enabledVal, defaultLanguage };
  await chrome.storage.local.set({ siteConfigs: localState.siteConfigs });
  if (hostInput) hostInput.value = "";
  renderSiteConfigs();
  setStatus(`已保存 ${rawHost} 的站点偏好。`);
}

async function restore() {
  const [values, local] = await Promise.all([
    chrome.storage.sync.get(DEFAULTS),
    chrome.storage.local.get({ siteRules: [], siteConfigs: {}, dictionaryEntries: [] })
  ]);
  setForm({ ...DEFAULTS, ...values });
  localState = {
    siteRules: Array.isArray(local.siteRules) ? local.siteRules : [],
    siteConfigs: local.siteConfigs && typeof local.siteConfigs === "object"
      ? local.siteConfigs
      : {},
    dictionaryEntries: Array.isArray(local.dictionaryEntries) ? local.dictionaryEntries : []
  };
  renderDictionary();
  renderRules();
  renderSiteConfigs();
  updateFontPreviews();
  setDirty(false);
}

async function save() {
  try {
    await chrome.storage.sync.set(readForm());
    setDirty(false);
    setStatus("已保存；已打开的网页会自动重新扫描。");
  } catch (error) {
    setStatus(`保存失败：${error.message}`);
  }
}

async function reset() {
  await chrome.storage.sync.set(DEFAULTS);
  setForm(DEFAULTS);
  updateFontPreviews();
  setDirty(false);
  setStatus("已恢复默认识别和字体设置；站点规则未删除。");
}

async function exportRules() {
  const payload = {
    format: "cjk-context-font-rules",
    version: 2,
    exportedAt: new Date().toISOString(),
    siteRules: localState.siteRules,
    siteConfigs: localState.siteConfigs,
    dictionaryEntries: localState.dictionaryEntries
  };
  downloadJson(payload, "cjk-context-font-rules.json");
  setStatus("已导出站点规则。");
}

async function importRules(file) {
  try {
    if (file.size > 2 * 1024 * 1024) throw new Error("规则文件超过 2 MB");
    const imported = Config.parseRulesImport(await file.text());
    localState = Config.mergeLocalData(localState, imported);
    await chrome.storage.local.set(localState);
    renderDictionary();
    renderRules();
    renderSiteConfigs();
    const configCount = Object.keys(imported.siteConfigs ?? {}).length;
    setStatus(`已导入并合并：${imported.siteRules.length} 条规则、${imported.dictionaryEntries.length} 条词典、${configCount} 条站点偏好。`);
  } catch (error) {
    setStatus(`导入失败：${error.message}`);
  }
}

async function exportBackup() {
  try {
    const syncSettings = await chrome.storage.sync.get(DEFAULTS);
    const payload = Config.createBackup({
      extensionVersion: chrome.runtime.getManifest().version,
      syncSettings,
      localData: localState,
      defaults: DEFAULTS
    });
    const date = new Date().toISOString().slice(0, 10);
    downloadJson(payload, `cjk-context-font-backup-${date}.json`);
    setStatus("已导出完整备份。");
  } catch (error) {
    setStatus(`导出失败：${error.message}`);
  }
}

async function importBackup(file) {
  try {
    if (file.size > 2 * 1024 * 1024) throw new Error("备份文件超过 2 MB");
    const parsed = Config.parseBackup(await file.text(), DEFAULTS);
    const mode = document.getElementById("backupImportMode").value;
    const nextLocal = mode === "merge"
      ? Config.mergeLocalData(localState, parsed.localData)
      : parsed.localData;
    const message = mode === "merge"
      ? "将合并备份中的配置、词典和规则。继续吗？"
      : "这会替换当前字体设置、词典和站点规则。继续吗？";
    if (!window.confirm(message)) return;
    await Promise.all([
      chrome.storage.sync.set(parsed.syncSettings),
      chrome.storage.local.set(nextLocal)
    ]);
    await restore();
    const ld = parsed.localData;
    const cfgCount = Object.keys(ld.siteConfigs ?? {}).length;
    setStatus(`已恢复备份${parsed.metadata.extensionVersion ? `（v${parsed.metadata.extensionVersion}）` : ""}：${ld.siteRules.length} 条规则、${ld.dictionaryEntries.length} 条词典、${cfgCount} 条站点偏好。`);
  } catch (error) {
    setStatus(`导入失败：${error.message}`);
  }
}

async function clearLocalData() {
  if (!window.confirm("确定删除全部个人词典、站点规则和站点偏好吗？此操作无法撤销。")) return;
  localState = { siteRules: [], siteConfigs: {}, dictionaryEntries: [] };
  await chrome.storage.local.set(localState);
  renderDictionary(); renderRules(); renderSiteConfigs();
  setStatus("已清除个性化数据；字体与识别设置未更改。");
}

document.getElementById("addDictionary").addEventListener("click", addDictionaryEntry);
document.getElementById("addBulkDictionary")?.addEventListener("click", addBulkDictionaryEntries);
document.getElementById("copyDictionaryTerms")?.addEventListener("click", async () => {
  const query = String(document.getElementById("dictionaryFilter")?.value ?? "").trim().toLowerCase();
  const list = localState.dictionaryEntries.filter(entry => {
    if (!query) return true;
    const langLabel = LANGUAGE_NAMES[entry.language] ?? entry.language;
    return `${entry.term} ${entry.host || "所有网站"} ${langLabel}`.toLowerCase().includes(query);
  });
  if (list.length === 0) {
    setStatus("当前没有可复制的词典项。");
    return;
  }
  try {
    await navigator.clipboard.writeText(list.map(entry => entry.term).join("\n"));
    setStatus(`已复制 ${list.length} 条词典词条。`);
  } catch (error) {
    setStatus(`复制失败：${error.message}`);
  }
});
for (const id of ["dictionaryTerm", "dictionaryHost"]) {
  document.getElementById(id).addEventListener("keydown", event => {
    if (event.key === "Enter") {
      event.preventDefault();
      void addDictionaryEntry();
    }
  });
}
document.getElementById("dictionaryFilter")?.addEventListener("input", renderDictionary);
document.getElementById("rulesFilter")?.addEventListener("input", renderRules);
document.getElementById("customPreviewText")?.addEventListener("input", updateFontPreviews);
document.getElementById("addSiteConfig")?.addEventListener("click", () => { void addSiteConfigEntry(); });
document.getElementById("siteConfigHost")?.addEventListener("keydown", event => {
  if (event.key === "Enter") {
    event.preventDefault();
    void addSiteConfigEntry();
  }
});
for (const button of document.querySelectorAll("[data-font-preset]")) {
  button.addEventListener("click", () => applyFontPreset(button.dataset.fontPreset));
}
document.getElementById("runPlayground").addEventListener("click", runPlayground);
document.getElementById("copyPlaygroundReport").addEventListener("click", copyPlaygroundReport);
document.getElementById("playgroundAddToDictionary")?.addEventListener("click", () => { void addPlaygroundTextToDictionary(); });
for (const id of IDS) {
  const el = document.getElementById(id);
  if (!el) continue;
  el.addEventListener(el.type === "checkbox" || el.tagName === "SELECT" ? "change" : "input", () => setDirty(true));
}
for (const id of ["jaSans", "jaSerif", "zhHansSans", "zhHansSerif", "zhHantSans", "zhHantSerif", "koSans", "koSerif"]) {
  document.getElementById(id).addEventListener("input", updateFontPreviews);
}
document.getElementById("save").addEventListener("click", save);
document.getElementById("reset").addEventListener("click", reset);
document.getElementById("exportRules").addEventListener("click", exportRules);
document.getElementById("importRules").addEventListener("click", () => {
  document.getElementById("importFile").click();
});
document.getElementById("importFile").addEventListener("change", event => {
  const file = event.target.files?.[0];
  if (file) void importRules(file);
  event.target.value = "";
});

document.getElementById("exportBackup").addEventListener("click", exportBackup);
document.getElementById("importBackup").addEventListener("click", () => document.getElementById("backupFile").click());
document.getElementById("backupFile").addEventListener("change", event => {
  const file = event.target.files?.[0];
  if (file) void importBackup(file);
  event.target.value = "";
});
document.getElementById("clearLocalData").addEventListener("click", clearLocalData);
chrome.storage?.onChanged?.addListener((changes, areaName) => {
  if (areaName !== "local") return;
  if (changes.siteRules) {
    localState.siteRules = Array.isArray(changes.siteRules.newValue) ? changes.siteRules.newValue : [];
    renderRules();
  }
  if (changes.dictionaryEntries) {
    localState.dictionaryEntries = Array.isArray(changes.dictionaryEntries.newValue) ? changes.dictionaryEntries.newValue : [];
    renderDictionary();
  }
  if (changes.siteConfigs) {
    localState.siteConfigs = changes.siteConfigs.newValue && typeof changes.siteConfigs.newValue === "object"
      ? changes.siteConfigs.newValue
      : {};
    renderSiteConfigs();
  }
});

initializeVersionLabels();

restore().catch(error => setStatus(`读取设置失败：${error.message}`));
