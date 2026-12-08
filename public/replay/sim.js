// 看盤考試：撮合引擎（頁面和測試共用）。研究用途，不是投資建議。
//
// 價格路徑：歷史資料只有 1 分K，分鐘內的走法用慣例重建：
//   收紅（收 ≥ 開）：開 → 低 → 高 → 收；收黑：開 → 高 → 低 → 收。
// 成交規則：
//   市價：買在 ask（最後價 + 1 tick），賣在 bid（最後價）。
//   限價：價格碰到限價就成交，成交價＝限價；跳空越過時用開盤價（對你有利）。
//   停損單（含止損）：價格碰到觸發價就成交，成交價＝觸發價；跳空越過時用開盤價（對你不利）。
// 部位：單一淨部位（期貨），止盈（限價）和止損（停損單）掛在部位上，數量自動跟著部位。
(function (root) {
  const TICK = 0.25;
  const INST = {
    NQ: { name: "NQ", label: "E-mini Nasdaq-100", pt: 20, commSide: 2.25 },
    MNQ: { name: "MNQ", label: "Micro E-mini Nasdaq-100", pt: 2, commSide: 0.75 },
  };
  const snap = p => Math.round(p / TICK) * TICK;

  function decode(day) {
    const b = day.base;
    return day.bars.map(r => ({ m: r[0], o: b + r[1] / 4, h: b + r[2] / 4, l: b + r[3] / 4, c: b + r[4] / 4, v: r[5] }));
  }

  // 一根 K 棒的價格路徑：[{p, gap}]，第一點是開盤（gap=true 表示和前一根收盤之間是跳空）
  function barPath(bar, n) {
    n = Math.max(4, n || 24);
    const pts = bar.c >= bar.o ? [bar.o, bar.l, bar.h, bar.c] : [bar.o, bar.h, bar.l, bar.c];
    const segs = [Math.abs(pts[1] - pts[0]), Math.abs(pts[2] - pts[1]), Math.abs(pts[3] - pts[2])];
    const tot = segs.reduce((a, b) => a + b, 0) || 1;
    const out = [{ p: bar.o, gap: true, f: 0 }];
    let used = 0;
    for (let s = 0; s < 3; s++) {
      const k = Math.max(1, Math.round((n - 1) * segs[s] / tot));
      for (let j = 1; j <= k; j++) out.push({ p: snap(pts[s] + (pts[s + 1] - pts[s]) * j / k), gap: false });
      used += k;
    }
    out.forEach((q, i) => (q.f = i / (out.length - 1)));
    return out;
  }

  function create(opts) {
    const o = Object.assign({ inst: "NQ", maxLoss: 3000, comm: null }, opts || {});
    const S = {
      inst: o.inst, maxLoss: o.maxLoss, comm: o.comm || { NQ: INST.NQ.commSide, MNQ: INST.MNQ.commSide },
      last: null, t: null, pos: { qty: 0, avg: 0, tp: null, sl: null, t: null }, orders: [], fills: [], closed: [],
      realized: 0, commPaid: 0, locked: false, lockReason: "", seq: 1, peak: 0, maxDD: 0, events: [],
    };
    const pt = () => INST[S.inst].pt;
    const bid = () => S.last;
    const ask = () => S.last + TICK;
    const ev = (text, kind) => { S.events.push({ t: S.t, text, kind: kind || "" }); };

    function unrealized() {
      const q = S.pos.qty; if (!q || S.last == null) return 0;
      const mark = q > 0 ? bid() : ask();
      return (mark - S.pos.avg) * q * pt();
    }
    const dayPnl = () => S.realized - S.commPaid + unrealized();

    function applyFill(side, qty, price, why, order = null) {
      const c = S.comm[S.inst] * qty;
      S.commPaid += c;
      const fill = { id: S.seq++, t: S.t, side, qty, price, inst: S.inst, comm: c, why };
      S.fills.push(fill);
      o.onFill?.(fill, order, S.pos);
      const p = S.pos; const signed = side * qty;
      if (p.qty === 0 || Math.sign(p.qty) === side) {               // 開倉或加碼
        const nq = p.qty + signed;
        p.avg = p.qty === 0 ? price : (p.avg * Math.abs(p.qty) + price * qty) / Math.abs(nq);
        if (p.qty === 0) p.t = S.t;
        p.qty = nq;
        return;
      }
      const closeQty = Math.min(qty, Math.abs(p.qty));               // 減碼／平倉／反手
      const pnl = (price - p.avg) * Math.sign(p.qty) * closeQty * pt();
      S.realized += pnl;
      S.closed.push({ id: S.seq++, inst: S.inst, side: Math.sign(p.qty), qty: closeQty, entry: p.avg, exit: price, tIn: p.t, tOut: S.t, pnl, comm: S.comm[S.inst] * closeQty * 2, why });
      p.qty += Math.sign(signed) * closeQty;
      const rest = qty - closeQty;
      if (p.qty === 0) { p.avg = 0; p.tp = null; p.sl = null; p.t = null; }
      if (rest > 0) { p.qty = side * rest; p.avg = price; p.t = S.t; p.tp = null; p.sl = null; }
    }

    function setBracket(tpPts, slPts) {
      const p = S.pos; if (!p.qty) return;
      const d = Math.sign(p.qty);
      if (tpPts) p.tp = snap(p.avg + d * tpPts);
      if (slPts) p.sl = snap(p.avg - d * slPts);
    }

    function fillOrder(ord, price) {
      S.orders = S.orders.filter(x => x !== ord);
      const wasFlat = S.pos.qty === 0 || Math.sign(S.pos.qty) !== ord.side;
      applyFill(ord.side, ord.qty, price, ord.type === "MKT" ? "市價" : ord.type === "LMT" ? "限價" : "停損單", ord);
      ev(`${ord.side > 0 ? "買" : "賣"} ${ord.qty} ${S.inst} ${ord.type === "MKT" ? "市價" : ord.type === "LMT" ? "限價" : "停損單"}成交 ${price.toFixed(2)}`, "fill");
      if (S.pos.qty && (ord.tpPts || ord.slPts) && (wasFlat || !S.pos.tp && !S.pos.sl)) setBracket(ord.tpPts, ord.slPts);
    }

    function lock(reason) {
      if (S.locked) return;
      flatten("觸及每日最大停損");
      S.locked = true; S.lockReason = reason; ev(reason, "lock");
    }

    function flatten(why) {
      S.orders = [];
      const q = S.pos.qty; if (!q) return;
      const side = -Math.sign(q);
      applyFill(side, Math.abs(q), side > 0 ? ask() : bid(), why || "全部平倉");
      ev(`${why || "全部平倉"}：${side > 0 ? "買" : "賣"} ${Math.abs(q)} @ ${(side > 0 ? ask() : bid()).toFixed(2)}`, "fill");
    }

    // 價格從 prev 走到 p（gap=true 時是跳空）
    function tick(p, t, gap) {
      const prev = S.last == null ? p : S.last;
      S.last = p; S.t = t;
      const lo = Math.min(prev, p), hi = Math.max(prev, p);
      const touched = lv => lv >= lo && lv <= hi;
      // 部位止損先於止盈
      const P = S.pos;
      if (P.qty) {
        const d = Math.sign(P.qty);
        if (P.sl != null && (d > 0 ? p <= P.sl : p >= P.sl) && (gap || touched(P.sl))) {
          const px = gap ? p : P.sl; const q = Math.abs(P.qty);
          applyFill(-d, q, px, "止損"); ev(`止損 ${q} @ ${px.toFixed(2)}`, "sl");
        } else if (P.tp != null && (d > 0 ? p >= P.tp : p <= P.tp) && (gap || touched(P.tp))) {
          const px = gap ? p : P.tp; const q = Math.abs(P.qty);
          applyFill(-d, q, px, "止盈"); ev(`止盈 ${q} @ ${px.toFixed(2)}`, "tp");
        }
      }
      for (const ord of S.orders.slice()) {
        if (S.locked) break;
        if (ord.type === "MKT") { fillOrder(ord, ord.side > 0 ? ask() : bid()); continue; }
        const hit = ord.side > 0 ? (ord.type === "LMT" ? p <= ord.price : p >= ord.price) : (ord.type === "LMT" ? p >= ord.price : p <= ord.price);
        if (!hit) continue;
        if (!gap && !touched(ord.price)) continue;
        fillOrder(ord, gap ? p : ord.price);
      }
      const eq = dayPnl();
      S.peak = Math.max(S.peak, eq); S.maxDD = Math.max(S.maxDD, S.peak - eq);
      if (!S.locked && eq <= -S.maxLoss) lock(`今天虧損到 −$${Math.abs(Math.round(eq)).toLocaleString("en-US")}，觸及每日最大停損 −$${S.maxLoss}，已全部平倉並停止交易`);
    }

    function place(side, type, qty, price, tpPts, slPts) {
      if (S.locked) return { ok: false, why: "今天已觸及每日最大停損，不能再下單" };
      qty = Math.max(1, Math.floor(qty || 1));
      if (type !== "MKT") {
        price = snap(price);
        if (!(price > 0)) return { ok: false, why: "價格不對" };
      }
      // 可立即成交的限價單（買價 ≥ ask／賣價 ≤ bid）直接用市價成交
      if (type === "LMT" && S.last != null && (side > 0 ? price >= ask() : price <= bid())) {
        const ord = { id: S.seq++, side, type, qty, price, tpPts, slPts, t: S.t };
        fillOrder(ord, side > 0 ? ask() : bid());
        return { ok: true, filled: true, id: ord.id };
      }
      if (type === "STP" && S.last != null && (side > 0 ? price <= S.last : price >= S.last))
        return { ok: false, why: side > 0 ? "買進停損單要掛在現價之上" : "賣出停損單要掛在現價之下" };
      const ord = { id: S.seq++, side, type, qty, price: type === "MKT" ? null : price, tpPts, slPts, t: S.t };
      if (type === "MKT" && S.last != null) { fillOrder(ord, side > 0 ? ask() : bid()); return { ok: true, filled: true, id: ord.id }; }
      S.orders.push(ord);
      ev(`${side > 0 ? "買" : "賣"} ${qty} ${S.inst} ${type === "LMT" ? "限價" : "停損單"} ${price.toFixed(2)} 已掛出`, "order");
      return { ok: true, filled: false, id: ord.id };
    }

    return {
      S, INST, TICK, snap, tick, place, flatten, unrealized, dayPnl, setBracket,
      bid, ask,
      cancel(id) { S.orders = S.orders.filter(x => x.id !== id); },
      cancelAll() { S.orders = []; },
      modify(id, price) { const o = S.orders.find(x => x.id === id); if (o) o.price = snap(price); },
      setTP(p) { if (S.pos.qty) S.pos.tp = p == null ? null : snap(p); },
      setSL(p) { if (S.pos.qty) S.pos.sl = p == null ? null : snap(p); },
      reverse(tpPts, slPts) {
        if (S.locked || !S.pos.qty) return;
        const q = Math.abs(S.pos.qty), side = -Math.sign(S.pos.qty);
        S.orders = [];
        applyFill(side, q * 2, side > 0 ? ask() : bid(), "反手");
        if(S.pos.qty && (tpPts || slPts))setBracket(tpPts,slPts);
        ev(`反手：${side > 0 ? "買" : "賣"} ${q * 2} @ ${(side > 0 ? ask() : bid()).toFixed(2)}`, "fill");
      },
      setInst(k) { if (!S.pos.qty && !S.orders.length && INST[k]) S.inst = k; return S.inst === k; },
      setMaxLoss(v) { S.maxLoss = v; },
    };
  }

  // 指標（全部用真實收盤價／成交量計算）
  function ema(vals, n) {
    const k = 2 / (n + 1); const out = new Array(vals.length).fill(null); let e = null;
    for (let i = 0; i < vals.length; i++) { const v = vals[i]; if (v == null) continue; e = e == null ? v : v * k + e * (1 - k); out[i] = e; }
    return out;
  }
  function rsi(closes, n) {
    n = n || 14; const out = new Array(closes.length).fill(null); let ag = 0, al = 0;
    for (let i = 1; i < closes.length; i++) {
      const ch = closes[i] - closes[i - 1], g = Math.max(ch, 0), l = Math.max(-ch, 0);
      if (i <= n) { ag += g / n; al += l / n; if (i === n) out[i] = al === 0 ? 100 : 100 - 100 / (1 + ag / al); continue; }
      ag = (ag * (n - 1) + g) / n; al = (al * (n - 1) + l) / n;
      out[i] = al === 0 ? 100 : 100 - 100 / (1 + ag / al);
    }
    return out;
  }
  function macd(closes, f, s, sig) {
    const a = ema(closes, f || 12), b = ema(closes, s || 26);
    const line = closes.map((_, i) => (i >= (s || 26) - 1 ? a[i] - b[i] : null));
    const sg = ema(line, sig || 9);
    return { line, signal: sg, hist: line.map((v, i) => (v == null || sg[i] == null ? null : v - sg[i])) };
  }

  const api = { create, decode, barPath, INST, TICK, snap, ema, rsi, macd };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.ExamSim = api;
})(typeof window !== "undefined" ? window : globalThis);
