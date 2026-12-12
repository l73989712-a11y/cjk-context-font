"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const Adapters = require("../../src/content/site-adapters.js");
test("resolves known sites and generic fallback", () => {
  assert.equal(Adapters.resolve("www.bilibili.com").id, "bilibili");
  assert.equal(Adapters.resolve("search.bilibili.com").id, "bilibili");
  assert.equal(Adapters.resolve("search.bilibili.com.example.org").id, "generic");
  assert.equal(Adapters.resolve("m.youtube.com").id, "youtube");
  assert.equal(Adapters.resolve("chatgpt.com").id, "chatgpt");
  assert.equal(Adapters.resolve("gemini.google.com").id, "gemini");
  assert.equal(Adapters.resolve("claude.ai").id, "claude");
  assert.equal(Adapters.resolve("chat.deepseek.com").id, "deepseek");
  assert.equal(Adapters.resolve("x.com").id, "x");
  assert.equal(Adapters.resolve("twitter.com").id, "x");
  assert.equal(Adapters.resolve("github.com").id, "github");
  assert.equal(Adapters.resolve("www.pixiv.net").id, "pixiv");
  assert.equal(Adapters.resolve("www.reddit.com").id, "reddit");
  assert.equal(Adapters.resolve("www.zhihu.com").id, "zhihu");
  assert.equal(Adapters.resolve("zenn.dev").id, "jp-tech");
  assert.equal(Adapters.resolve("qiita.com").id, "jp-tech");
  assert.equal(Adapters.resolve("note.com").id, "jp-tech");
  assert.equal(Adapters.resolve("news.naver.com").id, "naver");
  assert.equal(Adapters.resolve("example.org").id, "generic");
});
test("AI chat adapters use streaming-safe debounce and comment roles", () => {
  for (const [host, expectedId, selector] of [
    ["chatgpt.com", "chatgpt", "[data-message-author-role]"],
    ["gemini.google.com", "gemini", "message-content"],
    ["claude.ai", "claude", ".font-claude-message"],
    ["chat.deepseek.com", "deepseek", ".ds-markdown"]
  ]) {
    const adapter = Adapters.resolve(host);
    assert.equal(adapter.id, expectedId);
    assert.ok(adapter.mutationDelayMs >= 200);
    assert.ok(adapter.characterDebounceMs >= 300);
    assert.equal(Adapters.roleFor({ closest: s => s === selector }, adapter), "comment");
  }
});
test("search highlight scope is host, title and direct keyword child only", () => {
  const title = {tagName:"H3", matches: s => s === ".bili-video-card__info--tit"};
  const child = {parentElement:title, matches:s => s === "em.keyword"};
  assert.equal(Adapters.isSearchHighlight(title,child,"search.bilibili.com"),true);
  assert.equal(Adapters.isSearchHighlight(title,child,"www.bilibili.com"),false);
  assert.equal(Adapters.isSearchHighlight(title,child,"search.bilibili.com.example.org"),false);
  assert.equal(Adapters.isSearchHighlight(title,{...child,parentElement:{}}, "search.bilibili.com"),false);
  assert.equal(Adapters.isSearchHighlight(title,{...child,matches:()=>false}, "search.bilibili.com"),false);

  const suggestRow = { tagName: "DIV", matches: () => false };
  const suggestEm = { parentElement: suggestRow, matches: s => s === "em.suggest_high_light" };
  assert.equal(Adapters.isSearchHighlight(suggestRow, suggestEm, "www.bilibili.com"), true);
  assert.equal(Adapters.isSearchHighlight(suggestRow, suggestEm, "search.bilibili.com"), true);
  assert.equal(Adapters.isSearchHighlight(suggestRow, suggestEm, "bilibili.com.example.org"), false);
});
