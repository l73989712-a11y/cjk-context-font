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
    sanitizeSyncSettings, sanitizeLocalData, createBackup, parseBackup, mergeLocalData
  });
});
