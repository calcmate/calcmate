/* analytics.js — smTrack() GA4 이벤트 훅 · A/B 테스트 (Phase E-1, E-2)
   _JS_ORDER의 첫 번째 — 다른 모듈에서 smTrack()을 호출하기 전에 로드됨 */
(function (w, d) {
  "use strict";
  var CFG = w.SM_CONFIG || {};

  // ── E-1: GA4 gtag 전송 ───────────────────────────────────────────
  function _ga4(name, params) {
    if (typeof w.gtag === "function") {
      w.gtag("event", name, params || {});
    }
  }

  // AP-7.11: 보내도 되는 이벤트와 항목. 여기에 없는 것은 보내지 않는다.
  // 입력값, 계산 결과, 결과의 종류(수급 여부 등)를 알 수 있는 항목은 넣지 않는다.
  var ALLOWED = {
    calculator_view: ["page_path"],
    ab_impression: ["variant"],
    calculator_submit: [],
    retry_calculation: [],
    result_view: [],
    cta_click: ["variant"],
    related_calculator_click: ["href", "label"],
    share_click: ["method"],
    copy_result: [],
    faq_open: ["q"]
  };

  // smTrack: 모든 이벤트의 단일 진입점
  w.smTrack = function (event_name, params) {
    if (!Object.prototype.hasOwnProperty.call(ALLOWED, event_name)) return;
    var p = { calc_name: CFG.name || "", calc_slug: CFG.slug || "" };
    ALLOWED[event_name].forEach(function (k) {
      if (params && typeof params[k] === "string") p[k] = params[k];
    });
    _ga4(event_name, p);
    if (w.SM_TRACK_DEBUG || (w.location && w.location.hostname === "localhost")) {
      console.log("[smTrack]", event_name, p);
    }
  };

  // ── E-2: A/B 테스트 — CTA 변형 (A=대조군 / B=실험군) ────────────
  var SM_AB_VARIANT = "A";
  try {
    var _sk = "sm_cta_v_" + (CFG.slug || "all");
    var _stored = sessionStorage.getItem(_sk);
    if (!_stored) {
      _stored = Math.random() < 0.5 ? "A" : "B";
      sessionStorage.setItem(_sk, _stored);
    }
    SM_AB_VARIANT = _stored;
  } catch (e) { /* sessionStorage 불가 시 기본값 "A" */ }
  w.SM_AB_VARIANT = SM_AB_VARIANT;

  // ── E-1: calculator_view + 위임 이벤트 리스너 ────────────────────
  function _initAnalytics() {
    w.smTrack("calculator_view", { page_path: w.location.pathname });

    // E-2: cta_variant data-ph 스팬 업데이트 + AB impression
    d.querySelectorAll('[data-ph="cta_variant"]').forEach(function (el) {
      el.textContent = SM_AB_VARIANT;
    });
    w.smTrack("ab_impression", { variant: SM_AB_VARIANT });

    // cta_click — 결과 카드 내 CTA 링크. 링크가 결과에 따라 달라지므로 어떤 링크인지는 보내지 않는다.
    d.addEventListener("click", function (e) {
      var t = e.target;
      var el = t.closest ? t.closest(".sm-result-cta-link") : null;
      if (el) {
        w.smTrack("cta_click", { variant: SM_AB_VARIANT });
      }
    }, true);

    // related_calculator_click — 관련 계산기 링크
    d.addEventListener("click", function (e) {
      var t = e.target;
      var el = t.closest ? t.closest(".sm-related-item") : null;
      if (el) {
        var nm = el.querySelector(".sm-related-name");
        w.smTrack("related_calculator_click", {
          href: el.getAttribute("href") || "",
          label: nm ? (nm.textContent || "").trim() : ""
        });
      }
    }, true);

    // share_click — 카카오 공유 버튼
    d.addEventListener("click", function (e) {
      var t = e.target;
      var el = t.closest ? t.closest('.sm-action-btn[data-action="share"]') : null;
      if (el) w.smTrack("share_click", { method: "kakao" });
    }, true);

    // copy_result — 결과 저장 버튼
    d.addEventListener("click", function (e) {
      var t = e.target;
      var el = t.closest ? t.closest('.sm-action-btn[data-action="result_save"]') : null;
      if (el) w.smTrack("copy_result", {});
    }, true);
  }

  if (d.readyState === "loading") {
    d.addEventListener("DOMContentLoaded", _initAnalytics);
  } else {
    _initAnalytics();
  }
})(window, document);

/* number_input.js — 금액 입력 천단위 콤마 실시간 표시(표시만, 계산은 숫자) */
(function (w, d) {
  "use strict";
  function fmt(el) {
    // AP-7.4 C-3: 빼기 기호를 조용히 지우면 음수가 양수로 계산된다 — 남겨 두고 계산할 때 알린다.
    var sign = /^\s*[-\u2212]/.test(el.value) ? "-" : "";
    var raw = String(el.value).replace(/[^\d.]/g, "");
    if (raw === "") { el.value = sign; return; }
    var parts = raw.split(".");
    var intp = parts[0].replace(/^0+(?=\d)/, "");
    var f = Number(intp || "0").toLocaleString();
    el.value = sign + ((parts.length > 1) ? (f + "." + parts[1]) : f);
  }
  w.smInitNumberInputs = function () {
    d.querySelectorAll(".sm-input[data-comma]").forEach(function (el) {
      el.addEventListener("input", function () { fmt(el); });
    });
  };
  w.smGetNumber = function (el) { return parseFloat(String(el.value).replace(/,/g, "")) || 0; };
})(window, document);

/* result_save.js — 결과 카드만 PNG 저장(html2canvas 지연 로드, 클릭 시에만) */
(function (w, d) {
  "use strict";
  var LIB = "https://cdnjs.cloudflare.com/ajax/libs/html2canvas/1.4.1/html2canvas.min.js";
  function load() {
    return new Promise(function (res, rej) {
      if (w.html2canvas) return res(w.html2canvas);
      var s = d.createElement("script"); s.src = LIB;
      s.onload = function () { res(w.html2canvas); }; s.onerror = rej;
      d.head.appendChild(s);
    });
  }
  function ts(sep) {
    var n = new Date(), p = function (x) { return (x < 10 ? "0" : "") + x; };
    // 파일명용: YYYYMMDD_HHMM (초 제외)
    var fname = "" + n.getFullYear() + p(n.getMonth() + 1) + p(n.getDate()) + "_" + p(n.getHours()) + p(n.getMinutes());
    var human = n.getFullYear() + "-" + p(n.getMonth() + 1) + "-" + p(n.getDate()) + " " + p(n.getHours()) + ":" + p(n.getMinutes());
    return sep ? human : fname;
  }
  w.saveResultPng = function () {
    var card = d.getElementById("result-card");
    if (!card || !card.classList.contains("show")) { alert("먼저 계산을 실행해주세요."); return; }
    var cfg = w.SM_CONFIG || {};
    // 캡처용 임시 정보(계산기명 · 계산일시 · CalcMate) — 본문/광고 미포함
    var tag = d.createElement("div");
    tag.style.cssText = "margin-top:12px;font-size:12px;opacity:.85;line-height:1.6";
    tag.innerHTML = (cfg.name || "계산 결과") + "<br>" + ts(true) + " · CalcMate";
    card.appendChild(tag);
    load().then(function (h2c) {
      // AP-7.4 C-9: 복사본에서 등장 효과가 다시 시작돼 흐리게 찍히던 문제. 누를 수 없는 링크도 뺀다.
      return h2c(card, {
        backgroundColor: "#ffffff", scale: 2,
        onclone: function (doc) {
          var c = doc.getElementById("result-card");
          if (!c) return;
          c.style.animation = "none"; c.style.opacity = "1"; c.style.transform = "none";
          var cta = doc.getElementById("sm-result-cta");
          if (cta && cta.parentNode) cta.parentNode.removeChild(cta);
        }
      });
    }).then(function (canvas) {
      if (tag.parentNode) card.removeChild(tag);
      var a = d.createElement("a");
      a.href = canvas.toDataURL("image/png");
      a.download = (cfg.name || "calculator").replace(/\s+/g, "") + "_" + ts(false) + ".png";
      a.click();
    }).catch(function (e) {
      if (tag.parentNode) card.removeChild(tag);
      console.error(e); alert("이미지 저장에 실패했습니다.");
    });
  };
})(window, document);

/* share.js — 카카오 공유(SDK 연동 구조 + 미설정 시 안전 폴백, 오류 없음) */
(function (w, d) {
  "use strict";
  w.kakaoShare = function () {
    var cfg = w.SM_CONFIG || {};
    var valEl = d.getElementById("out_" + cfg.primaryOutput);
    var val = valEl ? valEl.textContent : "";
    var labelEl = d.querySelector(".sm-result-label");
    var label = labelEl ? labelEl.textContent.trim() : "";
    var text = (cfg.name || "계산 결과") + " 결과: " + (label ? label + " " : "") + val + (cfg.resultUnit || "");
    try {
      if (cfg.kakao_js_key && w.Kakao && w.Kakao.Share &&
          w.Kakao.isInitialized && w.Kakao.isInitialized()) {
        w.Kakao.Share.sendDefault({
          objectType: "text", text: text,
          link: { mobileWebUrl: location.href, webUrl: location.href }
        });
        return;
      }
    } catch (e) { console.error(e); }
    // SDK 미설정/미초기화 → 안전 폴백
    try {
      if (navigator.share) { navigator.share({ title: cfg.name || "계산 결과", text: text, url: location.href }); return; }
      if (navigator.clipboard) {
        navigator.clipboard.writeText(text + "\n" + location.href)
          .then(function () { alert("결과가 클립보드에 복사됐습니다."); });
        return;
      }
    } catch (e) { console.error(e); }
    alert(text);
  };
})(window, document);

/* pwa.js — 홈 화면 추가(beforeinstallprompt). 설치 가능 환경에서만 버튼 노출 */
(function (w, d) {
  "use strict";
  var deferred = null;
  w.addEventListener("beforeinstallprompt", function (e) {
    e.preventDefault(); deferred = e;
    var b = d.getElementById("pwa-btn"); if (b) b.style.display = "flex";
  });
  w.smInitPwa = function () {
    var b = d.getElementById("pwa-btn");
    if (b && !deferred) b.style.display = "none";  // 설치 불가 환경: 프롬프트 전까지 숨김
  };
  w.pwaInstall = function () {
    if (deferred) { deferred.prompt(); deferred.userChoice.then(function () { deferred = null; }); }
    else { alert("브라우저 주소창의 설치 아이콘을 눌러 홈 화면에 추가할 수 있습니다."); }
  };
})(window, document);

/* faq.js — FAQ 아코디언 토글 + ARIA (Phase C) */
(function (w, d) {
  "use strict";

  w.toggleFaq = function (btn) {
    var item = btn && btn.parentElement;
    if (!item) return;
    var isOpen = item.classList.toggle("open");
    btn.setAttribute("aria-expanded", isOpen ? "true" : "false");
    var ans = item.querySelector(".sm-faq-a");
    if (ans) ans.hidden = !isOpen;
    // E-1: faq_open 이벤트 (열릴 때만). 조건부 FAQ는 질문으로 결과를 알 수 있어 질문을 보내지 않는다(AP-7.11).
    if (isOpen && w.smTrack) {
      w.smTrack("faq_open", item.classList.contains("sm-faq-dynamic") ? {} :
        { q: (btn.textContent || "").trim().replace(/[+−]/g, "").trim() });
    }
  };

  function initFaqAria() {
    var idx = 0;
    d.querySelectorAll(".sm-faq-item").forEach(function (item) {
      var btn = item.querySelector(".sm-faq-q");
      var ans = item.querySelector(".sm-faq-a");
      if (!btn || !ans) return;
      var id = "faq-a-" + (idx++);
      ans.id = id;
      ans.hidden = true;
      btn.setAttribute("aria-expanded", "false");
      btn.setAttribute("aria-controls", id);
      btn.setAttribute("type", "button");
    });
  }

  if (d.readyState === "loading") d.addEventListener("DOMContentLoaded", initFaqAria);
  else initFaqAria();
})(window, document);

/* related.js — 관련 계산기(서버 렌더). 향후 slug 기반 동적 생성 훅(UI 동일) */
(function (w, d) {
  "use strict";
  // app_generator가 관련 계산기 앵커를 서버 렌더링함. 필요 시 동적 재구성 지원.
  w.smBuildRelated = function (items) {
    var host = d.querySelector(".sm-related-grid");
    if (!host || !items) return;
    host.innerHTML = items.map(function (it) {
      return '<a class="sm-related-item" href="' + (it.href || "#") + '">' +
        '<span class="sm-related-emoji">' + (it.emoji || "🧮") + '</span>' +
        '<span class="sm-related-name">' + (it.name || "") + "</span></a>";
    }).join("");
  };
})(window, document);

/* components.js — SalaryMate 공통 컴포넌트 (Phase C: notices / step accordion)
   계산 로직 없음. calculate()→computeResult()(계산기별)→renderResult()(공통 UI).
   계산기가 늘어나도 calculate()/renderResult()는 수정하지 않는다. */
(function (w, d) {
  "use strict";
  var CFG = w.SM_CONFIG || {};

  function num(v) { return (typeof v === "number") ? v : (parseFloat(String(v).replace(/,/g, "")) || 0); }
  // STEP 28-6: Math.round(-0.4) 등에서 나오는 -0이 그대로 "-0"으로 표시되는 것을 방지
  // (-0 + 0 === 0, toLocaleString()은 부호까지 그대로 반영하므로 +0으로 정규화 필요).
  // STEP 28-149: decimals 생략(기존 계산기 전부 해당)이면 이전과 완전히 동일한
  // 정수 표시를 유지한다. decimals>0인 계산기(현재 BMI만 해당)만 pyRound()로
  // 반올림한 뒤 최대 decimals자리까지 표시한다(37.5처럼 후행 0은 강제하지 않음 —
  // 기존 BMI Contract test_cases가 이미 이 형식을 전제로 확정돼 있다).
  function comma(n, decimals) {
    if (!decimals) return (Math.round(n) + 0).toLocaleString();
    var r = pyRound(n, decimals) + 0;
    return r.toLocaleString(undefined, { maximumFractionDigits: decimals });
  }

  // STEP 28-140: Python round(x, N)을 계산기 formula에서 그대로 옮기면 JS Math.round()가
  // 두 번째 인자(자릿수)를 조용히 무시해 소수점이 사라진다(_to_js()가 round(x,N)을
  // pyRound(x,N) 호출로 바꿔 여기로 연결한다 — modules/app_generator.py 참고).
  // Math.round(value * 10**digits) / 10**digits 방식은 채택하지 않는다 — 곱셈이
  // 이진 부동소수점 오차를 그대로 증폭시켜 pyRound(1.005, 2)가 1.01이 아니라 1이
  // 되는 등 잘 알려진 경계값 오류가 있다. 대신 숫자를 10진 문자열로 바꾼 뒤
  // 지수 표기("1.005e2")로 소수점을 옮겨 다시 파싱한다 — JS 엔진이 10진 리터럴에서
  // 직접 이진 근사값을 구하므로 곱셈 방식보다 원래 값에 더 가깝게 반올림된다.
  // 정책: JS Math.round()와 동일하게 0.5는 항상 양의 무한대 방향으로 반올림한다
  // (Python의 round-half-to-even과 다를 수 있음 — 대부분의 소수 리터럴은 이진수로
  // 정확히 .5가 아니므로 실제로는 거의 항상 일치하지만, 완전히 동일하다고 가정하지
  // 않는다. 계산기 도메인의 재무/측정값에서 정확히 .5 tie가 문제되는 사례는
  // 현재 없음 — STEP 28-140 진단 기준).
  function pyRound(value, digits) {
    digits = digits || 0;
    if (typeof value !== "number" || !isFinite(value)) return value;
    var shifted = Number(value.toString() + "e" + digits);
    if (!isFinite(shifted)) return value; // 극단적 자릿수/크기 방어(안전 폴백)
    var rounded = Math.round(shifted);
    return Number(rounded.toString() + "e" + (-digits));
  }

  // STEP 28-136: calculate()의 기존 가드(!isFinite(num(outputs[CFG.primaryOutput])))는
  // primaryOutput 한 필드만 검사한다. renderResult()는 CFG.outputs 전체(다중 출력)를
  // 화면에 렌더링하므로, primaryOutput이 아닌 다른 출력 필드가 NaN/Infinity/-Infinity가
  // 되면 가드를 통과해 그대로("NaN원", "∞" 등) 화면에 노출될 수 있다. 이 함수는 그
  // 간극을 메우는 순수 안전성 검사로, 특정 계산기의 Validation 정책이 아니라
  // outputs object 전체(문자열/배열/notices 등은 건드리지 않고 숫자 타입 값만)를
  // 대상으로 하는 계산기 공통 방어다.
  function _hasNonFiniteNumericOutput(outputs) {
    for (var k in outputs) {
      if (Object.prototype.hasOwnProperty.call(outputs, k) &&
          typeof outputs[k] === "number" && !isFinite(outputs[k])) {
        return true;
      }
    }
    return false;
  }

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }

  // 입력 수집: number → 숫자(콤마제거), date → 문자열, boolean(checkbox) → 1/0
  function collectInputs() {
    var inputs = {};
    (CFG.inputs || []).forEach(function (f) {
      var el = d.getElementById("in_" + f.name);
      if (!el) { inputs[f.name] = (f.type === "date") ? "" : 0; return; }
      // STEP 28-11: checkbox는 value가 아니라 checked로 상태를 판정해야 하며,
      // 값은 기존 computeResult()가 기대하는 1(적용)/0(미적용)으로 넘긴다.
      if (f.type === "boolean") { inputs[f.name] = el.checked ? 1 : 0; return; }
      // CQ24-D1: required 필드의 빈칸·숫자 아닌 값은 0이 아니라 null로 넘긴다(computeResult가
      // 거절 → 오류 표시). required가 없는 필드는 기존과 동일하게 num()의 0 폴백을 쓴다.
      if (f.required) {
        var rv = parseFloat(String(el.value).replace(/,/g, ""));
        inputs[f.name] = isFinite(rv) ? rv : null;
        return;
      }
      inputs[f.name] = (f.type === "date") ? el.value : num(el.value);
    });
    return inputs;
  }

  // 카운트업 애니메이션 (디자인 유지)
  // STEP 28-6: requestAnimationFrame은 배경 탭에서 스로틀/정지될 수 있어(Chrome 표준 동작),
  // 애니메이션 시작 전에 최종값을 먼저 동기적으로 표시한다 — rAF가 전혀 돌지 않아도
  // "0"/"-0"에 고착되지 않고 항상 정답이 남아있도록 하는 안전장치. rAF가 정상 동작하면
  // 이 즉시값은 같은 틱에서 애니메이션 시작 프레임(0)으로 바로 덮어써지므로 화면상
  // 기존 카운트업 효과는 그대로 유지된다.
  function countUp(el, target, decimals) {
    if (!el) return;
    el.textContent = comma(target, decimals);
    var dur = 600, start;
    function step(now) {
      if (start === undefined) start = now;
      var p = Math.min((now - start) / dur, 1);
      var ease = 1 - Math.pow(1 - p, 3);
      el.textContent = comma(ease * target, decimals);
      if (p < 1) requestAnimationFrame(step);
    }
    requestAnimationFrame(step);
  }

  // Phase C: notices 렌더 (계산 결과의 안내 메시지 목록)
  function renderNotices(notices) {
    var host = d.getElementById("notices-container");
    if (!host) return;
    if (!notices || !notices.length) {
      host.classList.remove("show");
      return;
    }
    host.innerHTML = notices.map(function (n) {
      return '<div class="sm-notice-item">'
        + '<span class="sm-notice-item-icon" aria-hidden="true">ℹ️</span>'
        + '<span>' + esc(n) + '</span>'
        + '</div>';
    }).join("");
    host.classList.add("show");
  }

  // Phase C: 계산 과정 step accordion 렌더
  // 항목이 2개 이상일 때 아코디언, 그 미만은 기존 detail-row 형태
  function renderSteps(detail, formula) {
    var host = d.getElementById("steps-list");
    var card = d.getElementById("steps-card");
    if (!host || !card) return;
    if (!detail || !detail.length) { card.style.display = "none"; return; }

    if (detail.length >= 3) {
      // 아코디언 형태 (연말정산 11단계 등)
      var idx = 0;
      host.innerHTML = detail.map(function (r) {
        var bid = "step-btn-" + (idx);
        var aid = "step-ans-" + (idx);
        idx++;
        var labelText = esc(r.label || "");
        var valueText = esc(r.value || "");
        var formulaHtml = formula
          ? '<div class="sm-steps-formula">' + esc(formula) + '</div>'
          : "";
        return '<div class="sm-steps-item">'
          + '<button class="sm-steps-q" id="' + bid + '" '
          + 'aria-expanded="false" aria-controls="' + aid + '" type="button" '
          + 'onclick="smToggleStep(this)">'
          + '<span class="sm-steps-label">' + labelText + '</span>'
          + '<span class="sm-steps-value">' + valueText + '</span>'
          + '<span class="sm-steps-icon" aria-hidden="true">+</span>'
          + '</button>'
          + '<div class="sm-steps-a" id="' + aid + '" hidden>'
          + '<strong>' + labelText + '</strong>: ' + valueText
          + formulaHtml
          + '</div>'
          + '</div>';
      }).join("");
      card.style.display = "block";
    } else {
      // 단순 목록 형태 (항목 수 적은 계산기)
      host.innerHTML = detail.map(function (r) {
        return '<div class="sm-detail-row">'
          + '<span class="sm-detail-label">' + esc(r.label) + '</span>'
          + '<span class="sm-detail-value">' + esc(r.value) + '</span>'
          + '</div>';
      }).join("");
      card.style.display = "block";
    }
  }

  // Phase C: step accordion 토글 (공통)
  w.smToggleStep = function (btn) {
    var item = btn && btn.parentElement;
    if (!item) return;
    var isOpen = item.classList.toggle("open");
    btn.setAttribute("aria-expanded", isOpen ? "true" : "false");
    var ans = item.querySelector(".sm-steps-a");
    if (ans) ans.hidden = !isOpen;
  };

  // STEP 28-157: BMI 전용 개인화 판정 등급(대한비만학회 2018 기준, 명확한 비교
  // 연산만 사용 — 경계 임의 보정 없음). registry/Contract/DB output_schema에
  // 새 필드를 추가하지 않고 out.bmi 값으로부터 화면 표시 전용으로 파생한다.
  // BMI slug에만 적용되며 다른 계산기의 renderResult() 동작에는 전혀 관여하지 않는다.
  function _bmiGrade(bmi) {
    if (bmi < 18.5) return "저체중";
    if (bmi < 23) return "정상체중";
    if (bmi < 25) return "비만전단계";
    if (bmi < 30) return "1단계 비만";
    if (bmi < 35) return "2단계 비만";
    return "3단계 비만";
  }

  function _renderBmiGrade(outputs) {
    if (CFG.slug !== "bmi-calculator") return;
    var bmi = num(outputs.bmi);
    if (!isFinite(bmi)) return;
    var el = d.getElementById("bmi-grade");
    if (!el) {
      var host = d.getElementById("result-formula");
      if (!host || !host.parentNode) return;
      el = d.createElement("div");
      el.id = "bmi-grade";
      el.className = "sm-result-sub";
      host.parentNode.insertBefore(el, host.nextSibling);
    }
    el.textContent = "판정: " + _bmiGrade(bmi);
  }

  // STEP 28-165: BMI 전용 적정 체중 범위. 정상체중 기준(18.5≤BMI<23) 중
  // 화면 표시 상한은 22.9를 사용한다(175cm → 56.7kg~70.1kg 예시와 일치).
  // weight_kg/out.bmi와 무관하게 height_cm만으로 항상 파생 가능하므로
  // inputs(=renderResult의 첫 번째 인자, collectInputs() 결과)만 사용한다.
  // 반올림/표시 형식은 기존 pyRound()/comma()를 그대로 재사용 — 새 반올림
  // 로직을 만들지 않는다. registry/Contract/DB output_schema 미변경.
  function _renderBmiWeightRange(inputs) {
    if (CFG.slug !== "bmi-calculator") return;
    var h = num(inputs && inputs.height_cm);
    if (!isFinite(h) || h <= 0) return;
    var hm = h / 100;
    var minW = 18.5 * hm * hm;
    var maxW = 22.9 * hm * hm;
    var el = d.getElementById("bmi-weight-range");
    if (!el) {
      var host = d.getElementById("bmi-grade");
      if (!host || !host.parentNode) return;
      el = d.createElement("div");
      el.id = "bmi-weight-range";
      el.className = "sm-result-sub";
      host.parentNode.insertBefore(el, host.nextSibling);
    }
    el.textContent = "적정 체중: " + comma(minW, 1) + "kg ~ " + comma(maxW, 1) + "kg";
  }

  // STEP 28-166: BMI 전용 6단계 시각 게이지(대한비만학회 2018 기준과 동일한
  // 경계값). 표시 범위는 BMI 15~40으로 고정하고, marker 위치는 반드시
  // 0~100%로 clamp한다(15 미만은 0%, 40 초과는 100%). 공유 CSS 파일은
  // 건드리지 않고 인라인 스타일만 사용 — 다른 계산기에는 아무 영향이 없다.
  function _renderBmiGauge(outputs) {
    if (CFG.slug !== "bmi-calculator") return;
    var bmi = num(outputs.bmi);
    if (!isFinite(bmi)) return;
    var GMIN = 15, GMAX = 40;
    var pct = (bmi - GMIN) / (GMAX - GMIN) * 100;
    if (pct < 0) pct = 0;
    if (pct > 100) pct = 100;

    var wrap = d.getElementById("bmi-gauge");
    if (!wrap) {
      var host = d.getElementById("bmi-weight-range") || d.getElementById("bmi-grade");
      if (!host || !host.parentNode) return;
      wrap = d.createElement("div");
      wrap.id = "bmi-gauge";
      wrap.style.cssText = "position:relative;margin-top:12px;padding-top:10px;";
      var bar = d.createElement("div");
      bar.style.cssText = "display:flex;width:100%;height:8px;border-radius:4px;overflow:hidden;";
      // 저체중/정상체중/비만전단계/1·2·3단계 비만 — 경계값(18.5/23/25/30/35)을
      // BMI 15~40 범위 기준 폭(%)으로 환산: 14/18/8/20/20/20.
      var segs = [
        [14, "#93C5FD"], [18, "#4ADE80"], [8, "#FBBF24"],
        [20, "#FB923C"], [20, "#F87171"], [20, "#DC2626"]
      ];
      segs.forEach(function (s) {
        var seg = d.createElement("div");
        seg.style.cssText = "flex:0 0 " + s[0] + "%;background:" + s[1] + ";";
        bar.appendChild(seg);
      });
      wrap.appendChild(bar);
      var marker = d.createElement("div");
      marker.id = "bmi-gauge-marker";
      marker.style.cssText = "position:absolute;top:0;width:4px;height:16px;"
        + "background:#1E293B;border-radius:2px;transform:translateX(-50%);";
      wrap.appendChild(marker);
      host.parentNode.insertBefore(wrap, host.nextSibling);
    }
    var markerEl = d.getElementById("bmi-gauge-marker");
    if (markerEl) markerEl.style.left = pct + "%";
  }

  // AP-7.4 C-7: 대표 값의 이름과 표시 숫자. 엔진이 out._display를 주면 그 값을 쓴다
  // (예: 음수 환급액 → "예상 추가납부세액" 양수). outputs의 계산값은 바꾸지 않는다.
  var _defaultLabel = null;
  function _applyPrimaryDisplay(outputs) {
    var el = d.querySelector(".sm-result-label");
    if (!el) return;
    if (_defaultLabel === null) _defaultLabel = el.textContent;
    var o = (outputs._display || {})[CFG.primaryOutput];
    el.textContent = (o && o.label) ? o.label : _defaultLabel;
  }
  function _displayValue(outputs, key) {
    var o = (outputs._display || {})[key];
    return num(o && o.value != null ? o.value : outputs[key]);
  }

  // AP-7.4 C-2: 오류가 나면 이전 계산의 결과·안내·과정을 모두 감춘다.
  function clearResult() {
    ["result-card", "result-actions", "notices-container"].forEach(function (id) {
      var el = d.getElementById(id);
      if (el) el.classList.remove("show");
    });
    ["steps-card", "detail-card"].forEach(function (id) {
      var el = d.getElementById(id);
      if (el) el.style.display = "none";
    });
    var faq = d.getElementById("sm-dynamic-faq");
    if (faq) faq.innerHTML = "";
    d.querySelectorAll("[data-ph]").forEach(function (el) {
      var orig = el.getAttribute("data-ph-default");
      if (orig !== null) el.textContent = orig;
    });
  }

  // AP-7.4 C-6: 계산 뒤 결과 카드가 다 보이지 않으면 카드의 시작 부분으로 이동한다.
  function revealResult() {
    var card = d.getElementById("result-card");
    if (!card || typeof card.getBoundingClientRect !== "function" || !w.scrollTo) return;
    var r = card.getBoundingClientRect();
    if (r.top >= 0 && r.bottom <= w.innerHeight) return;
    var still = w.matchMedia && w.matchMedia("(prefers-reduced-motion: reduce)").matches;
    w.scrollTo({ top: Math.max(0, r.top + (w.pageYOffset || 0) - 12), behavior: still ? "auto" : "smooth" });
  }

  // AP-7.4 C-3·C-4: 어느 칸이 왜 잘못됐는지 칸 아래에 표시한다.
  function _rawValue(f) {
    var el = d.getElementById("in_" + f.name);
    return el ? String(el.value == null ? "" : el.value).trim() : "";
  }
  function _isTyped(f) {
    if (f.type === "boolean" || f.type === "date") return false;
    var el = d.getElementById("in_" + f.name);
    return !!el && el.tagName !== "SELECT";
  }
  function _exampleText(f) {
    var el = d.getElementById("in_" + f.name);
    return String((el && el.placeholder) || "").replace(/[^\d.]/g, "");
  }
  function clearFieldErrors() {
    (CFG.inputs || []).forEach(function (f) {
      var msg = d.getElementById("err_" + f.name);
      if (msg && msg.remove) msg.remove();
      var el = d.getElementById("in_" + f.name);
      if (el && el.removeAttribute) { el.removeAttribute("aria-invalid"); el.removeAttribute("aria-describedby"); }
    });
  }
  function showFieldErrors(list) {
    list.forEach(function (it, i) {
      var el = d.getElementById("in_" + it.field.name);
      var box = el && el.closest ? el.closest(".sm-field") : null;
      if (!box) return;
      var p = d.createElement("p");
      p.id = "err_" + it.field.name;
      p.style.cssText = "color:#DC2626;font-size:13px;margin:6px 0 0;line-height:1.5;";
      p.textContent = it.message;
      box.appendChild(p);
      el.setAttribute("aria-invalid", "true");
      el.setAttribute("aria-describedby", p.id);
      if (i === 0) el.focus();
    });
  }
  function _negativeFields() {
    return (CFG.inputs || []).filter(function (f) {
      return _isTyped(f) && _rawValue(f).charAt(0) === "-";
    }).map(function (f) { return { field: f, message: "0보다 작은 값은 넣을 수 없습니다." }; });
  }
  function _accepts(inputs) {
    try {
      var o = w.computeResult(inputs);
      return !!o && !o._error && isFinite(num(o[CFG.primaryOutput])) && !_hasNonFiniteNumericOutput(o);
    } catch (e) { return false; }
  }
  // 계산이 거절된 뒤에만 부른다. 다른 칸을 예시 값으로 채우고 한 칸씩 사용자의 값을 넣어
  // 그래도 거절되는 칸을 찾는다 — 거절 조건은 엔진 한 곳에만 있고 여기서 다시 쓰지 않는다.
  // 날짜끼리는 앞뒤 순서가 있어 다른 날짜 칸에 예시를 넣으면 맞는 날짜도 거절된다.
  // 그래서 사용자가 넣은 날짜를 쓰고, 비어 있으면 1년 앞뒤의 날짜도 넣어 본다.
  function _rejectedFields(inputs) {
    var fields = CFG.inputs || [], dates = ["2020-01-01", "2024-01-01"], di = 0, sample = {};
    if (typeof w.computeResult !== "function") return [];
    fields.forEach(function (f) {
      var optional = String(f.label || "").indexOf("선택") >= 0;
      if (f.type === "date") sample[f.name] = optional ? "" : (dates[di++] || dates[1]);
      else if (_isTyped(f) && !optional) sample[f.name] = num(_exampleText(f));
      else sample[f.name] = _isTyped(f) ? 0 : inputs[f.name];
    });
    if (!_accepts(sample)) return [];
    var bad = fields.filter(function (f) {
      if (f.type !== "date" && !_isTyped(f)) return false;
      var probe = {};
      for (var k in sample) probe[k] = sample[k];
      probe[f.name] = inputs[f.name];
      if (f.type !== "date" || !inputs[f.name]) return !_accepts(probe);
      var at = Date.parse(inputs[f.name]), blank = [];
      fields.forEach(function (o) {
        if (o === f || o.type !== "date" || !sample[o.name]) return;
        if (inputs[o.name]) probe[o.name] = inputs[o.name]; else blank.push(o.name);
      });
      return ![null, -366, 366].some(function (gap) {
        if (gap !== null) {
          if (!blank.length || !isFinite(at)) return false;
          blank.forEach(function (n) { probe[n] = new Date(at + gap * 864e5).toISOString().slice(0, 10); });
        }
        return _accepts(probe);
      });
    }).map(function (f) {
      var raw = _rawValue(f), ex = _exampleText(f), msg;
      if (f.type === "date") msg = raw ? "날짜를 확인해 주세요." : "날짜를 입력해 주세요.";
      else if (raw === "") msg = "값을 입력해 주세요.";
      else if (num(raw) === 0) msg = "0보다 큰 값을 입력해 주세요.";
      else msg = "입력한 값을 확인해 주세요." + (ex ? " 예) " + comma(num(ex)) : "");
      return { field: f, message: msg };
    });
    var typedDates = fields.filter(function (f) { return f.type === "date" && _rawValue(f); });
    if (typedDates.length > 1 && bad.every(function (b) { return b.field.type === "date" && _rawValue(b.field); })) {
      return [{ field: typedDates[typedDates.length - 1], message: "앞의 날짜보다 뒤의 날짜여야 합니다." }];
    }
    return bad;
  }

  // 결과 UI 렌더 (계산 로직 없음 — 표시만)
  function renderResult(inputs, outputs) {
    outputs = outputs || {};
    var primary = CFG.primaryOutput;
    var pv = num(outputs[primary]);

    var card = d.getElementById("result-card");
    if (card) { card.classList.remove("show"); void card.offsetWidth; card.classList.add("show"); }
    // 결과 카드 내 모든 출력 요소(primary + 추가 출력)를 countUp으로 업데이트
    (CFG.outputs || []).forEach(function(o) {
      var el = d.getElementById("out_" + o.key);
      if (el) countUp(el, _displayValue(outputs, o.key), o.decimals);
    });
    _applyPrimaryDisplay(outputs);

    var sub = d.getElementById("result-formula");
    if (sub) sub.textContent = outputs._formula || "";

    // DEC-CQ13-01, DEC-CQ13-08: 총상환액·총이자 안내 문구 및 거치·유예 미지원 안내 표시
    if (outputs._disclaimer) {
      var disclaimerEl = d.getElementById("result-disclaimer");
      if (!disclaimerEl) {
        disclaimerEl = d.createElement("div");
        disclaimerEl.id = "result-disclaimer";
        disclaimerEl.style.cssText = "margin-top:12px;padding:10px;background:#FEF3C7;border:1px solid #FCD34D;border-radius:6px;font-size:13px;color:#92400E;line-height:1.6;white-space:pre-wrap;";
        var formulaEl = d.getElementById("result-formula");
        if (formulaEl && formulaEl.parentNode) {
          formulaEl.parentNode.insertBefore(disclaimerEl, formulaEl.nextSibling);
        }
      }
      disclaimerEl.textContent = outputs._disclaimer;
    } else {
      var disclaimerEl = d.getElementById("result-disclaimer");
      if (disclaimerEl) disclaimerEl.textContent = "";
    }

    // STEP 28-157: BMI 전용 판정 등급(slug 조건부, 다른 계산기는 즉시 return)
    _renderBmiGrade(outputs);
    // STEP 28-165: BMI 전용 적정 체중 범위(slug 조건부, 다른 계산기는 즉시 return)
    _renderBmiWeightRange(inputs);
    // STEP 28-166: BMI 전용 시각 게이지(slug 조건부, 다른 계산기는 즉시 return)
    _renderBmiGauge(outputs);

    var actions = d.getElementById("result-actions");
    if (actions) actions.classList.add("show");

    // D74 (CQ-12 §5.3): 법정 절사 미구현 caveat — GT 보유 계산기 결과에만 결과 notice로 표시.
    var _D74_SLUGS = ["severance-pay", "unemployment-benefit", "four-insurances", "연말정산_환급액_계산기", "loan-repayment-calculator"];
    if (_D74_SLUGS.indexOf(CFG.slug) >= 0) {
      if (!Array.isArray(outputs.notices)) outputs.notices = [];
      outputs.notices.push("본 계산 결과는 반올림·절사 기준에 따라 실제 고지·정산액과 몇 원 차이 날 수 있는 예상치입니다 (법정 절사 미적용).");
    }
    // Phase C: notices 표시
    renderNotices(outputs.notices);

    // Phase C: 계산 과정 step accordion
    renderSteps(outputs._detail || [], outputs._formula || "");

    // Phase D-1: article_content placeholder 치환
    updateArticlePlaceholders(inputs, outputs);
    // Phase D-3: 조건 기반 CTA 업데이트
    renderDynamicCta(inputs, outputs);
    // Phase D-4: 동적 FAQ 삽입
    renderDynamicFaq(inputs, outputs);

    // E-1: result_view 이벤트 — 횟수만 센다(AP-7.11). 결과 값은 보내지 않는다.
    if (w.smTrack) w.smTrack("result_view");

    // 기존 계산 상세 (detail-card) — steps-card와 중복 방지: steps-card 있으면 detail-card 숨김
    if (!d.getElementById("steps-card")) {
      var rows = [];
      (CFG.inputs || []).forEach(function (f) {
        var v = inputs[f.name];
        var disp = (f.type === "date") ? (v || "-") : (comma(num(v)) + (f.unit || ""));
        rows.push([f.label || f.name, disp]);
      });
      (outputs._detail || []).forEach(function (r) { rows.push([r.label, r.value]); });
      (CFG.outputs || []).forEach(function (o) {
        rows.push([o.label || o.key, comma(num(outputs[o.key])) + (o.unit || "")]);
      });
      if (CFG.show_detail !== false) {
        var host = d.getElementById("detail-rows");
        if (host) {
          host.innerHTML = rows.map(function (r) {
            return '<div class="sm-detail-row"><span class="sm-detail-label">' + esc(r[0]) +
              '</span><span class="sm-detail-value">' + esc(r[1]) + "</span></div>";
          }).join("");
          var dc = d.getElementById("detail-card"); if (dc) dc.style.display = "block";
        }
      }
    }
  }

  // Phase D-1: article_content 내 <span data-ph> 를 계산 결과로 치환
  function updateArticlePlaceholders(inputs, outputs) {
    d.querySelectorAll("[data-ph]").forEach(function (el) {
      var key = el.getAttribute("data-ph");
      if (el.getAttribute("data-ph-default") === null) el.setAttribute("data-ph-default", el.textContent);
      var fmt = el.getAttribute("data-fmt") || "text";
      // inputs 우선, 없으면 outputs 에서 읽기
      var raw = (outputs && outputs[key] != null) ? outputs[key]
              : (inputs  && inputs[key]  != null) ? inputs[key]
              : null;
      if (raw == null || raw === "" || raw === 0 && key !== "family_count") return;
      var display;
      if (fmt === "currency") {
        display = Math.round(num(raw)).toLocaleString() + "원";
      } else if (fmt === "currency_signed") {
        var n = Math.round(num(raw));
        display = (n >= 0 ? "+" : "") + n.toLocaleString() + "원";
      } else if (fmt === "number") {
        display = num(raw).toLocaleString();
      } else {
        display = String(raw);
      }
      el.textContent = display;
    });
  }

  // Phase D-3: SM_CTA_RULES 조건 평가 → #sm-result-cta 동적 업데이트
  function renderDynamicCta(inputs, outputs) {
    var host = d.getElementById("sm-result-cta");
    var rules = w.SM_CTA_RULES;
    if (!host || !rules) return;
    var matched = null;
    var ruleList = rules.rules || [];
    for (var i = 0; i < ruleList.length; i++) {
      try {
        var ok = (new Function("inputs", "outputs", "return !!(" + ruleList[i].condition + ");"))(inputs, outputs);
        if (ok) { matched = ruleList[i]; break; }
      } catch (e) { /* 조건 평가 실패 시 다음 룰 */ }
    }
    var rule = matched || rules.default;
    if (!rule) return;
    var linksHtml = (rule.links || []).map(function (l) {
      return '<a class="sm-result-cta-link" href="' + esc(l.href) + '">' + esc(l.label) + '</a>';
    }).join("");
    host.innerHTML =
      '<p class="sm-result-cta-text">' + esc(rule.text || "") + '</p>' +
      '<div class="sm-result-cta-links">' + linksHtml + '</div>';
  }

  // Phase D-4: SM_DYNAMIC_FAQ 조건 평가 → #sm-dynamic-faq 에 우선순위 순으로 삽입
  function renderDynamicFaq(inputs, outputs) {
    var host = d.getElementById("sm-dynamic-faq");
    var items = w.SM_DYNAMIC_FAQ;
    if (!host || !items || !items.length) return;
    // 우선순위(1→4) 정렬 후 조건 평가
    var sorted = items.slice().sort(function (a, b) { return (a.priority || 4) - (b.priority || 4); });
    var matched = [];
    sorted.forEach(function (item) {
      try {
        var ok = (new Function("inputs", "outputs", "return !!(" + item.condition + ");"))(inputs, outputs);
        if (ok) matched.push(item);
      } catch (e) { /* skip */ }
    });
    if (!matched.length) { host.innerHTML = ""; return; }
    var idx = 9000; // dynamic FAQ id prefix (정적 FAQ와 겹치지 않게)
    host.innerHTML = matched.map(function (item) {
      var bid = "faq-dyn-btn-" + idx;
      var aid = "faq-dyn-ans-" + (idx++);
      return '<div class="sm-faq-item sm-faq-dynamic">' +
        '<button class="sm-faq-q" id="' + bid + '" type="button" ' +
        'aria-expanded="false" aria-controls="' + aid + '" onclick="toggleFaq(this)">' +
        esc(item.q || "") +
        '<span class="sm-faq-icon" aria-hidden="true">+</span></button>' +
        '<div class="sm-faq-a" id="' + aid + '" hidden>' + esc(item.a || "") + '</div>' +
        '</div>';
    }).join("");
  }

  // E-1: calculate 호출 횟수 (retry 감지)
  var _calcCount = 0;

  // 공통 계산 진입점 — 계산기별 computeResult(inputs)만 교체하면 재사용
  function calculate() {
    _calcCount++;
    // E-1: calculator_submit (첫 번째) / retry_calculation (2번째~)
    if (w.smTrack) {
      w.smTrack(_calcCount > 1 ? "retry_calculation" : "calculator_submit", {});
    }
    clearFieldErrors();
    var inputs = collectInputs();
    var fieldErrors = _negativeFields();
    var outputs;
    try {
      outputs = (!fieldErrors.length && typeof w.computeResult === "function") ? w.computeResult(inputs) : null;
    } catch (e) { console.error(e); outputs = null; }
    
    // DEC-CQ13-05, DEC-CQ13-06: 구체적 오류 메시지
    var errorMessage = "";
    if (!outputs) {
      errorMessage = "입력값을 확인해주세요.";
    } else if (!isFinite(num(outputs[CFG.primaryOutput]))) {
      errorMessage = "계산 결과가 유효하지 않습니다. 입력값을 확인해주세요.";
    } else if (_hasNonFiniteNumericOutput(outputs)) {
      // 모든 계산기 공통 경로 — 특정 계산기(대출) 용어를 쓰지 않는다(D14).
      errorMessage = "계산 범위를 초과했습니다. 입력값을 줄여 다시 입력해 주세요.";
    } else if (outputs._error === "non_integer_term") {
      errorMessage = "상환 횟수는 정수 개월이어야 합니다. 대출 기간(년)을 조정해 주세요.";
    } else if (outputs._error === "invalid_input") {
      errorMessage = "입력값을 확인해주세요.";
    } else if (outputs._error === "overflow") {
      errorMessage = "계산 범위를 초과했습니다. 금액·금리·기간을 줄여 다시 입력해 주세요.";
    }
    
    if (errorMessage) {
      clearResult();
      if (!fieldErrors.length && (!outputs || outputs._error === "invalid_input")) fieldErrors = _rejectedFields(inputs);
      var errEl = d.getElementById("calc-error");
      if (!errEl) {
        errEl = d.createElement("p");
        errEl.id = "calc-error";
        errEl.style.cssText = "color:#DC2626;font-size:14px;margin-top:8px;font-weight:600;";
        var btn = d.querySelector(".sm-btn");
        if (btn && btn.parentNode) btn.parentNode.insertBefore(errEl, btn.nextSibling);
      }
      errEl.textContent = errorMessage;
      showFieldErrors(fieldErrors);
      return;
    }
    
    var errEl2 = d.getElementById("calc-error");
    if (errEl2) errEl2.textContent = "";
    renderResult(inputs, outputs);
    revealResult();
  }

  // 초기화: show_* 플래그 반영 + 기능 모듈 init
  function init() {
    if (CFG.show_adsense) toggleAll(".sm-adsense", true);
    if (CFG.show_cpa) toggleAll(".sm-cpa", true);
    hideActionIf("result_save", CFG.show_result_save === false);
    hideActionIf("share", CFG.show_share === false);
    hideActionIf("pwa", CFG.show_pwa === false);
    if (CFG.show_faq === false) hideEl("#faq-card");
    if (CFG.show_notice === false) hideEl(".sm-notice");
    if (CFG.show_related === false) hideEl("#related-card");
    if (CFG.show_article === false) hideEl(".sm-article");
    if (w.smInitNumberInputs) w.smInitNumberInputs();
    if (w.smInitPwa) w.smInitPwa();
  }

  function hideEl(sel) { var el = d.querySelector(sel); if (el) el.style.display = "none"; }
  function toggleAll(sel, on) { d.querySelectorAll(sel).forEach(function (el) { el.style.display = on ? "block" : "none"; }); }
  function hideActionIf(action, hide) {
    if (!hide) return;
    var b = d.querySelector('.sm-action-btn[data-action="' + action + '"]');
    if (b) b.style.display = "none";
  }

  w.calculate = calculate;
  w.smRenderResult = renderResult;
  // STEP 28-140: 계산기별 생성 코드(이 IIFE 바깥 전역 스코프에서 정의되는
  // computeResult 함수)가 pyRound()를 호출해야 하므로 명시적으로 전역에
  // 노출한다(기존 calculate/smRenderResult와 동일한 export 방식).
  w.pyRound = pyRound;
  if (d.readyState === "loading") d.addEventListener("DOMContentLoaded", init);
  else init();
})(window, document);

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


window.computeResult = function(inputs){
  var NP_RATE = 0.0475;
  var NP_MIN = 410000;
  var NP_MAX = 6590000;
  var NP_MIN_H1 = 400000;
  var NP_MAX_H1 = 6370000;
  var HI_RATE = 0.03595;
  var LTC_RATE = 0.1314;
  var EI_RATE = 0.009;
  var HI_MIN = 10080;
  var HI_MAX = 4591740;
  var LD_MAX = 20000000;
  var PER_PERSON = 1500000;
  var CREDIT_THRESHOLD = 1300000;
  var CREDIT_RATE_LOW = 0.55;
  var CREDIT_RATE_HIGH = 0.3;
  var CREDIT_BASE_HIGH = 715000;
  var STANDARD_CREDIT = 130000;
  var CHILD_ONE = 250000;
  var CHILD_TWO = 550000;
  var CHILD_MORE = 400000;
  var PENSION_SAVING_MAX = 6000000;
  var PENSION_TOTAL_MAX = 9000000;
  var PENSION_SALARY_LIMIT = 55000000;
  var PENSION_RATE_LOW_SALARY = 0.15;
  var PENSION_RATE = 0.12;
  var C = {"year":2026,"ld":[[5000000,70,0,0],[15000000,40,3500000,5000000],[45000000,15,7500000,15000000],[100000000,5,12000000,45000000],[null,2,14750000,100000000]],"tax":[[14000000,6,0],[50000000,15,1260000],[88000000,24,5760000],[150000000,35,15440000],[300000000,38,19940000],[500000000,40,25940000],[1000000000,42,35940000],[null,45,65940000]],"limits":[[33000000,740000,0,0,0],[70000000,740000,33000000,8,660000],[120000000,660000,70000000,500,500000],[null,500000,120000000,500,200000]],"birth":[0,300000,500000,700000]};
  function read(x) { var v = Number(x || 0); return isFinite(v) ? Math.round(v) : NaN; }
  function cut(a, n) { return (a - a % n) / n; }
  function won(v) { return v.toLocaleString() + "원"; }
  function clamp(v, lo, hi) { return Math.min(Math.max(v, lo), hi); }
  function row(rows, v) { return rows.filter(function (r) { return r[0] === null || v <= r[0]; })[0]; }
  var gross = read(inputs["total_salary"]), paid = read(inputs["paid_tax"]), family = read(inputs["family_count"]);
  var child = read(inputs["child_count"]), birth = read(inputs["birth_order"]), saving = read(inputs["pension_saving"]), irp = read(inputs["irp"]);
  var card = read(inputs["card_deduction"]), other = read(inputs["other_credit"]);
  if (!(gross > 0) || !(family >= 1)) { return null; }
  if (![paid, child, saving, irp, card, other].every(function (v) { return v >= 0; }) || !(C.birth[birth] >= 0)) { return null; }
  var out = {}; out.notices = [];

  // 소득에서 빼는 금액: 원 단위(q)와 10억분의 1원 단위(r)
  var UNIT = 1e9;
  function Sum() { this.q = 0; this.r = 0; }
  Sum.prototype.add = function (a, n) { this.q += cut(a, n); this.r += (a % n) * (UNIT / n); return this; };
  Sum.prototype.up = function () { return this.q + Math.ceil(this.r / UNIT); };
  Sum.prototype.near = function () { return this.q + Math.round(this.r / UNIT); };
  // 근로소득공제(제47조)
  var ld = row(C.ld, gross), ldCents = Math.min(ld[2] * 100 + (gross - ld[3]) * ld[1], LD_MAX * 100);
  // 국민연금(제51조의3): 월평균 급여에 상반기와 하반기의 기준소득월액 상·하한을 각각 적용
  var npYear = clamp(gross, NP_MIN_H1 * 12, NP_MAX_H1 * 12) + clamp(gross, NP_MIN * 12, NP_MAX * 12);
  var npRate = Math.round(NP_RATE * 10000), ltcRate = Math.round(LTC_RATE * 10000), eiRate = Math.round(EI_RATE * 1000);
  // 건강보험(월 상·하한 적용), 장기요양, 고용보험(제52조제1항)
  var hi = clamp(gross * Math.round(HI_RATE * 100000), HI_MIN * 12 * 100000, HI_MAX * 12 * 100000);
  function base() { return new Sum().add(ldCents, 100).add(npYear * npRate, 20000).add(family * PER_PERSON + card, 1); }
  function insurance(s) { return s.add(hi, 100000).add(hi * ltcRate, 1e9).add(gross * eiRate, 1000); }
  // 근로소득세액공제 한도(제59조제2항)
  var lim = row(C.limits, gross);
  var creditLimit = lim[3] ? Math.max(lim[1] - Math.ceil((gross - lim[2]) * lim[3] / 1000), lim[4]) : lim[1];
  // 자녀·출산(제59조의2), 연금계좌(제59조의3)
  var childCredit = child < 1 ? 0 : child === 1 ? CHILD_ONE : CHILD_TWO + (child - 2) * CHILD_MORE;
  childCredit += C.birth[birth];
  var savingUsed = Math.min(saving, PENSION_SAVING_MAX), pensionBase = Math.min(savingUsed + irp, PENSION_TOTAL_MAX);
  var pensionRate = Math.round((gross <= PENSION_SALARY_LIMIT ? PENSION_RATE_LOW_SALARY : PENSION_RATE) * 100);
  var pensionCredit = cut(pensionBase * pensionRate, 100);
  function settle(deducted, special) {
    var taxable = Math.max(0, gross - deducted.up());
    var t = row(C.tax, taxable), tax = Math.max(0, cut(taxable * t[1] - t[2] * 100, 100));
    var work = tax <= CREDIT_THRESHOLD ? cut(tax * Math.round(CREDIT_RATE_LOW * 100), 100)
      : CREDIT_BASE_HIGH + cut((tax - CREDIT_THRESHOLD) * Math.round(CREDIT_RATE_HIGH * 100), 100);
    work = Math.min(work, creditLimit);
    return { taxable: taxable, tax: tax, work: work, special: special,
             determined: Math.max(0, tax - work - childCredit - pensionCredit - special) };
  }
  // 둘 중 세금이 적은 쪽(같으면 보험료 공제)
  var a = settle(insurance(base()), other), b = settle(base(), STANDARD_CREDIT);
  var std = b.determined < a.determined, r = std ? b : a;
  var refund = paid - r.determined;
  var laborDed = Math.round(ldCents / 100), insDed = insurance(new Sum()).near(), npDed = new Sum().add(npYear * npRate, 20000).near();
  out["estimated_refund"] = refund;
  out["determined_tax"] = r.determined;
  out["total_with_local"] = refund + (refund < 0 ? -1 : 1) * cut(Math.abs(refund), 10);
  out._family = family;
  out._std_case = std ? 1 : 0;
  out._standard = STANDARD_CREDIT;
  out._other_excluded = std && other > 0 ? 1 : 0;
  out._pension_limit = saving > PENSION_SAVING_MAX || savingUsed + irp > PENSION_TOTAL_MAX ? 1 : 0;
  out._zero_case = r.determined === 0 ? 1 : 0;
  out._child_excluded = child > family - 1 ? 1 : 0;
  out._birth_case = birth > 0 && family < 2 ? 1 : 0;
  out._labor_ded = laborDed; out._personal_ded = family * PER_PERSON;
  out._np_ded = npDed; out._ins_ded = insDed; out._taxable = r.taxable; out._gross_tax = r.tax;
  out._work_credit = r.work; out._child_credit = childCredit;
  out._pension_base = pensionBase; out._pension_rate = pensionRate / 100; out._pension_credit = pensionCredit;
  out._special = r.special;
  out._detail = [
    { label: "①총급여", value: won(gross) },
    { label: "②근로소득공제", value: won(laborDed) },
    { label: "③인적공제", value: won(family * PER_PERSON) + " (" + family + "명, 본인 포함)" },
    { label: "④국민연금 공제", value: won(npDed) },
    { label: "⑤건강·장기요양·고용보험 공제", value: std ? "0원 (표준세액공제 선택)" : won(insDed) },
    { label: "⑥신용카드 등 소득공제", value: won(card) },
    { label: "⑦과세표준", value: won(r.taxable) },
    { label: "⑧산출세액", value: won(r.tax) },
    { label: "⑨근로소득세액공제", value: won(r.work) },
    { label: "⑩자녀·출산 세액공제", value: won(childCredit) },
    { label: "⑪연금계좌 세액공제", value: won(pensionCredit) },
    { label: std ? "⑫표준세액공제" : "⑫의료비 등 세액공제", value: won(r.special) },
    { label: "⑬결정세액", value: won(r.determined) },
    { label: "⑭기납부세액", value: won(paid) }
  ];
  out.notices.push(C.year + "년 귀속 기준입니다. 보험료는 총급여를 12로 나눈 금액과 그해 요율로 어림하므로 원천징수영수증과 다를 수 있습니다.");
  out._formula = C.year + "년 귀속 기준: 총급여 " + won(gross) + " → 과세표준 " + won(r.taxable) + " → 산출세액 " + won(r.tax)
    + " → 결정세액 " + won(r.determined) + " → " + (refund >= 0 ? "환급 " + won(refund) : "추가납부 " + won(-refund));
  return out;
};

window.SM_PAGE = {"version": 3, "basis": "2027년 1월 1일 ~ 2027년 12월 31일 · 2026년에 받은 월급 기준", "inputs": {"total_salary": {"example": 40000000}, "family_count": {"example": 3}, "paid_tax": {"example": 1200000, "empty_text": "없음"}, "child_count": {"example": 1, "default": 0}, "birth_order": {"default": 0, "advanced": true}, "pension_saving": {"empty_text": "없음", "advanced": true}, "irp": {"empty_text": "없음", "advanced": true}, "card_deduction": {"empty_text": "없음", "advanced": true}, "other_credit": {"empty_text": "없음", "advanced": true}}, "result": {"headline": {"value": "estimated_refund", "kind": "direction", "positive": "돌려받을 소득세", "negative": "더 낼 소득세", "zero": "돌려받거나 더 낼 소득세가 없습니다", "note": "지방소득세를 더하기 전 금액입니다"}, "status": [{"when": [{"field": "paid_tax", "lte": 0}, {"field": "determined_tax", "gt": 0}], "text": "이미 낸 소득세를 넣지 않아 1년 세금 전부가 더 낼 금액으로 나왔습니다."}, {"when": {"field": "_std_case", "eq": 1}, "text": "보험료 공제를 받는 것보다 표준세액공제 {_standard|won}을 받는 쪽이 세금이 적어 그쪽으로 계산했습니다."}, {"when": {"field": "_other_excluded", "eq": 1}, "text": "표준세액공제를 받으면 의료비 등 세액공제를 함께 받을 수 없어, 넣은 {other_credit}은 계산에서 뺐습니다."}, {"when": {"field": "_pension_limit", "eq": 1}, "text": "연금 납입액이 한도를 넘어 {_pension_base|won}까지만 계산했습니다."}, {"when": {"field": "_zero_case", "eq": 1}, "text": "공제를 빼고 나면 낼 소득세가 없습니다. 이미 낸 소득세보다 많이 돌려받을 수는 없습니다."}, {"when": {"field": "_birth_case", "eq": 1}, "text": "2026년에 낳거나 입양한 자녀도 기본공제 인원에 넣어야 합니다. 인원을 확인해 주세요."}], "breakdown": {"sum": false, "items": [{"value": "determined_tax", "label": "1년 소득세(결정세액)"}, {"value": "total_with_local", "label": "지방소득세까지 더한 금액", "format": "abs"}]}, "steps": [{"label": "소득에서 빼는 금액", "text": "근로소득공제 {_labor_ded|won}, 기본공제 {_personal_ded|won}({_family}명), 국민연금 {_np_ded|won}"}, {"when": {"field": "_std_case", "eq": 0}, "label": "보험료 공제", "text": "건강·장기요양·고용보험료 {_ins_ded|won}"}, {"when": {"field": "_std_case", "eq": 1}, "label": "보험료 공제", "text": "표준세액공제를 받으므로 빼지 않음"}, {"when": {"field": "card_deduction", "gt": 0}, "label": "신용카드 등 소득공제", "text": "{card_deduction}"}, {"label": "세금을 매기는 금액(과세표준)", "text": "총급여 {total_salary}에서 위 금액을 빼면 {_taxable|won}"}, {"label": "산출세액", "text": "과세표준 {_taxable|won}에 소득세율을 적용하면 {_gross_tax|won}"}, {"label": "근로소득세액공제", "text": "{_work_credit|won}"}, {"when": {"field": "_child_credit", "gt": 0}, "label": "자녀와 출산 세액공제", "text": "{_child_credit|won}"}, {"when": {"field": "_pension_credit", "gt": 0}, "label": "연금 세액공제", "text": "{_pension_base|won} × {_pension_rate|percent} → {_pension_credit|won}"}, {"when": {"field": "_std_case", "eq": 1}, "label": "표준세액공제", "text": "{_special|won}"}, {"when": [{"field": "_std_case", "eq": 0}, {"field": "_special", "gt": 0}], "label": "의료비 등 세액공제", "text": "{_special|won}"}, {"label": "1년 소득세(결정세액)", "text": "산출세액에서 세액공제를 모두 빼면 {determined_tax}"}, {"when": {"field": "estimated_refund", "gte": 0}, "label": "돌려받을 소득세", "text": "이미 낸 {paid_tax} − {determined_tax} = {estimated_refund}"}, {"when": {"field": "estimated_refund", "lt": 0}, "label": "더 낼 소득세", "text": "{determined_tax} − 이미 낸 {paid_tax} = {estimated_refund|abs}"}, {"label": "지방소득세까지 더한 금액", "text": "지방소득세도 소득세의 10분의 1만큼 함께 정산해 {total_with_local|abs}"}, {"label": "끝수", "text": "과세표준과 세금은 원 단위 아래를 버립니다."}], "unavailable": [{"when": {"field": "_child_excluded", "eq": 1}, "text": "자녀 수 {child_count}에 본인을 더하면 기본공제 인원 {_family}명보다 많습니다. 자녀도 기본공제 인원에 넣어 주세요."}], "premises": ["총급여 {total_salary}, 본인을 포함해 {family_count}, 자녀세액공제 대상 {child_count}", "연금저축 {pension_saving}, IRP {irp}", "한 회사에서 1년 내내 일한 경우", "보험료는 월급이 매달 같다고 보고 어림한 금액", "경로우대·장애인·한부모 추가공제, 주택자금 공제, 중소기업 취업자 감면은 넣지 않음"], "caution": "예상 금액입니다. 실제 보험료와 회사에 낸 공제 자료에 따라 다를 수 있습니다."}, "compare": {"title": "공제가 늘어나면", "note": "나머지 입력은 그대로 두고 한 가지만 더한 결과입니다.", "cases": [{"label": "기본공제 가족이 1명 많을 때", "add": {"family_count": 1}}, {"label": "연금저축을 300만 원 더 넣었을 때", "add": {"pension_saving": 3000000}}, {"label": "신용카드 등 소득공제가 100만 원 많을 때", "add": {"card_deduction": 1000000}}]}};
