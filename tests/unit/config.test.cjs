"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const Config = require("../../src/options/config.js");

const defaults = Object.freeze({ enabled: true, retries: 3, font: "system" });

test("sanitizeSyncSettings keeps only default keys and valid value types", () => {
  const source = { enabled: false, retries: "7", font: "custom", extra: "ignored" };
  assert.deepEqual(Config.sanitizeSyncSettings(source, defaults), {
    enabled: false, retries: 7, font: "custom"
  });
  assert.deepEqual(Config.sanitizeSyncSettings({ enabled: "false", retries: "bad", font: 1 }, defaults), defaults);
  assert.equal(Config.sanitizeSyncSettings({ font: "x".repeat(5001) }, defaults).font.length, 4000);
  assert.deepEqual(source, { enabled: false, retries: "7", font: "custom", extra: "ignored" });
});

test("sanitizeSiteRules validates, normalizes, and deduplicates rules", () => {
  const input = [
    { id: "first", host: " HTTPS://Example.COM/path ", selector: ".title", language: "ja", sample: "  one  ", createdAt: 1 },
    { id: "second", host: "example.com", selector: ".title", language: "zh-Hans", sample: "two", createdAt: 2 },
    { id: "invalid-host", host: "", selector: ".x", language: "ja" },
    { id: "invalid-selector", host: "example.com", selector: "", language: "ja" },
    { id: "invalid-language", host: "example.com", selector: ".x", language: "en" }
  ];
  assert.deepEqual(Config.sanitizeLocalData({ siteRules: input }).siteRules, [{
    id: "second", host: "example.com", selector: ".title", language: "zh-Hans", sample: "two", createdAt: 2
  }]);
  assert.equal(input[0].host, " HTTPS://Example.COM/path ");
});

test("sanitizeDictionary normalizes terms and removes invalid or duplicate entries", () => {
  const entries = [
    { id: "global", term: "  ＡＢＣ　自然  ", language: "ja", matchMode: "exact", host: "", createdAt: 1 },
    { id: "duplicate", term: "ABC 自然", language: "zh-Hans", matchMode: "exact", host: "", createdAt: 2 },
    { id: "contains", term: " 自然 ", language: "zh-Hant", matchMode: "contains", host: "Example.com", createdAt: 3 },
    { id: "invalid", term: "bad", language: "en", matchMode: "exact", host: "" }
  ];
  assert.deepEqual(Config.sanitizeLocalData({ dictionaryEntries: entries }).dictionaryEntries, [
    { id: "duplicate", term: "ABC 自然", language: "zh-Hans", matchMode: "exact", host: "", createdAt: 2 },
    { id: "contains", term: "自然", language: "zh-Hant", matchMode: "contains", host: "example.com", createdAt: 3 }
  ]);
  const result = Config.sanitizeLocalData({ dictionaryEntries: entries }).dictionaryEntries;
  assert.equal(result[0].id, "duplicate");
  assert.equal(result[0].term, "ABC 自然");
  assert.equal(result[1].host, "example.com");
});

test("sanitizeSiteConfigs filters invalid data and normalizes supported settings", () => {
  assert.deepEqual(Config.sanitizeLocalData({ siteConfigs: {
    "HTTPS://Example.COM/path": { enabled: false, defaultLanguage: "ja" },
    ".bad.": { enabled: true, defaultLanguage: "en" },
    valid: null
  } }).siteConfigs, {
    "example.com": { enabled: false, defaultLanguage: "ja" },
    bad: { enabled: true, defaultLanguage: "auto" }
  });
});

test("createBackup and parseBackup sanitize data without mutating input", () => {
  const input = {
    extensionVersion: " 1.0.0 ",
    syncSettings: { enabled: false, retries: "4", ignored: true },
    localData: { dictionaryEntries: [{ id: "term", term: " 自然 ", language: "ja", matchMode: "exact", host: "" }] },
    defaults
  };
  const backup = Config.createBackup(input);
  assert.equal(backup.format, "cjk-context-font-backup");
  assert.equal(backup.schemaVersion, 1);
  assert.equal(backup.extensionVersion, "1.0.0");
  assert.ok(Number.isFinite(Date.parse(backup.exportedAt)));
  assert.deepEqual(backup.syncSettings, { enabled: false, retries: 4, font: "system" });
  assert.equal(backup.localData.dictionaryEntries[0].term, "自然");
  assert.equal(input.localData.dictionaryEntries[0].term, " 自然 ");

  const parsed = Config.parseBackup(JSON.stringify(backup), defaults);
  assert.deepEqual(parsed.syncSettings, backup.syncSettings);
  assert.equal(parsed.localData.dictionaryEntries[0].term, "自然");
  assert.throws(() => Config.parseBackup({ format: "wrong", schemaVersion: 1 }, defaults));
  assert.throws(() => Config.parseBackup({ format: "cjk-context-font-backup", schemaVersion: 2 }, defaults));
});

test("mergeLocalData combines and deduplicates sanitized local data", () => {
  const current = {
    siteRules: [{ id: "old", host: "example.com", selector: ".title", language: "ja", createdAt: 1 }],
    siteConfigs: { "example.com": { enabled: false, defaultLanguage: "ja" } },
    dictionaryEntries: [{ id: "old-term", term: "自然", language: "ja", matchMode: "exact", host: "", createdAt: 1 }]
  };
  const incoming = {
    siteRules: [{ id: "new", host: "example.com", selector: ".title", language: "zh-Hans", createdAt: 2 }],
    siteConfigs: { "example.com": { enabled: true, defaultLanguage: "zh-Hans" } },
    dictionaryEntries: [{ id: "new-term", term: " 自然 ", language: "zh-Hans", matchMode: "exact", host: "", createdAt: 2 }]
  };
  const merged = Config.mergeLocalData(current, incoming);
  assert.equal(merged.siteRules.length, 1);
  assert.equal(merged.siteRules[0].id, "new");
  assert.deepEqual(merged.siteConfigs["example.com"], { enabled: true, defaultLanguage: "zh-Hans" });
  assert.equal(merged.dictionaryEntries.length, 1);
  assert.equal(merged.dictionaryEntries[0].id, "new-term");
  assert.equal(current.dictionaryEntries[0].language, "ja");
});

test("parseFontStack extracts named fonts and ignores generic CSS families", () => {
  assert.deepEqual(
    Config.parseFontStack('"Noto Sans JP", \'Yu Gothic UI\', Meiryo, sans-serif, system-ui'),
    ["Noto Sans JP", "Yu Gothic UI", "Meiryo"]
  );
  assert.deepEqual(Config.parseFontStack("serif, sans-serif"), []);
  assert.deepEqual(Config.parseFontStack(""), []);
});

test("FONT_PRESETS provide all 8 font keys across platforms", () => {
  const keys = ["jaSans", "jaSerif", "zhHansSans", "zhHansSerif", "zhHantSans", "zhHantSerif", "koSans", "koSerif"];
  for (const id of ["windows", "noto", "macos", "serif"]) {
    const preset = Config.FONT_PRESETS[id];
    assert.ok(preset && preset.label);
    for (const key of keys) assert.ok(Config.parseFontStack(preset[key]).length >= 1, `${id}.${key}`);
  }
});

test("parseRulesImport validates format and strips invalid entries", () => {
  const payload = JSON.stringify({
    format: "cjk-context-font-rules",
    version: 2,
    siteRules: [
      { host: "example.com", selector: ".ok", language: "ja" },
      { host: "example.com", selector: ".bad", language: "invalid-lang" }
    ],
    siteConfigs: { "HTTPS://Example.COM/": { enabled: false, defaultLanguage: "zh-Hant" } },
    dictionaryEntries: [
      { term: " 紅蓮華 ", language: "ja", matchMode: "exact", host: "" },
      { term: "bad", language: "en", matchMode: "exact", host: "" }
    ]
  });
  const parsed = Config.parseRulesImport(payload);
  assert.equal(parsed.siteRules.length, 1);
  assert.equal(parsed.siteRules[0].selector, ".ok");
  assert.deepEqual(parsed.siteConfigs["example.com"], { enabled: false, defaultLanguage: "zh-Hant" });
  assert.equal(parsed.dictionaryEntries.length, 1);
  assert.equal(parsed.dictionaryEntries[0].term, "紅蓮華");
  assert.throws(() => Config.parseRulesImport(JSON.stringify({ format: "wrong" })));
});

test("parseBulkDictionaryLines normalizes, deduplicates, and validates bulk entries", () => {
  const entries = Config.parseBulkDictionaryLines("  紅蓮華 \n\n  星海社\n紅蓮華\n東京駅  ", {
    language: "ja",
    matchMode: "exact",
    host: "HTTPS://www.bilibili.com/video/1"
  });
  assert.equal(entries.length, 3);
  assert.deepEqual(entries.map(e => e.term), ["紅蓮華", "星海社", "東京駅"]);
  assert.ok(entries.every(e => e.host === "www.bilibili.com" && e.language === "ja"));
  assert.deepEqual(Config.parseBulkDictionaryLines("紅蓮華", { language: "en" }), []);
});
