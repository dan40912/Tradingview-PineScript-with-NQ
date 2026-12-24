// 時間、交易日、換月。
function nthSunday(y, mon, n) { return 1 + ((7 - new Date(Date.UTC(y, mon, 1)).getUTCDay()) % 7) + 7 * (n - 1); }
function etOffsetMin(ms) {
    const y = new Date(ms).getUTCFullYear();
    return ms >= Date.UTC(y, 2, nthSunday(y, 2, 2), 7) && ms < Date.UTC(y, 10, nthSunday(y, 10, 1), 6) ? -240 : -300;
}
const ymdOf = (t) => t.getUTCFullYear() * 10000 + (t.getUTCMonth() + 1) * 100 + t.getUTCDate();
function etOf(ms) { const t = new Date(ms + etOffsetMin(ms) * 60000); return { ymd: ymdOf(t), m: t.getUTCHours() * 60 + t.getUTCMinutes() }; }
const tradeKey = (ms) => ymdOf(new Date(ms + etOffsetMin(ms) * 60000 + 6 * 3600000));   // 美東 18:00 起算
const hhmm = (ms) => { const m = etOf(ms).m; return String(Math.floor(m / 60)).padStart(2, "0") + ":" + String(m % 60).padStart(2, "0"); };
const dash = (k) => { const s = String(k); return `${s.slice(0, 4)}-${s.slice(4, 6)}-${s.slice(6)}`; };
// 換月：3／6／9／12 月第三個星期五當週的星期二
const CODE = { 3: "H", 6: "M", 9: "U", 12: "Z" };
function rollDay(y, mon) {
    const fri = 1 + ((5 - new Date(Date.UTC(y, mon - 1, 1)).getUTCDay() + 7) % 7) + 14;
    return y * 10000 + mon * 100 + fri - 3;
}
const isRoll = (k) => { const y = Math.floor(k / 10000), m = Math.floor(k / 100) % 100; return !!CODE[m] && rollDay(y, m) === k; };
function frontContract(k) {   // 例如 20261223 → H27
    let y = Math.floor(k / 10000), m = Math.ceil((Math.floor(k / 100) % 100) / 3) * 3;
    if (k >= rollDay(y, m)) { m += 3; if (m > 12) { m = 3; y += 1; } }
    return CODE[m] + String(y % 100).padStart(2, "0");
}
function rollKey(k) {   // k 當天或之後的第一個換月日
    let y = Math.floor(k / 10000), m = Math.ceil((Math.floor(k / 100) % 100) / 3) * 3;
    while (rollDay(y, m) < k) { m += 3; if (m > 12) { m = 3; y += 1; } }
    return rollDay(y, m);
}
module.exports = { etOf, tradeKey, hhmm, dash, isRoll, rollDay, frontContract, rollKey, etOffsetMin };
