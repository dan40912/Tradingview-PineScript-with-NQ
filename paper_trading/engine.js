// Historical OHLC replay. Minutes are Eastern Time and prices are in NQ points.
(function (root) {
  const instruments = Object.freeze({
    NQ: Object.freeze({ point: 20, cost: 48 }),
    MNQ: Object.freeze({ point: 2, cost: 4.8 }),
  });
  const decoded = new WeakMap();

  function decode(day) {
    if (!decoded.has(day)) {
      const price = ticks => day.base + ticks / 4;
      decoded.set(day, day.bars.map(([m, o, h, l, c, v]) => ({
        m: m + 420, o: price(o), h: price(h), l: price(l), c: price(c), v,
      })));
    }
    return decoded.get(day);
  }

  function hhmm(m) {
    if (m == null || m < 0) return "時間資料沒有";
    return [Math.floor(m / 60), m % 60].map(n => String(n).padStart(2, "0")).join(":");
  }

  function pnlUSD(t, inst = t.inst ?? "MNQ") {
    const { point, cost } = instruments[inst];
    return ((t.exit - t.entry) * t.dir * point - cost) * t.qty;
  }

  // Newly submitted orders only see the next bar and later ones.
  function orderFill(order, bar) {
    if (order.type === "market") return bar.o;
    const { dir, price, type } = order;
    if (type === "limit") {
      if ((bar.o - price) * dir <= 0) return bar.o;
      if ((dir > 0 ? bar.l : bar.h) * dir <= price * dir) return price;
    }
    if (type === "stop") {
      if ((bar.o - price) * dir >= 0) return bar.o;
      if ((dir > 0 ? bar.h : bar.l) * dir >= price * dir) return price;
    }
    return null;
  }

  function bracket(order, entry, name) {
    const value = order[name];
    if (value == null) return null;
    if (order.unit === "price") return value;
    return entry + order.dir * (name === "tp" ? value : -value);
  }

  // The frozen plan uses the bracket price, with stop taking priority on ties.
  function stepTrade(t, bar) {
    if (bar.m < t.entryM) return null;
    if (t.sl != null && (t.dir === 1 ? bar.l <= t.sl : bar.h >= t.sl)) {
      return { exitM: bar.m, exit: t.sl, why: "止損" };
    }
    if (t.tp != null && (t.dir === 1 ? bar.h >= t.tp : bar.l <= t.tp)) {
      return { exitM: bar.m, exit: t.tp, why: "止盈" };
    }
    if (bar.m >= t.tEnd) return { exitM: bar.m, exit: bar.c, why: "時間到" };
    return null;
  }

  function excursions(t, bar, exit) {
    // The price path inside a 1-minute bar is unknown. For an intrabar exit
    // only include the known exit price from that bar; never count its later range.
    const high = exit ?? bar.h;
    const low = exit ?? bar.l;
    const favorable = t.dir > 0 ? high - t.entry : t.entry - low;
    const adverse = t.dir > 0 ? t.entry - low : high - t.entry;
    t.mfe = Math.max(t.mfe ?? 0, favorable);
    t.mae = Math.max(t.mae ?? 0, adverse);
  }

  function close(t, result, qty = t.qty) {
    const trade = { ...t, ...result, qty };
    trade.pnl = pnlUSD(trade);
    return trade;
  }

  function runTrade(day, order, inst = order.inst ?? "MNQ") {
    const t = { ...order, inst, mae: 0, mfe: 0 };
    const bars = decode(day);
    for (const bar of bars) {
      if (bar.m < t.entryM) continue;
      const r = stepTrade(t, bar);
      excursions(t, bar, r && r.why !== "時間到" ? r.exit : null);
      if (r) return close(t, r);
    }
    const last = bars.at(-1);
    return close(t, { exitM: last.m, exit: last.c, why: "收盤" });
  }

  function createBook() {
    return { open: [], closed: [], orders: [], action: null, locked: null, nextId: 1 };
  }

  function equity(book, mark) {
    return book.closed.reduce((n, t) => n + t.pnl, 0)
      + book.open.reduce((n, t) => n + pnlUSD({ ...t, exit: mark }), 0);
  }

  function positions(book) {
    const bySide = new Map();
    for (const t of book.open) {
      const key = t.inst + "/" + t.dir;
      const p = bySide.get(key) ?? { inst: t.inst, dir: t.dir, qty: 0, value: 0 };
      p.qty += t.qty;
      p.value += t.qty * t.entry;
      bySide.set(key, p);
    }
    return Array.from(bySide.values(), p => ({ ...p, average: p.value / p.qty }));
  }

  function submit(book, order) {
    if (book.locked || book.action) return null;
    const pending = { ...order, id: book.nextId++ };
    book.orders.push(pending);
    return pending;
  }

  function openPosition(book, order, price, bar, events) {
    const t = {
      ...order, entry: price, entryM: bar.m, filledQty: order.qty, initialSL: bracket(order, price, "sl"),
      sl: bracket(order, price, "sl"), tp: bracket(order, price, "tp"), mae: 0, mfe: 0,
    };
    book.open.push(t);
    events.push({ kind: "fill", t: { ...t } });
  }

  function closePosition(book, t, price, bar, why, events, qty = t.qty) {
    excursions(t, bar, price);
    const result = close(t, { exitM: bar.m, exit: price, why }, qty);
    if (qty === t.qty) book.open.splice(book.open.indexOf(t), 1);
    else t.qty -= qty;
    book.closed.push(result);
    events.push({ kind: "exit", t: result, bar });
  }

  function closeAll(book, price, bar, why, events = []) {
    for (const t of [...book.open]) closePosition(book, t, price, bar, why, events);
    book.orders = [];
    book.action = null;
    return events;
  }

  function enforceLimit(book, bar, limit, oneLoss, events, mark = bar.c) {
    if (book.locked) return;
    const daily = equity(book, mark) <= -limit;
    if (!daily && !(oneLoss && book.closed.some(t => t.pnl < 0))) return;
    book.locked = { limit, m: bar.m, why: daily ? "每日最大停損" : "虧一筆就停" };
    closeAll(book, mark, bar, book.locked.why, events);
    events.push({ kind: "lock", ...book.locked });
  }

  function advanceBook(book, bar, { limit, oneLoss = false }) {
    const events = [];
    if (book.locked) return events;
    enforceLimit(book, bar, limit, oneLoss, events, bar.o);
    if (book.locked) return events;

    const action = book.action;
    if (action) {
      book.action = null;
      const previous = positions(book);
      const selected = new Map(previous.map(p => [p.inst + "/" + p.dir, Math.floor(p.qty / 2)]));
      for (const t of [...book.open]) {
        const key = t.inst + "/" + t.dir;
        const qty = action.kind === "half" ? Math.min(t.qty, selected.get(key)) : t.qty;
        selected.set(key, selected.get(key) - qty);
        if (qty) closePosition(book, t, bar.o, bar, action.label, events, qty);
      }
      if (action.kind === "reverse") {
        enforceLimit(book, bar, limit, oneLoss, events, bar.o);
        if (!book.locked) for (const p of previous) {
          openPosition(book, {
            ...action.ticket, id: book.nextId++, inst: p.inst, dir: -p.dir, qty: p.qty,
            type: "market", source: "反手",
          }, bar.o, bar, events);
        }
      }
    }

    enforceLimit(book, bar, limit, oneLoss, events, bar.o);
    if (book.locked) return events;
    for (const order of [...book.orders]) {
      if (bar.m > order.tEnd) {
        book.orders.splice(book.orders.indexOf(order), 1);
        events.push({ kind: "cancel", order });
        continue;
      }
      const price = orderFill(order, bar);
      if (price == null) continue;
      book.orders.splice(book.orders.indexOf(order), 1);
      openPosition(book, order, price, bar, events);
    }
    for (const t of [...book.open]) {
      const r = stepTrade(t, bar);
      if (!r || r.why === "時間到") excursions(t, bar);
      if (r) closePosition(book, t, r.exit, bar, r.why, events);
    }
    enforceLimit(book, bar, limit, oneLoss, events);
    return events;
  }

  const api = {
    instruments, decode, hhmm, pnlUSD, orderFill, bracket, stepTrade, runTrade,
    createBook, equity, positions, submit, closeAll, enforceLimit, advanceBook,
  };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.PaperEngine = api;
})(typeof window !== "undefined" ? window : globalThis);
