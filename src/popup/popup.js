"use strict";

const enabled = document.getElementById("enabled");
const siteEnabled = document.getElementById("siteEnabled");
const siteLanguage = document.getElementById("siteLanguage");
let activeTabId = null;
let currentHost = "";
let siteConfigs = {};
let diagnosticSnapshot = null;

async function activeTab() {
  const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
  return tabs[0] ?? null;
}

async function sendToPage(message) {
  if (activeTabId == null) return null;
  try {
    return await chrome.tabs.sendMessage(activeTabId, message);
  } catch {
    return null;
  }
}


function formatNumber(value) {
  return new Intl.NumberFormat("zh-CN", { maximumFractionDigits: 2 }).format(Number(value ?? 0));
}

const LANGUAGE_LABELS = [
  ["ja", "日文"],
  ["zh-Hans", "简中"],
  ["zh-Hant", "繁中"],
  ["ko", "韩文"]
];

function renderLanguageSummary(languageCounts) {
  const summary = document.getElementById("languageSummary");
  if (!summary || !languageCounts || typeof languageCounts !== "object") return;
  const parts = [];
  for (const [key, label] of LANGUAGE_LABELS) {
    const count = Number(languageCounts[key] ?? 0);
    if (count > 0) parts.push(`${label} ${formatNumber(count)}`);
  }
  summary.hidden = false;
  summary.textContent = parts.length > 0
    ? `当前页面已应用：${parts.join(" · ")}`
    : "当前页面暂未应用字体。";
}

function renderDiagnostics(snapshot) {
  if (!snapshot) return;
  diagnosticSnapshot = snapshot;
  const counters = snapshot.counters ?? {};
  document.getElementById("diagnosticsPanel").hidden = false;
  document.getElementById("diagProcessed").textContent = formatNumber(counters.textNodesProcessed);
  document.getElementById("diagApplied").textContent = formatNumber(counters.applyOperations);
  document.getElementById("diagMutations").textContent = formatNumber(counters.mutationRecords);
  document.getElementById("diagRate").textContent = `${formatNumber(snapshot.mutationRatePerSecond)} 次/秒`;
  document.getElementById("diagQueue").textContent = formatNumber(snapshot.queuePeak);
  document.getElementById("diagLongest").textContent = `${formatNumber(snapshot.longestScanMs)} ms`;
  document.getElementById("diagAdapter").textContent = snapshot.adapterId ?? snapshot.metadata?.adapter ?? "generic";
  document.getElementById("diagCache").textContent = `${formatNumber((snapshot.classificationCache?.hitRate ?? snapshot.classificationCacheHitRate ?? 0) * 100)}%`;
  document.getElementById("diagAverage").textContent = `${formatNumber(snapshot.averageScanMs)} ms`;
  document.getElementById("diagWrappers").textContent = formatNumber(snapshot.generatedWrappers);

  const warnings = [];
  if ((counters.queueDrops ?? 0) > 0) warnings.push(`扫描队列丢弃 ${counters.queueDrops} 次`);
  if ((snapshot.longestScanMs ?? 0) > 50) warnings.push("出现超过 50 ms 的单次扫描");
  if ((snapshot.generatedWrappers ?? 0) > 0 && snapshot.safeDomMode) warnings.push("稳定模式下发现包装节点");
  if (snapshot.lastError) warnings.push(`最近错误：${snapshot.lastError}`);
  const warning = document.getElementById("diagWarning");
  warning.hidden = warnings.length === 0;
  warning.textContent = warnings.join("；");
}

async function refreshDiagnostics() {
  const response = await sendToPage({ type: "CJKCF_GET_DIAGNOSTICS" });
  if (response?.ok) renderDiagnostics(response.diagnostics);
}

let refreshTimer = null;
function scheduleSiteInfoRefresh() {
  if (refreshTimer !== null) clearTimeout(refreshTimer);
  refreshTimer = setTimeout(async () => {
    refreshTimer = null;
    const response = await sendToPage({ type: "CJKCF_GET_SITE_INFO" });
    if (response?.ok) {
      renderLanguageSummary(response.languageCounts);
      document.getElementById("ruleCount").textContent = `此站有 ${response.ruleCount ?? 0} 条元素规则，${response.dictionaryCount ?? 0} 条可用词典项。`;
    }
    await refreshDiagnostics();
  }, 420);
}

async function saveSiteConfig() {
  if (!currentHost) return;
  siteConfigs[currentHost] = {
    enabled: siteEnabled.checked,
    defaultLanguage: siteLanguage.value
  };
  await chrome.storage.local.set({ siteConfigs });
  scheduleSiteInfoRefresh();
}

function normalizeQuickTerm(value) {
  return String(value ?? "").normalize("NFKC").replace(/\s+/gu, " ").trim();
}

async function addQuickDictionary() {
  const termInput = document.getElementById("quickDictTerm");
  const statusEl = document.getElementById("quickDictStatus");
  const term = normalizeQuickTerm(termInput?.value);
  if (!term || term.length > 160) {
    if (statusEl) {
      statusEl.hidden = false;
      statusEl.textContent = "请输入 1–160 个字符的词语或标题。";
    }
    return;
  }
  const language = document.getElementById("quickDictLanguage")?.value || "ja";
  const scope = document.getElementById("quickDictScope")?.value === "global" ? "global" : "site";
  const host = scope === "site" ? currentHost : "";
  const stored = await chrome.storage.local.get({ dictionaryEntries: [] });
  const existing = Array.isArray(stored.dictionaryEntries) ? stored.dictionaryEntries : [];
  const next = existing.filter(item => !(
    normalizeQuickTerm(item?.term) === term &&
    String(item?.host ?? "").toLowerCase() === host &&
    (item?.matchMode === "contains" ? "contains" : "exact") === "exact"
  ));
  next.push({
    id: typeof crypto !== "undefined" && crypto.randomUUID ? crypto.randomUUID() : `q-${Date.now()}`,
    term,
    language,
    matchMode: "exact",
    host,
    createdAt: Date.now()
  });
  await chrome.storage.local.set({ dictionaryEntries: next });
  if (termInput) termInput.value = "";
  if (statusEl) {
    statusEl.hidden = false;
    statusEl.textContent = `已加入${scope === "site" ? "本站" : "全局"}词典，正在重新应用。`;
  }
  scheduleSiteInfoRefresh();
}

async function initialize() {
  document.getElementById("popupVersion").textContent = `v${chrome.runtime.getManifest().version}`;
  const global = await chrome.storage.sync.get({ enabled: true });
  enabled.checked = global.enabled;

  const tab = await activeTab();
  activeTabId = tab?.id ?? null;
  let response = await sendToPage({ type: "CJKCF_GET_SITE_INFO" });
  if (!response?.ok) {
    const normalTabs = await chrome.tabs.query({ active: true, windowType: "normal" });
    const fallbackTab = normalTabs.find(item => item?.id != null && item.id !== activeTabId);
    if (fallbackTab) {
      activeTabId = fallbackTab.id;
      response = await sendToPage({ type: "CJKCF_GET_SITE_INFO" });
    }
  }

  if (!response?.ok) {
    document.getElementById("unsupported").hidden = false;
    return;
  }

  currentHost = response.host;
  const local = await chrome.storage.local.get({ siteConfigs: {} });
  siteConfigs = local.siteConfigs ?? {};
  const config = siteConfigs[currentHost] ?? response.siteConfig ?? {
    enabled: true,
    defaultLanguage: "auto"
  };

  document.getElementById("sitePanel").hidden = false;
  document.getElementById("siteName").textContent = currentHost;
  renderLanguageSummary(response.languageCounts);
  document.getElementById("ruleCount").textContent = `此站有 ${response.ruleCount ?? 0} 条元素规则，${response.dictionaryCount ?? 0} 条可用词典项。`;
  siteEnabled.checked = config.enabled !== false;
  siteLanguage.value = config.defaultLanguage ?? "auto";
  await refreshDiagnostics();
}

enabled.addEventListener("change", async () => {
  await chrome.storage.sync.set({ enabled: enabled.checked });
  scheduleSiteInfoRefresh();
});

siteEnabled.addEventListener("change", saveSiteConfig);
siteLanguage.addEventListener("change", saveSiteConfig);

document.getElementById("rescan").addEventListener("click", async () => {
  await sendToPage({ type: "CJKCF_RESCAN" });
  window.close();
});

const optionsButton = document.getElementById("options");
optionsButton.addEventListener("click", async () => {
  if (optionsButton.disabled) return;
  optionsButton.disabled = true;
  try {
    await chrome.runtime.openOptionsPage();
    window.close();
  } catch {
    // Keep the popup usable if the browser rejects the request.
    optionsButton.disabled = false;
    optionsButton.textContent = "打开设置失败，请重试";
  }
});

initialize();


document.getElementById("copyDiagnostics").addEventListener("click", async () => {
  if (!diagnosticSnapshot) await refreshDiagnostics();
  if (!diagnosticSnapshot) return;
  const report = {
    extension: "CJK Context Font",
    ...diagnosticSnapshot
  };
  try {
    await navigator.clipboard.writeText(JSON.stringify(report, null, 2));
    document.getElementById("copyDiagnostics").textContent = "已复制";
  } catch {
    document.getElementById("copyDiagnostics").textContent = "复制失败";
  }
});

document.getElementById("resetDiagnostics").addEventListener("click", async () => {
  await sendToPage({ type: "CJKCF_RESET_DIAGNOSTICS" });
  await refreshDiagnostics();
});

document.getElementById("quickDictAdd")?.addEventListener("click", () => {
  void addQuickDictionary();
});
document.getElementById("quickDictTerm")?.addEventListener("keydown", event => {
  if (event.key === "Enter") {
    event.preventDefault();
    void addQuickDictionary();
  }
});
