import assert from "node:assert/strict";
import { decide, MODEL, DEFAULT_EFFORT, PROMPT_VERSION } from "./decide.mjs";

const snapshot = {
  time_et: "10:40",
  price_now: 4,
  avg_daily_range_points: 250,
  bars_5m_recent: [{ t: "10:35", o: 6, h: 8, l: 3, c: 4 }],
  account: { contracts: "1 NQ", remaining_loss_allowance: 3000, roundtrip_commission_per_contract: 4.5 }
};
const valid = {
  action: "short", confidence: 80, sl_points: 28, tp_points: 56,
  reason: "兩根收回價值區，觀察下一根開盤。",
  checks: ["方向", "價位", "風控"].map(item => ({ item, state: "ok", note: "測試資料" }))
};
const fixture = raw => async (prompt, schema, options) => {
  assert.ok(prompt.includes(JSON.stringify(snapshot)));
  assert.deepEqual(options, { model: "gpt-6-luna", effort: "high" });
  assert.ok(schema.required.includes("checks"));
  return { raw, cliVersion: "fixture", usage: { input_tokens: 100 }, model: MODEL };
};
assert.equal(DEFAULT_EFFORT, "high");
const success = await decide(snapshot, { run: fixture(valid) });
assert.equal(success.decision.action, "short");
assert.equal(success.meta.cost_usd, null);
assert.equal(success.meta.prompt_version, PROMPT_VERSION);

const badOutput = await decide(snapshot, { run: fixture(null) });
assert.equal(badOutput.decision.action, "wait");
assert.match(badOutput.decision.error, /格式/);
const badChecks = await decide(snapshot, { run: fixture({ ...valid, checks: [] }) });
assert.equal(badChecks.decision.action, "wait");
const lowConfidence = await decide(snapshot, { run: fixture({ ...valid, confidence: 59 }) });
assert.match(lowConfidence.decision.error, /信心/);
const risk = await decide({ ...snapshot, account: { ...snapshot.account, remaining_loss_allowance: 564.49 } }, {
  run: async () => ({ raw: valid, model: MODEL })
});
assert.equal(risk.decision.action, "wait");
assert.match(risk.decision.error, /超出/);
const invalid = await decide({ ...snapshot, bars_5m_recent: [] }, { run: () => assert.fail("缺資料時不能啟動 CLI") });
assert.match(invalid.decision.error, /不完整/);
for (const message of ["Codex CLI 判斷逾時", "Codex CLI 已達使用限額", "找不到 Codex CLI"]) {
  const out = await decide(snapshot, { run: async () => { throw Error(message); } });
  assert.equal(out.decision.action, "wait");
  assert.equal(out.decision.error, message);
  assert.equal(out.meta.transport_failed, true);
}
console.log("CLI 決策驗收：Luna High、格式、信心、含費日損、缺資料、逾時／限額／離線觀望通過");
