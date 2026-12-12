(() => {
  "use strict";

  const Core = globalThis.CJKCFCore;
  const Diagnostics = globalThis.CJKCFDiagnostics;
  const SiteAdapters = globalThis.CJKCFSiteAdapters;
  const TextEngine = globalThis.CJKCFTextEngine;
  const DevOverlay = globalThis.CJKCFDevOverlay;
  if (!Core || !Diagnostics || !SiteAdapters || !TextEngine || !DevOverlay) {
    throw new Error("CJK Context Font 核心模块未完整加载。");
  }

  const { DEFAULTS, VALID_LANGUAGES, RE, normalizeLanguageTag } = Core;

  // The content script runs in every frame so embedded comment widgets and
  // players get the same treatment as the top document. Only the top frame
  // answers page-level popup queries and owns the developer overlay.
  const IS_TOP_FRAME = window.top === window;

  const LANGUAGE_CLASSES = [
    "cjkcf-ja",
    "cjkcf-zh-hans",
    "cjkcf-zh-hant",
    "cjkcf-ko"
  ];

  const SKIP_TAGS = new Set([
    "SCRIPT", "STYLE", "NOSCRIPT", "TEXTAREA", "INPUT", "SELECT", "OPTION",
    "CODE", "PRE", "KBD", "SAMP", "SVG", "MATH", "CANVAS", "IFRAME",
    "OBJECT", "EMBED", "RUBY", "RT", "RP", "TEMPLATE"
  ]);


  let settings = { ...DEFAULTS };
  let siteRules = [];
  let dictionaryEntries = [];
  let siteConfig = { enabled: true, defaultLanguage: "auto" };
  let topHost = IS_TOP_FRAME ? location.hostname.toLowerCase() : null;
  let topSiteEnabled = IS_TOP_FRAME;
  let topHostRetryDelay = 1000;
  let classificationRevision = 0;
  const adapter = SiteAdapters.resolve(location.hostname);
  let observer = null;
  let lastContextTarget = null;
  let observedRoots = new WeakSet();
  let serifCache = new WeakMap();
  const fontProbe = Core.createCanvasFontProbe();
  const fontAvailability = new Map();
  const FONT_STACK_KEYS = Object.freeze({
    ja: Object.freeze({ sans: "jaSans", serif: "jaSerif" }),
    "zh-Hans": Object.freeze({ sans: "zhHansSans", serif: "zhHansSerif" }),
    "zh-Hant": Object.freeze({ sans: "zhHantSans", serif: "zhHantSerif" }),
    ko: Object.freeze({ sans: "koSans", serif: "koSerif" })
  });
  const characterTimers = new Map();
  const CHARACTER_MAX_WAIT_MS = 1000;
  let characterFlushTimer = null;
  let characterFlushDue = Infinity;
  const mutationRoots = new Set();
  let mutationFlushTimer = null;
  let scanQueue = [];
  const deferredRoots = new Set();
  let scanQueueHead = 0;
  const MAX_SCAN_QUEUE = 2000;
  const SCAN_SLICE_MS = 8;
  const SCAN_SLICE_NODES = 64;
  const SCAN_DISCOVERY_NODES = 512;
  let pruneBacklogRequested = false;
  let activeScan = null;
  let queued = new WeakSet();
  let scanScheduled = false;
  let cleaning = false;
  const diagnostics = Diagnostics.create({
    version: chrome.runtime.getManifest().version,
    host: location.hostname.toLowerCase()
  });
  diagnostics.setMetadata("adapter", adapter.id);

  function manualLanguageForElement(element) {
    let current = element;
    while (current && current.nodeType === Node.ELEMENT_NODE) {
      const language = current.dataset?.cjkcfManualLanguage;
      if (VALID_LANGUAGES.has(language)) return language;
      current = current.parentElement;
    }
    return null;
  }

  function matchingSiteRule(element) {
    for (let index = siteRules.length - 1; index >= 0; index -= 1) {
      const rule = siteRules[index];
      try {
        if (element.closest(rule.selector)) return rule;
      } catch {
        // 无效规则会在设置页中保留，方便用户查看和删除，但不会影响页面。
      }
    }
    return null;
  }

  function nearestLanguage(element) {
    let current = element;
    let distance = 0;
    while (current && current.nodeType === Node.ELEMENT_NODE) {
      if (
        current.hasAttribute("lang") &&
        current.dataset.cjkcfAddedLang !== "1"
      ) {
        const language = normalizeLanguageTag(current.getAttribute("lang"));
        if (language) return { language, distance };
      }
      current = current.parentElement;
      distance += 1;
    }

    const documentLanguage = normalizeLanguageTag(document.documentElement.lang);
    return documentLanguage
      ? { language: documentLanguage, distance: Number.POSITIVE_INFINITY }
      : null;
  }

  function languageFromLocation() {
    const host = location.hostname.toLowerCase();
    const path = location.pathname.toLowerCase();

    if (host.endsWith(".jp") || /(^|\/)(ja|ja-jp)(\/|$)/.test(path)) return "ja";
    if (host.endsWith(".kr") || /(^|\/)(ko|ko-kr)(\/|$)/.test(path)) return "ko";
    if (
      host.endsWith(".tw") || host.endsWith(".hk") || host.endsWith(".mo") ||
      /(^|\/)(zh-tw|zh-hk|zh-hant)(\/|$)/.test(path)
    ) return "zh-Hant";
    if (
      host.endsWith(".cn") || host.endsWith(".sg") ||
      /(^|\/)(zh-cn|zh-sg|zh-hans)(\/|$)/.test(path)
    ) return "zh-Hans";

    return null;
  }

  function browserLanguageFallback() {
    const browserLanguages = navigator.languages ?? [navigator.language];
    for (const tag of browserLanguages) {
      const language = normalizeLanguageTag(tag);
      if (language) return language;
    }
    return null;
  }

  function textRoleForElement(element) {
    const adapterRole = SiteAdapters.roleFor(element, adapter);
    if (adapterRole !== "other") return adapterRole;
    if (element?.closest?.('h1,h2,h3,h4,h5,h6,[role="heading"]')) return "title";
    const identity = `${element?.id ?? ""} ${element?.className ?? ""}`.toLowerCase();
    if (/(^|[\s_-])(title|headline|subject|caption)([\s_-]|$)/u.test(identity)) return "title";
    return "other";
  }

  function titleLikelihoodForElement(element, text) {
    const role = textRoleForElement(element);
    if (role === "title") return 1;
    if (role === "comment") return 0.05;
    const length = [...String(text ?? "").trim()].length;
    if (element?.closest?.("a") && length > 0 && length <= 48) return 0.55;
    if (length > 0 && length <= 24) return 0.22;
    return 0;
  }

  function classificationContext(text, parentElement) {
    const inherited = nearestLanguage(parentElement);
    const siteRule = matchingSiteRule(parentElement);
    const dictionary = Core.findDictionaryMatch(text, dictionaryEntries, currentHost());
    const textRole = textRoleForElement(parentElement);
    return {
      manualLanguage: manualLanguageForElement(parentElement),
      siteRuleLanguage: siteRule?.language ?? null,
      dictionaryLanguage: dictionary?.language ?? null,
      dictionaryEvidence: dictionary,
      inheritedLanguage: inherited?.language ?? null,
      inheritedDistance: inherited?.distance ?? Number.POSITIVE_INFINITY,
      locationLanguage: languageFromLocation(),
      siteDefaultLanguage: siteConfig.defaultLanguage,
      ambiguousHan: settings.ambiguousHan,
      browserLanguage: browserLanguageFallback(),
      acgTitleHeuristics: settings.acgTitleHeuristics,
      recognitionMode: settings.recognitionMode,
      textRole,
      titleLikelihood: titleLikelihoodForElement(parentElement, text),
      minimumTextLength: settings.minimumTextLength,
      maximumTextLength: settings.maximumTextLength
    };
  }

  const textEngine = TextEngine.create({
    Core,
    getContext: classificationContext,
    getRevision: () => classificationRevision,
    segmentationEnabled: () => settings.segmentMixedText,
    diagnostics,
    maxCacheEntries: 2048,
    maxCacheTextLength: 640
  });

  function classifyText(text, parentElement) {
    return textEngine.classifyText(text, parentElement);
  }

  function segmentText(text, parentElement) {
    return textEngine.segmentText(text, parentElement);
  }

  // Explain "nothing changed" honestly: the rule may be applied while the
  // configured local family is missing and the page falls back silently.
  function fontStatusFor(language, serif) {
    if (!fontProbe) return null;
    const keys = FONT_STACK_KEYS[language];
    if (!keys) return null;
    const key = serif ? keys.serif : keys.sans;
    const stack = settings[key];
    if (!stack) return null;
    const cacheKey = `${key}\u001f${stack}`;
    if (!fontAvailability.has(cacheKey)) {
      if (fontAvailability.size > 64) fontAvailability.clear();
      fontAvailability.set(cacheKey, fontProbe.probe(stack).matched);
    }
    return { key, matched: fontAvailability.get(cacheKey) };
  }

  function isSerif(element) {
    const cached = serifCache.get(element);
    if (cached !== undefined) return cached;

    const family = getComputedStyle(element).fontFamily.toLowerCase();
    let result = false;
    if (
      !family.includes("sans-serif") &&
      !/(gothic|hei|yahei|jhenghei|meiryo|malgun|黑体|雅黑|ゴシック)/i.test(family)
    ) {
      result = /(serif|mincho|ming|song|simsun|pmingliu|宋体|明朝|명조|바탕)/i.test(family);
    }
    serifCache.set(element, result);
    return result;
  }

  // closest() does not cross shadow boundaries. Honor protected hosts as well.
  function closestAcrossShadowRoots(element, selector) {
    if (!element) return null;
    const direct = element.closest(selector);
    if (direct) return direct;
    let root = element.getRootNode();
    while (root instanceof ShadowRoot && root.host) {
      const match = root.host.closest(selector);
      if (match) return match;
      root = root.host.getRootNode();
    }
    return null;
  }

  function isProtectedMutationArea(node) {
    const element = node?.nodeType === Node.ELEMENT_NODE
      ? node
      : node?.parentElement;
    if (!element) return false;

    return Boolean(closestAcrossShadowRoots(element,
      'ruby,rt,rp,[data-kt-generated="true"],[data-cjkcf-wrapper="1"],' +
      '[data-cjkcf-generated="1"],[data-cjkcf-ignore="true"]'
    ));
  }

  function shouldSkip(parent) {
    if (!parent || SKIP_TAGS.has(parent.tagName)) return true;
    if (isProtectedMutationArea(parent)) return true;
    if (parent.closest('[data-cjkcf-wrapper="1"]')) return false;
    if (closestAcrossShadowRoots(parent, "[hidden],[aria-hidden='true']")) return true;

    try {
      if (settings.ignoreSelectors && closestAcrossShadowRoots(parent, settings.ignoreSelectors)) return true;
    } catch (error) {
      console.warn("[CJK Context Font] 无效的忽略选择器：", error);
    }

    return false;
  }

  function classForLanguage(language) {
    switch (language) {
      case "ja": return "cjkcf-ja";
      case "zh-Hans": return "cjkcf-zh-hans";
      case "zh-Hant": return "cjkcf-zh-hant";
      case "ko": return "cjkcf-ko";
      default: return null;
    }
  }

  function clearAppliedElement(element, { removeManual = false } = {}) {
    for (const name of LANGUAGE_CLASSES) element.classList.remove(name);
    element.classList.remove("cjkcf-sans", "cjkcf-serif");
    delete element.dataset.cjkcfLanguage;
    delete element.dataset.cjkcfReason;
    delete element.dataset.cjkcfConfidence;
    delete element.dataset.cjkcfEvidence;

    if (element.dataset.cjkcfAddedLang === "1") {
      element.removeAttribute("lang");
      delete element.dataset.cjkcfAddedLang;
    }

    if (removeManual) delete element.dataset.cjkcfManualLanguage;
  }

  // Only revoke automatic styling; explicit user overrides remain owned by the user.
  function clearStaleAutomaticClassification(element) {
    if (element.dataset.cjkcfApplied !== "1" || element.dataset.cjkcfManualLanguage) return;
    clearAppliedElement(element);
    delete element.dataset.cjkcfApplied;
    diagnostics.increment("staleAutomaticClears");
  }

  function applyClassification(element, result, serif, markApplied = true) {
    // Streaming pages often reclassify the same element without changing its
    // language. Avoid removing and re-adding identical styles and metadata.
    const nextClass = result && classForLanguage(result.language);
    const nextFamily = serif ? "cjkcf-serif" : "cjkcf-sans";
    const nextEvidence = Array.isArray(result?.evidence) && result.evidence.length > 0
      ? result.evidence.slice(0, 8).join(",") : undefined;
    const addedLang = element.dataset.cjkcfAddedLang === "1";
    const langIsConsistent = addedLang
      ? settings.applyLangAttribute && element.getAttribute("lang") === result?.language
      : !settings.applyLangAttribute || element.hasAttribute("lang");
    if (nextClass && markApplied && element.dataset.cjkcfApplied === "1" &&
        element.dataset.cjkcfLanguage === result.language &&
        element.dataset.cjkcfReason === String(result.reason) &&
        element.dataset.cjkcfConfidence === Number(result.confidence ?? 0).toFixed(3) &&
        element.dataset.cjkcfEvidence === nextEvidence && langIsConsistent &&
        element.classList.contains(nextClass) && element.classList.contains(nextFamily) &&
        LANGUAGE_CLASSES.every(name => name === nextClass || !element.classList.contains(name)) &&
        !element.classList.contains(serif ? "cjkcf-sans" : "cjkcf-serif")) {
      diagnostics.increment("applyOperations");
      return;
    }
    const hadPrior = element.dataset.cjkcfApplied === "1" || Boolean(element.dataset.cjkcfLanguage);
    if (hadPrior) clearAppliedElement(element);
    if (!result) return;

    const languageClass = classForLanguage(result.language);
    if (!languageClass) return;

    element.classList.add(languageClass, serif ? "cjkcf-serif" : "cjkcf-sans");
    element.dataset.cjkcfLanguage = result.language;
    element.dataset.cjkcfReason = result.reason;
    element.dataset.cjkcfConfidence = Number(result.confidence ?? 0).toFixed(3);
    if (Array.isArray(result.evidence) && result.evidence.length > 0) {
      element.dataset.cjkcfEvidence = result.evidence.slice(0, 8).join(",");
    }

    if (markApplied) {
      element.dataset.cjkcfApplied = "1";
    }
    diagnostics.increment("applyOperations");

    if (settings.applyLangAttribute && !element.hasAttribute("lang")) {
      element.setAttribute("lang", result.language);
      element.dataset.cjkcfAddedLang = "1";
    }
  }

  function createRun(text, result, serif, { manual = false } = {}) {
    const span = document.createElement("span");
    span.className = "cjkcf-run";
    span.dataset.cjkcfWrapper = "1";
    span.dataset.cjkcfGenerated = "1";
    span.textContent = text;
    applyClassification(span, result, serif, true);
    if (manual && result?.language) span.dataset.cjkcfManualLanguage = result.language;
    return span;
  }

  function needsSegmentedReplacement(segments) {
    if (segments.length <= 1) return false;
    const languages = new Set(
      segments.map(segment => segment.result?.language).filter(Boolean)
    );
    return languages.size > 1;
  }

  // A chat response can contain separate languages in one text node. In safe
  // mode we cannot style those lines separately without altering the DOM, so
  // avoid imposing a single automatic font when strong line evidence conflicts.
  function hasConflictingStrongLines(text, parent, combined) {
    if (!combined || combined.source === "explicit" || combined.source === "markup" ||
        !/[\r\n]/u.test(text) || text.length > 4096) return false;
    const lines = text.split(/\r\n|[\r\n]/u, 33).filter(line => RE.cjk.test(line));
    if (lines.length < 2) return false;
    const languages = new Set();
    for (const line of lines) {
      const result = classifyText(line, parent);
      if (result && (result.source === "script" || result.source === "automatic") &&
          Number(result.confidence) >= 0.75) languages.add(result.language);
      if (languages.size > 1) return true;
    }
    return false;
  }

  // Stable mode may safely style an element containing transparent inline
  // children (for example a <wbr> or a navigation span) when all CJK-bearing
  // descendants agree on one language. This keeps the DOM tree intact while
  // avoiding the old all-or-nothing skip for harmless child elements.
  const RUBY_HOST_DISALLOWED_TAGS = new Set(["HTML", "BODY", "MAIN", "SECTION", "NAV", "FORM", "TABLE", "UL", "OL"]);
  const RUBY_INLINE_TAGS = new Set(["RUBY", "RT", "RP", "RB"]);

  function extractLogicalLinesText(parent) {
    if (!parent || !parent.querySelector?.("br,ruby,rt,rp")) return parent?.textContent ?? "";
    const parts = [];
    const walk = node => {
      if (node.nodeType === Node.TEXT_NODE) {
        parts.push(node.nodeValue ?? "");
      } else if (node.nodeType === Node.ELEMENT_NODE) {
        if (node.tagName === "BR") parts.push("\n");
        else if (node.tagName === "RT" || node.tagName === "RP") return;
        else for (const child of node.childNodes) walk(child);
      }
    };
    walk(parent);
    return parts.join("");
  }

  function hasDirectCjkText(parent) {
    for (const node of parent.childNodes) {
      if (node.nodeType === Node.TEXT_NODE && RE.cjk.test(node.nodeValue ?? "")) return true;
    }
    return false;
  }

  function isSafeRubyAnnotationChild(parent, child, parentHasDirectCjk) {
    if (!parentHasDirectCjk || !parent || !child) return false;
    if (RUBY_HOST_DISALLOWED_TAGS.has(parent.tagName)) return false;
    if (!RUBY_INLINE_TAGS.has(child.tagName)) return false;
    if (child.hasAttribute("lang") || child.hasAttribute("dir") ||
        child.hasAttribute("contenteditable") || child.dataset.cjkcfManualLanguage) return false;
    return true;
  }

  function classifySafeDomContainer(parent) {
    if (!parent || !parent.querySelectorAll) return null;
    diagnostics.increment("complexContainerAttempts");
    const combinedText = extractLogicalLinesText(parent);
    if (!RE.cjk.test(combinedText)) {
      diagnostics.increment("complexContainerRejected");
      return null;
    }
    const combined = classifyText(combinedText, parent);
    if (!combined || hasConflictingStrongLines(combinedText, parent, combined)) {
      diagnostics.increment("complexContainerRejected");
      return null;
    }

    const parentHasDirectCjk = hasDirectCjkText(parent);

    // A nested element carrying CJK text can own a different style or
    // language. Keep the stable-mode escape hatch limited to transparent
    // layout nodes (<wbr>/<br>), recognized search highlights, and inline
    // <ruby> annotations (never mutating the <ruby>/<rt>/<rp> nodes).
    for (const child of parent.querySelectorAll("*")) {
      if (child.tagName === "WBR" || child.tagName === "BR") continue;
      if (isSafeRubyAnnotationChild(parent, child, parentHasDirectCjk)) continue;
      if (SiteAdapters.isSearchHighlight(parent, child, location.hostname) &&
          !shouldSkip(child) && !child.hasAttribute("lang") &&
          !child.hasAttribute("dir") && !child.hasAttribute("contenteditable") &&
          !child.hasAttribute("style") && !child.dataset.cjkcfManualLanguage &&
          child.childElementCount === 0) continue;
      if (RE.cjk.test(child.textContent ?? "")) {
        diagnostics.increment("complexContainerRejected");
        return null;
      }
    }

    const walker = document.createTreeWalker(parent, NodeFilter.SHOW_TEXT);
    const childResults = [];
    let unclassifiedRisk = false;
    while (walker.nextNode()) {
      const node = walker.currentNode;
      const owner = node.parentElement;
      const text = node.nodeValue ?? "";
      if (!owner || !RE.cjk.test(text)) continue;
      if (owner.closest?.("rt,rp")) continue;
      const allowedRubyBase = isSafeRubyAnnotationChild(parent, owner, parentHasDirectCjk) &&
        (owner.tagName === "RUBY" || owner.tagName === "RB");
      if (!allowedRubyBase && (SKIP_TAGS.has(owner.tagName) || isProtectedMutationArea(owner))) {
        diagnostics.increment("complexContainerRejected");
        return null;
      }
      const result = classifyText(text, owner);
      if (result) childResults.push({ ...result, _inHighlight: SiteAdapters.isSearchHighlight(parent, owner, location.hostname) });
      else {
        const hanCount = (text.match(/[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]/gu) || []).length;
        const kanaCount = (text.match(/[\u3040-\u30ff\u31f0-\u31ff\uff66-\uff9d]/gu) || []).length;
        if (hanCount > 2 || kanaCount > 0) unclassifiedRisk = true;
      }
    }

    if (unclassifiedRisk) {
      diagnostics.increment("complexContainerRejected");
      return null;
    }

    const conflicts = childResults.filter(result => result.language !== combined.language);
    const weakPureHanConflicts = conflicts.length > 0 &&
      combined.language === "ja" &&
      combined.reason === "kana-or-japanese-mark" &&
      conflicts.every(result => {
        const han = Number(result.scriptStats?.han ?? 0);
        const neutralHan = Number(result.scriptStats?.simplifiedHints ?? 0) === 0 &&
          Number(result.scriptStats?.traditionalHints ?? 0) === 0;
        if (result.reason === "document-lang" && han <= 2) return true;
        return result.source === "fallback" && neutralHan && (han <= 4 || (result._inHighlight && han <= 8));
      });
    if (conflicts.length > 0 && !weakPureHanConflicts) {
      diagnostics.increment("complexContainerLanguageConflict");
      return null;
    }
    return combined;
  }

  function processTextNode(textNode) {
    diagnostics.increment("textNodesSeen");
    if (cleaning || !effectiveEnabled() || !textNode.isConnected) {
      diagnostics.increment("textNodesInactive");
      return;
    }

    const parent = textNode.parentElement;
    if (settings.safeDomMode && parent && SiteAdapters.isSearchHighlight(parent.parentElement, parent, location.hostname)) {
      const title = parent.parentElement;
      if (!shouldSkip(title) && !title.dataset.cjkcfManualLanguage) {
        const titleResult = classifySafeDomContainer(title);
        if (titleResult) applyClassification(title, titleResult, isSerif(title), true);
        else clearStaleAutomaticClassification(title);
      }
    }
    if (!parent || shouldSkip(parent)) {
      diagnostics.increment("textNodesSkipped");
      return;
    }

    const text = textNode.nodeValue ?? "";
    const elementRole = SiteAdapters.roleFor(parent, adapter);
    if (elementRole !== "other") diagnostics.increment(`role:${elementRole}`);

    /*
     * 稳定模式：绝不 splitText、replaceWith 或插入 span。
     * 只有元素全部可见文本由这一个文本节点构成时，才在元素本身加字体类。
     * 这样不会与 Vue/React 虚拟 DOM、ruby 注音脚本和翻译脚本争夺文本节点。
     */
    if (settings.safeDomMode) {
      if (isProtectedMutationArea(parent)) {
        diagnostics.increment("protectedSkips");
        return;
      }

      const onlyChildIsText =
        parent.childNodes.length === 1 &&
        parent.firstChild === textNode;

      if (!onlyChildIsText) {
        const safeResult = classifySafeDomContainer(parent);
        if (!safeResult) {
          diagnostics.increment("complexElementSkips");
          clearStaleAutomaticClassification(parent);
          return;
        }
        diagnostics.increment("complexElementsHandled");
        diagnostics.increment("textNodesProcessed");
        applyClassification(parent, safeResult, isSerif(parent), true);
        return;
      }

      diagnostics.increment("textNodesProcessed");
      const result = classifyText(text, parent);
      if (result && !hasConflictingStrongLines(text, parent, result)) {
        applyClassification(parent, result, isSerif(parent), true);
      } else {
        clearStaleAutomaticClassification(parent);
      }
      return;
    }

    if (parent.dataset.cjkcfWrapper === "1") {
      applyClassification(parent, classifyText(text, parent), isSerif(parent), true);
      return;
    }

    const segments = segmentText(text, parent);

    if (parent.dataset.cjkcfApplied === "1") {
      if (needsSegmentedReplacement(segments)) {
        const serif = isSerif(parent);
        clearAppliedElement(parent);
        delete parent.dataset.cjkcfApplied;
        const fragment = document.createDocumentFragment();
        for (const segment of segments) {
          if (segment.result) fragment.append(createRun(segment.text, segment.result, serif));
          else fragment.append(document.createTextNode(segment.text));
        }
        textNode.replaceWith(fragment);
      } else {
        applyClassification(parent, segments[0]?.result ?? classifyText(text, parent), isSerif(parent), true);
      }
      return;
    }
    if (needsSegmentedReplacement(segments)) {
      const serif = isSerif(parent);
      const fragment = document.createDocumentFragment();
      for (const segment of segments) {
        if (segment.result) fragment.append(createRun(segment.text, segment.result, serif));
        else fragment.append(document.createTextNode(segment.text));
      }
      textNode.replaceWith(fragment);
      return;
    }

    const result = segments[0]?.result ?? classifyText(text, parent);
    if (!result) return;

    const onlyChildIsText =
      parent.childNodes.length === 1 &&
      parent.firstChild === textNode &&
      !parent.hasAttribute("data-cjkcf-applied");

    if (onlyChildIsText) {
      applyClassification(parent, result, isSerif(parent), true);
      return;
    }

    textNode.replaceWith(createRun(text, result, isSerif(parent)));
  }

  // Do not continue processing roots observed under a previous opt-in setting.
  function shadowScopeAllowed(node) {
    const root = node instanceof ShadowRoot ? node : node?.getRootNode?.();
    if (!(root instanceof ShadowRoot)) return true;
    return settings.processOpenShadowRoots && root.mode === "open" &&
      root.host.isConnected && !shouldSkip(root.host);
  }

  function discoverShadow(element) {
    const root = element?.shadowRoot;
    if (!root || !shadowScopeAllowed(root)) return;
    ensureShadowStyle(root);
    enqueueScan(root);
    observeRoot(root);
  }

  function ensureShadowStyle(shadowRoot) {
    if (!shadowRoot || shadowRoot.querySelector('style[data-cjkcf-shadow-style="1"]')) return;
    const style = document.createElement("style");
    style.dataset.cjkcfShadowStyle = "1";
    style.textContent = `
      .cjkcf-ja.cjkcf-sans{font-family:var(--cjkcf-ja-sans)!important}
      .cjkcf-ja.cjkcf-serif{font-family:var(--cjkcf-ja-serif)!important}
      .cjkcf-zh-hans.cjkcf-sans{font-family:var(--cjkcf-zh-hans-sans)!important}
      .cjkcf-zh-hans.cjkcf-serif{font-family:var(--cjkcf-zh-hans-serif)!important}
      .cjkcf-zh-hant.cjkcf-sans{font-family:var(--cjkcf-zh-hant-sans)!important}
      .cjkcf-zh-hant.cjkcf-serif{font-family:var(--cjkcf-zh-hant-serif)!important}
      .cjkcf-ko.cjkcf-sans{font-family:var(--cjkcf-ko-sans)!important}
      .cjkcf-ko.cjkcf-serif{font-family:var(--cjkcf-ko-serif)!important}
    `;
    shadowRoot.prepend(style);
  }

  // Keep a stable text-node snapshot: aggressive mode can replace the nodes
  // while applying fonts, so a live TreeWalker must not resume through them.
  // Applying the snapshot is split into bounded, cancellable main-thread slices.
  // Only pre-read simple leaves in safe DOM mode. Complex containers and
  // replacement mode retain their original sequential classification semantics.
  function prefetchLeafStyles(job, root, sliceDeadline) {
    if (!settings.safeDomMode) return;
    const limit = Math.min(job.nodes.length, job.index + SCAN_SLICE_NODES);
    for (let index = job.index; index < limit; index += 1) {
      if (performance.now() >= sliceDeadline) break;
      const node = job.nodes[index];
      const parent = node?.parentElement;
      if (!parent || !root.contains(node) || !shadowScopeAllowed(node)) continue;
      // Stop at a complex container: it may affect the inherited styling of
      // later leaves. Do not move its reads ahead of the corresponding writes.
      if (parent.childNodes.length !== 1 || parent.firstChild !== node) break;
      if (serifCache.has(parent) || shouldSkip(parent)) continue;
      isSerif(parent);
      diagnostics.increment("prefetchedLeafStyles");
    }
  }

  function scanRoot(root, job, sliceDeadline) {
    const scanStarted = performance.now();
    try {
      if (cleaning || !effectiveEnabled() || !root) return null;
      if (root.nodeType === Node.ELEMENT_NODE && !root.isConnected) return null;
      if (root.nodeType === Node.TEXT_NODE && !root.isConnected) return null;
      if (root instanceof ShadowRoot && !root.host?.isConnected) return null;
      if (!shadowScopeAllowed(root)) return null;

      if (!job) {
        diagnostics.increment("scanRoots");
        if (root.nodeType === Node.TEXT_NODE) {
          processTextNode(root);
          return null;
        }
        if (root instanceof ShadowRoot) ensureShadowStyle(root);
        if (settings.safeDomMode && root.nodeType === Node.ELEMENT_NODE &&
            root.dataset.cjkcfApplied === "1" && !shouldSkip(root) &&
            !Array.from(root.childNodes).some(node =>
              node.nodeType === Node.TEXT_NODE && RE.cjk.test(node.nodeValue ?? "")
            )) {
          clearStaleAutomaticClassification(root);
        }
        if (root.nodeType !== Node.ELEMENT_NODE &&
            root.nodeType !== Node.DOCUMENT_NODE &&
            root.nodeType !== Node.DOCUMENT_FRAGMENT_NODE) return null;

        // NodeIterator adjusts its position when the page removes nodes.
        // Discover in bounded slices; do not run an unbounded filtered
        // TreeWalker.nextNode() across an entire large subtree.
        job = { root, iterator: document.createNodeIterator(root, NodeFilter.SHOW_ALL),
          nodes: [], index: 0, shadowIterator: null };
      }

      let processed = 0;
      if (job.iterator) {
        let visited = 0;
        while (visited < SCAN_DISCOVERY_NODES && performance.now() < sliceDeadline) {
          const node = job.iterator.nextNode();
          if (!node) {
            job.iterator = null;
            break;
          }
          visited += 1;
          if (node.nodeType !== Node.TEXT_NODE || !RE.cjk.test(node.nodeValue ?? "")) continue;
          if (node.parentElement && !shouldSkip(node.parentElement)) job.nodes.push(node);
        }
        diagnostics.increment("scanNodesDiscovered", visited);
        if (job.iterator) return job;
      }
      if (job.index < job.nodes.length) prefetchLeafStyles(job, root, sliceDeadline);
      while (job.index < job.nodes.length) {
        if (processed >= SCAN_SLICE_NODES || performance.now() >= sliceDeadline) return job;
        const node = job.nodes[job.index];
        job.nodes[job.index++] = null; // Release each completed reference.
        if (root.contains(node) && shadowScopeAllowed(node)) processTextNode(node);
        processed += 1;
      }
      // Release references to processed text before inspecting shadow hosts.
      job.nodes = [];
      job.index = 0;

      if (settings.processOpenShadowRoots && root.querySelectorAll) {
        if (!job.shadowIterator) {
          if (performance.now() >= sliceDeadline) return job;
          job.shadowIterator = document.createNodeIterator(root, NodeFilter.SHOW_ELEMENT);
        }
        let visited = 0;
        while (visited < SCAN_DISCOVERY_NODES && performance.now() < sliceDeadline) {
          const element = job.shadowIterator.nextNode();
          if (!element) return null;
          if (element.isConnected && root.contains(element) && element.shadowRoot) discoverShadow(element);
          visited += 1;
        }
        return job;
      }
      return null;
    } finally {
      diagnostics.noteScan(performance.now() - scanStarted);
    }
  }

  function scheduleDrain() {
    if (scanScheduled) return;
    scanScheduled = true;
    // Idle callbacks can be starved by rendering on very large pages.
    // Continue a bounded slice on a regular timer when work has accumulated.
    if (activeScan || pendingScanCount() > 64 || !window.requestIdleCallback) {
      window.setTimeout(() => drainQueue({ timeRemaining: () => 8 }), 16);
    } else {
      window.requestIdleCallback(drainQueue, { timeout: 500 });
    }
  }

  function pendingScanCount() {
    return scanQueue.length - scanQueueHead + deferredRoots.size + (activeScan ? 1 : 0);
  }

  function enqueueScan(root) {
    if (!root || queued.has(root) || !shadowScopeAllowed(root)) return;
    if (root.nodeType === Node.ELEMENT_NODE && !root.isConnected) return;
    if (root.nodeType === Node.TEXT_NODE && !root.isConnected) return;
    if (root instanceof ShadowRoot && !root.host?.isConnected) return;
    queued.add(root);
    // Keep the ready queue bounded, but never silently discard a valid update.
    // Deferred roots retain exact text-node identity (including Latin transitions).
    if (deferredRoots.size || scanQueue.length - scanQueueHead >= MAX_SCAN_QUEUE) {
      deferredRoots.add(root);
      diagnostics.increment("queueDeferred");
    } else {
      scanQueue.push(root);
    }
    diagnostics.noteQueue(pendingScanCount());
    scheduleDrain();
  }

  function refillScanQueue() {
    let moved = 0;
    for (const root of deferredRoots) {
      if (moved >= 64 || scanQueue.length - scanQueueHead >= MAX_SCAN_QUEUE) break;
      deferredRoots.delete(root);
      scanQueue.push(root);
      moved += 1;
    }
  }

  function scheduleCharacterFlush(due) {
    if (characterFlushTimer !== null && characterFlushDue <= due) return;
    if (characterFlushTimer !== null) window.clearTimeout(characterFlushTimer);
    characterFlushDue = due;
    characterFlushTimer = window.setTimeout(flushCharacterScans, Math.max(0, due - performance.now()));
  }

  function flushCharacterScans() {
    characterFlushTimer = null;
    characterFlushDue = Infinity;
    const now = performance.now();
    let nextDue = Infinity;
    for (const [node, entry] of characterTimers) {
      if (!node.isConnected || !shadowScopeAllowed(node) || isProtectedMutationArea(node)) {
        characterTimers.delete(node);
        continue;
      }
      if (entry.due <= now) {
        characterTimers.delete(node);
        enqueueScan(node);
      } else {
        nextDue = Math.min(nextDue, entry.due);
      }
    }
    if (nextDue !== Infinity) scheduleCharacterFlush(nextDue);
  }

  function debounceCharacterScan(textNode) {
    if (isProtectedMutationArea(textNode) || !shadowScopeAllowed(textNode)) return;
    const now = performance.now();
    const first = characterTimers.get(textNode)?.first ?? now;
    // A continuous stream must not postpone recognition indefinitely.
    const due = Math.min(now + adapter.characterDebounceMs, first + CHARACTER_MAX_WAIT_MS);
    characterTimers.set(textNode, { first, due });
    scheduleCharacterFlush(due);
  }

  function connectedScanRoot(root) {
    return Boolean(root && (root.nodeType === Node.DOCUMENT_NODE ||
      (root instanceof ShadowRoot ? root.host?.isConnected : root.isConnected)));
  }

  function pruneDetachedBacklog() {
    pruneBacklogRequested = false;
    let removed = 0;
    // A single removal can invalidate thousands of queued sibling roots.
    // Compact once per drain rather than retaining each until its turn.
    for (let index = scanQueueHead; index < scanQueue.length; index += 1) {
      const root = scanQueue[index];
      if (root && !connectedScanRoot(root)) {
        queued.delete(root);
        scanQueue[index] = null;
        removed += 1;
      }
    }
    scanQueue = scanQueue.slice(scanQueueHead).filter(Boolean);
    scanQueueHead = 0;
    for (const root of deferredRoots) {
      if (!connectedScanRoot(root)) {
        deferredRoots.delete(root);
        queued.delete(root);
        removed += 1;
      }
    }
    if (activeScan && !connectedScanRoot(activeScan.root)) {
      activeScan = null;
      removed += 1;
    }
    for (const node of characterTimers.keys()) {
      if (!node.isConnected) {
        characterTimers.delete(node);
        removed += 1;
      }
    }
    for (const node of mutationRoots) {
      if (!node.isConnected) {
        mutationRoots.delete(node);
        removed += 1;
      }
    }
    if (removed) diagnostics.increment("detachedPendingPruned", removed);
  }

  function drainQueue(deadline) {
    scanScheduled = false;
    if (pruneBacklogRequested) pruneDetachedBacklog();
    refillScanQueue();
    const sliceDeadline = performance.now() + SCAN_SLICE_MS;
    let processed = 0;

    while (activeScan || scanQueueHead < scanQueue.length) {
      if (!activeScan) {
        const root = scanQueue[scanQueueHead];
        scanQueue[scanQueueHead] = null;
        scanQueueHead += 1;
        queued.delete(root);
        activeScan = { root, job: null };
      }
      const { root, job } = activeScan;
      const remaining = scanRoot(root, job, sliceDeadline);
      activeScan = remaining ? { root, job: remaining } : null;
      processed += 1;
      if (activeScan || processed >= 64 || performance.now() >= sliceDeadline ||
          (deadline.timeRemaining && deadline.timeRemaining() < 2)) break;
    }

    if (scanQueueHead >= scanQueue.length) {
      scanQueue.length = 0;
      scanQueueHead = 0;
    } else if (scanQueueHead > 512 && scanQueueHead * 2 > scanQueue.length) {
      scanQueue.splice(0, scanQueueHead);
      scanQueueHead = 0;
    }
    if (activeScan || scanQueueHead < scanQueue.length || deferredRoots.size) scheduleDrain();
  }

  function queueMutationRoot(node) {
    if (!node || isProtectedMutationArea(node) || !shadowScopeAllowed(node)) return;
    if (node.nodeType === Node.ELEMENT_NODE && !node.isConnected) return;
    if (node.nodeType === Node.TEXT_NODE && !node.isConnected) return;

    mutationRoots.add(node);
    if (mutationFlushTimer !== null) return;

    // Bilibili 等无限滚动页面一次会插入大量兄弟节点。先合并一小段时间，
    // 再只扫描最上层新增根，避免 MutationObserver 风暴。
    mutationFlushTimer = window.setTimeout(flushMutationRoots, adapter.mutationDelayMs);
  }

  function flushMutationRoots() {
    mutationFlushTimer = null;
    diagnostics.increment("mutationFlushes");
    const candidates = [...mutationRoots].filter(node =>
      (node.nodeType === Node.ELEMENT_NODE || node.nodeType === Node.TEXT_NODE) &&
      node.isConnected && !isProtectedMutationArea(node) && shadowScopeAllowed(node)
    );
    mutationRoots.clear();

    const elementRoots = new Set(candidates.filter(node => node.nodeType === Node.ELEMENT_NODE));
    for (const node of candidates) {
      // Preserve explicit stale-marker cleanup and non-CJK text changes: an
      // ancestor's CJK-only walker cannot replace those exact-node scans.
      if ((node.nodeType === Node.TEXT_NODE && !RE.cjk.test(node.nodeValue ?? "")) ||
          (node.nodeType === Node.ELEMENT_NODE && node.dataset.cjkcfApplied === "1")) {
        enqueueScan(node);
        continue;
      }
      let ancestor = node.parentElement;
      let covered = false;
      while (ancestor) {
        if (elementRoots.has(ancestor)) {
          covered = true;
          break;
        }
        ancestor = ancestor.parentElement;
      }
      if (!covered) enqueueScan(node);
    }
  }

  function observeRoot(root) {
    if (!settings.observeDynamic || observedRoots.has(root) || !shadowScopeAllowed(root)) return;
    observedRoots.add(root);

    if (!observer) {
      observer = new MutationObserver(records => {
        if (cleaning || !effectiveEnabled() || !settings.observeDynamic) return;
        diagnostics.increment("mutationCallbacks");
        diagnostics.increment("mutationRecords", records.length);

        for (const record of records) {
          if (record.type === "characterData") {
            diagnostics.increment("characterMutations");
            debounceCharacterScan(record.target);
            continue;
          }

          if (record.removedNodes.length && (pendingScanCount() || characterTimers.size || mutationRoots.size)) {
            pruneBacklogRequested = true;
            scheduleDrain();
          }
          diagnostics.increment("addedNodes", record.addedNodes.length);
          // Revisit styled parents to revoke stale styles, and removal-only
          // changes that may make previously skipped direct text eligible.
          const target = record.target;
          if (settings.safeDomMode && target.nodeType === Node.ELEMENT_NODE &&
              SiteAdapters.isSearchHighlight(target.parentElement, target, location.hostname)) {
            queueMutationRoot(target.parentElement);
          }
          if (settings.safeDomMode && target.nodeType === Node.ELEMENT_NODE &&
              !target.dataset.cjkcfManualLanguage &&
              (target.dataset.cjkcfApplied === "1" ||
               (record.removedNodes.length > 0 && Array.from(target.childNodes).some(node =>
                 node.nodeType === Node.TEXT_NODE && RE.cjk.test(node.nodeValue ?? "")
               )))) {
            queueMutationRoot(target);
          }
          for (const node of record.addedNodes) {
            if (isProtectedMutationArea(node)) {
              diagnostics.increment("protectedMutationSkips");
              continue;
            }
            if (
              node.nodeType === Node.ELEMENT_NODE &&
              (node.dataset?.cjkcfWrapper === "1" || node.dataset?.cjkcfGenerated === "1")
            ) continue;
            queueMutationRoot(node);
          }
        }
      });
    }

    observer.observe(root, {
      childList: true,
      characterData: true,
      subtree: true
    });
  }

  function setCssVariables() {
    const style = document.documentElement.style;
    style.setProperty("--cjkcf-ja-sans", settings.jaSans);
    style.setProperty("--cjkcf-ja-serif", settings.jaSerif);
    style.setProperty("--cjkcf-zh-hans-sans", settings.zhHansSans);
    style.setProperty("--cjkcf-zh-hans-serif", settings.zhHansSerif);
    style.setProperty("--cjkcf-zh-hant-sans", settings.zhHantSans);
    style.setProperty("--cjkcf-zh-hant-serif", settings.zhHantSerif);
    style.setProperty("--cjkcf-ko-sans", settings.koSans);
    style.setProperty("--cjkcf-ko-serif", settings.koSerif);
  }

  function makeCleanupBudget() {
    let started = performance.now();
    let count = 0;
    return function checkpoint() {
      count += 1;
      if (count < 256 && performance.now() - started < SCAN_SLICE_MS) return null;
      return new Promise(resolve => window.setTimeout(() => {
        started = performance.now();
        count = 0;
        resolve();
      }, 0));
    };
  }

  async function collectManagedRoots(checkpoint) {
    const roots = [document];
    const seen = new Set(roots);
    for (let i = 0; i < roots.length; i += 1) {
      const root = roots[i];
      if (!root?.querySelectorAll) continue;
      for (const element of root.querySelectorAll("*")) {
        const shadowRoot = element.shadowRoot;
        if (shadowRoot && !seen.has(shadowRoot)) {
          seen.add(shadowRoot);
          roots.push(shadowRoot);
        }
        const pause = checkpoint();
        if (pause) await pause;
      }
    }
    return roots;
  }

  async function cleanup({ removeManual = false } = {}) {
    diagnostics.increment("cleanupRuns");
    cleaning = true;
    document.documentElement.dataset.cjkcfEnabled = "false";
    const checkpoint = makeCleanupBudget();
    try {
      const roots = await collectManagedRoots(checkpoint);
      for (const root of roots) {
        for (const element of root.querySelectorAll('[data-cjkcf-applied="1"]')) {
          if (element.isConnected) {
            clearAppliedElement(element, { removeManual });
            delete element.dataset.cjkcfApplied;
          }
          const pause = checkpoint();
          if (pause) await pause;
        }
      }
      for (const root of roots) {
        for (const wrapper of root.querySelectorAll('[data-cjkcf-wrapper="1"]')) {
          if (wrapper.isConnected) {
            if (!removeManual && wrapper.dataset.cjkcfManualLanguage) clearAppliedElement(wrapper);
            else wrapper.replaceWith(document.createTextNode(wrapper.textContent ?? ""));
          }
          const pause = checkpoint();
          if (pause) await pause;
        }
        if (root instanceof ShadowRoot) {
          for (const style of root.querySelectorAll('style[data-cjkcf-shadow-style="1"]')) style.remove();
        }
      }
      serifCache = new WeakMap();
    } finally {
      cleaning = false;
    }
  }

  function currentHost() {
    return location.hostname.toLowerCase();
  }

  async function loadSettings() {
    const saved = await chrome.storage.sync.get(DEFAULTS);
    settings = { ...DEFAULTS, ...saved };
  }

  async function loadLocalState() {
    const {
      siteRules: rawRules = [],
      siteConfigs = {},
      dictionaryEntries: rawDictionaryEntries = []
    } = await chrome.storage.local.get({
      siteRules: [],
      siteConfigs: {},
      dictionaryEntries: []
    });
    const host = currentHost();
    siteRules = Array.isArray(rawRules)
      ? rawRules.filter(rule => rule?.host === host && VALID_LANGUAGES.has(rule?.language))
      : [];
    dictionaryEntries = Array.isArray(rawDictionaryEntries)
      ? rawDictionaryEntries.filter(entry =>
        VALID_LANGUAGES.has(entry?.language) && (!entry?.host || entry.host === host)
      )
      : [];
    siteConfig = {
      enabled: true,
      defaultLanguage: "auto",
      ...(siteConfigs?.[host] ?? {})
    };
    topSiteEnabled = IS_TOP_FRAME || Boolean(topHost && siteConfigs?.[topHost]?.enabled !== false);
  }

  function reportBadgeState() {
    if (!IS_TOP_FRAME) return;
    try {
      void chrome.runtime.sendMessage({
        type: "CJKCF_UPDATE_BADGE",
        globalEnabled: settings.enabled !== false,
        siteEnabled: siteConfig.enabled !== false
      }).catch?.(() => {});
    } catch {
      // Extension context may be invalidated during reload.
    }
  }

  function effectiveEnabled() {
    return settings.enabled && siteConfig.enabled !== false && topSiteEnabled;
  }

  let reloadTask = null;
  let pendingReload = null;
  function reloadAndRescan(options = {}) {
    diagnostics.increment("reloadRequests");
    if (pendingReload || reloadTask) diagnostics.increment("reloadCoalesced");
    pendingReload = {
      removeManual: Boolean(pendingReload?.removeManual || options.removeManual)
    };
    if (!reloadTask) {
      reloadTask = (async () => {
        while (pendingReload) {
          // Batch nearby changes; read the latest settings for each pass.
          await new Promise(resolve => setTimeout(resolve, 80));
          const next = pendingReload;
          pendingReload = null;
          try {
            diagnostics.increment("reloadPasses");
            await performReload(next);
          } catch (error) {
            diagnostics.noteError(error);
            console.error("[CJK Context Font] Reload failed:", error);
          }
        }
      })().finally(() => {
        reloadTask = null;
        if (pendingReload) reloadAndRescan(pendingReload);
      });
    }
    return reloadTask;
  }

  async function performReload({ removeManual = false } = {}) {
    await Promise.all([loadSettings(), loadLocalState()]);
    classificationRevision += 1;
    textEngine.clearCache();
    setCssVariables();
    // Rebuild observer registrations whenever the eligible root set changes.
    // A fresh full scan follows cleanup when enabled.
    observer?.disconnect();
    observer = null;
    observedRoots = new WeakSet();
    if (mutationFlushTimer !== null) window.clearTimeout(mutationFlushTimer);
    mutationFlushTimer = null;
    mutationRoots.clear();
    if (characterFlushTimer !== null) window.clearTimeout(characterFlushTimer);
    characterFlushTimer = null;
    characterFlushDue = Infinity;
    characterTimers.clear();
    deferredRoots.clear();
    pruneBacklogRequested = false;
    activeScan = null;
    scanQueue.length = 0;
    scanQueueHead = 0;
    queued = new WeakSet();
    await cleanup({ removeManual });
    // A newer request will load the latest settings. Avoid starting a scan
    // with a configuration already known to be superseded.
    if (pendingReload) return;
    document.documentElement.dataset.cjkcfEnabled = effectiveEnabled() ? "true" : "false";
    reportBadgeState();
    if (effectiveEnabled()) {
      enqueueScan(document);
      observeRoot(document);
    }
    updateDeveloperOverlay();
  }

  function usefulTextLength(element) {
    return (element.textContent ?? "").trim().length;
  }

  function isProtectedManualTarget(element) {
    if (!(element instanceof Element)) return true;
    const protectedTags = [...SKIP_TAGS].join(",");
    if (closestAcrossShadowRoots(element, `${protectedTags},[contenteditable]:not([contenteditable="false"])`)) return true;
    if (element.isContentEditable || closestAcrossShadowRoots(element,
        '[data-kt-generated="true"],[data-cjkcf-ignore="true"],[hidden],[aria-hidden="true"]')) return true;
    try {
      return Boolean(settings.ignoreSelectors && closestAcrossShadowRoots(element, settings.ignoreSelectors));
    } catch {
      return false;
    }
  }

  function findContextElement(target) {
    if (isProtectedManualTarget(target)) return null;
    const wrapper = target.closest('[data-cjkcf-wrapper="1"]');
    if (wrapper) return wrapper;

    let current = target;
    let fallback = null;
    for (let depth = 0; current && depth < 7; depth += 1) {
      if (SKIP_TAGS.has(current.tagName)) return null;
      const length = usefulTextLength(current);
      if (length > 0 && length <= 500 && RE.cjk.test(current.textContent ?? "")) {
        if (!fallback) fallback = current;
        const tag = current.tagName;
        if (/^(H1|H2|H3|H4|P|LI|A|SPAN|ARTICLE|YT-FORMATTED-STRING)$/u.test(tag)) return current;
      }
      current = current.parentElement;
    }
    return fallback ?? target;
  }

  function stableClassNames(element) {
    return [...element.classList].filter(name =>
      !name.startsWith("cjkcf-") &&
      name.length <= 48 &&
      !/\d{5,}/u.test(name) &&
      !/^[a-f0-9_-]{12,}$/iu.test(name)
    ).slice(0, 2);
  }

  function selectorPart(element) {
    let part = element.tagName.toLowerCase();
    const classes = stableClassNames(element);
    if (classes.length > 0) {
      part += classes.map(name => `.${CSS.escape(name)}`).join("");
    } else if (element.parentElement) {
      const sameTag = [...element.parentElement.children]
        .filter(child => child.tagName === element.tagName);
      if (sameTag.length > 1) {
        part += `:nth-of-type(${sameTag.indexOf(element) + 1})`;
      }
    }
    return part;
  }

  function generateSelector(element) {
    if (element.getRootNode() instanceof ShadowRoot) return null;

    if (element.id) {
      const idSelector = `#${CSS.escape(element.id)}`;
      try {
        if (document.querySelectorAll(idSelector).length === 1) return idSelector;
      } catch {
        // 继续生成路径。
      }
    }

    const parts = [];
    let current = element;
    for (let depth = 0; current && current !== document.documentElement && depth < 6; depth += 1) {
      parts.unshift(selectorPart(current));
      const selector = parts.join(" > ");
      try {
        const count = document.querySelectorAll(selector).length;
        if (count > 0 && count <= 8) return selector;
      } catch {
        // 继续向上构建。
      }
      current = current.parentElement;
    }
    return parts.join(" > ") || null;
  }

  function showToast(message, durationMs = 2600) {
    const old = document.getElementById("cjkcf-toast-host");
    old?.remove();

    const host = document.createElement("div");
    host.id = "cjkcf-toast-host";
    host.style.cssText = "position:fixed;z-index:2147483647;left:50%;bottom:28px;transform:translateX(-50%);pointer-events:none";
    const shadow = host.attachShadow({ mode: "open" });
    const box = document.createElement("div");
    box.textContent = message;
    box.style.cssText = "max-width:min(560px,calc(100vw - 32px));padding:10px 14px;border-radius:9px;background:rgba(20,20,20,.92);color:white;font:14px/1.5 system-ui,-apple-system,Segoe UI,sans-serif;box-shadow:0 5px 24px rgba(0,0,0,.25)";
    shadow.append(box);
    document.documentElement.append(host);
    window.setTimeout(() => host.remove(), durationMs);
  }

  function applyManualToElement(element, language) {
    applyClassification(element, { language, confidence: 1, reason: "manual" }, isSerif(element), true);
    element.dataset.cjkcfManualLanguage = language;
    enqueueScan(element);
  }

  function wrapCurrentSelection(language) {
    const selection = window.getSelection();
    if (!selection || selection.isCollapsed || selection.rangeCount === 0) return null;

    const range = selection.getRangeAt(0);
    if (
      !range.toString().trim() ||
      range.commonAncestorContainer.getRootNode() !== document ||
      range.startContainer !== range.endContainer ||
      range.startContainer.nodeType !== Node.TEXT_NODE ||
      isProtectedManualTarget(range.startContainer.parentElement)
    ) return null;

    const span = createRun(
      range.toString(),
      { language, confidence: 1, reason: "manual-selection" },
      isSerif(range.commonAncestorContainer.parentElement ?? document.body),
      { manual: true }
    );

    try {
      range.deleteContents();
      range.insertNode(span);
      selection.removeAllRanges();
      return span;
    } catch {
      return null;
    }
  }

  async function applyContextLanguage(language, persist) {
    if (!VALID_LANGUAGES.has(language)) return;
    if (!effectiveEnabled()) {
      showToast("请先在扩展弹窗中启用此页面。");
      return;
    }
    const target = findContextElement(lastContextTarget);
    if (!target) {
      showToast("没有找到可处理的文本元素。");
      return;
    }

    if (!persist) {
      const selectionWrapper = wrapCurrentSelection(language);
      if (selectionWrapper) {
        showToast("已临时设置所选文字；刷新页面后恢复。");
        return;
      }
      applyManualToElement(target, language);
      showToast("已临时设置当前元素；刷新页面后恢复。");
      return;
    }

    const selector = generateSelector(target);
    if (!selector) {
      applyManualToElement(target, language);
      showToast("已临时生效，但 Shadow DOM 内的元素暂时无法保存为站点规则。");
      return;
    }

    applyManualToElement(target, language);
    const response = await chrome.runtime.sendMessage({
      type: "CJKCF_SAVE_SITE_RULE",
      rule: {
        host: currentHost(),
        selector,
        language,
        sample: (target.textContent ?? "").trim()
      }
    });

    showToast(response?.ok
      ? `已记住规则：${selector}`
      : `保存规则失败：${response?.error ?? "未知错误"}`);
  }


  function selectedOrContextText() {
    const selection = window.getSelection();
    const selected = selection && !selection.isCollapsed
      ? Core.normalizeDictionaryTerm(selection.toString())
      : "";
    if (selected && selected.length <= 160) return selected;

    const target = findContextElement(lastContextTarget);
    const value = Core.normalizeDictionaryTerm(target?.textContent ?? "");
    return value && value.length <= 160 ? value : "";
  }

  async function saveDictionaryAtContext(language, scope) {
    if (!VALID_LANGUAGES.has(language)) return;
    const term = selectedOrContextText();
    if (!term) {
      showToast("请选择不超过 160 个字符的文字，或在较短标题上右键。");
      return;
    }

    const response = await chrome.runtime.sendMessage({
      type: "CJKCF_SAVE_DICTIONARY_ENTRY",
      entry: {
        term,
        language,
        matchMode: "exact",
        host: scope === "site" ? currentHost() : ""
      }
    });
    if (response?.ok) {
      const target = findContextElement(lastContextTarget);
      if (target) enqueueScan(target);
    }
    showToast(response?.ok
      ? `已将“${term.slice(0, 42)}”加入${scope === "site" ? "本站" : "全局"}词典。`
      : `保存词典失败：${response?.error ?? "未知错误"}`);
  }

  async function removeMatchingDictionaryAtContext() {
    const term = selectedOrContextText();
    if (!term) {
      showToast("没有找到可匹配的短文本。");
      return;
    }
    const matches = dictionaryEntries.filter(entry => {
      const normalizedTerm = Core.normalizeDictionaryTerm(entry.term);
      return entry.matchMode === "contains"
        ? term.includes(normalizedTerm)
        : term === normalizedTerm;
    });
    if (matches.length === 0) {
      showToast("当前文字没有匹配的个人词典项。");
      return;
    }
    const response = await chrome.runtime.sendMessage({
      type: "CJKCF_REMOVE_DICTIONARY_ENTRIES",
      ids: matches.map(entry => entry.id)
    });
    showToast(response?.ok
      ? `已删除 ${response.removed} 条词典项。`
      : `删除失败：${response?.error ?? "未知错误"}`);
  }

  function clearManualAtContext() {
    const target = findContextElement(lastContextTarget);
    const manual = target?.closest?.("[data-cjkcf-manual-language]") ??
      (target?.dataset?.cjkcfManualLanguage ? target : null);
    if (!manual) {
      showToast("当前元素没有临时标记。");
      return;
    }

    const parent = manual.parentElement;
    if (manual.dataset.cjkcfWrapper === "1") {
      manual.replaceWith(document.createTextNode(manual.textContent ?? ""));
      parent?.normalize();
      if (parent) enqueueScan(parent);
    } else {
      delete manual.dataset.cjkcfManualLanguage;
      clearAppliedElement(manual);
      delete manual.dataset.cjkcfApplied;
      enqueueScan(manual);
    }
    showToast("已清除当前临时标记。");
  }

  async function removeMatchingRulesAtContext() {
    const target = findContextElement(lastContextTarget);
    if (!target) {
      showToast("没有找到可匹配的元素。");
      return;
    }

    const matching = siteRules.filter(rule => {
      try {
        return Boolean(target.closest(rule.selector));
      } catch {
        return false;
      }
    });

    if (matching.length === 0) {
      showToast("当前元素没有匹配的站点规则。");
      return;
    }

    const response = await chrome.runtime.sendMessage({
      type: "CJKCF_REMOVE_SITE_RULES",
      ids: matching.map(rule => rule.id)
    });
    if (response?.ok) {
      // Only drop a manual mark that the deleted rule itself produced; a
      // temporary right-click mark in another language stays the user's choice.
      const affected = new Map();
      const addAffected = (element, languages) => {
        if (!element) return;
        if (!affected.has(element)) affected.set(element, new Set());
        for (const language of languages) {
          if (VALID_LANGUAGES.has(language)) affected.get(element).add(language);
        }
      };
      addAffected(target, matching.map(rule => rule.language));
      for (const rule of matching) {
        try {
          addAffected(target.closest(rule.selector), [rule.language]);
        } catch {
          // 忽略无效选择器。
        }
      }
      for (const [element, languages] of affected) {
        if (languages.has(element.dataset?.cjkcfManualLanguage)) {
          delete element.dataset.cjkcfManualLanguage;
        }
        clearAppliedElement(element);
        delete element.dataset.cjkcfApplied;
        enqueueScan(element);
      }
    }
    showToast(response?.ok
      ? `已删除 ${response.removed} 条站点规则。`
      : `删除失败：${response?.error ?? "未知错误"}`);
  }

  const INSPECT_LANGUAGE_NAMES = Object.freeze({
    ja: "日文",
    "zh-Hans": "简体中文",
    "zh-Hant": "繁体中文",
    ko: "韩文"
  });

  function inspectAtContext() {
    if (isProtectedManualTarget(lastContextTarget)) {
      showToast("受保护区域（代码 / 注音 / 编辑器 / 忽略规则），扩展不会修改此元素。", 4200);
      return;
    }
    const target = findContextElement(lastContextTarget);
    if (!target) {
      showToast("当前位置未找到可识别的 CJK 文本元素。", 3600);
      return;
    }
    let appliedEl = target.closest?.('[data-cjkcf-applied="1"]') ?? (target.dataset?.cjkcfApplied === "1" ? target : null);
    if (!appliedEl && target.querySelectorAll) {
      const descendants = [...target.querySelectorAll('[data-cjkcf-applied="1"]')];
      const uniqueLangs = new Set(descendants.map(el => el.dataset?.cjkcfLanguage).filter(Boolean));
      if (uniqueLangs.size === 1) appliedEl = descendants[0];
    }
    if (appliedEl?.dataset?.cjkcfLanguage) {
      const lang = appliedEl.dataset.cjkcfLanguage;
      const langLabel = INSPECT_LANGUAGE_NAMES[lang] ?? lang;
      const reason = appliedEl.dataset.cjkcfReason || "auto";
      const conf = appliedEl.dataset.cjkcfConfidence ? `${Math.round(Number(appliedEl.dataset.cjkcfConfidence) * 100)}%` : "";
      const styleLabel = appliedEl.classList.contains("cjkcf-serif") ? "衬线" : "无衬线";
      const status = fontStatusFor(lang, appliedEl.classList.contains("cjkcf-serif"));
      const fontLabel = !status
        ? ""
        : status.matched
          ? ` · 字体：${status.matched}`
          : " · ⚠ 配置字体未安装，已回退系统默认";
      showToast(`识别结果：${langLabel}${conf ? `（${conf}）` : ""} · 依据：${reason} · 样式：${styleLabel}${fontLabel}`, 5000);
      return;
    }
    const sample = (target.textContent ?? "").trim().slice(0, 120);
    if (!RE.cjk.test(sample)) {
      showToast("当前元素不含中日韩文字，无需处理。", 3600);
      return;
    }
    if (!effectiveEnabled()) {
      showToast("当前网站已停用 CJK Context Font。", 4200);
      return;
    }
    const snippet = sample.length > 18 ? `${sample.slice(0, 18)}…` : sample;
    if (target.querySelector?.('ruby,rt,rp,[data-kt-generated="true"]')) {
      showToast(`未应用「${snippet}」（含 ruby 注音/片假名脚本节点，稳定模式默认保护跳过）。`, 4800);
      return;
    }
    const onlyChildIsText = target.childNodes.length === 1 && target.firstChild?.nodeType === Node.TEXT_NODE;
    if (settings.safeDomMode && !onlyChildIsText) {
      showToast(`未应用「${snippet}」（含嵌套子元素，稳定模式保守跳过；可右键手动指定）。`, 4800);
      return;
    }
    const dryRun = classifyText(sample, target);
    if (dryRun && hasConflictingStrongLines(extractLogicalLinesText(target), target, dryRun)) {
      showToast(`未应用「${snippet}」（含多语言冲突换行，稳定模式保持原样）。`, 4800);
      return;
    }
    showToast(`未应用「${snippet}」（纯汉字证据不足或低于识别阈值；可通过右键或词典手动指定）。`, 4500);
  }

  async function toggleCurrentSite() {
    const host = currentHost();
    if (!host) return { ok: false };
    const local = await chrome.storage.local.get({ siteConfigs: {} });
    const configs = local.siteConfigs && typeof local.siteConfigs === "object" ? { ...local.siteConfigs } : {};
    const current = configs[host] ?? { enabled: true, defaultLanguage: "auto" };
    const nextEnabled = current.enabled === false;
    configs[host] = { ...current, enabled: nextEnabled };
    await chrome.storage.local.set({ siteConfigs: configs });
    showToast(nextEnabled ? `已在 ${host} 启用 CJK Context Font。` : `已在 ${host} 停用 CJK Context Font。`, 2800);
    return { ok: true, host, enabled: nextEnabled };
  }

  function getDiagnosticSnapshot() {
    return diagnostics.snapshot({
      enabled: effectiveEnabled(),
      safeDomMode: settings.safeDomMode,
      observeDynamic: settings.observeDynamic,
      adapterId: adapter.id,
      queueLength: pendingScanCount(),
      deferredQueueLength: deferredRoots.size,
      pendingCharacterTimers: characterTimers.size,
      pendingMutationRoots: mutationRoots.size,
      managedElements: document.querySelectorAll('[data-cjkcf-applied="1"]').length,
      generatedWrappers: document.querySelectorAll('[data-cjkcf-wrapper="1"]').length,
      dictionaryEntries: dictionaryEntries.length,
      classificationCache: textEngine.stats()
    });
  }

  const developerOverlay = DevOverlay.create({ getSnapshot: getDiagnosticSnapshot });

  // R1's local browser harness can request a diagnostics snapshot without
  // opening the extension popup. The bridge is restricted to an explicit test
  // query on loopback pages and never exposes page text or settings.
  function installLocalTestBridge() {
    if (!IS_TOP_FRAME) return;
    if (!/^(localhost|127\.0\.0\.1)$/u.test(location.hostname)) return;
    if (!new URL(location.href).searchParams.has("cjkcf_test")) return;
    const publish = () => {
      document.documentElement.dataset.cjkcfR1Diagnostics = JSON.stringify(getDiagnosticSnapshot());
    };
    publish();
    window.setInterval(publish, 250);
    window.addEventListener("message", event => {
      if (event.source !== window || event.data?.source !== "cjkcf-r1") return;
      if (event.data.type !== "GET_DIAGNOSTICS") return;
      window.postMessage({
        source: "cjkcf-r1",
        type: "DIAGNOSTICS",
        requestId: event.data.requestId ?? null,
        diagnostics: getDiagnosticSnapshot()
      }, "*");
    });
  }

  installLocalTestBridge();

  function updateDeveloperOverlay() {
    if (!IS_TOP_FRAME) return;
    if (settings.developerOverlay && effectiveEnabled()) developerOverlay.start();
    else developerOverlay.stop();
  }

  document.addEventListener("contextmenu", event => {
    const pathTarget = event.composedPath?.().find(node => node instanceof Element);
    lastContextTarget = pathTarget ?? (
      event.target instanceof Element
        ? event.target
        : event.target?.parentElement ?? null
    );
  }, true);

  chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
    if (message?.type === "CJKCF_IDENTIFY_TOP_HOST") {
      if (!IS_TOP_FRAME) return false;
      sendResponse({ ok: true, host: currentHost() });
      return false;
    }
    if (message?.type === "CJKCF_CONTEXT_COMMAND") {
      Promise.resolve().then(async () => {
        if (message.action === "apply") {
          await applyContextLanguage(message.language, Boolean(message.persist));
        } else if (message.action === "clear-manual") {
          clearManualAtContext();
        } else if (message.action === "remove-matching-rules") {
          await removeMatchingRulesAtContext();
        } else if (message.action === "save-dictionary") {
          await saveDictionaryAtContext(message.language, message.scope);
        } else if (message.action === "remove-matching-dictionary") {
          await removeMatchingDictionaryAtContext();
        } else if (message.action === "inspect") {
          inspectAtContext();
        }
        lastContextTarget = null;
        sendResponse({ ok: true });
      }).catch(error => {
        console.error("[CJK Context Font] 右键命令失败：", error);
        sendResponse({ ok: false, error: error.message });
      });
      return true;
    }

    if (message?.type === "CJKCF_GET_SITE_INFO") {
      const languageCounts = { ja: 0, "zh-Hans": 0, "zh-Hant": 0, ko: 0 };
      for (const element of document.querySelectorAll('[data-cjkcf-applied="1"]')) {
        const lang = element.dataset.cjkcfLanguage;
        if (lang && Object.prototype.hasOwnProperty.call(languageCounts, lang)) {
          languageCounts[lang] += 1;
        }
      }
      sendResponse({
        ok: true,
        host: currentHost(),
        globalEnabled: settings.enabled,
        siteConfig,
        ruleCount: siteRules.length,
        dictionaryCount: dictionaryEntries.length,
        manualCount: document.querySelectorAll("[data-cjkcf-manual-language]").length,
        languageCounts
      });
      return false;
    }

    if (message?.type === "CJKCF_GET_DIAGNOSTICS") {
      sendResponse({ ok: true, diagnostics: getDiagnosticSnapshot() });
      return false;
    }

    if (message?.type === "CJKCF_RESET_DIAGNOSTICS") {
      diagnostics.reset();
      sendResponse({ ok: true });
      return false;
    }

    if (message?.type === "CJKCF_RESCAN") {
      void reloadAndRescan();
      sendResponse({ ok: true });
      return false;
    }

    if (message?.type === "CJKCF_CLEAR_ALL_MANUAL") {
      const manualEls = [...document.querySelectorAll("[data-cjkcf-manual-language]")];
      for (const el of manualEls) {
        const parent = el.parentElement;
        if (el.dataset.cjkcfWrapper === "1") {
          el.replaceWith(document.createTextNode(el.textContent ?? ""));
          parent?.normalize();
        } else {
          delete el.dataset.cjkcfManualLanguage;
          clearAppliedElement(el);
          delete el.dataset.cjkcfApplied;
        }
      }
      if (manualEls.length > 0) void reloadAndRescan({ removeManual: true });
      sendResponse({ ok: true, cleared: manualEls.length });
      return false;
    }

    if (message?.type === "CJKCF_TOGGLE_SITE") {
      toggleCurrentSite()
        .then(result => sendResponse(result))
        .catch(error => sendResponse({ ok: false, error: error.message }));
      return true;
    }

    return false;
  });

  /*
   * Options, the popup and other tabs all rewrite whole `siteConfigs`,
   * `siteRules` and `dictionaryEntries` objects. Only a change that can alter
   * this page's outcome deserves a cleanup + full rescan.
   */
  function localChangeAffectsPage(changes) {
    const host = currentHost();
    const configChange = changes.siteConfigs;
    if (configChange) {
      const before = configChange.oldValue?.[host] ?? null;
      const after = configChange.newValue?.[host] ?? null;
      if (JSON.stringify(before) !== JSON.stringify(after)) return true;
      if (!IS_TOP_FRAME && topHost && topHost !== host &&
          (configChange.oldValue?.[topHost]?.enabled !== false) !==
          (configChange.newValue?.[topHost]?.enabled !== false)) return true;
    }
    const rulesChange = changes.siteRules;
    if (rulesChange) {
      const pickRules = value => JSON.stringify(
        (Array.isArray(value) ? value : []).filter(rule => rule?.host === host)
      );
      if (pickRules(rulesChange.oldValue) !== pickRules(rulesChange.newValue)) return true;
    }
    const dictionaryChange = changes.dictionaryEntries;
    if (dictionaryChange) {
      const pickEntries = value => JSON.stringify(
        (Array.isArray(value) ? value : []).filter(entry => !entry?.host || entry.host === host)
      );
      if (pickEntries(dictionaryChange.oldValue) !== pickEntries(dictionaryChange.newValue)) return true;
    }
    return false;
  }

  chrome.storage.onChanged.addListener((changes, areaName) => {
    if (areaName === "sync") {
      const detectionKeys = new Set([
        "ambiguousHan", "recognitionMode", "minimumTextLength", "maximumTextLength", "ignoreSelectors",
        "processOpenShadowRoots", "observeDynamic", "safeDomMode", "segmentMixedText", "acgTitleHeuristics", "applyLangAttribute"
      ]);
      const needsRescan = Object.keys(changes).some(key => detectionKeys.has(key) || key === "enabled");
      if (needsRescan) void reloadAndRescan();
      else void loadSettings().then(() => {
        setCssVariables();
        updateDeveloperOverlay();
      });
      return;
    }

    if (areaName === "local" &&
        (changes.siteRules || changes.siteConfigs || changes.dictionaryEntries) &&
        localChangeAffectsPage(changes)) {
      void reloadAndRescan();
    }
  });


  async function start() {
    if (!IS_TOP_FRAME && !topHost) {
      // The parent content script may start after this frame. Keep the frame
      // inactive until the extension can establish its real top-level host.
      try {
        const response = await chrome.runtime.sendMessage({ type: "CJKCF_GET_TOP_HOST" });
        if (response?.ok && typeof response.host === "string" && response.host) topHost = response.host;
      } catch { /* retry when the parent or service worker becomes available */ }
      if (!topHost) {
        const delay = topHostRetryDelay;
        topHostRetryDelay = Math.min(topHostRetryDelay * 2, 30000);
        window.setTimeout(() => void start().catch(error => diagnostics.noteError(error)), delay);
        return;
      }
    }
    await Promise.all([loadSettings(), loadLocalState()]);
    setCssVariables();
    document.documentElement.dataset.cjkcfEnabled = effectiveEnabled() ? "true" : "false";
    reportBadgeState();

    updateDeveloperOverlay();
    if (!effectiveEnabled()) return;
    enqueueScan(document);
    observeRoot(document);
  }

  start().catch(error => {
    diagnostics.noteError(error);
    console.error("[CJK Context Font] 启动失败：", error);
  });
})();
