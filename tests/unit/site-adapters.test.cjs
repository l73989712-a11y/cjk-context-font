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
  assert.equal(Adapters.resolve("example.org").id, "generic");
});
test("search highlight scope is host, title and direct keyword child only", () => {
  const title = {tagName:"H3", matches: s => s === ".bili-video-card__info--tit"};
  const child = {parentElement:title, matches:s => s === "em.keyword"};
  assert.equal(Adapters.isSearchHighlight(title,child,"search.bilibili.com"),true);
  assert.equal(Adapters.isSearchHighlight(title,child,"www.bilibili.com"),false);
  assert.equal(Adapters.isSearchHighlight(title,child,"search.bilibili.com.example.org"),false);
  assert.equal(Adapters.isSearchHighlight(title,{...child,parentElement:{}}, "search.bilibili.com"),false);
  assert.equal(Adapters.isSearchHighlight(title,{...child,matches:()=>false}, "search.bilibili.com"),false);
});
