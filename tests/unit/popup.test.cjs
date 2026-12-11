"use strict";

const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");

const coreSource = fs.readFileSync(path.join(__dirname, "../../src/content/core.js"), "utf8");
const popupSource = fs.readFileSync(path.join(__dirname, "../../src/popup/popup.js"), "utf8");

function createCanvasStub(measureFor) {
  return () => ({
    getContext() {
      let spec = "";
      return {
        set font(value) { spec = value; },
        get font() { return spec; },
        measureText(text) { return { width: measureFor(spec, text) }; }
      };
    }
  });
}

function createPopupHarness(openOptionsPage = () => Promise.resolve(), siteInfo = null, options = {}) {
  const elements = new Map();
  const getElement = id => {
    if (!elements.has(id)) {
      elements.set(id, {
        checked: false,
        disabled: false,
        hidden: false,
        textContent: "",
        value: "auto",
        addEventListener(type, listener) { this.listeners ??= {}; this.listeners[type] = listener; }
      });
    }
    return elements.get(id);
  };

  const localStore = { siteConfigs: {}, dictionaryEntries: [] };
  const syncStore = { enabled: true, ...(options.syncSettings ?? {}) };
  const calls = { openOptionsPage: 0, close: 0, localSets: [], messages: [] };
  const changeListeners = [];

  const context = {
    Intl,
    Promise,
    setTimeout,
    clearTimeout,
    crypto: { randomUUID: () => "uuid-test" },
    console,
    document: {
      getElementById: getElement,
      createElement: options.fontMeasure ? createCanvasStub(options.fontMeasure) : () => ({ getContext: () => null })
    },
    window: { close: () => { calls.close += 1; } },
    chrome: {
      runtime: {
        getManifest: () => ({ version: "1.3.1" }),
        openOptionsPage: () => { calls.openOptionsPage += 1; return openOptionsPage(); }
      },
      storage: {
        sync: {
          get: async defaults => ({ ...(defaults ?? {}), ...syncStore }),
          set: async patch => { Object.assign(syncStore, patch); }
        },
        local: {
          get: async defaults => ({ ...defaults, ...localStore }),
          set: async patch => { Object.assign(localStore, patch); calls.localSets.push(patch); }
        },
        onChanged: {
          addListener: listener => { changeListeners.push(listener); }
        }
      },
      tabs: {
        query: async () => (siteInfo ? [{ id: 1 }] : []),
        sendMessage: async (_tabId, message) => {
          if (message?.type === "CJKCF_GET_SITE_INFO") return siteInfo;
          return null;
        }
      }
    }
  };
  if (options.runtimeSave) {
    context.chrome.runtime.sendMessage = async message => {
      calls.messages.push(message);
      return options.runtimeSave(message);
    };
  }
  vm.createContext(context);
  vm.runInContext(coreSource, context, { filename: "core.js" });
  vm.runInContext(popupSource, context, { filename: "popup.js" });
  return {
    calls,
    elements,
    getElement,
    localStore,
    syncStore,
    emitChange: (changes, areaName = "local") => {
      for (const listener of changeListeners) listener(changes, areaName);
    }
  };
}

test("opening Options closes the popup after the request succeeds", async () => {
  const { calls, elements } = createPopupHarness();
  await elements.get("options").listeners.click();
  assert.equal(calls.openOptionsPage, 1);
  assert.equal(calls.close, 1);
});

test("rejected Options request keeps popup open and retryable", async () => {
  let attempt = 0;
  const { calls, elements } = createPopupHarness(() => ++attempt === 1 ? Promise.reject(new Error("unavailable")) : Promise.resolve());
  const button = elements.get("options");
  await button.listeners.click();
  assert.equal(calls.close, 0);
  assert.equal(button.disabled, false);
  assert.match(button.textContent, /失败/);
  await button.listeners.click();
  assert.equal(calls.openOptionsPage, 2);
  assert.equal(calls.close, 1);
});

test("pending Options request ignores duplicate clicks and closes only on success", async () => {
  let complete;
  const pending = new Promise(resolve => { complete = resolve; });
  const { calls, elements } = createPopupHarness(() => pending);
  const button = elements.get("options");
  const first = button.listeners.click();
  await button.listeners.click();
  assert.equal(calls.openOptionsPage, 1);
  assert.equal(calls.close, 0);
  complete();
  await first;
  assert.equal(calls.close, 1);
});

test("popup renders concise per-language summary from site info", async () => {
  const { elements } = createPopupHarness(() => Promise.resolve(), {
    ok: true,
    host: "chatgpt.com",
    ruleCount: 1,
    dictionaryCount: 2,
    languageCounts: { ja: 5, "zh-Hans": 12, "zh-Hant": 0, ko: 1 }
  });
  await new Promise(resolve => setTimeout(resolve, 20));
  const summary = elements.get("languageSummary");
  assert.equal(summary.hidden, false);
  assert.equal(summary.textContent, "当前页面已应用：日文 5 · 简中 12 · 韩文 1");
});

test("popup reports a missing configured font instead of silently falling back", async () => {
  const widthFor = spec => (spec.includes("Installed") ? 140 : 100);
  const { getElement } = createPopupHarness(() => Promise.resolve(), {
    ok: true,
    host: "example.com",
    ruleCount: 0,
    dictionaryCount: 0,
    languageCounts: { ja: 3, "zh-Hans": 2, "zh-Hant": 0, ko: 0 }
  }, {
    fontMeasure: widthFor,
    syncSettings: {
      jaSans: '"Missing JA", sans-serif',
      zhHansSans: '"Installed Hans", sans-serif'
    }
  });
  await new Promise(resolve => setTimeout(resolve, 30));
  const warning = getElement("fontWarning");
  assert.equal(warning.hidden, false);
  assert.match(warning.textContent, /日文（Missing JA）未检测到/);
  assert.doesNotMatch(warning.textContent, /简中/);
});

test("popup hides the font warning when every applied font is installed", async () => {
  const widthFor = spec => (spec.includes("Installed") ? 140 : 100);
  const { getElement } = createPopupHarness(() => Promise.resolve(), {
    ok: true,
    host: "example.com",
    ruleCount: 0,
    dictionaryCount: 0,
    languageCounts: { ja: 1, "zh-Hans": 0, "zh-Hant": 0, ko: 0 }
  }, {
    fontMeasure: widthFor,
    syncSettings: { jaSans: '"Installed JA", sans-serif' }
  });
  await new Promise(resolve => setTimeout(resolve, 30));
  assert.equal(getElement("fontWarning").hidden, true);
  assert.equal(getElement("fontWarning").textContent, "");
});

test("popup quick dictionary normalizes, deduplicates, and rejects empty terms", async () => {
  const { getElement, localStore } = createPopupHarness(() => Promise.resolve(), {
    ok: true,
    host: "www.bilibili.com",
    ruleCount: 0,
    dictionaryCount: 0,
    languageCounts: { ja: 1, "zh-Hans": 0, "zh-Hant": 0, ko: 0 }
  });
  await new Promise(resolve => setTimeout(resolve, 20));

  getElement("quickDictTerm").value = "   ";
  await getElement("quickDictAdd").listeners.click();
  await new Promise(resolve => setTimeout(resolve, 10));
  assert.equal(localStore.dictionaryEntries.length, 0);
  assert.match(getElement("quickDictStatus").textContent, /1–160/);

  getElement("quickDictTerm").value = "  紅蓮華  ";
  getElement("quickDictLanguage").value = "ja";
  getElement("quickDictScope").value = "site";
  await getElement("quickDictAdd").listeners.click();
  await new Promise(resolve => setTimeout(resolve, 10));
  assert.equal(localStore.dictionaryEntries.length, 1);
  assert.equal(localStore.dictionaryEntries[0].term, "紅蓮華");
  assert.equal(localStore.dictionaryEntries[0].host, "www.bilibili.com");
  assert.equal(getElement("quickDictTerm").value, "");

  getElement("quickDictTerm").value = "紅蓮華";
  getElement("quickDictLanguage").value = "zh-Hant";
  await getElement("quickDictAdd").listeners.click();
  await new Promise(resolve => setTimeout(resolve, 10));
  assert.equal(localStore.dictionaryEntries.length, 1);
  assert.equal(localStore.dictionaryEntries[0].language, "zh-Hant");
});

test("popup mirrors a site toggle written by the shortcut while it stays open", async () => {
  const { getElement, emitChange } = createPopupHarness(() => Promise.resolve(), {
    ok: true,
    host: "example.com",
    ruleCount: 0,
    dictionaryCount: 0,
    languageCounts: { ja: 1, "zh-Hans": 0, "zh-Hant": 0, ko: 0 }
  });
  await new Promise(resolve => setTimeout(resolve, 20));
  assert.equal(getElement("siteEnabled").checked, true);

  emitChange({
    siteConfigs: {
      oldValue: { "example.com": { enabled: true, defaultLanguage: "auto" } },
      newValue: { "example.com": { enabled: false, defaultLanguage: "ja" } }
    }
  });
  assert.equal(getElement("siteEnabled").checked, false);
  assert.equal(getElement("siteLanguage").value, "ja");
});

test("popup follows a global enable change from another surface", async () => {
  const { getElement, emitChange } = createPopupHarness(() => Promise.resolve(), {
    ok: true,
    host: "example.com",
    ruleCount: 0,
    dictionaryCount: 0,
    languageCounts: { ja: 0, "zh-Hans": 0, "zh-Hant": 0, ko: 0 }
  });
  await new Promise(resolve => setTimeout(resolve, 20));
  emitChange({ enabled: { oldValue: true, newValue: false } }, "sync");
  assert.equal(getElement("enabled").checked, false);
  assert.equal(getElement("sitePanel").hidden, true);
});

test("popup delegates quick dictionary writes to the validated service-worker path", async () => {
  const { getElement, localStore, calls } = createPopupHarness(() => Promise.resolve(), {
    ok: true,
    host: "www.bilibili.com",
    ruleCount: 0,
    dictionaryCount: 0,
    languageCounts: { ja: 0, "zh-Hans": 0, "zh-Hant": 0, ko: 0 }
  }, {
    runtimeSave: () => ({ ok: true })
  });
  await new Promise(resolve => setTimeout(resolve, 20));
  getElement("quickDictTerm").value = "星海社";
  getElement("quickDictLanguage").value = "ja";
  getElement("quickDictScope").value = "global";
  await getElement("quickDictAdd").listeners.click();
  await new Promise(resolve => setTimeout(resolve, 10));
  assert.equal(calls.messages.length, 1);
  assert.equal(calls.messages[0].type, "CJKCF_SAVE_DICTIONARY_ENTRY");
  assert.deepEqual(
    { term: calls.messages[0].entry.term, language: calls.messages[0].entry.language, host: calls.messages[0].entry.host },
    { term: "星海社", language: "ja", host: "" }
  );
  assert.equal(localStore.dictionaryEntries.length, 0);
});

test("popup surfaces service-worker dictionary rejections", async () => {
  const { getElement } = createPopupHarness(() => Promise.resolve(), {
    ok: true,
    host: "www.bilibili.com",
    ruleCount: 0,
    dictionaryCount: 0,
    languageCounts: { ja: 0, "zh-Hans": 0, "zh-Hant": 0, ko: 0 }
  }, {
    runtimeSave: () => ({ ok: false, error: "词典数据无效。" })
  });
  await new Promise(resolve => setTimeout(resolve, 20));
  getElement("quickDictTerm").value = "星海社";
  getElement("quickDictLanguage").value = "ja";
  await getElement("quickDictAdd").listeners.click();
  await new Promise(resolve => setTimeout(resolve, 10));
  assert.match(getElement("quickDictStatus").textContent, /词典数据无效/);
});

test("popup shows clearManual button only when manual marks exist and clears on click", async () => {
  const { getElement } = createPopupHarness(() => Promise.resolve(), {
    ok: true,
    host: "example.com",
    ruleCount: 0,
    dictionaryCount: 0,
    manualCount: 2,
    languageCounts: { ja: 2, "zh-Hans": 0, "zh-Hant": 0, ko: 0 }
  });
  await new Promise(resolve => setTimeout(resolve, 25));
  const btn = getElement("clearManual");
  assert.equal(btn.hidden, false);
  assert.match(btn.textContent, /2/);
  await btn.listeners.click();
  assert.equal(btn.hidden, true);
});
