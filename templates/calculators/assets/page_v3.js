/* page_v3.js — AP-8.7 새 페이지 구조(calculator_v3)의 화면 동작. 표시 정의(SM_PAGE)가 있는 계산기에만 붙는다.
   계산은 하지 않는다. components.js의 calculate()가 부른 엔진의 결과를 받아 보여 주기만 하고,
   비교도 조건만 바꿔 같은 엔진을 다시 부른다. */
(function (w, d) {
  "use strict";
  var CFG = w.SM_CONFIG || {};
  var baseCalculate = w.calculate;
  var shown = null;          // 지금 화면에 보이는 결과 {inputs, outputs, notices, view, date, snap}

  function page() { return w.SM_PAGE || { inputs: {}, result: {} }; }
  function $(id) { return d.getElementById(id); }
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }
  function find(list, key, name) {
    return (list || []).filter(function (x) { return x[key] === name; })[0] || null;
  }

  // ── 값 → 글자 ──────────────────────────────────────────────
  function digits(v, max) {
    return (w.pyRound(v, max) + 0).toLocaleString("ko-KR", { maximumFractionDigits: max });
  }
  function dateText(s) {
    var m = /^(\d{4})-(\d\d)-(\d\d)$/.exec(s);
    return m ? (+m[1]) + "년 " + (+m[2]) + "월 " + (+m[3]) + "일" : s;
  }
  // {number, unit}. 결과 값은 지금 화면과 같은 자릿수(기본 정수), 입력 값은 넣은 그대로 보여 준다.
  function parts(name, format, ctx) {
    var isOut = ctx.outputs[name] != null, v = isOut ? ctx.outputs[name] : ctx.inputs[name];
    var input = isOut ? null : find(CFG.inputs, "name", name), output = isOut ? find(CFG.outputs, "key", name) : null;
    var el = input && $("in_" + name);
    if (el && el.tagName === "SELECT") {
      var o = Array.prototype.filter.call(el.options, function (x) { return String(Number(x.value)) === String(Number(v)); })[0];
      return { number: o ? o.textContent : String(v), unit: "" };
    }
    if (input && input.type === "boolean") return { number: v ? "예" : "아니요", unit: "" };
    if (typeof v !== "number") return { number: v == null || v === "" ? "-" : dateText(String(v)), unit: "" };
    if (format === "percent") return { number: digits(v * 100, 4), unit: "%" };
    if (format === "abs") v = Math.abs(v);
    var own = (page().result.decimals || {})[name];
    var max = own != null ? own : input ? 4 : output ? (output.decimals || 0) : 4;
    return { number: digits(v, max), unit: format === "won" ? "원" : format === "number" ? "" : ((input || output || {}).unit || "") };
  }
  function show(name, format, ctx) { var p = parts(name, format, ctx); return p.number + p.unit; }
  function fill(text, ctx) {
    return String(text).replace(/\{(\w+)(?:\|(\w+))?\}/g, function (_, name, format) { return show(name, format, ctx); });
  }
  function holds(when, ctx) {
    return (Array.isArray(when) ? when : [when]).every(function (r) {
      var v = ctx.outputs[r.field] != null ? ctx.outputs[r.field] : ctx.inputs[r.field];
      if ("eq" in r) return v === r.eq;
      if ("ne" in r) return v !== r.ne;
      if (typeof v !== "number") return false;
      return "lt" in r ? v < r.lt : "lte" in r ? v <= r.lte : "gt" in r ? v > r.gt : v >= r.gte;
    });
  }
  function pick(list, ctx) {
    return (list || []).filter(function (x) { return !x.when || holds(x.when, ctx); });
  }

  // ── 결과 하나를 화면·복사·저장이 함께 쓰는 내용으로 만든다 ──
  function headline(ctx) {
    var h = page().result.headline, v = ctx.outputs[h.value];
    var note = [h.conditional ? "요건을 모두 충족할 때의 예상 금액입니다" : "", h.note ? fill(h.note, ctx) : ""]
      .filter(Boolean).join(" · ");
    if (h.kind === "compare") {
      return { label: fill(h.label, ctx), main: fill(v > 0 ? h.positive : v < 0 ? h.negative : h.zero, ctx), unit: "", text: true, note: note };
    }
    var p = parts(h.value, h.kind === "direction" ? "abs" : null, ctx);
    var label = h.kind === "direction" ? (v > 0 ? h.positive : v < 0 ? h.negative : h.zero) : h.label;
    return { label: fill(label, ctx) + (h.period ? " (" + h.period + ")" : ""),
             main: (h.kind === "limit" ? "최대 " : "") + p.number, unit: p.unit, text: false, note: note };
  }
  function makeView(ctx) {
    var r = page().result, blocked = pick(r.unavailable, ctx)[0];
    if (blocked) return { blocked: fill(blocked.text, ctx) };
    var steps = r.steps === "engine"
      ? (ctx.outputs._detail || []).map(function (x) { return { label: x.label, text: x.value }; })
      : pick(r.steps, ctx).map(function (x) { return { label: x.label, text: fill(x.text, ctx) }; });
    return {
      head: headline(ctx),
      status: pick(r.status, ctx).map(function (x) { return fill(x.text, ctx); }),
      rows: ((r.breakdown || {}).items || []).map(function (x) {
        return { key: x.value, label: x.label, value: show(x.value, x.format, ctx) };
      }),
      steps: steps,
      premises: (r.premises || []).map(function (t) { return fill(t, ctx); }).concat(["적용 기준: " + page().basis]),
      caution: r.caution
    };
  }
  function mainHtml(h) {
    return esc(h.main) + (h.unit ? '<span class="pg-unit">' + esc(h.unit) + "</span>" : "");
  }
  function list(items) { return items.map(function (t) { return "<li>" + esc(t) + "</li>"; }).join(""); }

  // ── 그리기 ────────────────────────────────────────────────
  function setHtml(id, html) { var el = $(id); if (el) { el.innerHTML = html; el.hidden = !html; } }
  function draw(ctx) {
    var v = ctx.view, ok = !v.blocked;
    $("pg-ok").hidden = !ok;
    $("pg-blocked").hidden = ok;
    $("result-actions").classList.toggle("show", ok);
    if (ok) {
      $("pg-label").textContent = v.head.label;
      $("pg-main").className = "pg-main" + (v.head.text ? " is-text" : "");
      $("pg-main").innerHTML = mainHtml(v.head);
      setHtml("pg-note", esc(v.head.note));
      setHtml("pg-status", list(v.status));
      v.rows.forEach(function (r) {
        var el = d.querySelector('.pg-rows [data-out="' + r.key + '"]');
        if (el) el.textContent = r.value;
      });
      setHtml("pg-steps-list", v.steps.map(function (s) {
        return "<li><b>" + esc(s.label) + "</b>" + esc(s.text) + "</li>";
      }).join(""));
      $("pg-steps").hidden = !v.steps.length;
      $("pg-steps").open = false;
      setHtml("pg-premises-list", list(v.premises));
    } else {
      $("pg-blocked-text").textContent = v.blocked;
    }
    $("result-live").textContent = ok
      ? v.head.label + " " + v.head.main + v.head.unit : "계산할 수 없습니다. " + v.blocked;
    $("page-notices").hidden = !ctx.notices.length;
    $("page-notices").open = false;
    $("page-notices-count").textContent = ctx.notices.length + "개";
    $("page-notices-list").innerHTML = list(ctx.notices);
    $("result-after").hidden = false;
    toast("");
    drawCompare(ctx);
  }
  function drawCompare(ctx) {
    var box = $("compare-card"), c = page().compare;
    if (!box) return;
    var h = page().result.headline, rows = [];
    if (!ctx.view.blocked) c.cases.forEach(function (one) {
      var inputs = {}, k, changed = false, o;
      for (k in ctx.inputs) inputs[k] = ctx.inputs[k];
      for (k in one.set || {}) inputs[k] = one.set[k];
      for (k in one.add || {}) inputs[k] = Number(inputs[k]) + one.add[k];
      for (k in inputs) if (inputs[k] !== ctx.inputs[k]) changed = true;
      if (!changed) return;
      try { o = w.computeResult(inputs); } catch (e) { return; }
      if (!o || o._error || !isFinite(o[h.value])) return;
      var other = { inputs: inputs, outputs: o }, view = makeView(other), gap = "";
      if (view.blocked) { rows.push([one.label, "계산할 수 없음", view.blocked]); return; }
      if (h.kind === "amount" || h.kind === "limit" || h.kind === "plain") {
        var diff = o[h.value] - ctx.outputs[h.value], t = parts(h.value, "abs", { inputs: {}, outputs: (function (x) { x[h.value] = diff; return x; })({}) });
        var unit = parts(h.value, null, other).unit;
        gap = diff === 0 ? "지금과 같음" : "지금보다 " + t.number + unit + (diff > 0 ? " 많음" : " 적음");
      }
      rows.push([one.label, (h.kind === "direction" ? view.head.label + " " : "") + view.head.main + view.head.unit, gap]);
    });
    box.hidden = !rows.length;
    if (!rows.length) return;
    var now = ctx.view.head;
    $("compare-rows").innerHTML = '<tr class="is-now"><th scope="row">지금 조건</th><td>'
      + esc((h.kind === "direction" ? now.label + " " : "") + now.main + now.unit) + "</td></tr>"
      + rows.map(function (r) {
        return '<tr><th scope="row">' + esc(r[0]) + "</th><td>" + esc(r[1])
          + (r[2] ? "<small>" + esc(r[2]) + "</small>" : "") + "</td></tr>";
      }).join("");
  }
  function hideResult() {
    shown = null;
    ["result-card", "result-actions"].forEach(function (id) { $(id).classList.remove("show"); });
    $("result-after").hidden = true;
    $("result-live").textContent = "";
    if ($("compare-card")) $("compare-card").hidden = true;
    markStale();
  }

  // ── 입력칸 ────────────────────────────────────────────────
  function fields() {
    return (CFG.inputs || []).map(function (f) { return { f: f, el: $("in_" + f.name), p: page().inputs[f.name] || {} }; })
      .filter(function (x) { return x.el; });
  }
  function snapshot() {
    return JSON.stringify(fields().map(function (x) { return x.f.type === "boolean" ? x.el.checked : x.el.value; }));
  }
  function setField(x, v) {
    if (x.f.type === "boolean") x.el.checked = !!Number(v);
    else if (x.el.tagName === "SELECT") { if (v == null) x.el.selectedIndex = 0; else x.el.value = String(v); }
    else x.el.value = v == null ? "" : String(v);
    x.el.dispatchEvent(new w.Event("input", { bubbles: true }));
  }
  function clearErrors() {
    $("calc-error").textContent = "";
    fields().forEach(function (x) {
      var msg = $("err_" + x.f.name);
      if (msg) msg.parentNode.removeChild(msg);
      x.el.removeAttribute("aria-invalid");
      describe(x);
    });
  }
  // 도움말은 늘 읽히게 하고, 오류가 있으면 오류를 먼저 읽힌다(components.js는 오류만 연결한다).
  function describe(x) {
    var ids = [$("err_" + x.f.name) ? "err_" + x.f.name : "", $("help_" + x.f.name) ? "help_" + x.f.name : ""].filter(Boolean);
    if (ids.length) x.el.setAttribute("aria-describedby", ids.join(" "));
  }
  function summary() {
    var el = $("more-now");
    if (!el) return;
    el.textContent = fields().filter(function (x) { return x.p.advanced; }).map(function (x) {
      var raw = x.f.type === "boolean" ? (x.el.checked ? "예" : "아니요")
        : x.el.tagName === "SELECT" ? (x.el.options[x.el.selectedIndex] || {}).textContent : x.el.value;
      if (raw === "" && x.p["default"] != null) raw = String(x.p["default"]);
      var plain = x.f.type === "boolean" || x.el.tagName === "SELECT";
      return x.f.label.split(" — ")[0] + ": "
        + (raw === "" ? (x.p.empty_text || "입력 안 함") : x.f.type === "date" ? dateText(raw) : raw + (plain ? "" : x.f.unit || ""));
    }).join(" · ");
  }
  function markStale() {
    var stale = !!shown && shown.snap !== snapshot();
    $("result-stale").hidden = !stale;
    $("result-card").classList.toggle("is-stale", stale);
    $("mobile-cta-btn").textContent = shown ? "다시 계산" : "지금 계산하기";
  }

  // ── 이동 ──────────────────────────────────────────────────
  function goTo(el) {
    if (!el || !w.scrollTo) return;
    var still = w.matchMedia && w.matchMedia("(prefers-reduced-motion: reduce)").matches;
    var top = 0, x = el;   // 등장 효과로 옮겨진 위치가 아니라 원래 자리로 간다
    while (x) { top += x.offsetTop; x = x.offsetParent; }
    w.scrollTo({ top: Math.max(0, top - 12), behavior: still ? "auto" : "smooth" });
  }

  // ── 이용 측정: 횟수만 센다. 입력, 결과, 오류가 난 칸은 보내지 않는다(품질 기준 C4-1) ──
  var COUNTED = ["calculation_error", "example_load", "result_copy"];
  function count(name) {
    if (COUNTED.indexOf(name) >= 0 && typeof w.gtag === "function") {
      w.gtag("event", name, { calc_name: CFG.name || "", calc_slug: CFG.slug || "" });
    }
  }

  // ── 계산: components.js의 calculate()를 그대로 부르고 엔진이 돌려준 값만 받아 온다 ──
  function runCalculate() {
    var engine = w.computeResult, last = null;
    fields().forEach(function (x) {
      if (x.p["default"] != null && x.f.type !== "boolean" && String(x.el.value).trim() === "") setField(x, x.p["default"]);
    });
    w.computeResult = function (inputs) {
      var o = engine(inputs);
      last = { inputs: inputs, outputs: o, notices: ((o && o.notices) || []).concat(o && o._disclaimer ? [o._disclaimer] : []) };
      return o;
    };
    try { baseCalculate(); } finally { w.computeResult = engine; }
    fields().forEach(describe);
    if (!last || !last.outputs || !$("result-card").classList.contains("show")) {
      hideResult();
      var bad = d.querySelector('[aria-invalid="true"]'), more = bad && bad.closest("details");
      if (more && !more.open) { more.open = true; bad.focus(); }
      if (!bad) goTo($("input-card"));
      count("calculation_error");
      return;
    }
    last.view = makeView(last);
    last.date = new Date();
    last.snap = snapshot();
    shown = last;
    draw(last);
    markStale();
    goTo($("result-card"));
  }
  w.calculate = runCalculate;
  w.smPrimaryAction = function () {
    if (shown && shown.snap === snapshot()) goTo($("input-card"));
    else w.calculate();
  };
  w.smLoadExample = function () {
    clearErrors();
    fields().forEach(function (x) { setField(x, x.p.example != null ? x.p.example : x.p["default"]); });
    count("example_load");
  };
  w.smResetForm = function () {
    clearErrors();
    fields().forEach(function (x) { setField(x, x.p["default"]); });
    d.querySelectorAll("[data-ph-default]").forEach(function (el) { el.textContent = el.getAttribute("data-ph-default"); });
    if ($("more-fields")) $("more-fields").open = false;
    hideResult();
    goTo($("input-card"));
  };

  // ── 복사·공유·저장: 결론, 내역, 전제를 함께 담는다 ─────────
  function address() { return w.location.origin + w.location.pathname; }
  function plainText(withRows) {
    var v = shown.view, out = [(CFG.name || "계산 결과"), v.head.label + ": " + v.head.main + v.head.unit];
    if (v.head.note) out.push("(" + v.head.note + ")");
    out = out.concat(v.status);
    if (withRows) v.rows.forEach(function (r) { out.push("- " + r.label + ": " + r.value); });
    return out.concat(v.premises.map(function (t) { return "· " + t; }), [v.caution]).join("\n");
  }
  function toast(t) { $("result-toast").textContent = t; }
  function ready() { return !!(shown && !shown.view.blocked); }
  function copy(text) {
    function old() {
      var t = d.createElement("textarea");
      t.value = text; t.style.cssText = "position:fixed;left:-10000px;top:0";
      d.body.appendChild(t); t.select();
      var ok = false;
      try { ok = d.execCommand("copy"); } catch (e) { ok = false; }
      d.body.removeChild(t);
      return ok;
    }
    var nav = w.navigator;
    var done = nav.clipboard && nav.clipboard.writeText
      ? nav.clipboard.writeText(text).then(function () { return true; }, old) : Promise.resolve(old());
    return done.then(function (ok) { toast(ok ? "결과를 복사했습니다." : "복사하지 못했습니다. 결과를 직접 선택해 복사해 주세요."); });
  }
  w.smCopyResult = function () {
    if (!ready()) return;
    count("result_copy");
    return copy(plainText(true) + "\n" + address());
  };
  w.kakaoShare = function () {
    if (!ready()) return;
    var text = plainText(false), url = address(), K = w.Kakao;
    try {
      if (CFG.kakao_js_key && K && K.Share && K.isInitialized && K.isInitialized()) {
        K.Share.sendDefault({ objectType: "text", text: text, link: { mobileWebUrl: url, webUrl: url } });
        return;
      }
    } catch (e) { console.error(e); }
    if (w.navigator.share) {
      w.navigator.share({ title: CFG.name || "계산 결과", text: text, url: url }).catch(function () {});
      return;
    }
    copy(text + "\n" + url);
  };
  function two(n) { return (n < 10 ? "0" : "") + n; }
  function saveCard() {
    var v = shown.view, t = shown.date, el = d.createElement("div");
    el.className = "pg-save";
    el.innerHTML = "<h3>" + esc(CFG.name) + "</h3>"
      + '<p class="pg-label">' + esc(v.head.label) + "</p>"
      + '<p class="pg-main' + (v.head.text ? " is-text" : "") + '">' + mainHtml(v.head) + "</p>"
      + (v.head.note ? '<p class="pg-note">' + esc(v.head.note) + "</p>" : "")
      + (v.status.length ? '<ul class="pg-status">' + list(v.status) + "</ul>" : "")
      + (v.rows.length ? '<dl class="pg-rows">' + v.rows.map(function (r) {
        return "<div><dt>" + esc(r.label) + "</dt><dd>" + esc(r.value) + "</dd></div>";
      }).join("") + "</dl>" : "")
      + '<div class="pg-premises"><ul>' + list(v.premises) + "</ul></div>"
      + '<p class="pg-foot">' + esc(v.caution) + "<br>"
      + esc(t.getFullYear() + "년 " + (t.getMonth() + 1) + "월 " + t.getDate() + "일 계산 · " + decodeURI(address())) + "</p>";
    return el;
  }
  function loadCanvas() {
    return new Promise(function (ok, fail) {
      if (w.html2canvas) return ok(w.html2canvas);
      var s = d.createElement("script");
      s.src = "https://cdnjs.cloudflare.com/ajax/libs/html2canvas/1.4.1/html2canvas.min.js";
      s.onload = function () { ok(w.html2canvas); }; s.onerror = fail;
      d.head.appendChild(s);
    });
  }
  w.saveResultPng = function () {
    if (!ready()) return;
    var card = saveCard(), t = shown.date;
    d.body.appendChild(card);
    toast("이미지를 만드는 중입니다.");
    return loadCanvas().then(function (h2c) {
      return h2c(card, { backgroundColor: "#ffffff", scale: 2 });
    }).then(function (canvas) {
      var a = d.createElement("a");
      a.href = canvas.toDataURL("image/png");
      a.download = (CFG.name || "calculator").replace(/\s+/g, "") + "_" + t.getFullYear() + two(t.getMonth() + 1)
        + two(t.getDate()) + "_" + two(t.getHours()) + two(t.getMinutes()) + ".png";
      a.click();
      toast("이미지로 저장했습니다.");
    }).catch(function (e) { console.error(e); toast("이미지를 저장하지 못했습니다."); })
      .then(function () { if (card.parentNode) card.parentNode.removeChild(card); });
  };

  function init() {
    fields().forEach(function (x) {
      ["input", "change"].forEach(function (ev) {
        x.el.addEventListener(ev, function () { summary(); markStale(); });
      });
    });
    summary();
    if (w.IntersectionObserver && $("calc-btn")) {
      new w.IntersectionObserver(function (e) {
        $("mobile-cta").classList.toggle("is-hidden", e[e.length - 1].isIntersecting);
      }).observe($("calc-btn"));
    }
  }
  if (d.readyState === "loading") d.addEventListener("DOMContentLoaded", init);
  else w.setTimeout(init, 0);   // SM_PAGE는 이 파일 뒤에서 정해진다
})(window, document);
