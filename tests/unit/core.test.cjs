"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const Core = require("../../src/content/core.js");

const base = {
  minimumTextLength: 1,
  maximumTextLength: 5000,
  inheritedLanguage: null,
  inheritedDistance: Infinity,
  locationLanguage: null,
  siteDefaultLanguage: "auto",
  ambiguousHan: "none",
  browserLanguage: null,
  acgTitleHeuristics: true,
  recognitionMode: "balanced",
  titleLikelihood: 0
};

function classify(text, context = {}) {
  return Core.classifyText(text, { ...base, ...context });
}

test("平假名和片假名是强日文证据", () => {
  assert.equal(classify("残酷な天使のテーゼ").language, "ja");
  assert.equal(classify("ゲーム").reason, "kana-or-japanese-mark");
});

test("中文句子中的少量片假名不会把整句强制判为日文", () => {
  const result = classify("这个视频里的ゲーム翻译得很好");
  assert.equal(result.language, "zh-Hans");
  assert.equal(result.reason, "mixed-script-chinese-context");
});

test("短日文标题仍由假名判定为日文", () => {
  assert.equal(classify("君の名は很好看").language, "ja");
});

test("中文里装饰性的单独「の」不会把句子判成日文", () => {
  const title = classify("08年美国讽刺金曲《朋友的酒》（英语填词cover）“空城计の小曲”");
  assert.equal(title.language, "zh-Hans");
  assert.equal(title.reason, "lone-kana-simplified-han");

  const sentence = classify("今天の天气不错，我们出去走走吧");
  assert.equal(sentence.language, "zh-Hans");
  assert.equal(sentence.reason, "lone-kana-simplified-han");
});

test("简体线索不足的日文仍然判为日文", () => {
  // 日本語の勉強 must stay Japanese: no simplified-only characters here.
  assert.equal(classify("日本語の勉強").language, "ja");
  assert.equal(classify("今日の天気はいい").language, "ja");
  assert.equal(classify("の").language, "ja");
});

test("韩文是强证据", () => {
  assert.equal(classify("한국어와 漢字").language, "ko");
});

test("常见简体和繁体评论能够区分", () => {
  assert.equal(classify("这个视频真的很好看").language, "zh-Hans");
  assert.equal(classify("這個影片真的很好看").language, "zh-Hant");
});

test("局部 lang 优先于纯汉字标题启发式", () => {
  assert.equal(classify("紅蓮華", { inheritedLanguage: "zh-Hans", inheritedDistance: 1 }).language, "zh-Hans");
});

test("强辨识度 ACG 纯汉字标题可自动识别", () => {
  const result = classify("紅蓮華");
  assert.equal(result.language, "ja");
  assert.equal(result.reason, "han-title-score");
});

test("宽泛标题词只在标题语境中明显增加分数", () => {
  assert.equal(classify("新世界", { titleLikelihood: 0 }), null);
  const title = classify("新世界", { titleLikelihood: 1, recognitionMode: "aggressive" });
  assert.equal(title.language, "ja");
});

test("保守模式比积极模式更少处理纯汉字", () => {
  const conservative = classify("物語", { titleLikelihood: 1, recognitionMode: "conservative" });
  const aggressive = classify("物語", { titleLikelihood: 1, recognitionMode: "aggressive" });
  assert.equal(conservative, null);
  assert.equal(aggressive.language, "ja");
});

test("手动标记和站点规则具有最高优先级", () => {
  assert.equal(classify("这个视频", { manualLanguage: "ja" }).language, "ja");
  assert.equal(classify("ゲーム", { siteRuleLanguage: "zh-Hans" }).language, "zh-Hans");
});

test("真正歧义的纯汉字在 none 策略下保持不处理", () => {
  assert.equal(classify("自然"), null);
});

test("浏览器语言只作为低置信度回退", () => {
  const result = classify("自然", { ambiguousHan: "inherit", browserLanguage: "zh-Hans" });
  assert.equal(result.language, "zh-Hans");
  assert.equal(result.reason, "browser-language");
});

test("语言标签规范化", () => {
  assert.equal(Core.normalizeLanguageTag("ja-JP"), "ja");
  assert.equal(Core.normalizeLanguageTag("zh_TW"), "zh-Hant");
  assert.equal(Core.normalizeLanguageTag("zh-CN"), "zh-Hans");
});

test("个人词典优先于自动文字系统判断", () => {
  const dictionary = Core.findDictionaryMatch("ゲーム", [
    { term: "ゲーム", language: "zh-Hans", matchMode: "exact", host: "" }
  ], "example.com");
  const result = classify("ゲーム", {
    dictionaryLanguage: dictionary.language,
    dictionaryEvidence: dictionary
  });
  assert.equal(result.language, "zh-Hans");
  assert.equal(result.reason, "user-dictionary-exact");
});

test("站点词典优先于全局词典，完全匹配优先于包含匹配", () => {
  const match = Core.findDictionaryMatch("紅蓮華", [
    { id: "a", term: "紅", language: "zh-Hant", matchMode: "contains", host: "" },
    { id: "b", term: "紅蓮華", language: "ja", matchMode: "exact", host: "example.com" }
  ], "example.com");
  assert.equal(match.id, "b");
  assert.equal(match.language, "ja");
});

test("词典规范化全角与空白", () => {
  assert.equal(Core.normalizeDictionaryTerm("  ＡＢＣ　紅蓮華  "), "ABC 紅蓮華");
});

test("分析接口返回文字系统密度和决策解释", () => {
  const analysis = Core.analyzeText("这个视频里的ゲーム翻译得很好", base);
  assert.ok(analysis.scripts.kana > 0);
  assert.ok(analysis.scripts.han > 0);
  assert.equal(analysis.result.reason, "mixed-script-chinese-context");
});

test("日文特有新字体可在均衡模式下准确识别且不误判简繁中文", () => {
  const balanced = Core.classifyText("東京駅", { ...base, recognitionMode: "balanced", acgTitleHeuristics: false });
  assert.equal(balanced?.language, "ja");
  assert.ok(balanced.evidence.includes("japanese-shinjitai:1"));

  const conservativeSingle = Core.classifyText("東京駅", { ...base, recognitionMode: "conservative", acgTitleHeuristics: false });
  assert.equal(conservativeSingle, null);

  const conservativeDouble = Core.classifyText("発売予定", { ...base, recognitionMode: "conservative", acgTitleHeuristics: false });
  assert.equal(conservativeDouble?.language, "ja");

  assert.equal(Core.analyzeScripts("这个视频真的很好看").japaneseShinjitaiHints, 0);
  assert.equal(Core.analyzeScripts("這個影片真的很好看").japaneseShinjitaiHints, 0);
  assert.equal(Core.analyzeScripts("鬼滅之刃").japaneseShinjitaiHints, 0);
});

test("严格简体扩展字表提升中文短词识别且不误判日文汉字", () => {
  for (const term of ["系统设计资讯", "翻译选择结果", "评论标签历史", "测试错误备份"]) {
    const res = Core.classifyText(term, { ...base, recognitionMode: "balanced", acgTitleHeuristics: false });
    assert.equal(res?.language, "zh-Hans", term);
  }
  assert.equal(Core.analyzeScripts("問題設定").simplifiedHints, 0);
  assert.equal(Core.analyzeScripts("評価記事").simplifiedHints, 0);
});

test("台湾/香港高频繁体网络词可准确识别为繁体中文", () => {
  for (const term of ["台灣軟體網路資訊", "瀏覽器檔案教學開箱", "討論區熱門精選貼文"]) {
    const res = Core.classifyText(term, { ...base, recognitionMode: "balanced", acgTitleHeuristics: true });
    assert.equal(res?.language, "zh-Hant", term);
  }
});

test("繁体中文里装饰性的单独「の」不误判为日文，真实日文仍判为日文", () => {
  for (const term of ["台灣旅行の心得", "瀏覽器の教學指南"]) {
    const res = Core.classifyText(term, { ...base, recognitionMode: "balanced", acgTitleHeuristics: true });
    assert.equal(res?.language, "zh-Hant", term);
  }
  for (const jp of ["日本語の勉強", "東京駅の風景", "君の名は。"]) {
    const res = Core.classifyText(jp, { ...base, recognitionMode: "balanced", acgTitleHeuristics: true });
    assert.equal(res?.language, "ja", jp);
  }
});

test("字体栈解析只保留真实字体名", () => {
  assert.deepEqual(
    Core.parseFontFamilies('"Noto Sans JP", \'Yu Gothic\', sans-serif'),
    ["Noto Sans JP", "Yu Gothic"]
  );
  assert.deepEqual(Core.parseFontFamilies("serif, system-ui, monospace"), []);
  assert.deepEqual(Core.parseFontFamilies(""), []);
  assert.deepEqual(Core.parseFontFamilies(null), []);
});

test("Canvas 字体探测区分已安装与缺失字体", () => {
  const metrics = {
    "48px monospace": 100,
    "48px serif": 100,
    "48px sans-serif": 100,
    '48px "Missing Font", monospace': 100,
    '48px "Missing Font", serif': 100,
    '48px "Missing Font", sans-serif': 100,
    '48px "Installed Font", monospace': 132,
    '48px "Installed Font", serif': 132,
    '48px "Installed Font", sans-serif': 132
  };
  const probe = Core.createFontProbe({ measure: spec => metrics[spec] ?? 100 });

  const installed = probe.probe('"Missing Font", "Installed Font", sans-serif');
  assert.deepEqual(installed.families, ["Missing Font", "Installed Font"]);
  assert.equal(installed.matched, "Installed Font");

  const missing = probe.probe('"Missing Font", sans-serif');
  assert.equal(missing.matched, null);
  assert.equal(probe.probe("sans-serif").matched, null);
  assert.equal(Core.createFontProbe(), null);
  assert.equal(Core.createCanvasFontProbe(), null);
});
