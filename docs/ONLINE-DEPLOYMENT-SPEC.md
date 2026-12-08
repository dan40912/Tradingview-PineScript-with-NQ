# Good Trader 線上比賽：部署規格與安裝說明

版本 v0.3 · 2026-12-08（依持有人決定：一場＝一天、看盈利排名、可無限重開、NQ／MNQ 皆可、DEMO 無報名費；v0.3 新增：三種模式都參賽、玩家名字、天梯標示「名字-模式」）。設計理由見 `ONLINE-LADDER-DESIGN.md`；本文件是給開發／部署代理（例如 Codex）照著做的規格。標「預設」的項目是持有人尚未決定時採用的值，改動時只改環境變數或本文件，不改程式邏輯。

---

## 1. 範圍

做出可公開上線的多人比賽 MVP：

1. 參賽者登入，第一次進來先登記名字（暱稱），報名賽季。
2. 每位參賽者可以用三種模式參賽，**每種模式各是一個 $50,000 帳戶**，排行榜顯示為「名字-模式」，例如 `Jay-手動交易`、`Jay-教練示範`、`Jay-AI趨勢跟隨`：
   - **手動交易**：參賽者自己下單。
   - **教練示範**：伺服器上的教練依固定規則自己下單，參賽者只能看。
   - **AI 操盤（AI 交易團隊）**：參賽者選交易員的風格（穩健型、平衡型、積極型「承擔風險，追求利潤」）與分析方法；每次下單前，交易員和九個審查角色（安全守門員、部位管理員、市場觀察員、策略教練、授權確認員、停利停損教練、風控主管、執行審查員、複盤教練）在伺服器上逐一討論，任何角色否決就不下單。參賽者只能看討論與交易。
3. 依排程開場。所有人同時看同一段行情，伺服器按固定速度推進 K 棒。
4. 伺服器撮合、計算損益、判定爆倉；教練與 AI 的判斷也只在伺服器執行。
5. 即時排行榜：每推進一根更新；爆倉的帳戶立刻從榜上消失、不能再交易。

這是 **DEMO**：沒有報名費、沒有獎金。不在本次範圍：真實行情、金錢、外部模型 AI（本機 `engine=external`，需要使用者電腦上的 CLI，不上線）、原型教練（高頻／穩健／高 RR，需要使用者自帶的背景資料）、行動 App。

> 內建 AI 在 2024–2026 NQ 歷史回測沒有穩定獲利（`docs/AI-TRADERS-BACKTEST.md`）。介面與宣傳不得把 AI 帳戶描述成會賺錢的工具。

## 2. 比賽規則（伺服器強制執行）

| 規則 | 值 | 環境變數 |
|---|---|---|
| 起始資金 | $50,000 | `CONTEST_START_BALANCE=50000` |
| 一天 | **一場就是一個交易日**，不看時區或日曆。參賽者可以連續交易很多天（很多場） | — |
| 單日爆倉 | 任何一天（一場）虧損達 $3,000（已實現＋未平倉，含手續費）即爆倉 | `CONTEST_DAILY_LOSS=3000` |
| 爆倉後 | 帳戶永久停用並從排行榜消失；參賽者**可以無限次開新帳戶**，新帳戶重新從 $50,000、第 0 天開始 | — |
| 名字 | 第一次參賽先登記；1～16 字，去頭尾空白，不可含控制字元或 `<` `>`；全站唯一（不分大小寫）。排行榜只顯示名字，不顯示 email | — |
| 模式（lane） | `exam` 手動交易、`teach` 教練示範、`ai-steady` AI穩健型、`ai-balanced` AI平衡型、`ai-aggressive` AI積極型（AI 依交易員風格分帳戶；分析方法是每場的設定，記在場次上）。標籤＝`名字-模式名稱`（模式名稱沿用 `GoodTraderLadder.LANES`） | — |
| 同時帳戶數 | 每人**每種模式**同一時間只有一個未爆倉的帳戶；不同模式的帳戶各自計算、各自爆倉，互不影響 | — |
| 商品 | **NQ 與 MNQ 都可以**，報名每一場時選擇。NQ 每點 $20、MNQ 每點 $2，tick 0.25；單邊手續費 NQ $2.25、MNQ $0.75 | — |
| 最大口數（預設） | 手動交易：NQ 1 口、MNQ 10 口（兩者曝險相同）。教練與 AI：固定 1 口 | `CONTEST_MAX_QTY_NQ=1`、`CONTEST_MAX_QTY_MNQ=10` |
| 排名 | 所有模式的帳戶在**同一個排行榜**，依**累計盈利**（權益 − $50,000，權益含未平倉）高到低；同分時交易天數多者、再早開戶者在前。排行榜顯示「名字-模式」、累計盈利、交易天數；可依模式篩選 | — |
| 場次長度（預設） | 120 根 1 分 K | `ROUND_BARS=120` |
| 推進速度（預設） | 每 2 秒一根 | `BAR_INTERVAL_MS=2000` |
| 開場時間（預設） | 每天台北 21:00、22:00 | `ROUND_SCHEDULE=21:00,22:00` |
| 報名截止（預設） | 開場後第 10 根之前可加入 | `ROUND_LATE_JOIN_BARS=10` |

### 撮合（必須與現有 `public/replay/sim.js` 一致）

- 直接在伺服器載入 `public/replay/sim.js`（`ExamSim.create`、`place`、`tick`、`flatten`、`barPath`），不要重寫一份。
- 每推進一根：先送出「上一根完成的 K 棒＋這一根的開盤價」，以開盤價 `tick(o, m, true)`；收到的委託立即以當時價格處理（市價買 ask、賣 bid；限價／停損依 sim.js 規則）。推進到下一根前，以 `barPath(bar, 30)` 的路徑逐點 `tick`，處理止盈止損與掛單。
- 每個帳戶在每個場次用一個 sim 實例（商品依報名時的選擇），`maxLoss` 設為 `CONTEST_DAILY_LOSS`（每場重新計算，因為一場就是一天）。sim 觸發 lock 即代表爆倉：強制平倉、帳戶狀態改為 `blown`。
- 進場必須附 TP、SL（點數）。範圍：SL 1–300 點、TP 1–600 點，0.25 tick。
- 場次結束時，所有部位以最後價平倉，原因「場次結束」。

### 教練與 AI 帳戶（伺服器代為下單）

和本機回放頁的規則完全一致，伺服器直接載入同一份檔案：

| 模式 | 判斷 | 載入 |
|---|---|---|
| `teach` | 最近 2 根已完成 1 分 K 同方向收盤（都收紅或都收黑），在下一根開盤進場；TP 10 點、SL 10 點 | 依 `public/replay/replay.js` 的 `coachStep` 規則移植到 `contest/server/traders.mjs`，加測試對照本機結果 |
| `ai-*` | 每根完整 5 分 K 收盤（1 分 K 分鐘數為 5 的倍數）呼叫 `GoodTraderAIDesk.deliberate({style, strategy, bars:已完成的 1 分 K, instrument, remainingRisk, closed})`。回傳交易員與各審查角色的討論（`discussion`）、最後動作與 `tpPoints`／`slPoints`；`action` 不是 `wait` 才以市價下 1 口 | `public/replay/ai-desk.js`、`public/replay/ai-traders.js`、`public/replay/ai-risk.js` |

- 只把**目前這一根之前已完成**的 K 棒交給判斷，不可傳入當根或未來資料。
- 持有部位或有掛單時不判斷。交易風格決定信心門檻、止損止盈倍數、單筆風險占今天剩餘額度的比例、一天最多幾筆、虧幾筆就停（穩健 75／1 筆／虧 1 停、平衡 60／2 筆／虧 1 停、積極 60／4 筆／虧 2 停，數值以 `ai-desk.js` 的 `STYLES` 為準）。
- 每次判斷都寫入 `ai_decisions`（含完整 `discussion`、`reason`、`confidence`、版本 `ai-desk-v1`＋`ai-traders-v1`），並送給該帳戶的觀看者顯示。
- 教練與 AI 帳戶**拒絕**參賽者送來的 `order.place`、`order.cancel`、`position.flatten`（`order.rejected`，原因「這個帳戶由教練／AI 操作」）。前端右側面板唯讀（`inert`），與本機回放頁相同。
- 參賽者為教練或 AI 帳戶報名一場時，只選商品（NQ／MNQ）；AI 帳戶的風格就是模式（例如 `ai-aggressive`），每場另選分析方法（自動選擇、趨勢跟隨、區間反轉、突破追價）。帳戶不需要有人在線，報名後由伺服器整場代操。

### 規則模組共用

`public/replay/ladder.js`（store version 3）已實作「玩家＋模式帳戶、$50,000 起始、一場算一天、任何一天 ≤ −$3,000 爆倉、所有模式同榜依累計盈利排名、名字驗證 `cleanPlayer`、標籤 `accountLabel`」。把純規則（模式清單、名字驗證、標籤、爆倉判斷、排序比較）抽成 `shared/contest-rules.js`，讓瀏覽器版和伺服器共用，並保留 `tests/core.test.mjs` 現有測試通過。

## 3. 平台需求檢查表（先確認「GPT SITE」能做到哪些）

部署前，代理先逐項確認並在回報中列出結果：

| # | 需求 | 用途 | 沒有時怎麼辦 |
|---|---|---|---|
| P1 | 能放靜態網頁（HTML／JS／CSS） | 前端 | 必要 |
| P2 | 能長時間執行 Node.js 20+ 程序（不是只有幾秒的 serverless 函式） | 場次時鐘、撮合 | 後端改放第 4 節的方案 B |
| P3 | 支援 WebSocket（`wss://`），連線至少能維持 10 分鐘 | 即時行情與排行榜 | 同上 |
| P4 | PostgreSQL 15+ | 帳戶、委託、成交、排行榜快照 | 同上（或用 Render／Neon／Supabase 的 Postgres） |
| P5 | 能設定機密環境變數 | OAuth 金鑰、Session 金鑰、資料庫連線 | 必要 |
| P6 | 自訂網域與 HTTPS | 登入 Cookie、OAuth 回呼 | 強烈建議 |

## 4. 兩種部署方式

### 方案 A：平台符合 P1–P6

一個服務同時提供前端與 API／WebSocket：

```
https://goodtrader.example.com/          靜態前端（public/）
https://goodtrader.example.com/api/...   HTTP API
wss://goodtrader.example.com/ws          WebSocket
```

### 方案 B：平台只能放靜態網頁（只有 P1）

- 前端放在 GPT SITE：`https://app.example.com`
- 後端放在支援長駐 Node 與 WebSocket 的主機（建議 Render Web Service＋Render Postgres；Fly.io、Railway 亦可）：`https://api.example.com`
- **兩者必須是同一個主網域的子網域**（同 site），登入 Cookie 才能用 `SameSite=Lax` 正常運作。不要用兩個不同的網域。
- 前端在 `public/contest/config.js` 設定 `API_ORIGIN = "https://api.example.com"`；後端 `ALLOWED_ORIGINS=https://app.example.com`。

## 5. 程式結構（新增）

```
contest/
  server/
    index.mjs          HTTP + WebSocket 入口，/healthz
    config.mjs         讀取並驗證環境變數，缺少就啟動失敗
    db.mjs             pg 連線池、交易
    auth.mjs           Google OAuth（OpenID Connect）、Session Cookie
    rounds.mjs         賽季／場次排程、場次時鐘
    market.mjs         合成行情產生器（以 HMAC(MARKET_SEED_SECRET, roundId) 為種子）
    engine.mjs         載入 public/replay/sim.js，每帳戶每場一個實例
    traders.mjs        教練規則與 AI 交易團隊（載入 ai-desk.js、ai-traders.js、ai-risk.js），每根推進後代為下單
    leaderboard.mjs    排名計算與廣播（每秒最多一次）
    protocol.mjs       WebSocket 訊息格式驗證
  migrations/
    001_init.sql
  test/
    engine.test.mjs    與 sim.js 逐筆一致、爆倉、場次結束平倉
    traders.test.mjs   教練與 AI 只看已完成 K 棒、與本機回放結果一致、拒絕手動委託
    protocol.test.mjs  訊息驗證、重複 clientOrderId
    e2e.mjs            兩個瀏覽器同場比賽、排行榜、爆倉消失
shared/
  contest-rules.js     起始資金、模式、名字驗證、標籤、爆倉判斷、排序（瀏覽器與伺服器共用）
public/contest/
  index.html           大廳：登記名字、下一場倒數、選模式報名、我的各模式帳戶
  play.html            比賽畫面：沿用回放交易台（模式分頁、行情與播放列、右側面板）；手動可下單，教練／AI 面板唯讀並顯示逐項檢查與決策紀錄；即時排行榜
  contest.js
  config.js            API_ORIGIN（方案 A 留空）
```

`research/`（含 `ai-traders-backtest.mjs`）與任何歷史行情檔是**本機研究工具**，不部署、不放進 `public/`。`scripts/serve.mjs` 和 `server/decide.mjs` 是**本機 AI 工具**，只接受本機連線，並會呼叫使用者電腦上的 Codex CLI。**不要部署到公開主機**，比賽伺服器也不要 import 它們。

## 6. 安裝套件

只加這三個執行期套件：

```bash
npm install ws pg openid-client
```

| 套件 | 用途 |
|---|---|
| `ws` | WebSocket 伺服器 |
| `pg` | PostgreSQL |
| `openid-client` | Google 登入（OpenID Connect） |

Session Cookie 用 `node:crypto` 的 HMAC 簽章，不另裝套件。開發測試沿用 repo 現有的 `playwright`。

新增 npm scripts：

```json
{
  "contest:migrate": "node contest/server/migrate.mjs",
  "contest:start": "node contest/server/index.mjs",
  "contest:test": "node --test contest/test/*.test.mjs",
  "contest:e2e": "node contest/test/e2e.mjs"
}
```

## 7. 環境變數

| 變數 | 必填 | 說明 |
|---|---|---|
| `PORT` | 是 | 伺服器埠，平台通常自動提供 |
| `DATABASE_URL` | 是 | `postgres://...`，正式環境需 SSL |
| `SESSION_SECRET` | 是 | 至少 32 位元組的隨機字串 |
| `MARKET_SEED_SECRET` | 是 | 至少 32 位元組；產生每場行情的種子，外洩就能預知行情 |
| `PUBLIC_ORIGIN` | 是 | 前端網址，例如 `https://app.example.com` |
| `ALLOWED_ORIGINS` | 是 | 允許的前端來源，逗號分隔；WebSocket 也檢查 Origin |
| `GOOGLE_CLIENT_ID`、`GOOGLE_CLIENT_SECRET` | 是 | Google Cloud Console 建立的 OAuth 用戶端 |
| `OAUTH_REDIRECT_URL` | 是 | 例如 `https://api.example.com/api/auth/callback` |
| `ADMIN_USER_IDS` | 否 | 可以建立賽季、暫停場次的使用者 id（不用 email） |
| `CONTEST_*`、`ROUND_*`、`BAR_INTERVAL_MS` | 否 | 第 2 節規則，有預設值（沒有時區變數：一場就是一天） |

產生隨機金鑰：

```bash
node -e "console.log(require('crypto').randomBytes(48).toString('base64url'))"
```

金鑰只放在平台的機密設定，不進 Git、不進前端、不寫進日誌。

## 8. 資料庫（`contest/migrations/001_init.sql`）

```sql
create table users (
  id uuid primary key default gen_random_uuid(),
  oauth_provider text not null,
  oauth_subject text not null,
  nickname text check (char_length(nickname) between 1 and 16),   -- 第一次參賽前登記；未登記為 null
  created_at timestamptz not null default now(),
  unique (oauth_provider, oauth_subject)
);
create unique index users_nickname_unique on users (lower(nickname)) where nickname is not null;
create table seasons (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  starts_at timestamptz not null,
  ends_at timestamptz not null,
  time_zone text not null,
  start_balance numeric(12,2) not null,
  daily_loss numeric(12,2) not null,
  max_qty_nq int not null default 1,
  max_qty_mnq int not null default 10,
  created_at timestamptz not null default now()
);
create table rounds (
  id uuid primary key default gen_random_uuid(),
  season_id uuid not null references seasons(id),
  starts_at timestamptz not null,
  bar_count int not null,
  bar_interval_ms int not null,
  market_hash text,                -- 場次結束後才公開
  status text not null check (status in ('scheduled','live','finished','cancelled')),
  unique (season_id, starts_at)
);
create table accounts (
  id uuid primary key default gen_random_uuid(),
  season_id uuid not null references seasons(id),
  user_id uuid not null references users(id),
  lane text not null check (lane in ('exam','teach','ai-steady','ai-balanced','ai-aggressive')),
  status text not null check (status in ('active','blown')),
  blown_at timestamptz,
  blown_reason text,
  trading_days int not null default 0,   -- 一場算一天
  created_at timestamptz not null default now()
);
-- 爆倉後可以無限次開新帳戶；每種模式同一時間只能有一個未爆倉帳戶
create unique index one_active_account on accounts (season_id, user_id, lane) where status = 'active';
create table round_entries (
  round_id uuid not null references rounds(id),
  account_id uuid not null references accounts(id),
  joined_bar int not null,
  instrument text not null check (instrument in ('NQ','MNQ')),
  primary key (round_id, account_id)
);
create table orders (
  id uuid primary key default gen_random_uuid(),
  round_id uuid not null references rounds(id),
  account_id uuid not null references accounts(id),
  client_order_id text not null,
  type text not null check (type in ('MKT','LMT','STP','CANCEL','FLATTEN')),
  side int check (side in (-1,1)),
  qty int,
  price numeric(12,2),
  tp_points numeric(8,2),
  sl_points numeric(8,2),
  received_at timestamptz not null default now(),
  received_bar int not null,
  result text not null,
  unique (account_id, client_order_id)
);
create table fills (
  id uuid primary key default gen_random_uuid(),
  round_id uuid not null references rounds(id),
  account_id uuid not null references accounts(id),
  order_id uuid references orders(id),
  bar int not null,
  side int not null,
  qty int not null,
  price numeric(12,2) not null,
  commission numeric(8,2) not null,
  reason text not null,
  created_at timestamptz not null default now()
);
create table ai_decisions (
  id uuid primary key default gen_random_uuid(),
  round_id uuid not null references rounds(id),
  account_id uuid not null references accounts(id),
  bar int not null,                -- 判斷時的 bar 序號；只用了這之前已完成的 K 棒
  version text not null,           -- ai-desk-v1+ai-traders-v1 或 coach-consecutive-v1
  style text,                      -- 交易員風格（AI 帳戶）
  strategy text not null,          -- 實際使用的分析方法（自動選擇時為被選中的那一個）
  action text not null check (action in ('wait','long','short')),
  confidence int not null,
  decision jsonb not null,         -- discussion（每位角色的發言與同意／否決）、reason、tpPoints、slPoints、metrics
  order_id uuid references orders(id),
  created_at timestamptz not null default now(),
  unique (round_id, account_id, bar)
);
create table equity_snapshots (
  round_id uuid not null references rounds(id),
  account_id uuid not null references accounts(id),
  bar int not null,
  equity numeric(12,2) not null,
  day_pnl numeric(12,2) not null,
  open_pnl numeric(12,2) not null,
  max_drawdown numeric(12,2) not null,
  primary key (round_id, account_id, bar)
);
create table account_events (
  id bigserial primary key,
  account_id uuid not null references accounts(id),
  round_id uuid references rounds(id),
  kind text not null,
  detail jsonb not null default '{}',
  created_at timestamptz not null default now()
);
create index on equity_snapshots (round_id, bar);
create index on account_events (account_id, created_at);
```

## 9. HTTP API

| 方法 | 路徑 | 說明 |
|---|---|---|
| GET | `/healthz` | 健康檢查：資料庫可連線、時鐘正常 |
| GET | `/api/auth/login` | 轉到 Google 登入 |
| GET | `/api/auth/callback` | OAuth 回呼，建立 Session Cookie（`HttpOnly; Secure; SameSite=Lax`） |
| POST | `/api/auth/logout` | 登出 |
| GET | `/api/me` | 目前使用者、名字、本賽季各模式帳戶 |
| POST | `/api/nickname` | 登記或更換名字（1～16 字、全站唯一、過濾不當字）；更換後排行榜標籤跟著改 |
| GET | `/api/season` | 目前賽季規則、模式清單與下一場時間 |
| POST | `/api/season/join` | body `{lane}`：取得這個模式的目前帳戶；沒有或已爆倉時開新的 $50,000 帳戶。未登記名字回 409 |
| GET | `/api/leaderboard?season=&lane=` | 目前排行（未爆倉帳戶，含 label、lane）；`lane` 省略為全部模式 |
| GET | `/api/accounts/:id/decisions?round=` | 教練／AI 帳戶在某場的判斷紀錄（場次結束後公開；進行中只有帳戶擁有者可看） |
| GET | `/api/rounds/:id/replay` | 場次結束後：行情雜湊、全部成交，供重算驗證 |

所有寫入 API 檢查 Origin 與 Session，並限制頻率。

## 10. WebSocket 協定（`/ws`）

連線時帶 Session Cookie；伺服器檢查 Origin。每個訊息都是 JSON，`type` 必填，未知欄位拒絕。

伺服器 → 瀏覽器：

| type | 內容 |
|---|---|
| `round.state` | roundId、狀態、開始時間、bar 序號、總根數 |
| `round.bar` | roundId、bar 序號、剛完成的 K 棒 {o,h,l,c}、這一根開盤價 |
| `account.update` | 權益、累計盈利、交易天數、本場損益、本場距爆倉剩多少、部位、掛單 |
| `fill` | 成交明細 |
| `order.rejected` | clientOrderId、原因 |
| `leaderboard` | 前 50 名 {rank, accountId, label（名字-模式）, nickname, lane, profit, equity, tradingDays, dayPnl, live}、我的各帳戶名次、在線人數；每秒最多一次 |
| `trader.decision` | 只送給帳戶擁有者：accountId、bar、action、confidence、reason、discussion（角色、發言、同意／否決）、tpPoints、slPoints、是否下單 |
| `account.blown` | accountId、時間、原因；前端停用該帳戶的交易按鈕 |
| `leaderboard.remove` | 爆倉帳戶的 accountId 與 label，前端從榜上移除 |

瀏覽器 → 伺服器：

| type | 內容 |
|---|---|
| `round.join` | roundId、lane、instrument（NQ／MNQ）。教練與 AI 帳戶報名後由伺服器代操 |
| `order.place` | clientOrderId、side（1／−1）、orderType（MKT／LMT／STP）、qty、price（LMT／STP 必填）、tpPoints、slPoints |
| `order.cancel` | clientOrderId |
| `position.flatten` | clientOrderId |

- 同一個 `clientOrderId` 只處理一次。
- 未來的 K 棒永遠不送到前端；`market_hash` 在場次結束後才公開。
- 帳戶已爆倉、場次未開或已結束、超過口數、缺 TP／SL、帳戶是教練或 AI 模式：回 `order.rejected`。

## 11. 本機開發與測試

```bash
npm install
npm install ws pg openid-client
docker run -d --name gt-pg -e POSTGRES_PASSWORD=dev -p 5432:5432 postgres:16
export DATABASE_URL=postgres://postgres:dev@localhost:5432/postgres
export SESSION_SECRET=$(node -e "console.log(require('crypto').randomBytes(48).toString('base64url'))")
export MARKET_SEED_SECRET=$(node -e "console.log(require('crypto').randomBytes(48).toString('base64url'))")
export PUBLIC_ORIGIN=http://localhost:8780 ALLOWED_ORIGINS=http://localhost:8780 PORT=8780
npm run contest:migrate
npm run contest:start
```

本機測試可加 `CONTEST_DEV_LOGIN=1` 使用假登入（只在 `NODE_ENV!=='production'` 生效，正式環境出現就拒絕啟動）。

每次提交前必須通過：

```bash
npm test
npm run check
npm run test:browser
npm run contest:test
npm run contest:e2e
```

## 12. 上線步驟

1. 依第 3 節確認平台能力，選方案 A 或 B。
2. 建立 PostgreSQL，取得 `DATABASE_URL`。
3. 在 Google Cloud Console 建立 OAuth 用戶端（網頁應用程式），授權重新導向 URI 填 `OAUTH_REDIRECT_URL`。
4. 在平台機密設定填入第 7 節所有必填變數。
5. 執行 `npm run contest:migrate`。
6. 啟動 `npm run contest:start`；確認 `/healthz` 回 200。
7. 用管理員帳號建立第一個賽季。
8. 依第 13 節驗收；通過後才公開網址。
9. 設定資料庫每日備份；日誌不得含金鑰、Cookie、OAuth token。

## 13. 驗收情境

| 編號 | 必過情境 |
|---|---|
| O01 | 未登入只能看排行榜；登入後先登記名字（重複、空白、超過 16 字、含 `<>` 被拒）才能報名，帳戶 $50,000 |
| O02 | 兩個不同使用者同場：同一時間收到同一根 K 棒，前端拿不到未來 K 棒（檢查網路紀錄） |
| O03 | 同一組委託在伺服器與本機 `sim.js` 重算，成交價、損益逐筆一致 |
| O04 | 帳戶在一場（一天）內虧到 −$3,000：伺服器強制平倉、狀態 blown、`account.blown` 送出、排行榜立刻移除、之後的委託全部拒絕、重新整理後仍是 blown |
| O05 | 第一場虧 $2,000、第二場再虧 $2,000：不爆倉（一場算一天），交易天數 2、累計盈利 −$4,000 |
| O06 | 同一個 `clientOrderId` 送兩次只成交一次；網路斷線重連後狀態一致 |
| O07 | 50 個模擬連線同場：排行榜每秒更新一次，伺服器 CPU 與延遲在可接受範圍 |
| O08 | 爆倉後可立即開新帳戶（$50,000、第 0 天），舊帳戶不再出現在排行榜；同一時間不能有兩個未爆倉帳戶；NQ 超過 1 口、MNQ 超過 10 口被拒 |
| O09 | 場次結束後 `/api/rounds/:id/replay` 公開行情雜湊與全部成交，用公開工具可重算排名 |
| O10 | 公開檔案掃描（`npm run check` 擴充）：前端與 Git 沒有金鑰、資料庫連線字串或 `MARKET_SEED_SECRET` |
| O11 | 桌機 1440 px、手機 390 px：大廳、比賽、排行榜可操作，無橫向溢出，鍵盤可用 |
| O12 | 同一人同時持有 `exam`、`teach`、`ai-aggressive` 三個未爆倉帳戶，排行榜顯示 `名字-手動交易`、`名字-教練示範`、`名字-AI積極型`；其中一個爆倉只移除那一個 |
| O13 | 教練與 AI 帳戶：判斷只用已完成 K 棒（測試改動未來 K 棒不影響判斷）；同一段行情在伺服器與本機 `ai-desk.js`／回放頁得到相同的討論、成交與損益；任何審查角色否決就不下單；參賽者對這些帳戶送 `order.place` 被拒；面板唯讀並顯示團隊討論 |
| O14 | 每次教練／AI 判斷寫入 `ai_decisions`，場次結束後可從 `/api/accounts/:id/decisions` 取回並與成交對照 |

## 14. 持有人仍可調整的預設

口數上限、場次時間與速度、報名截止根數，都在第 2 節。名字全站唯一是預設；若持有人想允許同名，改為顯示「名字#短碼」。目前是 DEMO，沒有報名費或獎金；若之後要涉及金錢，上線前需確認當地博弈與金融法規。
