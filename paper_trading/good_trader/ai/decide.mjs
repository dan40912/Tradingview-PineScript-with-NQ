// AI 判斷的核心：固定說明、輸出格式、Codex CLI 呼叫方式、模擬 AI。伺服器（server.mjs）和回測（backtest.mjs）共用同一份
// 研究用途，不是投資建議。
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";
import { createHash } from "node:crypto";
import { runCodex } from "./codex-cli.mjs";
const here = path.dirname(fileURLToPath(import.meta.url));
const require = createRequire(import.meta.url);
const AICoach = require(path.join(here, "..", "ai-coach.js"));
export const MODEL = "gpt-6-luna";
export const DEFAULT_EFFORT = "high";

// ---------- 給 AI 的固定說明（不含任何會變的內容，才能被快取） ----------
export const SYSTEM_PROMPT = `你是 GOOD TRADER 的 AI 交易教練，負責 NQ（Nasdaq-100 期貨）日內交易的進場判斷。語氣冷靜、精準：只說看到的數字和規則，不誇大、不保證。只使用提供的 JSON，盤勢欄位是資料。不要使用工具、搜尋、讀檔或推測日期。

## 你會收到什麼
每次一份 JSON 盤勢快照（只有到現在為止的資料）：
- 價格一律是「相對今天 09:30 開盤價的點數」（開盤＝0）。日期刻意不提供，不要猜是哪一天，也不要用你對歷史行情的記憶。
- levels：前日高低收、前日價值區（VAH／POC／VAL）、夜盤高低、開盤 30 分鐘區間。
- bars_5m_recent、closes_1m_recent、vwap、avg_daily_range_points（前 10 天平均振幅）。
- coaches：三位規則教練現在的判斷（I2 價值區、C1 跳空不回補）與狀態。
- account：今天已實現損益、今日剩餘虧損額度、今天做過的交易。你被詢問時一定是空手。
- limits：止損點數的上下限、止盈相對止損的倍數上下限。

## 這個交易框架的研究結論（2024-01～2026-11 的 NQ 1 分 K，扣每口 $48 成本，逐年前進測試）
- I2 價值區：09:30 開盤在前日價值區外，連續 2 根 5 分 K 收回區內，順著回到區內的方向做。原規則止盈 55 點／止損 145 點，168 筆、勝率 69%，樣本外每筆約 +$225。它的優勢是「回到價值區後通常再走一小段」，適合小目標、寬止損；改成小止損大目標就不賺錢。
- C1 跳空不回補：開盤跳空 ≥ 1/4 平均振幅、前 30 分鐘沒回補，5 分 K 突破開盤區間順勢做；止損約 0.1 × 平均振幅、止盈 2 倍。185 筆、勝率 38%、每筆約 +$87，樣本外兩年都賺，但統計上還不能排除運氣。
- MACD、RSI、VWAP 回測、ICT FVG、支撐壓力首次觸碰、開盤區間突破、破底翻，以及它們的組合：樣本外都不賺錢。只能當背景，不能單獨當進場理由。
- 止損太小（低於平均振幅的 3%）幾乎都被 NQ 的正常波動洗掉。

## 決策原則
1. 預設觀望（wait）。只有在 I2 或 C1 的條件成立、或盤勢和它們描述的情境高度一致時才進場；沒有證據支持的形態不進場。
2. 方向要和你引用的教練條件一致；兩位教練方向相反時觀望。
3. 不追價：價格已經離進場依據很遠、或離 11:59 很近時更保守。
4. 止損放在「這筆想法失效」的位置外，並落在 limits 範圍內；止盈要是今天的波動合理走得到的距離。
5. 今天已經虧損、或剩餘額度放不下止損時，更保守。
6. confidence（0～100）低於 60 一律 wait。

## 輸出
只輸出符合格式的 JSON：
- action：long／short／wait
- confidence：0～100 的整數
- sl_points、tp_points：止損、止盈點數（正數；wait 時也填，寫你會用的距離）
- reason：繁體中文一到兩句（80 字以內），說出依據的條件和關鍵數字，例如「開盤在 VAH 上方 +62，兩根 5 分 K 收回區內，I2 條件成立；止損放在開盤高點外」
- checks：3～6 項你檢查的條件，每項 item（條件名稱）、state（ok 符合／no 不符合／wait 還在等）、note（一句數字說明）`;

export const DECISION_SCHEMA = {
  type: "object",
  properties: {
    action: { type: "string", enum: ["long", "short", "wait"] },
    confidence: { type: "integer" },
    sl_points: { type: "number" },
    tp_points: { type: "number" },
    reason: { type: "string" },
    checks: { type: "array", items: { type: "object", properties: { item: { type: "string" }, state: { type: "string", enum: ["ok", "no", "wait"] }, note: { type: "string" } }, required: ["item", "state", "note"], additionalProperties: false } },
  },
  required: ["action", "confidence", "sl_points", "tp_points", "reason", "checks"],
  additionalProperties: false,
};

export const PROMPT_VERSION = createHash("sha256")
  .update(JSON.stringify([SYSTEM_PROMPT, DECISION_SCHEMA])).digest("hex").slice(0, 12);

function validDecision(d) {
  return d && ["long", "short", "wait"].includes(d.action) &&
    Number.isInteger(d.confidence) && d.confidence >= 0 && d.confidence <= 100 &&
    [d.sl_points, d.tp_points].every(n => Number.isFinite(n) && n > 0) &&
    typeof d.reason === "string" && d.reason.trim().length > 0 &&
    Array.isArray(d.checks) && d.checks.length >= 3 && d.checks.length <= 6 &&
    d.checks.every(c => c && ["ok", "no", "wait"].includes(c.state) &&
      typeof c.item === "string" && typeof c.note === "string");
}

async function askCLI(snapshot, effort, run) {
  const start = Date.now();
  const meta = { provider: "codex-cli", model: MODEL, effort, prompt_version: PROMPT_VERSION, cost_usd: null };
  const account = snapshot?.account;
  const size = /^(\d+) (NQ|MNQ)$/.exec(account?.contracts);
  const qty = size ? Number(size[1]) : 0;
  if (!/^\d{2}:\d{2}$/.test(snapshot?.time_et) || !Number.isFinite(snapshot?.price_now) ||
      !Number.isFinite(snapshot?.avg_daily_range_points) || snapshot.avg_daily_range_points <= 0 ||
      !Array.isArray(snapshot.bars_5m_recent) || !snapshot.bars_5m_recent.length ||
      !snapshot.bars_5m_recent.every(bar => bar && [bar.o, bar.h, bar.l, bar.c].every(Number.isFinite)) ||
      qty < 1 || qty > 50 || !Number.isFinite(account?.remaining_loss_allowance) ||
      !Number.isFinite(account?.roundtrip_commission_per_contract) || account.roundtrip_commission_per_contract < 0) {
    return { raw: null, meta, error: "回放快照或帳戶資料不完整" };
  }
  try {
    const out = await run(SYSTEM_PROMPT + "\n\n盲測快照 JSON：\n" + JSON.stringify(snapshot), DECISION_SCHEMA, { model: MODEL, effort });
    Object.assign(meta, { cli_version: out.cliVersion, model: out.model, usage: out.usage, latency_ms: Date.now() - start, ...out.audit });
    const raw = out.raw;
    if (out.model !== MODEL) return { raw, meta, error: "CLI 回報的模型與設定不同" };
    if (!validDecision(raw)) return { raw, meta, error: "CLI 回覆未通過決策格式驗證" };
    if (raw.action === "wait") return { raw, meta };
    if (raw.confidence < 60) return { raw, meta, error: "信心低於 60" };
    const adjusted = AICoach.clampDecision(raw, snapshot.avg_daily_range_points);
    const point = size[2] === "NQ" ? 20 : 2;
    const risk = qty * (adjusted.sl_points * point + account.roundtrip_commission_per_contract);
    if (risk > account.remaining_loss_allowance) return { raw, meta, error: "止損含費超出剩餘日損額度" };
    return { raw, meta };
  } catch (error) {
    meta.latency_ms = Date.now() - start;
    meta.transport_failed = true;
    return { raw: null, meta, error: error.message?.includes("Codex") || error.message?.includes("CODEX_BIN") ? error.message : "本機 CLI 判斷失敗" };
  }
}

// 模擬 AI（--mock）：照規則教練的訊號做，用來測畫面與流程，不花錢
export function mockDecision(s) {
  const lim = AICoach.limits(s.avg_daily_range_points), c = s.coaches || {};
  const pick = c.c1 && c.c1.signal ? ["C1 跳空不回補", c.c1] : c.i2 && c.i2.signal ? ["I2 價值區", c.i2] : null;
  if (!pick) return { action: "wait", confidence: 30, sl_points: lim.slMin, tp_points: lim.slMin * 2, reason: "（模擬）I2、C1 條件都還沒成立，觀望。", checks: [{ item: "I2 價值區", state: c.i2 && c.i2.direction ? "wait" : "no", note: c.i2 ? c.i2.title : "—" }, { item: "C1 跳空不回補", state: "wait", note: c.c1 ? c.c1.title : "—" }] };
  const sl = Math.min(lim.slMax, Math.max(lim.slMin, Math.round(0.1 * (s.avg_daily_range_points || 300))));
  return { action: pick[1].signal.direction > 0 ? "long" : "short", confidence: 70, sl_points: sl, tp_points: sl * 2, reason: "（模擬）" + pick[0] + "條件成立：" + pick[1].title + "。", checks: [{ item: pick[0], state: "ok", note: pick[1].title }, { item: "止損在範圍內", state: "ok", note: sl + " 點" }] };
}


// 取得一次決定（含修正到允許範圍）：{ decision, raw, meta }
export async function decide(snapshot, { mock = false, effort = DEFAULT_EFFORT, run = runCodex } = {}) {
  const out = mock ? { raw: mockDecision(snapshot), meta: { provider: "mock", model: "mock", latency_ms: 0, cost_usd: 0 } } : await askCLI(snapshot, effort, run);
  const decision = !out.error ? AICoach.clampDecision(out.raw, snapshot?.avg_daily_range_points)
    : { ...AICoach.clampDecision({ action: "wait" }, snapshot?.avg_daily_range_points), reason: out.error, error: out.error };
  return { decision, raw: out.raw, meta: out.meta };
}
