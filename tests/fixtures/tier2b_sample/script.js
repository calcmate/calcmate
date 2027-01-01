window.computeResult = function(inputs) {
  var MONTHS = {army:18, marine:18, navy:20, air_force:21, social_service:21};
  var enlistmentStr = inputs["enlistment_date"];
  var branch = inputs["branch"];
  if (!enlistmentStr || !branch || !MONTHS[branch]) { return {_error: "invalid_input"}; }
  function parseDate(s) {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(s)) { return null; }
    var d = new Date(s + "T00:00:00Z");
    if (isNaN(d.getTime())) { return null; }
    return d;
  }
  function pad(n) { return n < 10 ? "0" + n : "" + n; }
  function daysInMonth(y, m) { return new Date(Date.UTC(y, m + 1, 0)).getUTCDate(); }
  function addMonths(d, n) {
    var y = d.getUTCFullYear();
    var m = d.getUTCMonth() + n;
    var ny = y + Math.floor(m / 12);
    var nm = ((m % 12) + 12) % 12;
    var nd = Math.min(d.getUTCDate(), daysInMonth(ny, nm));
    return new Date(Date.UTC(ny, nm, nd));
  }
  function fmt(d) {
    return d.getUTCFullYear() + "-" + pad(d.getUTCMonth() + 1) + "-" + pad(d.getUTCDate());
  }
  var en = parseDate(enlistmentStr);
  if (!en) { return {_error: "invalid_date"}; }
  var m = MONTHS[branch];
  var cand = addMonths(en, m);
  var dc;
  if (cand.getUTCDate() === en.getUTCDate()) {
    // 해당일이 존재하는 경우: 만료일 = 해당일의 전날 (민법 제160조 제2항)
    dc = new Date(cand.getTime());
    dc.setUTCDate(dc.getUTCDate() - 1);
  } else {
    // 해당일이 없는 경우(말일 클램프): 만료일 = 해당 월의 말일 (민법 제160조 제3항)
    dc = cand;
  }
  var total = Math.round((dc.getTime() - en.getTime()) / 86400000) + 1;
  var out = {
    discharge_date: fmt(dc),
    total_days: total,
  };
  var refStr = inputs["reference_date"];
  if (refStr) {
    var ref = parseDate(refStr);
    if (ref) {
      var remaining = Math.round((dc.getTime() - ref.getTime()) / 86400000);
      var served = Math.min(Math.max(0, Math.round((ref.getTime() - en.getTime()) / 86400000)), total);
      var progress = Math.min(100, Math.max(0, Math.round(served / total * 100)));
      out.remaining_days = remaining;
      out.progress_pct = progress;
    }
  }
  return out;
};

var MONTHS = {army:18, marine:18, navy:20, air_force:21, social_service:21};
var NAMES = {army:'육군', marine:'해병대', navy:'해군', air_force:'공군', social_service:'사회복무요원'};

function calculate(){
  var s = document.getElementById('enlistment_date').value;
  var b = document.getElementById('branch').value;
  if (!s) { alert('입영일을 선택해 주세요.'); return; }
  // 한국 날짜(UTC+9). UTC 날짜를 쓰면 0시~9시에 어제로 잡힌다.
  var today = new Date(Date.now() + 9 * 60 * 60 * 1000).toISOString().slice(0,10);
  var res = window.computeResult({ enlistment_date: s, branch: b, reference_date: today });
  if (!res || res._error) { alert('입력값을 확인해 주세요.'); return; }
  function fmt(d){ return d.getUTCFullYear()+'년 '+(d.getUTCMonth()+1)+'월 '+d.getUTCDate()+'일'; }
  var dc = new Date(res.discharge_date + 'T00:00:00Z');
  document.getElementById('discharge_date').textContent = fmt(dc);
  document.getElementById('service_period').textContent = NAMES[b] + ' ' + MONTHS[b] + '개월';
  var rem = res.remaining_days;
  document.getElementById('remaining_days').textContent = rem > 0 ? 'D-' + rem : rem === 0 ? 'D-Day (오늘 전역)' : '전역 완료';
  document.getElementById('progress_pct').textContent = res.progress_pct + '%';
  document.getElementById('progress_fill').style.width = res.progress_pct + '%';
  document.getElementById('result').style.display = 'block';
}
