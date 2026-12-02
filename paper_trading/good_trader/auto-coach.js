"use strict";

// 自動交易：教練依 I2 v1 規則全自動下單，口數由使用者決定。研究用途，不是投資建議。
// 規則（NQ_I2_價值區助手.pine、docs/03_交易邏輯設計.md）：
//   開盤在前日價值區外 → 連續 2 根完整 5 分 K 收回區內 → 下一分鐘開盤進場（當日一次）
//   止盈 55 點、止損 145 點、12:29 收盤仍未結束就出場；09:58–10:02 不進場。
// 教練只讀取回放游標之前的 K 棒，不看未來。
(function (root) {
  // 兩種策略。穩健＝I2 v1 原版；高頻＝同樣的進場條件，止盈 20、止損 100，出場後重新數 2 根 5 分 K 可再進場，一天最多 5 筆
  // （research/coach_winrate：高頻勝率約 88%、次數約 2.4 倍，但每筆賺得少，2026 年總獲利低於穩健）
  const RULES = {
    i2: { key: "i2", name: "穩健", k: 2, tp: 55, sl: 145, exitMinute: 749, maxTrades: 1, stopAfterLoss: true },
    hf: { key: "hf", name: "高頻", k: 2, tp: 20, sl: 100, exitMinute: 899, maxTrades: 5, stopAfterLoss: true },
    // 高 RR（實驗）：跳空不回補＋突破開盤區間；停損＝平均振幅 10%、止盈 2 倍（research/high_rr 第 2 輪最好的結果，t 值沒過）
    // sl／tp 只是估算口數用的預設值，實際依當天平均振幅計算
    // AI 判斷（Claude Sonnet 5.5）：每根 5 分 K 收盤問一次，AI 決定方向與止盈止損（範圍由程式限制）；sl／tp 只是估算口數的預設值
    ai: { key: "ai", name: "AI", kind: "ai", k: 0, r: 2, tp: 60, sl: 30, exitMinute: 955, maxTrades: 2, stopAfterLoss: true, lossByNet: true },
    rr: { key: "rr", name: "高 RR", kind: "c1", k: 0, r: 2, tp: 100, sl: 50, exitMinute: 955, maxTrades: 1, stopAfterLoss: true, lossByNet: true },
  };
  const RULE = Object.assign({ maxMNQ: 10 }, RULES.i2);
  const POINT = { NQ: 20, MNQ: 2 };
  const fmt = v => Number(v).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const usd = v => (v < 0 ? "−$" : "+$") + Math.abs(v).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const money = v => "$" + Math.round(v).toLocaleString("en-US");
  const clock = m => { const x = ((Math.floor(m) % 1440) + 1440) % 1440; return String(Math.floor(x / 60)).padStart(2, "0") + ":" + String(x % 60).padStart(2, "0"); };

  // 指定的商品與口數：打到止損的金額（含雙邊手續費）
  function sized(inst, qty, comm, rule) {
    inst = POINT[inst] ? inst : "NQ"; qty = Math.max(1, Math.floor(qty || 1));
    return { inst, qty, risk: ((rule || RULE).sl * POINT[inst] + comm[inst] * 2) * qty };
  }

  // 沒有指定口數時的預設：1 口 NQ 的止損放得進今日剩餘額度就用 NQ，否則改用 MNQ（最多 10 口）。
  function size(remaining, comm, rule) {
    const sl = (rule || RULE).sl, nq = sl * POINT.NQ + comm.NQ * 2;
    if (nq <= remaining) return { inst: "NQ", qty: 1, risk: nq };
    const per = sl * POINT.MNQ + comm.MNQ * 2;
    const qty = Math.min(RULE.maxMNQ, Math.floor(remaining / per));
    return qty >= 1 ? { inst: "MNQ", qty, risk: per * qty } : null;
  }

  function create(host) {
    // host: { sim, evaluate(minute), remaining(), comm(), onAction(kind), size?() → {inst, qty} }
    let S = fresh();
    function fresh() { return { log: [], said: {}, checksSeen: 0, lastCount: 0, trade: null, done: false, trades: [], armedFrom: 570, after: -1e9, notesSeen: 0 }; }
    const rule = () => (host.rule && host.rule()) || RULES.i2;
    const evalOpts = () => { const R = rule(); return { kind: R.kind || "i2", from: S.armedFrom, after: S.after, k: R.k, tp: R.tp, sl: R.sl, skipBlock: R.maxTrades > 1 }; };
    const hhmm = m => clock(m);
    const say = (t, text, kind) => S.log.push({ t, text, kind: kind || "" });
    const once = (key, t, text, kind) => { if (S.said[key]) return; S.said[key] = true; say(t, text, kind); };

    // opts.noEntry：游標在 K 棒中間（例如剛切到教學模式），只更新狀態，不進場。
    function onBarOpen(m, opts) {
      if (S.trade) { status(m); return false; }
      const r = host.evaluate(m, evalOpts()), lv = r.levels, R = rule();
      if (r.phase === "unavailable") { once("unavailable", m, r.title + "。", "stop"); S.done = true; return false; }
      if (r.open != null) {
        const where = r.direction < 0 ? "高於 VAH " + fmt(lv.VAH) + "。今天只找空單。"
          : r.direction > 0 ? "低於 VAL " + fmt(lv.VAL) + "。今天只找多單。"
          : "在價值區內。今天不交易。";
        once("open", 570, "09:30 開盤 " + fmt(r.open) + "，" + where, r.direction ? "open" : "stop");
      }
      if (r.phase === "skip") { S.done = true; return false; }
      for (const c of r.checks.slice(S.checksSeen)) {
        const at = c.m + 1;
        if (c.inside) say(at, clock(c.m - 4) + " 的 5 分 K 收 " + fmt(c.close) + "，回到區內。" + Math.min(c.count, 2) + "/2", "check");
        else if (S.lastCount > 0) say(at, clock(c.m - 4) + " 的 5 分 K 收 " + fmt(c.close) + "，回到區外。重新計數 0/2", "reset");
        else {   // 每根 5 分 K 都回報，讓人看得到教練一直在盯盤
          const gap = r.direction < 0 ? c.close - lv.VAH : lv.VAL - c.close;
          say(at, clock(c.m - 4) + " 的 5 分 K 收 " + fmt(c.close) + "，仍在區外（離 " + (r.direction < 0 ? "VAH" : "VAL") + " " + fmt(Math.max(0, gap)) + " 點）。繼續等 0/" + R.k, "watch");
        }
        S.lastCount = c.count;
      }
      S.checksSeen = r.checks.length;
      // 高 RR：每根 5 分 K 回報離最近關鍵價位多遠（只說最新的，不補舊的）
      for (const n of (r.notes || []).slice(S.notesSeen)) if (n.m >= m - 1) say(n.m, n.text, "watch");
      S.notesSeen = (r.notes || []).length;
      if (r.phase === "blocked") { once("blocked", m, r.title + "。", "stop"); S.done = true; return false; }
      if (r.phase === "expired") { once("expired", m, S.trades.length ? (R.kind === "c1" ? "11:59" : "11:29") + " 後不再開新倉。今天共 " + S.trades.length + " 筆。" : r.title + "。", "stop"); S.done = true; return false; }
      if (r.phase !== "signal" || S.done) return false;
      if (m > r.signal.minute) { once("missed", m, "訊號已在 " + clock(r.signal.minute) + " 出現，錯過就不追。", "stop"); S.done = true; return false; }
      if (r.signal.minute !== m || (opts && opts.noEntry)) return false;
      return enter(r, m);
    }

    function enter(r, m) {
      S.done = true;
      const sim = host.sim;
      if (sim.S.locked) { say(m, "今日已觸及虧損上限，不下單。", "stop"); return false; }
      const R = rule(), remaining = host.remaining(), z = pick(remaining);
      if (!z) { say(m, "今日剩餘額度 " + money(remaining) + "，放不下 " + R.sl + " 點止損。不下單。", "stop"); return false; }
      if (remaining <= 0) { say(m, "今日額度已用完，不下單。", "stop"); return false; }
      const d = r.signal.direction;
      let tpPts = R.tp, slPts = R.sl;
      if (r.signal.slPts != null) { slPts = r.signal.slPts; tpPts = r.signal.tpPts; }   // 高 RR：依當天平均振幅；AI：AI 決定（已限制範圍）
      sim.setInst(z.inst);
      const res = sim.place(d, "MKT", z.qty, null, tpPts, slPts);
      const pos = sim.S.portfolio[z.inst].pos;
      if (!res.ok || !pos.qty) { say(m, "下單失敗：" + (res.why || "沒有成交") + "。", "stop"); return false; }
      const pt = POINT[z.inst];
      S.trade = {
        inst: z.inst, side: d, qty: z.qty, entry: pos.avg, tp: pos.tp, sl: pos.sl, t: m,
        confirmed: r.signal.confirmedMinute, risk: slPts * pt * z.qty, reward: tpPts * pt * z.qty, n: S.trades.length + 1, rule: R.key,
        reason: r.signal.reason ? r.signal.reason : (d < 0 ? "開盤在 VAH 上方" : "開盤在 VAL 下方") + "，" + R.k + " 根 5 分 K 收回區內", result: null, remaining,
      };
      const zr = r.signal.slPts != null ? { ...z, risk: (slPts * pt + host.comm()[z.inst] * 2) * z.qty } : z;
      say(m, (R.maxTrades > 1 ? "第 " + S.trade.n + " 筆：" : "") + (d > 0 ? "買進 " : "賣出 ") + z.qty + " " + z.inst + " @ " + fmt(pos.avg) + "。止盈 " + fmt(pos.tp) + "（" + fmt(tpPts) + " 點），止損 " + fmt(pos.sl) + "（" + fmt(slPts) + " 點" + (R.kind === "c1" ? "，平均振幅的 10%；風報比 1:" + R.r : "") + "），" + hhmm(R.exitMinute) + " 未結束就出場。", "entry");
      if (zr.risk > remaining) say(m, "你選的 " + z.qty + " " + z.inst + " 打到止損會虧 " + money(zr.risk) + "，超過今日額度 " + money(remaining) + "。虧到上限會被強制平倉。", "warn");
      else say(m, "打到止損會虧 " + money(zr.risk) + "（含手續費），今日額度剩 " + money(remaining) + "。", "risk");
      host.onAction("entry");
      return true;
    }

    // 教學每 5 分鐘回報，AI 沿用每 15 分鐘回報（只報數字，不改計畫）
    function status(m) {
      const T = S.trade;
      const interval = rule().kind === "ai" ? 15 : 5;
      if (!T || T.result || T.handedOver || m <= T.t || (m - T.t) % interval !== 0) return;
      const acct = host.sim.S.portfolio[T.inst];
      if (!acct.pos.qty || acct.last == null) return;
      const mark = T.side > 0 ? acct.last : acct.last + 0.25, pts = (mark - T.entry) * T.side;
      say(m, "持倉 " + (m - T.t) + " 分鐘：現價 " + fmt(acct.last) + "，浮動 " + (pts >= 0 ? "+" : "−") + fmt(Math.abs(pts)) + " 點（" + usd(pts * POINT[T.inst] * T.qty) + "），離止盈 " + fmt(Math.abs(T.tp - acct.last)) + " 點、離止損 " + fmt(Math.abs(T.sl - acct.last)) + " 點。照計畫持有。", "status");
    }

    function onBarClose(m) {
      const T = S.trade;
      if (!T || T.result || T.handedOver || m !== rule().exitMinute) return;
      if (host.sim.S.portfolio[T.inst].pos.qty) host.sim.flatten("時間出場", T.inst);
      sync();
    }

    function sync() {
      const T = S.trade;
      if (!T || T.result) return false;
      const acct = host.sim.S.portfolio[T.inst];
      if (acct.pos.qty) return false;
      const c = acct.closed.filter(x => x.tIn >= T.t - 1e-9).at(-1);
      if (!c) return false;
      const pts = (c.exit - c.entry) * c.side, net = c.pnl - c.comm;
      T.result = { exit: c.exit, t: c.tOut, pts, net, why: c.why };
      const lead = c.why === "止盈" ? "止盈成交" : c.why === "止損" ? "止損成交" : c.why === "時間出場" ? hhmm(Math.floor(c.tOut)) + " 收盤，時間出場" : c.why + "出場";
      say(c.tOut, lead + " " + fmt(c.exit) + "。" + (pts >= 0 ? "+" : "−") + fmt(Math.abs(pts)) + " 點，淨 " + usd(net) + "。" + (c.why === "止損" ? "照規則出場。" : ""), net >= 0 ? "win" : "loss");
      S.trades.push(T);
      const R = rule(), lost = R.lossByNet ? net < 0 : pts < 0, again = S.trades.length < R.maxTrades && !(R.stopAfterLoss && lost) && !host.sim.S.locked;
      if (again) {   // 出場後可再進場：高頻重新數 5 分 K；高 RR 繼續盯關鍵價位
        S.trade = null; S.done = false; S.armedFrom = Math.floor(c.tOut) + 1; S.after = Math.floor(c.tOut); S.checksSeen = 0; S.lastCount = 0;
        say(c.tOut, "今天第 " + S.trades.length + "/" + R.maxTrades + " 筆結束。" + (R.kind === "c1" ? "今天不再進場。" : "重新數 " + R.k + " 根 5 分 K，條件再成立就再進場。"), "rearm");
      } else say(c.tOut, S.trades.length > 1 ? "今天的交易結束，共 " + S.trades.length + " 筆，合計 " + usd(S.trades.reduce((a, t) => a + t.result.net, 0)) + "。" : "今天的交易結束。", "stop");
      host.onAction("exit");
      return true;
    }

    // 使用者切回考試模式：部位交給使用者，教練不再管理。
    function handOver(m) {
      const T = S.trade;
      if (!T || T.result || T.handedOver) return;
      T.handedOver = true;
      say(m, "你已接手這筆部位，教練不再管理止盈止損與時間出場。", "handover");
    }

    function pick(remaining) {
      const want = host.size && host.size();
      return want ? sized(want.inst, want.qty, host.comm(), rule()) : size(remaining, host.comm(), rule());
    }

    // 檢查清單：給面板顯示用（純資料）
    function checklist(r, remaining, comm) {
      if (rule().kind === "c1") return checklistRR(r, remaining);
      if (rule().kind === "ai") return checklistAI(r, remaining);
      const lv = r.levels || {}, T = S.trade, list = [];
      const okLv = [lv.VAL, lv.VAH].every(Number.isFinite);
      list.push({ key: "va", label: "前日價值區", value: okLv ? "VAH " + fmt(lv.VAH) + " · VAL " + fmt(lv.VAL) : "—",
        state: r.phase === "unavailable" && !r.open ? "no" : okLv ? "ok" : "no" });
      list.push({ key: "open", label: "開盤位置", value: r.open == null ? "等 09:30" : r.direction < 0 ? fmt(r.open) + " 在 VAH 上方 → 只做空" : r.direction > 0 ? fmt(r.open) + " 在 VAL 下方 → 只做多" : fmt(r.open) + " 在區內 → 不做",
        state: r.open == null ? (r.phase === "unavailable" ? "no" : "wait") : r.direction ? "ok" : "no" });
      const k = rule().k, count = r.phase === "signal" || T ? k : Math.min(k, r.count || 0);
      list.push({ key: "count", label: "5 分 K 收回區內", value: count + " / " + k + (S.trades.length && !T ? "（第 " + (S.trades.length + 1) + " 筆）" : ""),
        state: count >= k ? "ok" : r.phase === "expired" || r.phase === "skip" || r.phase === "unavailable" ? "no" : "wait" });
      const entryAt = T ? T.t : r.signal ? r.signal.minute : null;
      list.push({ key: "window", label: "避開 09:58–10:02", value: r.phase === "blocked" ? "條件落在避開時段" : entryAt != null ? clock(entryAt) + " 進場，不在避開時段" : "這段時間不進場",
        state: r.phase === "blocked" ? "no" : count >= k ? "ok" : "wait" });
      const z = T ? { inst: T.inst, qty: T.qty, risk: T.risk + host.comm()[T.inst] * 2 * T.qty } : pick(remaining);
      const over = z && z.risk > (T ? T.remaining : remaining);
      list.push({ key: "risk", label: "止損放得進今日額度", value: !z ? "額度不足" : z.qty + " " + z.inst + " · 止損 " + money(z.risk) + (over ? " ＞ 額度 " + money(T ? T.remaining : remaining) : ""),
        state: !z ? "no" : over ? "warn" : T || count >= k ? "ok" : "wait" });
      return list;
    }

    // AI：顯示 AI 自己最新一次判斷列出的檢查項目，加上程式的額度檢查
    function checklistAI(r, remaining) {
      const list = (r.aiChecks || []).map((c, i) => ({ key: "ai" + i, label: c.item, value: c.note, state: c.state === "ok" ? "ok" : c.state === "no" ? "no" : "wait" }));
      if (!list.length) list.push({ key: "ai", label: "AI 判斷", value: "等第一次判斷", state: "wait" });
      const z = pick(remaining), over = z && z.risk > remaining;
      list.push({ key: "risk", label: "止損放得進今日額度", value: z ? z.qty + " " + z.inst + " · 約 " + money(z.risk) : "額度不足", state: !z ? "no" : over ? "warn" : "wait" });
      return list;
    }

    function checklistRR(r, remaining) {
      const lv = r.levels || {}, T = S.trade || S.trades.at(-1), list = [], comm = host.comm();
      const gapOk = lv.gap != null && lv.atr > 0 && Math.abs(lv.gap) >= 0.25 * lv.atr;
      list.push({ key: "gap", label: "開盤跳空 ≥ 1/4 平均振幅", value: lv.gap == null ? (lv.atr > 0 ? "門檻 " + fmt(0.25 * lv.atr) + " 點" : "—") : (lv.gap >= 0 ? "+" : "−") + fmt(Math.abs(lv.gap)) + " 點／門檻 " + fmt(0.25 * lv.atr),
        state: lv.gap == null ? (r.phase === "unavailable" ? "no" : "wait") : gapOk ? "ok" : "no" });
      const orReady = lv.ORH != null, filled = r.phase === "skip" && gapOk;
      list.push({ key: "fill", label: "前 30 分鐘沒回補", value: !gapOk ? "—" : orReady ? (filled ? "回補了" : "沒回補（區間 " + fmt(lv.ORL) + "～" + fmt(lv.ORH) + "）") : "等 10:00",
        state: !gapOk ? "wait" : !orReady ? "wait" : filled ? "no" : "ok" });
      list.push({ key: "break", label: "突破開盤區間", value: T ? T.reason : r.signal ? r.signal.reason : r.phase === "expired" ? "11:59 前沒有突破" : "等待",
        state: T || r.signal ? "ok" : r.phase === "expired" || filled || (lv.gap != null && !gapOk) ? "no" : "wait" });
      const sl = T ? Math.abs(T.entry - T.sl) : lv.slPts;
      list.push({ key: "rr", label: "停損 10% 平均振幅・風報比 1:" + rule().r, value: sl ? "停損 " + fmt(sl) + " 點・止盈 " + fmt(sl * rule().r) + " 點" : "—", state: sl ? "ok" : "wait" });
      const want = host.size && host.size(), z = want && sl ? sized(want.inst, want.qty, comm, { sl }) : pick(remaining), over = z && z.risk > remaining;
      list.push({ key: "risk", label: "止損放得進今日額度", value: z ? z.qty + " " + z.inst + " · 最多虧 " + money(z.risk) : "額度不足", state: !z ? "no" : over ? "warn" : T ? "ok" : "wait" });
      return list;
    }

    return {
      get state() { return S; },
      restore(saved) { S = Object.assign(fresh(), saved || {}); },
      reset() { S = fresh(); },
      evalOpts, rule,
      onBarOpen, onBarClose, sync, handOver, checklist,
    };
  }

  const api = { create, size, sized, RULE, RULES, POINT };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.AutoCoach = api;
})(typeof window !== "undefined" ? window : globalThis);
