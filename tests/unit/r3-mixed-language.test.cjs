"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const Core = require("../../src/content/core.js");

const base = {
  minimumTextLength: 1, maximumTextLength: 5000,
  inheritedLanguage: null, inheritedDistance: Infinity,
  locationLanguage: null, siteDefaultLanguage: "auto",
  ambiguousHan: "none", browserLanguage: null,
  acgTitleHeuristics: true, recognitionMode: "balanced", titleLikelihood: 0
};

// Whole-text dominant language expectations, not per-character segmentation.
// Website priors must not override clear script/sentence evidence.
const cases = [
  ["Japanese title + English", "歌ってみた feat. English", { inheritedLanguage:"zh-Hans", inheritedDistance:5 }, "ja"],
  ["Japanese sentence + Chinese label", "この動画はとても面白いです【中文翻译】", { inheritedLanguage:"zh-Hans", inheritedDistance:5 }, "ja"],
  ["Simplified sentence + short Japanese title", "这首歌曲真的很好听，作者还发布了「君の名は。」", { locationLanguage:"ja" }, "zh-Hans"],
  ["Traditional sentence + short Japanese title", "這首歌曲真的很好聽，作者還發佈了「君の名は。」", { locationLanguage:"ja" }, "zh-Hant"],
  ["Simplified sentence + decorative kana", "这部动画的字幕真的很好 (゜-゜)つロ", {}, "zh-Hans"],
  ["Traditional sentence + decorative kana", "這部動畫的字幕真的很好 （゜-゜）つロ", {}, "zh-Hant"],
  ["Japanese sentence + same decoration", "この動画はとても面白いです (゜-゜)つロ", {}, "ja"],
  ["Simplified sentence on Japanese website", "这个视频真的很好看", { inheritedLanguage:"ja", inheritedDistance:5, locationLanguage:"ja" }, "zh-Hans"],
  ["Traditional sentence on Japanese website", "這個影片真的很好看", { inheritedLanguage:"ja", inheritedDistance:5, locationLanguage:"ja" }, "zh-Hant"],
  ["Korean sentence + CJK text", "한국어 댓글입니다 漢字", {}, "ko"],
  ["Pure Han without sufficient context", "自然", {}, null],
  ["Pure Han with a distant document prior", "自然", { inheritedLanguage:"ja", inheritedDistance:5 }, "ja"],
];
for (const [name, text, context, expected] of cases) {
  test("R3 mixed corpus: " + name, () => {
    assert.equal(Core.classifyText(text, {...base,...context})?.language ?? null, expected);
  });
}

// R2-CANDIDATE-001 intentionally has no required label: the logo's emoticon
// and brand are not a normal sentence. Preserve observation pending policy.
test("R3 ambiguous brand sample: inspectable decision, no forced ground truth", () => {
  const analysis = Core.analyzeText("哔哩哔哩 (゜-゜)つロ 干杯~-bilibili", {...base,inheritedLanguage:"zh-Hans",inheritedDistance:5});
  assert.ok(analysis.scripts.kana > 0);
  assert.ok(analysis.scripts.han > 0);
  assert.ok(analysis.result?.reason);
});
