"use strict";

const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");

const popupSource = fs.readFileSync(path.join(__dirname, "../../src/popup/popup.js"), "utf8");

function createPopupHarness(openOptionsPage = () => Promise.resolve(), siteInfo = null) {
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

  const calls = { openOptionsPage: 0, close: 0 };
  const context = {
    Intl,
    Promise,
    setTimeout,
    clearTimeout,
    document: { getElementById: getElement },
    window: { close: () => { calls.close += 1; } },
    chrome: {
      runtime: {
        getManifest: () => ({ version: "1.0.0" }),
        openOptionsPage: () => { calls.openOptionsPage += 1; return openOptionsPage(); }
      },
      storage: {
        sync: { get: async () => ({ enabled: true }), set: async () => {} },
        local: { get: async () => ({ siteConfigs: {} }), set: async () => {} }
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
  vm.runInNewContext(popupSource, context, { filename: "popup.js" });
  return { calls, elements };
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
