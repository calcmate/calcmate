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
