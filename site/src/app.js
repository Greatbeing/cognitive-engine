/* ==========================================================================
   算力回收 · promotional site — interactions (vanilla JS, no dependencies)
   ========================================================================== */
(function () {
  "use strict";
  var DATA = JSON.parse(document.getElementById("site-data").textContent);
  var ASSETS = DATA.assets || [];
  var STATS = DATA.stats || {};
  var M = DATA.measurements || { arms: [], recycle: [] };
  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var $ = function (id) { return document.getElementById(id); };
  var $$ = function (sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); };
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function fmt(n) { return Number(n || 0).toLocaleString("en-US"); }
  function fmtSec(s) { if (s == null) return "—"; return s < 1 ? Math.round(s * 1000) + " ms" : Number(s).toFixed(2) + " s"; }
  function isVerified(a) { return a.lifecycle === "verified" || a.lifecycle === "tested" || a.lifecycle === "validated" || a.lifecycle === "stable"; }
  var toastTimer = null;
  function toast(msg) {
    var t = $("toast"); t.textContent = msg; t.classList.add("show");
    clearTimeout(toastTimer); toastTimer = setTimeout(function () { t.classList.remove("show"); }, 2400);
  }
  function copyText(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { toast("已复制 · " + text); },
        function () { fallbackCopy(text); });
    } else { fallbackCopy(text); }
  }
  function fallbackCopy(text) {
    try {
      var ta = document.createElement("textarea"); ta.value = text; ta.style.position = "fixed"; ta.style.opacity = "0";
      document.body.appendChild(ta); ta.select(); document.execCommand("copy"); document.body.removeChild(ta);
      toast("已复制 · " + text);
    } catch (e) { toast("复制失败，请手动选择文本"); }
  }
  /* ---------------------------------------------------------------- copy buttons */
  document.addEventListener("click", function (e) {
    var el = e.target.closest ? e.target.closest("[data-copy]") : null;
    if (el) { copyText(el.getAttribute("data-copy")); }
  });

  /* ---------------------------------------------------------------- nav + scroll progress */
  var nav = $("nav"), progress = $("scrollProgress");
  var spyLinks = $$(".nav-links a");
  var spySections = ["problem", "insight", "archive", "pipeline", "laws", "dev"].map(function (id) { return document.getElementById(id); }).filter(Boolean);
  function onScroll() {
    var y = window.scrollY || window.pageYOffset;
    nav.classList.toggle("scrolled", y > 28);
    var max = document.documentElement.scrollHeight - window.innerHeight;
    progress.style.width = (max > 0 ? Math.min(100, (y / max) * 100) : 0) + "%";
    var cur = "";
    for (var i = 0; i < spySections.length; i++) {
      var s = spySections[i];
      if (s.getBoundingClientRect().top <= window.innerHeight * 0.42) cur = s.id;
    }
    spyLinks.forEach(function (a) { a.classList.toggle("on", a.getAttribute("data-spy") === cur); });
  }
  window.addEventListener("scroll", onScroll, { passive: true });
  window.addEventListener("resize", onScroll);
  onScroll();

  /* ---------------------------------------------------------------- reveal */
  if ("IntersectionObserver" in window && !reduce) {
    var revealObs = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting) { en.target.classList.add("in"); revealObs.unobserve(en.target); }
      });
    }, { threshold: 0.1, rootMargin: "0px 0px -6% 0px" });
    $$(".reveal").forEach(function (el) { revealObs.observe(el); });
    // Scroll-sweep fallback: guarantees content is revealed even when the page is moved by
    // anchors, programmatic scrollIntoView or scripted clicks without an IO tick.
    var sweepReveals = function () {
      $$(".reveal:not(.in)").forEach(function (el) {
        var r = el.getBoundingClientRect();
        if (r.top < window.innerHeight * 0.94 && r.bottom > 0) {
          el.classList.add("in"); if (revealObs) revealObs.unobserve(el);
        }
      });
    };
    window.addEventListener("scroll", sweepReveals, { passive: true });
    window.addEventListener("resize", sweepReveals);
    setTimeout(sweepReveals, 120);
    // Some embedded/automation webviews move the scroll offset without firing a window
    // scroll event; a light periodic sweep keeps reveals reliable there too.
    setInterval(sweepReveals, 320);
    ["click", "pointerdown", "keydown", "touchstart", "focusin"].forEach(function (ev) {
      document.addEventListener(ev, function () { setTimeout(sweepReveals, 0); setTimeout(sweepReveals, 80); }, true);
    });
  } else {
    $$(".reveal").forEach(function (el) { el.classList.add("in"); });
  }

  /* ---------------------------------------------------------------- counters */
  function formatCount(el, v) { el.textContent = fmt(Math.round(v)); }
  function runCounter(el) {
    if (el.dataset.countDone) return; el.dataset.countDone = "1";
    var target = parseInt(el.getAttribute("data-count"), 10) || 0;
    if (reduce || target === 0) { formatCount(el, target); return; }
    var t0 = null, dur = 1700;
    function tick(ts) {
      if (!t0) t0 = ts;
      var p = Math.min(1, (ts - t0) / dur), e = 1 - Math.pow(1 - p, 3);
      formatCount(el, target * e);
      if (p < 1) requestAnimationFrame(tick); else formatCount(el, target);
    }
    requestAnimationFrame(tick);
  }
  var counters = $$("[data-count]");
  if ("IntersectionObserver" in window) {
    var cObs = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) { if (en.isIntersecting) { runCounter(en.target); cObs.unobserve(en.target); } });
    }, { threshold: 0.35 });
    counters.forEach(function (el) { cObs.observe(el); });
  } else { counters.forEach(runCounter); }

  /* ---------------------------------------------------------------- hero instrument */
  (function astro() {
    var ticks = $("ticks");
    if (ticks) {
      var out = "";
      for (var i = 0; i < 180; i++) {
        var a = (i * 2) * Math.PI / 180, long = i % 15 === 0, mid = i % 5 === 0;
        var r1 = 264, r2 = long ? 248 : (mid ? 252 : 256);
        var x1 = 300 + r1 * Math.cos(a), y1 = 300 + r1 * Math.sin(a), x2 = 300 + r2 * Math.cos(a), y2 = 300 + r2 * Math.sin(a);
        out += '<line x1="' + x1.toFixed(1) + '" y1="' + y1.toFixed(1) + '" x2="' + x2.toFixed(1) + '" y2="' + y2.toFixed(1) + '"' + (long ? ' class="long"' : (mid ? ' class="mid"' : "")) + "/>";
      }
      ticks.innerHTML = out;
    }
    var ring = $("progressRing");
    if (ring) {
      var r = 236, c = 2 * Math.PI * r, pct = STATS.total ? STATS.verified / STATS.total : 0;
      ring.style.strokeDasharray = c.toFixed(2) + " " + c.toFixed(2);
      ring.style.strokeDashoffset = c.toFixed(2);
      ring.style.transition = "stroke-dashoffset 2.2s cubic-bezier(.2,.8,.2,1) .5s";
      setTimeout(function () { ring.style.strokeDashoffset = (c * (1 - pct)).toFixed(2); }, 250);
    }
    var rec = $("reclaimer"), art = $(".hero-art");
    if (rec && art && !reduce) {
      art.addEventListener("mousemove", function (e) {
        var b = art.getBoundingClientRect();
        var x = (e.clientX - b.left) / b.width - 0.5, y = (e.clientY - b.top) / b.height - 0.5;
        rec.style.transform = "rotateX(" + (-y * 4).toFixed(2) + "deg) rotateY(" + (x * 5).toFixed(2) + "deg)";
      });
      art.addEventListener("mouseleave", function () { rec.style.transform = ""; });
      rec.style.transition = "transform .5s ease-out";
      rec.style.transformStyle = "preserve-3d";
    }
  })();

  /* ---------------------------------------------------------------- ember canvas */
  (function embers() {
    var canvas = $("embers"), hero = document.getElementById("hero");
    if (!canvas || !hero || reduce) return;
    var ctx = canvas.getContext("2d");
    var W = 0, H = 0, DPR = 1, parts = [], running = true, raf = 0, lastT = 0;
    function resize() {
      var b = hero.getBoundingClientRect();
      W = Math.max(1, b.width); H = Math.max(1, b.height);
      DPR = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.round(W * DPR); canvas.height = Math.round(H * DPR);
      canvas.style.width = W + "px"; canvas.style.height = H + "px";
      ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
      seed();
    }
    function seed() {
      var n = Math.min(150, Math.max(55, Math.round(W * H / 11500)));
      parts = [];
      for (var i = 0; i < n; i++) parts.push(makePart(true));
    }
    function makePart(initial) {
      return {
        x: initial ? Math.random() * W : -10 + Math.random() * W * 0.15,
        y: initial ? Math.random() * H : H * (0.35 + Math.random() * 0.65),
        vx: 0.10 + Math.random() * 0.42, vy: -(0.06 + Math.random() * 0.30),
        r: 0.5 + Math.random() * 1.65, ph: Math.random() * Math.PI * 2,
        a: 0.16 + Math.random() * 0.42
      };
    }
    function draw(t) {
      if (!running) return;
      raf = requestAnimationFrame(draw);
      if (t - lastT < 30) return; lastT = t;
      ctx.clearRect(0, 0, W, H);
      var split = W * 0.62, span = W * 0.20;
      for (var i = 0; i < parts.length; i++) {
        var p = parts[i];
        p.x += p.vx + Math.sin(t * 0.0005 + p.ph) * 0.09;
        p.y += p.vy + Math.cos(t * 0.0004 + p.ph) * 0.04;
        if (p.x > W + 12 || p.y < -12) { parts[i] = makePart(false); continue; }
        var tr = Math.max(0, Math.min(1, (p.x - (split - span)) / (span * 2)));
        var cr = Math.round(233 + (140 - 233) * tr), cg = Math.round(160 + (239 - 160) * tr), cb = Math.round(107 + (192 - 107) * tr);
        var alpha = p.a * (0.62 + 0.38 * Math.sin(t * 0.0011 + p.ph));
        ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
        ctx.fillStyle = "rgba(" + cr + "," + cg + "," + cb + "," + alpha.toFixed(3) + ")";
        ctx.fill();
      }
    }
    function start() { if (running) return; running = true; raf = requestAnimationFrame(draw); }
    function stop() { running = false; cancelAnimationFrame(raf); }
    resize();
    var rz; window.addEventListener("resize", function () { clearTimeout(rz); rz = setTimeout(resize, 180); });
    if ("IntersectionObserver" in window) {
      new IntersectionObserver(function (es) { es.forEach(function (e) { if (e.isIntersecting) start(); else stop(); }); }, { threshold: 0.02 }).observe(hero);
    }
    raf = requestAnimationFrame(draw);
  })();

  /* ---------------------------------------------------------------- experiment */
  (function experiment() {
    var box = $("experiment"); if (!box) return;
    var arms = M.arms || [];
    var frontier = arms.filter(function (a) { return /gpt|claude|astra|sol/i.test(a.model); })[0] || arms[0] || { model: "frontier", conditions: [] };
    var fcond = function (c) { return (frontier.conditions || []).filter(function (x) { return x.condition === c; })[0] || null; };
    var A1 = fcond("A1") || { n: 4, first_shot: 0, within: 0, mean_tokens: 15833, mean_seconds_on_success: null };
    var A2 = fcond("A2") || { n: 4, first_shot: 1, within: 1, mean_tokens: 4032, mean_seconds_on_success: 50.3 };
    var REC = (M.recycle || []).filter(function (r) { return r.status === "pass"; });
    var recN = REC.length || 4;
    var recMin = REC.length ? Math.min.apply(null, REC.map(function (r) { return r.duration_s; })) : 0.095;
    var recMax = REC.length ? Math.max.apply(null, REC.map(function (r) { return r.duration_s; })) : 0.162;
    var CODE_A1 = [
      '<span class="c-com"># 任务：从零重写 analysis_score.py —— 只看到接口与文档</span>',
      '<span class="c-dim">"""分析分（A4）：评推导质量，不评格式。确定性规则，不调 LLM。"""</span>',
      '',
      '<span class="c-key">def</span> analysis_score(meta, body):',
      '    <span class="c-com"># 签名给了，返回值给了…</span>',
      '    <span class="c-com"># 但「长链怎么拆环」「多少环有依据才达标」没给。</span>',
      '',
      '<span class="c-warn">→ 4 次重建，全部卡在这些“文档里没有的规则”上。</span>'
    ].join("\n");
    var CODE_A2 = [
      '<span class="c-com"># 同一接口，外加原测试全文（tests/test_analysis_score.py）</span>',
      '<span class="c-key">def</span> test_short_chain_deducts(self):',
      '    self.assertEqual(s, 86)',
      '',
      '<span class="c-key">def</span> test_long_chain_with_unmarked_tail_ok(self):',
      '    <span class="c-dim">"""9 环里 7 环有依据（收尾环节无引用）：达标，不扣分。"""</span>',
      '    self.assertEqual(a.analysis_score(m, BODY), (100, []))',
      '',
      '<span class="c-warn">→ 规则被写成了可执行断言：这一次，4 / 4 首轮通过。</span>'
    ].join("\n");
    var CODE_C = [
      '<span class="c-com"># 不重写。直接运行资产自带的预言机（oracle）</span>',
      '<span class="c-key">$</span> python tests/test_analysis_score.py',
      '',
      'Ran 5 tests in 0.116s',
      '<span class="c-key">OK</span>',
      '',
      '<span class="c-warn">→ 0 token · ' + recMin.toFixed(2) + '–' + recMax.toFixed(2) + ' 秒 · 今天通过 = 可继承</span>'
    ].join("\n");
    var MODES = {
      a1: {
        cond: "CONDITION A1", model: esc(frontier.model), tone: "fail",
        big: Math.round((A1.first_shot || 0) * A1.n), of: "/ " + A1.n,
        kicker: "只给签名与文档，让前沿模型从零重建",
        verdict: "首轮通过 · 文档没能说清规则",
        trials: Array.from({ length: A1.n }, function (_, i) { return { pass: false, label: "T" + (i + 1) }; }),
        first: "0 / " + A1.n, tokens: fmt(A1.mean_tokens) + " token", secs: "—", code: CODE_A1,
        note: "失败点不是语法，是历史上踩坑才定下的规则——它们不在 docstring 里。"
      },
      a2: {
        cond: "CONDITION A2", model: esc(frontier.model), tone: "pass",
        big: Math.round((A2.first_shot || 0) * A2.n), of: "/ " + A2.n,
        kicker: "同一模型，额外拿到原测试全文",
        verdict: "首轮通过 · 测试把规则说清楚了",
        trials: Array.from({ length: A2.n }, function (_, i) { return { pass: true, label: "T" + (i + 1) }; }),
        first: Math.round((A2.first_shot || 0) * A2.n) + " / " + A2.n,
        tokens: fmt(A2.mean_tokens) + " token",
        secs: A2.mean_seconds_on_success != null ? A2.mean_seconds_on_success + " 秒" : "—", code: CODE_A2,
        note: "所以真正不可再生的是测试：它携带了代码里的经验，也定义了“什么叫对”。"
      },
      c: {
        cond: "CONDITION C", model: "ORIGINAL ASSET · 原资产", tone: "pass",
        big: recN, of: "/ " + recN,
        kicker: "不动代码，也不调模型——直接回收原资产",
        verdict: "原测试全绿 · 今天仍然可继承",
        trials: Array.from({ length: recN }, function (_, i) { return { pass: true, label: "T" + (i + 1) }; }),
        first: recN + " / " + recN, tokens: "0 token", secs: recMin.toFixed(2) + "–" + recMax.toFixed(2) + " 秒", code: CODE_C,
        note: "回收只要一次验证。测试才是可以放心继承的部分。"
      }
    };
    function setMode(key, animate) {
      var m = MODES[key]; if (!m) return;
      $$(".exp-mode", box).forEach(function (b) { var on = b.getAttribute("data-exp") === key; b.classList.toggle("is-on", on); b.setAttribute("aria-selected", on ? "true" : "false"); });
      box.setAttribute("data-tone", m.tone);
      $("expCondTag").textContent = m.cond;
      $("expModelTag").textContent = m.model;
      $("expCode").innerHTML = m.code;
      $("expNote").textContent = m.note;
      $("expResultKicker").textContent = m.kicker;
      $("expBig").textContent = m.big;
      $("expOf").textContent = m.of;
      $("expVerdict").textContent = m.verdict;
      $("expTrials").innerHTML = m.trials.map(function (t, i) {
        return '<span class="exp-trial ' + (t.pass ? "pass" : "fail") + '" style="transition-delay:' + (animate ? i * 70 : 0) + 'ms">' + (t.pass ? "✓ PASS" : "✗ FAIL") + "</span>";
      }).join("");
      $("expFirst").textContent = m.first;
      $("expTokens").textContent = m.tokens;
      $("expSecs").textContent = m.secs;
    }
    $$(".exp-mode", box).forEach(function (b) { b.addEventListener("click", function () { setMode(b.getAttribute("data-exp"), true); }); });
    setMode("c", false);
  })();

  /* ---------------------------------------------------------------- archive */
  var arch = { q: "", filter: "all", repo: "all", expanded: false };
  var indexOfAsset = {};
  ASSETS.forEach(function (a, i) { indexOfAsset[a.id] = i; });
  function assetNo(a) { var i = indexOfAsset[a.id] || 0; return "A·" + String(i + 1).padStart(2, "0"); }
  function filteredAssets() {
    var q = arch.q.trim().toLowerCase().split(/\s+/).filter(Boolean);
    return ASSETS.filter(function (a) {
      if (arch.filter === "verified" && !isVerified(a)) return false;
      if (arch.filter === "retired" && isVerified(a)) return false;
      if (arch.repo !== "all" && a.repo !== arch.repo) return false;
      if (!q.length) return true;
      var hay = [a.title, a.module, a.summary, a.repo, (a.public || []).join(" "), a.test_rel,
        (a.invariants || []).map(function (i) { return i.test + " " + i.doc + " " + i.pins.join(" "); }).join(" ")].join(" ").toLowerCase();
      return q.every(function (t) { return hay.indexOf(t) >= 0; });
    });
  }
  function renderArchFilters() {
    var ver = ASSETS.filter(isVerified).length, ret = ASSETS.length - ver;
    var defs = [["all", "全部", ASSETS.length], ["verified", "已验证", ver], ["retired", "已退役", ret]];
    var f = $("archFilters"); if (!f) return;
    f.innerHTML = defs.map(function (d) {
      return '<button type="button" class="arch-filter' + (arch.filter === d[0] ? " is-on" : "") + '" role="tab" aria-selected="' + (arch.filter === d[0]) + '" data-filter="' + d[0] + '">' + d[1] + "<b>" + d[2] + "</b></button>";
    }).join("");
    var repos = [];
    ASSETS.forEach(function (a) { if (repos.indexOf(a.repo) < 0) repos.push(a.repo); });
    repos.sort();
    var r = $("archRepos"); if (!r) return;
    r.innerHTML = '<button type="button" class="arch-repo' + (arch.repo === "all" ? " is-on" : "") + '" data-repo="all">全部仓库</button>' + repos.map(function (x) {
      return '<button type="button" class="arch-repo' + (arch.repo === x ? " is-on" : "") + '" data-repo="' + esc(x) + '">' + esc(x) + "</button>";
    }).join("");
  }
  function renderArchive() {
    var grid = $("assetGrid"); if (!grid) return;
    var list = filteredAssets();
    var LIMIT = 9;
    var qActive = arch.q.trim().length > 0 || arch.filter !== "all" || arch.repo !== "all";
    var showAll = arch.expanded || qActive;
    var shown = showAll ? list : list.slice(0, LIMIT);
    $("archCount").textContent = (qActive ? "匹配 " + list.length + " / " : "共 ") + ASSETS.length + " 件藏品 · " + ASSETS.filter(isVerified).length + " 已验证 · " + (ASSETS.length - ASSETS.filter(isVerified).length) + " 已退役";
    $("archEmpty").hidden = list.length !== 0;
    grid.innerHTML = shown.map(function (a, i) {
      var ok = isVerified(a);
      return '<button type="button" class="asset-card' + (ok ? "" : " retired") + '" data-id="' + esc(a.id) + '" style="animation-delay:' + Math.min(i * 35, 350) + 'ms" aria-label="打开档案：' + esc(a.title) + '">' +
        '<span class="ac-top"><span class="ac-no">' + assetNo(a) + "</span>" +
        '<span class="ac-status' + (ok ? "" : " retired") + '"><i></i>' + (ok ? "已验证" : "已退役") + "</span></span>" +
        '<span class="ac-repo">' + esc(a.repo) + "</span>" +
        '<span class="ac-title">' + esc(a.module) + "</span>" +
        '<span class="ac-sum">' + esc(a.summary || "") + "</span>" +
        '<span class="ac-foot"><span><b>' + fmt(a.loc) + "</b> 行</span><span><b>" + a.tests + "</b> 测试</span><span><b>" + (a.inv_count || 0) + "</b> 组不变量</span><span>" + esc(a.license) + "</span></span></button>";
    }).join("");
    var more = $("archMore");
    if (more) {
      more.hidden = showAll || list.length <= LIMIT;
      if (!more.hidden) $("archMoreN").textContent = "（还有 " + (list.length - LIMIT) + " 件）";
    }
  }
  (function archiveInit() {
    if (!$("assetGrid")) return;
    renderArchFilters(); renderArchive();
    var q = $("archQ");
    q.addEventListener("input", function () { arch.q = q.value; arch.expanded = false; renderArchive(); });
    document.addEventListener("click", function (e) {
      var f = e.target.closest ? e.target.closest("[data-filter]") : null;
      if (f) { arch.filter = f.getAttribute("data-filter"); arch.expanded = false; renderArchFilters(); renderArchive(); return; }
      var r = e.target.closest ? e.target.closest("[data-repo]") : null;
      if (r) { arch.repo = r.getAttribute("data-repo"); arch.expanded = false; renderArchFilters(); renderArchive(); return; }
      var more = e.target.closest ? e.target.closest("#archMore") : null;
      if (more) { arch.expanded = true; renderArchive(); return; }
      var card = e.target.closest ? e.target.closest(".asset-card") : null;
      var g = $("assetGrid");
      if (card && g && g.contains(card)) { openModal(card.getAttribute("data-id")); }
    });
  })();

  /* ---------------------------------------------------------------- modal */
  var modal = $("modal"), lastFocus = null;
  function renderModal(a) {
    var ok = isVerified(a);
    var inv = a.invariants || [];
    var why = (a.tests || 0) + " 个测试钉住了 " + (a.inv_count || 0) + " 组不变量：" +
      (inv.length ? "接口文档说不清、只有历史踩坑才知道的规则，在这里被写成了可执行的断言。" : "它们构成了这台机器的外部预言机：今天仍然通过，说明行为仍被钉住。");
    var h = "";
    h += '<div class="mo-top"><div class="mo-serial">档案 No. <b>' + assetNo(a) + "</b> · " + esc(a.lifecycle) + ' · 来自 <b>' + esc(a.repo) + "</b></div>" +
      '<div class="mo-chips"><span class="mo-chip ' + (ok ? "ok" : "bad") + '">' + (ok ? "已验证 · 可继承" : "已退役 · 不可继承") + '</span><span class="mo-chip">' + esc(a.license) + " license</span></div></div>";
    h += '<h3 class="mo-title" id="modalTitle">' + esc(a.module) + "</h3>";
    h += '<div class="mo-repo">' + esc(a.repo) + " @ " + esc(a.commit || "—") + " · 最近验证 " + esc(String(a.ran_at || "").slice(0, 16).replace("T", " ")) + "</div>";
    h += '<div class="mo-id"><code>' + esc(a.id) + '</code><button type="button" class="mo-copy" data-copy="' + esc(a.id) + '">复制 IAS ID</button></div>';
    h += '<p class="mo-summary">' + esc(a.summary || "") + "</p>";
    h += '<div class="mo-metrics">' +
      '<div class="mo-metric"><div class="mm-k">代码量</div><div class="mm-v">' + fmt(a.loc) + "<small>行</small></div></div>" +
      '<div class="mo-metric"><div class="mm-k">测试 · 预言机</div><div class="mm-v">' + a.tests + "<small>个</small></div></div>" +
      '<div class="mo-metric"><div class="mm-k">验证耗时</div><div class="mm-v">' + fmtSec(a.duration) + "</div></div>" +
      '<div class="mo-metric"><div class="mm-k">资产包文件</div><div class="mm-v">' + a.n_files + "<small>个</small></div></div></div>";
    if (!ok && a.negative) h += '<div class="mo-sec"><div class="mo-neg"><b>负面结果也是资产：</b>这件资产今天未通过自身测试（' + esc(a.negative) + "），因此降级为 retired。记录保留在注册表中，不会静默删除。</div></div>";
    h += '<div class="mo-sec"><div class="mo-h">为什么它值得继承</div><div class="mo-why"><span aria-hidden="true">◆</span><span><b>' + esc(why) + "</b></span></div></div>";
    if (inv.length) {
      h += '<div class="mo-sec"><div class="mo-h">测试钉住的不变量 <span>' + inv.length + " 组</span></div><ul class=\"mo-inv\">";
      inv.forEach(function (iv) {
        h += '<li><div class="mi-t"><span>' + esc(iv.test) + "</span></div>" + (iv.doc ? '<p class="mi-doc">' + esc(iv.doc) + "</p>" : "") +
          '<div class="mo-pins">' + esc((iv.pins || []).join("\n")) + "</div></li>";
      });
      h += "</ul></div>";
    }
    h += '<div class="mo-sec"><div class="mo-h">验证配方</div><div class="mo-recipe"><span><b>$ python</b> ' + esc(a.test_rel || "") + '</span><span>沙箱复验 · 0 token · cwd: bundle</span></div>';
    if (a.healed && a.healed.length) h += '<p class="mo-healed" style="margin:10px 0 0">沙箱自愈：运行测试时自动从原仓库补全了 ' + a.healed.length + " 个依赖 / fixture：" + a.healed.map(function (x) { return "<code>" + esc(x) + "</code>"; }).join("") + "</p>";
    h += "</div>";
    h += '<div class="mo-sec"><div class="mo-h">溯源 · 许可证</div><dl class="mo-kv">' +
      "<div><dt>仓库</dt><dd>" + esc(a.repo) + "</dd></div><div><dt>提交</dt><dd>" + esc(a.commit || "—") + "</dd></div>" +
      "<div><dt>模块路径</dt><dd>" + esc(a.path || a.module) + "</dd></div><div><dt>测试</dt><dd>" + esc(a.test_rel || "—") + "</dd></div>" +
      "<div><dt>许可证</dt><dd>" + esc(a.license) + (a.license_ok === false ? " · 仅指针" : " · 允许再分发") + "</dd></div><div><dt>公开入口</dt><dd>" + esc((a.public || []).join(" · ") || "—") + "</dd></div></dl></div>";
    $("modalBody").innerHTML = h;
  }
  function openModal(id) {
    var a = ASSETS.filter(function (x) { return x.id === id; })[0]; if (!a) return;
    lastFocus = document.activeElement;
    renderModal(a);
    modal.classList.add("open"); modal.setAttribute("aria-hidden", "false");
    document.body.style.overflow = "hidden";
    var x = modal.querySelector(".modal-x"); if (x) x.focus();
  }
  function closeModal() {
    if (!modal.classList.contains("open")) return;
    modal.classList.remove("open"); modal.setAttribute("aria-hidden", "true");
    document.body.style.overflow = "";
    if (lastFocus && lastFocus.focus) lastFocus.focus();
  }
  if (modal) {
    modal.addEventListener("click", function (e) { if (e.target.closest && e.target.closest("[data-close]")) closeModal(); });
  }
  document.addEventListener("keydown", function (e) {
    var typing = /^(INPUT|TEXTAREA|SELECT)$/.test((document.activeElement || {}).tagName || "");
    if (e.key === "Escape") { if (modal && modal.classList.contains("open")) { closeModal(); return; } if (typing && document.activeElement === $("archQ")) { $("archQ").blur(); } }
    if (e.key === "/" && !typing && !(modal && modal.classList.contains("open"))) { var q = $("archQ"); if (q) { e.preventDefault(); q.focus(); q.scrollIntoView({ block: "center" }); } }
  });

  /* ---------------------------------------------------------------- pipeline */
  (function pipeline() {
    var navEl = $("pipeNav"); if (!navEl) return;
    var anim = DATA.assets.filter(function (a) { return /analysis_score\.py$/.test(a.title); })[0] || DATA.assets[0] || {};
    var retired = ASSETS.filter(function (a) { return a.lifecycle !== "verified"; });
    var maxHealed = ASSETS.slice().sort(function (a, b) { return (b.healed || []).length - (a.healed || []).length; })[0] || {};
    var healedN = (maxHealed.healed || []).length;
    var healedNames = (maxHealed.healed || []).slice(0, 8).map(function (x) { return '<span class="g">' + esc(x) + "</span>"; }).join("  ");
    var invSample = (anim.invariants && anim.invariants[0]) ? esc((anim.invariants[0].pins || [""])[0]) : "self.assertEqual(…, …)";
    var scoreAssets = ASSETS.filter(function (a) { return isVerified(a) && ((a.title + " " + a.summary + " " + (a.public || []).join(" ")).toLowerCase().indexOf("score") >= 0); }).slice(0, 3);
    var retiredHtml = retired.map(function (a) { return '<span class="r">' + esc(a.title) + "  ← " + esc(a.negative || a.lifecycle) + "</span>"; }).join("\n");
    var STAGES = [
      {
        name: "扫描", en: "SCAN", title: "01 · 扫描 — 找出还在呼吸的旧模块", badge: "AST · NO MODEL · NO TOKEN",
        desc: "静态 AST 分析一个历史仓库：找出<b>自带测试</b>、只依赖标准库与本地代码、有公开接口的模块，输出 IAS v0.1 候选记录（lifecycle=candidate）。不执行任何代码。",
        body: '<pre class="stage-pre"><span class="o">$</span> cr extract ../geointel --adapter code --owner greatbeing\n<span class="g">extracted 28 code candidate(s) -> runs/candidates.json</span>\n\ngh.greatbeing.geointel.trigger_lint    tests=20  license=MIT\ngh.greatbeing.geointel.memo            tests=20  license=MIT\ngh.greatbeing.geointel.feeds           tests= 8  license=MIT\ngh.greatbeing.geointel.analysis_score  tests= 5  license=MIT\n…\n<span class="d">next: cr code-build ../geointel --out runs/code-assets</span></pre>',
        foot: "输入：一个历史 Python 仓库；输出：schema-valid 的候选资产列表", cmd: "cr extract <仓库目录> --adapter code --owner you"
      },
      {
        name: "抽取", en: "EXTRACT", title: "02 · 抽取 — 连同缺失的环境一起打包", badge: "SELF-HEALING BUNDLE",
        desc: "把模块、传递依赖、测试与缺失的 fixture 打成<b>自包含资产包</b>。沙箱里缺什么，就从原仓库自愈补全什么，完整记录在 healed 字段里。",
        body: '<pre class="stage-pre"><span class="g">' + esc(maxHealed.title || "geointel/urlnorm.py") + '</span>  ← module\n' + (maxHealed.healed || []).map(function (x) { return "  + " + esc(x); }).slice(0, 10).join("\n") + '\n  … <span class="o">' + healedN + " 个依赖 / fixture 由沙箱自愈补全</span>\n\n" + '<span class="d"># 这些环境配方本身就是资产的一部分</span></pre>',
        chips: ['<span class="stage-chip jade">healed × ' + healedN + "</span>", '<span class="stage-chip">module</span>', '<span class="stage-chip">test</span>', '<span class="stage-chip">fixture</span>', '<span class="stage-chip">dependency</span>'],
        foot: "缺依赖、缺 fixture 不是内容失败：先自愈，自愈不了才如实退役", cmd: "cr code-build <仓库目录> --out runs/code-assets --owner you"
      },
      {
        name: "验证", en: "VERIFY", title: "03 · 验证 — 今天通过，才算数", badge: "ORACLE · UNIT-TESTS · 0 TOKEN",
        desc: "在干净沙箱里运行原测试。<b>这是唯一的准入证据</b>：0 token、0.1 秒级。超时、缺依赖、失败都被如实分类，不会被悄悄记成成功。",
        body: '<pre class="stage-pre"><span class="o">$</span> cd bundles/gh.greatbeing.geointel.analysis_score && python tests/test_analysis_score.py\n\n<span class="g">Ran 5 tests in 0.156s</span>\n<span class="g">OK</span>\n\n<span class="o">✓</span> status: pass   tokens: 0   duration: 0.156s\n<span class="d"># 31 / 33 通过；2 件失败 → retired，作为负面结果保留</span></pre>',
        tiles: [["31", " 件", "今天验证通过"], ["371", " 个", "测试被钉住"], ["0", " token", "全量验证消耗"], ["0.9", " 秒", "平均每件验证耗时"]],
        foot: "验证失败即退役；失败原因与输出留在注册表里", cmd: "cr code-build <仓库目录> --out runs/code-assets"
      },
      {
        name: "入册", en: "MINT", title: "04 · 入册 — 给资产一个可复验的身份", badge: "IAS v0.1 · ORACLE-BACKED",
        desc: "生成 IAS v0.1 记录：<b>接口 + 测试钉住的不变量 + 验证证据 + 实现哈希 + 许可证 + 成本账本</b>。ID 形如 gh.&lt;owner&gt;.&lt;repo&gt;.&lt;module&gt;；复验前校验实现 sha256，不匹配即拒绝执行。",
        body: '<pre class="stage-pre">{ "id": "<span class="g">' + esc(anim.id || "gh.owner.repo.module") + '</span>", "kind": "code", "lifecycle": "<span class="g">tested</span>",\n  "implementation": { "ref": "analysis_score.py", "sha256": "…", "entrypoints": [ … ] },\n  "oracle": { "test": "tests/test_analysis_score.py", "n_tests": ' + (anim.tests || "5") + ',\n    "invariants": [ { "test": "test_short_chain_deducts",\n      "pins": [ "<span class="o">' + invSample + '</span>" ] } ] },\n  "validation": { "method": "unit-tests", "last_run": "…" },\n  "provenance": { "repo": "' + esc(anim.repo || "") + '", "license": "' + esc(anim.license || "MIT") + '", "commit": "' + esc(anim.commit || "") + '" } }</pre>',
        foot: "实现哈希不符即拒绝复验；无许可证的代码不进可分发资产库", cmd: "cr code-build <仓库目录> --out runs/code-assets --owner you"
      },
      {
        name: "继承", en: "INHERIT", title: "05 · 继承 — 让下一位 Agent 直接接着用", badge: "MCP STDIO · 4 TOOLS",
        desc: "通过 MCP stdio 服务器向其他 Agent 暴露 search / get / verify / stats。模型直接拿到接口与不变量，不必重读整个仓库；<b>不信记录，就当场复验</b>。",
        body: '<pre class="stage-pre"><span class="d"># tools/call recycle_search {"query": "score"}</span>\n' + scoreAssets.map(function (a) {
          return '<span class="g">' + esc(a.id) + '</span>  <span class="g">tested</span>  ' + esc(a.title) + "  tests=" + a.tests + "  invariants=" + (a.inv_count || 0);
        }).join("\n") + '\n\n<span class="d"># recycle_get → 完整 IAS 记录 · recycle_verify → 现场复验</span>\n<span class="d"># 用法：cr mcp runs/code-assets（stdio · 零依赖）</span></pre>',
        chips: ['<span class="stage-chip jade">recycle_search</span>', '<span class="stage-chip jade">recycle_get</span>', '<span class="stage-chip jade">recycle_verify</span>', '<span class="stage-chip jade">recycle_stats</span>'],
        foot: "MCP 服务器零依赖；任何 MCP 客户端都可调用 search / get / verify / stats", cmd: "cr mcp runs/code-assets"
      },
      {
        name: "退役", en: "RETIRE", title: "06 · 退役 — 失败也留在册上", badge: "NEGATIVE RESULTS ARE ASSETS",
        desc: "复验失败即降级为 <b>retired</b>，记录原因并保留在注册表里。负面结果也是资产：不静默删除，不让下一个人或下一个模型在同一个坑里再烧一次算力。",
        body: '<pre class="stage-pre"><span class="d"># 今天未通过自身测试的资产（已保留为负面结果）</span>\n' + retiredHtml + '\n\n<span class="d"># 失败的两类真实原因：</span>\n# · 同仓 taxonomy 已更新 → 旧测试仍期望旧分类键（历史漂移）\n# · 原仓库快照的测试自身失败（真实内容失败）</pre>',
        tiles: [[String(retired.length), " 件", "已退役 · 保留在册"], [String(STATS.verified || 0), " 件", "今天可继承"]],
        foot: "复验失败不会删除资产；生命周期的每一次变化都进入证据时间线", cmd: "recycle_search { lifecycle: \"retired\" }"
      }
    ];
    navEl.innerHTML = STAGES.map(function (s, i) {
      return '<button type="button" class="pipe-step' + (i === 0 ? " is-on" : "") + '" role="tab" aria-selected="' + (i === 0) + '" data-stage="' + i + '"><span class="ps-no">' + String(i + 1).padStart(2, "0") + '</span><span class="ps-name">' + s.name + '</span><span class="ps-en">' + s.en + "</span></button>";
    }).join("");
    var cur = 0;
    function setStage(i, animate) {
      cur = i; var s = STAGES[i];
      $$(".pipe-step", navEl).forEach(function (b, j) { b.classList.toggle("is-on", j === i); b.setAttribute("aria-selected", j === i ? "true" : "false"); });
      $("stageTitle").textContent = s.title; $("stageBadge").textContent = s.badge;
      var extra = "";
      if (s.chips) extra += '<div class="stage-chips">' + s.chips.join("") + "</div>";
      if (s.tiles) extra += '<div class="stage-tiles">' + s.tiles.map(function (t) { return '<div class="stage-tile"><div class="st-v num">' + t[0] + "<small>" + t[1] + '</small></div><div class="st-n">' + t[2] + "</div></div>"; }).join("") + "</div>";
      var bodyHtml = '<p class="stage-desc">' + s.desc + "</p>" + s.body + extra;
      var body = $("stageBody"); body.innerHTML = bodyHtml;
      if (animate) { body.classList.remove("swap"); void body.offsetWidth; body.classList.add("swap"); }
      $("stageFoot").textContent = s.foot; $("stageCmd").textContent = "$ " + s.cmd;
    }
    navEl.addEventListener("click", function (e) {
      var b = e.target.closest ? e.target.closest(".pipe-step") : null;
      if (b) setStage(parseInt(b.getAttribute("data-stage"), 10), true);
    });
    setStage(0, false);
  })();

  /* ---------------------------------------------------------------- dev terminal */
  (function devTerminal() {
    var box = $("devTools"); if (!box) return;
    var target = ASSETS.filter(function (a) { return /analysis_score\.py$/.test(a.title); })[0] || ASSETS[0] || {};
    var lr = (target.ran_at || "");
    function searchOut() {
      var hits = ASSETS.filter(function (a) {
        return isVerified(a) && ((a.title + " " + a.summary + " " + (a.public || []).join(" ")).toLowerCase().indexOf("score") >= 0);
      }).slice(0, 4);
      var lines = hits.map(function (a) {
        return '  <span class="tb">' + esc(a.id) + '</span>\n  <span class="tg">' + a.lifecycle + "</span>   " + esc(a.title) + "   tests=" + a.tests + "  invariants=" + (a.inv_count || 0) + "  loc=" + a.loc + "\n  <span class=\"td\">" + esc((a.summary || "").slice(0, 84)) + "…</span>";
      }).join("\n");
      return '<span class="td"># tools/call</span>\n<span class="to">→</span> <span class="tg">recycle_search</span> { "query": <span class="to">"score"</span> }\n\n<span class="tg">' + hits.length + ' asset(s) matched "score":</span>\n' + lines + '\n\n<span class="td">→ recycle_get an id for the interface, invariants and recipe; recycle_verify re-runs its tests.</span>';
    }
    function getOut() {
      var e = (target.public || []).slice(0, 4).map(function (x) { return '"def ' + esc(x) + '(…)"'; }).join(", ");
      var inv = target.invariants && target.invariants[0] ? target.invariants[0] : { test: "test_full", pins: ["self.assertEqual(…, …)"] };
      return '<span class="td"># tools/call</span>\n<span class="to">→</span> <span class="tg">recycle_get</span> { "id": <span class="to">"' + esc(target.title || "") + '"</span> }\n\n<span class="tg">{</span>\n  "id": "' + esc(target.id || "") + '",\n  "title": "' + esc(target.title || "") + '",\n  "lifecycle": "<span class="tg">verified</span>",\n  "interface": {\n    "entrypoints": [ ' + e + ' ],\n    "invariants": [\n      { "test": "' + esc(inv.test) + '",\n        "pins": [ "' + esc((inv.pins[0] || "").slice(0, 110)) + '" ] }\n    ]\n  },\n  "provenance": { "repo": "' + esc(target.repo || "") + '", "license": "' + esc(target.license || "MIT") + '", "commit": "' + esc(target.commit || "") + '" }\n<span class="tg">}</span>';
    }
    function verifyOut() {
      return '<span class="td"># tools/call — 在干净沙箱里重跑原测试</span>\n<span class="to">→</span> <span class="tg">recycle_verify</span> { "id": <span class="to">"' + esc(target.title || "") + '"</span> }\n\n<span class="tg">{</span>\n  "title": "' + esc(target.title || "") + '",\n  "lifecycle": "<span class="tg">verified</span>",\n  "status": "<span class="tg">pass</span>",\n  "duration_s": ' + (target.duration || 0.147) + ',\n  "n_tests": ' + (target.tests || 5) + ',\n  "ran_at": "' + esc(target.ran_at || "") + '",\n  "note": "verified today"\n<span class="tg">}</span>\n<span class="td"># 结果写回注册表；若失败则自动降级为 retired</span>';
    }
    function statsOut() {
      var s = STATS;
      return '<span class="td"># tools/call</span>\n<span class="to">→</span> <span class="tg">recycle_stats</span>\n\n<span class="tg">{</span>\n  "total": ' + s.total + ',\n  "verified": <span class="tg">' + s.verified + '</span>,\n  "retired": <span class="to">' + s.retired + '</span>,\n  "repos_with_verified": ' + s.repos_with_verified + ',\n  "total_tests": ' + s.total_tests + ',\n  "verified_loc": ' + s.verified_loc + ',\n  "verify_tokens": <span class="tg">0</span>,\n  "reuse_tokens": <span class="tg">0</span>\n<span class="tg">}</span>';
    }
    var OUT = { search: ["MCP · recycle_search", searchOut], get: ["MCP · recycle_get", getOut], verify: ["MCP · recycle_verify", verifyOut], stats: ["MCP · recycle_stats", statsOut] };
    function setTool(name) {
      var t = OUT[name]; if (!t) return;
      $$(".tool", box).forEach(function (b) { b.classList.toggle("is-on", b.getAttribute("data-tool") === name); });
      $("termTitle").textContent = t[0]; $("termBody").innerHTML = t[1]();
    }
    box.addEventListener("click", function (e) {
      var b = e.target.closest ? e.target.closest(".tool") : null;
      if (b) setTool(b.getAttribute("data-tool"));
    });
    setTool("search");
  })();

  /* ---------------------------------------------------------------- footer meta */
  if (DATA.generated_at) {
    var gd = $("genDate"); if (gd) gd.textContent = String(DATA.generated_at).slice(0, 10);
  }
})();
