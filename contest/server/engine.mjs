import '../../public/replay/sim.js';
import { DAILY_LOSS } from '../../shared/contest-rules.js';
export const SIM_VERSION = 'good-trader-sim-v1';
export function createEngine(instrument) {
  if (!['NQ', 'MNQ'].includes(instrument)) throw Error('商品無效');
  return globalThis.ExamSim.create({ inst: instrument, maxLoss: DAILY_LOSS });
}
export function order(sim, message, maxQty = sim.S.inst === 'NQ' ? 1 : 10) {
  const { side, orderType, qty, price, tpPoints, slPoints } = message;
  if (![1, -1].includes(side) || !['MKT', 'LMT', 'STP'].includes(orderType) || !Number.isInteger(qty) || qty < 1 || qty > maxQty) throw Error('委託或口數無效');
  if (sim.S.pos.qty || sim.S.orders.length) throw Error('已有部位或掛單，請先平倉或撤單');
  const tick = n => Number.isFinite(n) && Math.abs(n * 4 - Math.round(n * 4)) < 1e-8;
  if (!tick(tpPoints) || !tick(slPoints) || slPoints < 1 || slPoints > 300 || tpPoints < 1 || tpPoints > 600 || (orderType !== 'MKT' && (!tick(price) || price <= 0))) throw Error('TP／SL 或委託價格無效');
  const risk = (slPoints * sim.INST[sim.S.inst].pt + sim.S.comm[sim.S.inst] * 2) * qty;
  if (risk > Math.max(0, DAILY_LOSS + Math.min(0, sim.dayPnl()))) throw Error('含費風險超出本場剩餘額度');
  const result = sim.place(side, orderType, qty, price, tpPoints, slPoints);
  if (!result.ok) throw Error(result.why);
  return result;
}
export function completeBar(sim, bar) {
  for (const point of globalThis.ExamSim.barPath(bar, 30)) sim.tick(point.p, bar.m + point.f, point.gap);
}
