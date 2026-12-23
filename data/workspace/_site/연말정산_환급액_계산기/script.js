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
      return !_accepts(probe);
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


window.computeResult = function(inputs){
  var total_salary = inputs["total_salary"] || 0;
  var family_count  = inputs["family_count"]  || 1;
  var paid_tax = inputs["paid_tax"] || 0;
  if (!(total_salary > 0) || !isFinite(total_salary) || paid_tax < 0 || !isFinite(paid_tax)) { return null; }
  family_count = Math.max(1, Math.round(family_count));
  var out = {};
  out.notices = [];
  var NP_RATE=0.0475; var NP_MIN=410000; var NP_MAX=6590000;
  var HI_RATE=0.03595; var LTC_RATE=0.1314; var EI_RATE=0.009;
  var HI_MIN=10080; var HI_MAX=4591740;
  var LD_MAX=20000000; var PER_PERSON=1500000;
  var CREDIT_THRESHOLD=1300000;
  var CREDIT_RATE_LOW=0.55; var CREDIT_RATE_HIGH=0.3;
  var CREDIT_BASE_HIGH=715000;
  var LD_TBL=[{lim:5000000,rate:0.7,base:0,prev:0},{lim:15000000,rate:0.4,base:3500000,prev:5000000},{lim:45000000,rate:0.15,base:7500000,prev:15000000},{lim:100000000,rate:0.05,base:12000000,prev:45000000},{lim:Infinity,rate:0.02,base:14750000,prev:100000000}];
  function laborDeduction(s) {
    for (var i=0;i<LD_TBL.length;i++) {
      if (s <= LD_TBL[i].lim) {
        return Math.min(LD_TBL[i].base + (s - LD_TBL[i].prev) * LD_TBL[i].rate, LD_MAX);
      }
    }
    return LD_MAX;
  }
  var TAX_TBL=[{lim:14000000,rate:0.06,ded:0},{lim:50000000,rate:0.15,ded:1260000},{lim:88000000,rate:0.24,ded:5760000},{lim:150000000,rate:0.35,ded:15440000},{lim:300000000,rate:0.38,ded:19940000},{lim:500000000,rate:0.4,ded:25940000},{lim:1000000000,rate:0.42,ded:35940000},{lim:Infinity,rate:0.45,ded:65940000}];
  function incomeTax(t) {
    if (t <= 0) { return 0; }
    for (var i=0;i<TAX_TBL.length;i++) {
      if (t <= TAX_TBL[i].lim) {
        return Math.max(0, Math.round(t * TAX_TBL[i].rate - TAX_TBL[i].ded));
      }
    }
    return Math.max(0, Math.round(t * 0.45 - 65940000));
  }
  var TCL_TBL=[{sm:33000000,fx:740000,rr:null,ba:null,rf:null,fl:null},{sm:70000000,fx:null,rr:0.008,ba:740000,rf:33000000,fl:660000},{sm:120000000,fx:null,rr:0.5,ba:660000,rf:70000000,fl:500000},{sm:Infinity,fx:null,rr:0.5,ba:500000,rf:120000000,fl:200000}];
  function creditLimit(s) {
    for (var i=0;i<TCL_TBL.length;i++) {
      if (s <= TCL_TBL[i].sm) {
        if (TCL_TBL[i].fx !== null) { return TCL_TBL[i].fx; }
        return Math.max(TCL_TBL[i].ba - (s - TCL_TBL[i].rf) * TCL_TBL[i].rr, TCL_TBL[i].fl);
      }
    }
    return 200000;
  }
  function earnedCredit(gt) {
    if (gt <= CREDIT_THRESHOLD) { return Math.round(gt * CREDIT_RATE_LOW); }
    return Math.round(CREDIT_BASE_HIGH + (gt - CREDIT_THRESHOLD) * CREDIT_RATE_HIGH);
  }
  var gross = total_salary;
  var labor_ded = Math.round(laborDeduction(gross));
  var labor_income = gross - labor_ded;
  var personal_ded = Math.min(family_count * PER_PERSON, labor_income);
  var monthly = gross / 12;
  var np_base = Math.min(Math.max(monthly, NP_MIN), NP_MAX);
  var np_m  = np_base  * NP_RATE;
  var hi_raw = monthly * HI_RATE;
  var hi_m  = Math.min(Math.max(hi_raw, HI_MIN), HI_MAX);
  var hi_cap = (hi_raw < HI_MIN) ? "min" : ((hi_raw > HI_MAX) ? "max" : "");
  var ltc_m = hi_m     * LTC_RATE;
  var ei_m  = monthly  * EI_RATE;
  var ins_ded = Math.round((np_m + hi_m + ltc_m + ei_m) * 12);
  var taxable = Math.max(0, labor_income - personal_ded - ins_ded);
  var gross_tax = incomeTax(Math.round(taxable));
  var raw_credit = earnedCredit(gross_tax);
  var cl = Math.round(creditLimit(gross));
  var tax_credit = Math.min(raw_credit, cl);
  var determined = Math.max(0, gross_tax - tax_credit);
  var local_tax = Math.round(determined * 0.10);
  var refund = Math.round(paid_tax) - determined;
  out["estimated_refund"] = refund;
  out._detail = [
    {label:"①총급여",                value:gross.toLocaleString()+"원"},
    {label:"②근로소득공제",           value:labor_ded.toLocaleString()+"원 차감"},
    {label:"③근로소득금액",           value:labor_income.toLocaleString()+"원"},
    {label:"④인적공제",              value:(-personal_ded).toLocaleString()+"원 ("+family_count+"명, 본인 포함)"},
    {label:"⑤4대보험공제(연간)",      value:(-ins_ded).toLocaleString()+"원"},
    {label:"⑥과세표준",              value:Math.round(taxable).toLocaleString()+"원"},
    {label:"⑦산출세액",              value:gross_tax.toLocaleString()+"원"},
    {label:"⑧근로소득세액공제",       value:(-tax_credit).toLocaleString()+"원"},
    {label:"⑨결정세액",              value:determined.toLocaleString()+"원"},
    {label:"⑩지방소득세(10%, 환급액 미반영)", value:local_tax.toLocaleString()+"원"},
    {label:"⑪기납부세액",            value:Math.round(paid_tax).toLocaleString()+"원"},
  ];
  if (hi_cap === "min") {
    out.notices.push("2026년 보수월액 기준 건강보험료(" + Math.round(hi_raw).toLocaleString() + "원)가 월 하한(" + HI_MIN.toLocaleString() + "원)보다 낮아 하한을 적용했습니다(보건복지부고시 제2025-222호).");
  } else if (hi_cap === "max") {
    out.notices.push("2026년 보수월액 기준 건강보험료(" + Math.round(hi_raw).toLocaleString() + "원)가 월 상한(" + HI_MAX.toLocaleString() + "원)보다 높아 상한을 적용했습니다(보건복지부고시 제2025-222호).");
  }
  out.notices.push("4대보험료는 2026년 귀속 기준 요율로 자동 계산한 예상값이며 실제 원천징수영수증과 차이가 있을 수 있습니다.");
  out.notices.push("4대보험료 공제는 소득세법 제51조의3(연금보험료)·제52조(보험료)에 따라 근로자 부담분을 반영했으며, 국민연금은 2026년 7월~2027년 6월 기준소득월액 상·하한(410,000원~6,590,000원)을 월평균 급여에 적용한 예상치입니다. 2026년 1~6월 종전 상·하한(400,000원~6,370,000원)과는 차이가 날 수 있습니다.");
  out.notices.push("본 계산은 소득세법 제137조에 따른 연말정산 중 근로소득공제(제47조)·기본공제(제50조)·4대보험공제(제51조의3·제52조)·근로소득세액공제(제59조)만 반영하며, 의료비·교육비·신용카드·연금저축·자녀세액공제·표준세액공제 등 추가 공제는 반영하지 않습니다.");
  out.notices.push("인적공제는 본인을 포함한 인원수 1명당 연 150만원(소득세법 제50조)으로 계산하며, 경로우대·장애인·부녀자·한부모 추가공제는 반영하지 않습니다.");
  out.notices.push("지방소득세(결정세액의 10%)는 계산 내역에 표시하며 예상 환급액에는 포함하지 않습니다. 실제 연말정산에서는 소득세와 지방소득세를 함께 정산합니다.");
  out.notices.push("기납부 세액에는 근로소득에 대해 이미 원천징수된 소득세를 입력하세요(지방소득세 제외).");
  out.notices.push("본 계산 결과는 참고용 예상치이며, 실제 연말정산 결과는 국세청 홈택스 및 회사 정산 결과와 다를 수 있습니다.");
  if (refund >= 0) {
    out.notices.push("환급 예상: 기납부세액이 결정세액보다 " + refund.toLocaleString() + "원 많아 환급될 것으로 보입니다.");
  } else {
    out.notices.push("추가납부 예상: 결정세액이 기납부세액보다 " + (-refund).toLocaleString() + "원 많아 추가 납부가 필요할 것으로 보입니다.");
    out._display = {estimated_refund: {label: "예상 추가납부세액", value: -refund}};
  }
  out._formula = "2026년 귀속 기준: 총급여 "+gross.toLocaleString()+"원 → 과세표준 "+Math.round(taxable).toLocaleString()+"원 → 산출세액 "+gross_tax.toLocaleString()+"원 → 결정세액 "+determined.toLocaleString()+"원 → "+(refund>=0?"환급 "+refund.toLocaleString()+"원":"추가납부 "+(-refund).toLocaleString()+"원");
  return out;
};

window.SM_CTA_RULES = {"default": {"text": "절세 방법이 궁금하다면", "links": [{"label": "연말정산 계산 방법", "href": "/blog/연말정산_환급액_계산기/"}, {"label": "전체 계산기", "href": "/"}], "analytics": "cta_yt_default"}, "rules": [{"condition": "outputs.estimated_refund > 0", "text": "환급금이 예상됩니다! 공제 항목을 더 챙겨 보세요", "links": [{"label": "연말정산 계산 방법", "href": "/blog/연말정산_환급액_계산기/"}, {"label": "4대보험 확인하기", "href": "../four-insurances/"}], "analytics": "cta_yt_refund"}, {"condition": "outputs.estimated_refund < 0", "text": "추가납부가 예상됩니다. 공제 항목을 확인하세요", "links": [{"label": "연말정산 계산 방법", "href": "/blog/연말정산_환급액_계산기/"}, {"label": "전체 계산기", "href": "/"}], "analytics": "cta_yt_additional"}]};
window.SM_DYNAMIC_FAQ = [{"priority": 2, "condition": "(outputs.notices||[]).some(function(n){return n.indexOf('상한')>=0 || n.indexOf('하한')>=0;})", "q": "4대보험료에도 상한과 하한이 있나요?", "a": "국민연금은 기준소득월액 하한(410,000원)과 상한(6,590,000원) 사이에서 계산합니다. 건강보험은 근로자가 내는 월 보험료에 하한(10,080원)과 상한(4,591,740원)이 있습니다. 고용보험에는 상한과 하한이 없습니다."}, {"priority": 3, "condition": "outputs.estimated_refund > 0", "q": "환급금은 언제 받을 수 있나요?", "a": "2월 말 연말정산 완료 후 3월 급여일에 환급금이 지급되는 것이 일반적입니다. 회사마다 지급 시기가 다를 수 있으며, 직접 신고한 경우 5월 종합소득세 신고 후 환급됩니다."}, {"priority": 3, "condition": "outputs.estimated_refund < 0", "q": "추가납부액을 줄이려면 어떻게 해야 하나요?", "a": "연금저축·IRP·의료비·교육비·기부금 등 세액공제 항목을 최대한 활용하면 결정세액을 낮출 수 있습니다. 연간 계획적인 공제 항목 관리가 중요합니다."}];
