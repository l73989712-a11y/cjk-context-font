(function (root, factory) {
  "use strict";
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  root.CJKCFConfig = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const LANGUAGES = new Set(["ja", "zh-Hans", "zh-Hant", "ko"]);
  const DEFAULT_LANGUAGE_VALUES = new Set(["auto", "ja", "zh-Hans", "zh-Hant", "ko"]);
  const MAX_RULES = 2000;
  const MAX_DICTIONARY_ENTRIES = 4000;
  const MAX_SITE_CONFIGS = 2000;
  const GENERIC_FONT_FAMILIES = new Set([
    "serif", "sans-serif", "monospace", "cursive", "fantasy",
    "system-ui", "ui-serif", "ui-sans-serif", "ui-monospace", "ui-rounded",
    "emoji", "math", "fangsong"
  ]);

  const FONT_PRESETS = Object.freeze({
    windows: Object.freeze({
      label: "Windows 推荐",
      jaSans: '"Noto Sans JP","Noto Sans CJK JP","Yu Gothic UI","Yu Gothic","Meiryo",sans-serif',
      jaSerif: '"Noto Serif JP","Noto Serif CJK JP","Yu Mincho","MS PMincho",serif',
      zhHansSans: '"Microsoft YaHei UI","Microsoft YaHei","Noto Sans CJK SC","Source Han Sans SC",sans-serif',
      zhHansSerif: '"Noto Serif CJK SC","Source Han Serif SC","SimSun",serif',
      zhHantSans: '"Microsoft JhengHei UI","Microsoft JhengHei","Noto Sans CJK TC","Source Han Sans TC",sans-serif',
      zhHantSerif: '"Noto Serif CJK TC","Source Han Serif TC","PMingLiU",serif',
      koSans: '"Noto Sans KR","Noto Sans CJK KR","Malgun Gothic",sans-serif',
      koSerif: '"Noto Serif KR","Noto Serif CJK KR","Batang",serif'
    }),
    noto: Object.freeze({
      label: "Noto · 思源黑体",
      jaSans: '"Noto Sans CJK JP","Source Han Sans JP","Noto Sans JP","Yu Gothic UI",sans-serif',
      jaSerif: '"Noto Serif CJK JP","Source Han Serif JP","Noto Serif JP","Yu Mincho",serif',
      zhHansSans: '"Noto Sans CJK SC","Source Han Sans SC","Microsoft YaHei UI",sans-serif',
      zhHansSerif: '"Noto Serif CJK SC","Source Han Serif SC","SimSun",serif',
      zhHantSans: '"Noto Sans CJK TC","Source Han Sans TC","Microsoft JhengHei UI",sans-serif',
      zhHantSerif: '"Noto Serif CJK TC","Source Han Serif TC","PMingLiU",serif',
      koSans: '"Noto Sans CJK KR","Source Han Sans KR","Noto Sans KR","Malgun Gothic",sans-serif',
      koSerif: '"Noto Serif CJK KR","Source Han Serif KR","Noto Serif KR","Batang",serif'
    }),
    macos: Object.freeze({
      label: "macOS 推荐",
      jaSans: '"Hiragino Sans","Hiragino Kaku Gothic ProN","Noto Sans JP",sans-serif',
      jaSerif: '"Hiragino Mincho ProN","Noto Serif JP",serif',
      zhHansSans: '"PingFang SC","Hiragino Sans GB","Noto Sans CJK SC",sans-serif',
      zhHansSerif: '"Songti SC","Noto Serif CJK SC",serif',
      zhHantSans: '"PingFang TC","Hiragino Sans CNS","Noto Sans CJK TC",sans-serif',
      zhHantSerif: '"Songti TC","Noto Serif CJK TC",serif',
      koSans: '"Apple SD Gothic Neo","Noto Sans KR",sans-serif',
      koSerif: '"AppleMyungjo","Noto Serif KR",serif'
    }),
    serif: Object.freeze({
      label: "衬线阅读",
      jaSans: '"Noto Serif JP","Noto Serif CJK JP","Yu Mincho","Hiragino Mincho ProN",serif',
      jaSerif: '"Noto Serif JP","Noto Serif CJK JP","Yu Mincho","Hiragino Mincho ProN",serif',
      zhHansSans: '"Noto Serif CJK SC","Source Han Serif SC","Songti SC","SimSun",serif',
      zhHansSerif: '"Noto Serif CJK SC","Source Han Serif SC","Songti SC","SimSun",serif',
      zhHantSans: '"Noto Serif CJK TC","Source Han Serif TC","Songti TC","PMingLiU",serif',
      zhHantSerif: '"Noto Serif CJK TC","Source Han Serif TC","Songti TC","PMingLiU",serif',
      koSans: '"Noto Serif KR","Noto Serif CJK KR","Batang",serif',
      koSerif: '"Noto Serif KR","Noto Serif CJK KR","Batang",serif'
    })
  });

  function parseFontStack(fontFamily) {
    return String(fontFamily ?? "")
      .split(",")
      .map(part => part.trim().replace(/^["']|["']$/gu, "").trim())
      .filter(name => name.length > 0 && !GENERIC_FONT_FAMILIES.has(name.toLowerCase()));
  }

  function cleanString(value, maxLength = 500) {
    return String(value ?? "").trim().slice(0, maxLength);
  }

  function cleanHost(value) {
    return cleanString(value, 253).toLowerCase().replace(/^https?:\/\//u, "").split("/")[0].replace(/^\.+|\.+$/gu, "");
  }

  function sanitizeSyncSettings(raw, defaults) {
    const source = raw && typeof raw === "object" ? raw : {};
    const result = {};
    for (const [key, fallback] of Object.entries(defaults ?? {})) {
      const value = source[key];
      if (typeof fallback === "boolean") result[key] = typeof value === "boolean" ? value : fallback;
      else if (typeof fallback === "number") result[key] = Number.isFinite(Number(value)) ? Number(value) : fallback;
      else result[key] = typeof value === "string" ? value.slice(0, 4000) : fallback;
    }
    return result;
  }

  function sanitizeSiteRules(raw) {
    if (!Array.isArray(raw)) return [];
    const byKey = new Map();
    for (const item of raw.slice(0, MAX_RULES)) {
      if (!item || typeof item !== "object") continue;
      const host = cleanHost(item.host);
      const selector = cleanString(item.selector, 700);
      const language = cleanString(item.language, 20);
      if (!host || !selector || !LANGUAGES.has(language)) continue;
      const rule = {
        id: cleanString(item.id, 100) || crypto.randomUUID(),
        host, selector, language,
        sample: cleanString(item.sample, 160),
        createdAt: Number.isFinite(Number(item.createdAt)) ? Number(item.createdAt) : Date.now()
      };
      byKey.set(`${host}\n${selector}`, rule);
    }
    return [...byKey.values()];
  }

  function sanitizeDictionary(raw) {
    if (!Array.isArray(raw)) return [];
    const byKey = new Map();
    for (const item of raw.slice(0, MAX_DICTIONARY_ENTRIES)) {
      if (!item || typeof item !== "object") continue;
      const term = cleanString(item.term, 160).normalize("NFKC").replace(/\s+/gu, " ");
      const language = cleanString(item.language, 20);
      const host = cleanHost(item.host);
      const matchMode = item.matchMode === "contains" ? "contains" : "exact";
      if (!term || !LANGUAGES.has(language)) continue;
      const entry = {
        id: cleanString(item.id, 100) || crypto.randomUUID(),
        term, language, matchMode, host,
        createdAt: Number.isFinite(Number(item.createdAt)) ? Number(item.createdAt) : Date.now()
      };
      byKey.set(`${host}\n${matchMode}\n${term}`, entry);
    }
    return [...byKey.values()];
  }

  function sanitizeSiteConfigs(raw) {
    if (!raw || typeof raw !== "object" || Array.isArray(raw)) return {};
    const result = {};
    for (const [rawHost, rawConfig] of Object.entries(raw).slice(0, MAX_SITE_CONFIGS)) {
      const host = cleanHost(rawHost);
      if (!host || !rawConfig || typeof rawConfig !== "object") continue;
      const defaultLanguage = DEFAULT_LANGUAGE_VALUES.has(rawConfig.defaultLanguage)
        ? rawConfig.defaultLanguage : "auto";
      result[host] = { enabled: rawConfig.enabled !== false, defaultLanguage };
    }
    return result;
  }

  function sanitizeLocalData(raw) {
    const source = raw && typeof raw === "object" ? raw : {};
    return {
      siteRules: sanitizeSiteRules(source.siteRules),
      siteConfigs: sanitizeSiteConfigs(source.siteConfigs),
      dictionaryEntries: sanitizeDictionary(source.dictionaryEntries)
    };
  }

  function createBackup({ extensionVersion, syncSettings, localData, defaults }) {
    return {
      format: "cjk-context-font-backup",
      schemaVersion: 1,
      extensionVersion: cleanString(extensionVersion, 40),
      exportedAt: new Date().toISOString(),
      syncSettings: sanitizeSyncSettings(syncSettings, defaults),
      localData: sanitizeLocalData(localData)
    };
  }

  function parseBackup(value, defaults) {
    const payload = typeof value === "string" ? JSON.parse(value) : value;
    if (!payload || payload.format !== "cjk-context-font-backup" || payload.schemaVersion !== 1) {
      throw new Error("这不是受支持的 CJK Context Font 备份文件。");
    }
    return {
      syncSettings: sanitizeSyncSettings(payload.syncSettings, defaults),
      localData: sanitizeLocalData(payload.localData),
      metadata: {
        extensionVersion: cleanString(payload.extensionVersion, 40),
        exportedAt: cleanString(payload.exportedAt, 80)
      }
    };
  }

  function parseRulesImport(value) {
    const payload = typeof value === "string" ? JSON.parse(value) : value;
    if (!payload || payload.format !== "cjk-context-font-rules") {
      throw new Error("文件格式不正确");
    }
    return sanitizeLocalData({
      siteRules: payload.siteRules,
      siteConfigs: payload.siteConfigs,
      dictionaryEntries: payload.dictionaryEntries
    });
  }

  function parseBulkDictionaryLines(text, { language = "ja", matchMode = "exact", host = "" } = {}) {
    const cleanLang = cleanString(language, 20);
    if (!LANGUAGES.has(cleanLang)) return [];
    const normalizedMode = matchMode === "contains" ? "contains" : "exact";
    const normalizedHost = cleanHost(host);
    const rawLines = String(text ?? "").split(/\r\n|[\r\n]/u).slice(0, 500);
    const candidates = [];
    for (const line of rawLines) {
      const term = cleanString(line, 160).normalize("NFKC").replace(/\s+/gu, " ");
      if (!term) continue;
      candidates.push({
        term,
        language: cleanLang,
        matchMode: normalizedMode,
        host: normalizedHost,
        createdAt: Date.now()
      });
    }
    return sanitizeDictionary(candidates);
  }

  function mergeLocalData(current, incoming) {
    const existing = sanitizeLocalData(current);
    const imported = sanitizeLocalData(incoming);
    return sanitizeLocalData({
      siteRules: [...existing.siteRules, ...imported.siteRules],
      siteConfigs: { ...existing.siteConfigs, ...imported.siteConfigs },
      dictionaryEntries: [...existing.dictionaryEntries, ...imported.dictionaryEntries]
    });
  }

  return Object.freeze({
    FONT_PRESETS,
    parseFontStack,
    sanitizeSyncSettings,
    sanitizeLocalData,
    createBackup,
    parseBackup,
    parseRulesImport,
    parseBulkDictionaryLines,
    mergeLocalData
  });
});
