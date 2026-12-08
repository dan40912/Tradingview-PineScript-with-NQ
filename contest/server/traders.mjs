import '../../public/replay/ai-traders.js';
import '../../public/replay/ai-risk.js';
import { DAILY_LOSS } from '../../shared/contest-rules.js';
import { order } from './engine.mjs';
export function traderStep(lane, sim, completed, minute) {
  if (lane === 'exam' || sim.S.locked || sim.S.pos.qty || sim.S.orders.length) return null;
  let decision;
  if (lane === 'teach') {
    const recent = completed.slice(-2);
    const continuous = recent.length === 2 && recent[1].m - recent[0].m === 1 && minute - recent[1].m === 1;
    const up = continuous && recent.every(b => b.c > b.o), down = continuous && recent.every(b => b.c < b.o);
    decision = { action: up ? 'long' : down ? 'short' : 'wait', confidence: up || down ? 60 : 0, strategy: 'consecutive', version: 'coach-consecutive-v1', reason: up || down ? '兩根完成棒同方向' : '等待兩根連續同方向完成棒', checks: [{ label: '完成棒連續且方向一致', ok: !!(up || down) }], tpPoints: 10, slPoints: 10 };
  } else {
    if (minute % 5 || sim.S.closed.length >= 2 || sim.S.closed.some(t => t.pnl - t.comm < 0)) return null;
    decision = globalThis.GoodTraderAITraders.decide({ strategy: lane.slice(3), bars: completed, instrument: sim.S.inst, remainingRisk: Math.max(0, DAILY_LOSS + Math.min(0, sim.dayPnl())) });
  }
  const record = { ...decision, execution: { placed: false } };
  if (decision.action !== 'wait') {
    try {
      if (lane !== 'teach') {
        const check = globalThis.GoodTraderAIRisk.validate(decision, sim.S.inst, Math.max(0, DAILY_LOSS + Math.min(0, sim.dayPnl())));
        if (!check.ok) throw Error(check.reason);
      }
      order(sim, { side: decision.action === 'long' ? 1 : -1, orderType: 'MKT', qty: 1, ...decision });
      record.execution.placed = true;
    } catch (error) { record.execution.reason = error.message; }
  }
  return record;
}
