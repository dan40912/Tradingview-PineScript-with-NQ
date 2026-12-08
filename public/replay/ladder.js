// 本機練習天梯。
// 玩家：開始遊戲先登記名字。每個「玩家＋模式」是一個獨立帳戶，天梯顯示為「名字-模式」，例如 Jay-手動交易、Jay-AI趨勢跟隨。
// 帳戶：每個帳戶都從 $50,000 開始，損益（含進行中場次的未平倉）累計在同一個帳戶。手動交易、教練示範、AI 操盤都計入。
// 一天＝一場：每打一場就是一個交易日，可以連續交易很多天。
// 爆倉：任何一天（一場）虧損達 $3,000，帳戶立即爆倉、不能再交易，帳戶和它的所有場次從天梯移除；可以無限次開新帳戶。
// 帳戶排名看累計盈利（權益 − $50,000）。
// 這份規則會與雲端競賽伺服器共用，見 docs/ONLINE-LADDER-DESIGN.md。
// 排名：同一行情、商品、日損額度與手續費為一組，首次練習與已知結局的重練分開排名。
// 資料只存在這個瀏覽器。
(function(root) {
  const KEY = "goodTrader.ladder.v1";
  const LIVE_KEY = "goodTrader.ladder.live.v1";
  const LIVE_TTL_MS = 12 * 60 * 60 * 1000;
  const STARTING_BALANCE = 50000;
  const MAX_DAILY_LOSS = 3000;
  const MAX_ENTRIES = 2000;
  const MAX_ACCOUNTS = 500;
  const UUID = /^[a-f0-9-]{36}$/i;
  const HASH = /^[a-f0-9]{64}$/i;
  const EPS = 1e-9;
  const finite = value => typeof value === "number" && Number.isFinite(value);
  const count = value => Number.isInteger(value) && value >= 0;
  const text = (value, max) => typeof value === "string" && value.length <= max;
  const time = value => text(value, 40) && !Number.isNaN(Date.parse(value));
  const cents = value => Math.round(value * 100) / 100;
  const uuid = () => root.crypto.randomUUID();
  const emptyStore = () => ({type:"good-trader-ladder", version:3, current:{}, accounts:[], entries:[]});
  // 模式（lane）：同一個玩家每種模式各有一個帳戶。AI 依交易員風格分帳戶（穩健／平衡／積極）；ai-auto 等舊鍵保留給先前的紀錄。
  const LANES = {exam:"手動交易", teach:"教練示範", "ai-steady":"AI穩健型", "ai-balanced":"AI平衡型", "ai-aggressive":"AI積極型", "ai-auto":"AI自動選擇", "ai-trend":"AI趨勢跟隨", "ai-reversion":"AI區間反轉", "ai-breakout":"AI突破追價", "ai-external":"AI外部模型"};
  const LEGACY_PLAYER = "玩家";
  const PLAYER_MAX = 16;
  // 名字：去頭尾空白，1～16 字，不可含控制字元或 < >。
  function cleanPlayer(value) {
    const name = typeof value === "string" ? value.normalize("NFC").trim().replace(/\s+/g, " ") : "";
    if (!name || [...name].length > PLAYER_MAX || /[\u0000-\u001f\u007f<>]/.test(name)) return null;
    return name;
  }
  const laneLabel = lane => LANES[lane] || lane;
  const accountLabel = account => account.player + "-" + laneLabel(account.lane);
  const slotKey = (player, lane) => JSON.stringify([player, lane]);
  const laneOf = record => typeof record?.lane === "string" ? record.lane : record?.mode === "exam" ? "exam" : record?.mode === "teach" ? "teach" : record?.mode === "ai" ? "ai-external" : null;

  function entryFromRecord(record, savedAt = new Date().toISOString(), {live = false, accountId = record?.accountId} = {}) {
    if (record?.type !== "good-trader-session" || record.version !== 1 || (!live && record.ended !== true)) return {entry:null,reason:"本局尚未結算。"};
    const lane = laneOf(record);
    if (!Object.hasOwn(LANES, lane)) return {entry:null,reason:"不明的交易模式，不計入練習天梯。"};
    const stats = root.GoodTraderStats.summarize(record.closed);
    const entry = {
      version:1, sessionId:record.sessionId, parentSessionId:record.parentSessionId || null, accountId, lane, savedAt,
      scenario:record.scenario, scenarioTitle:record.scenarioTitle || record.scenario,
      repeat:!!record.repeat, attempt:record.attempt,
      instrument:record.instrument, datasetHash:record.dataset?.hash, datasetSource:record.dataset?.source?.type,
      dailyLimit:record.simulation?.dailyLimit, commissionPerSide:record.simulation?.commissionPerSide,
      trades:stats.trades, wins:stats.wins, losses:stats.losses, breakeven:stats.breakeven,
      net:cents(live && finite(record.equity) ? record.equity : stats.total),
      maxDrawdown:cents(record.maxDrawdown ?? 0),
      dailyLossHit:!!record.dailyLossHit
    };
    if (live) entry.live = true;
    validateEntry(entry);
    return {entry,reason:null};
  }

  function validateEntry(entry) {
    if (entry && Object.hasOwn(entry, "live") && entry.live !== true) throw Error("天梯即時標記無效。");
    if (!entry || entry.version !== 1 || !UUID.test(entry.sessionId || "") || !UUID.test(entry.accountId || "") || (entry.parentSessionId !== null && !UUID.test(entry.parentSessionId || ""))) throw Error("天梯紀錄識別碼無效。");
    if (!time(entry.savedAt)) throw Error("天梯紀錄時間無效。");
    if (!Object.hasOwn(LANES, entry.lane)) throw Error("天梯紀錄模式無效。");
    if (!text(entry.scenario, 100) || !entry.scenario || !text(entry.scenarioTitle, 200)) throw Error("天梯紀錄情境無效。");
    if (typeof entry.repeat !== "boolean" || !Number.isInteger(entry.attempt) || entry.attempt < 1 || entry.repeat !== entry.attempt > 1) throw Error("天梯紀錄的首次／重練標示不一致。");
    if (!["NQ","MNQ"].includes(entry.instrument) || !HASH.test(entry.datasetHash || "") || !["synthetic","user-file"].includes(entry.datasetSource)) throw Error("天梯紀錄商品或行情來源無效。");
    if (!finite(entry.dailyLimit) || entry.dailyLimit <= 0 || !finite(entry.commissionPerSide) || entry.commissionPerSide < 0) throw Error("天梯紀錄風控或成本無效。");
    if (![entry.trades,entry.wins,entry.losses,entry.breakeven].every(count) || entry.wins + entry.losses + entry.breakeven !== entry.trades) throw Error("天梯紀錄筆數不一致。");
    if (!finite(entry.net) || !finite(entry.maxDrawdown) || entry.maxDrawdown < 0 || typeof entry.dailyLossHit !== "boolean") throw Error("天梯紀錄損益無效。");
    return entry;
  }
  function validateAccount(account) {
    if (!account || !UUID.test(account.id || "") || !time(account.createdAt) || account.startingBalance !== STARTING_BALANCE || account.maxDailyLoss !== MAX_DAILY_LOSS || (account.blownAt !== null && !time(account.blownAt)) || cleanPlayer(account.player) !== account.player || !Object.hasOwn(LANES, account.lane)) throw Error("天梯帳戶資料無效。");
    return account;
  }
  const newAccount = (player, lane, createdAt = new Date().toISOString()) => ({id:uuid(), createdAt, startingBalance:STARTING_BALANCE, maxDailyLoss:MAX_DAILY_LOSS, blownAt:null, player, lane});

  // ---- 儲存格式 v3（玩家＋模式帳戶）；v1（無帳戶）、v2（無名字）自動搬到「玩家-手動交易」 ----
  function parseStore(raw) {
    if (raw === null || raw === undefined) return emptyStore();
    const data = typeof raw === "string" ? JSON.parse(raw) : raw;
    if (data?.type !== "good-trader-ladder" || !Array.isArray(data.entries) || data.entries.length > MAX_ENTRIES) throw Error("天梯檔案格式或版本不符。");
    if (data.version === 1) {
      const account = newAccount(LEGACY_PLAYER, "exam", data.entries.map(entry => entry.savedAt).filter(time).sort()[0] || new Date().toISOString());
      const store = {...emptyStore(), current:{[slotKey(LEGACY_PLAYER, "exam")]:account.id}, accounts:[account], entries:data.entries.map(entry => validateEntry({...entry, accountId:account.id, lane:"exam"}))};
      refreshBlown(store, [], account.createdAt);
      return store;
    }
    if (![2,3].includes(data.version) || !Array.isArray(data.accounts) || data.accounts.length > MAX_ACCOUNTS) throw Error("天梯檔案格式或版本不符。");
    const legacy = data.version === 2;
    const accounts = data.accounts.map(account => validateAccount(legacy ? {...account, player:LEGACY_PLAYER, lane:"exam"} : account));
    const ids = new Set(accounts.map(account => account.id));
    if (ids.size !== accounts.length) throw Error("天梯帳戶重複。");
    const entries = data.entries.map(entry => validateEntry(legacy ? {...entry, lane:"exam"} : entry));
    if (entries.some(entry => !ids.has(entry.accountId))) throw Error("天梯紀錄指向不存在的帳戶。");
    let current = {};
    if (legacy) { if (data.currentAccountId !== null) { if (!ids.has(data.currentAccountId)) throw Error("目前帳戶不存在。"); current = {[slotKey(LEGACY_PLAYER, "exam")]:data.currentAccountId}; } }
    else {
      if (!data.current || typeof data.current !== "object" || Array.isArray(data.current)) throw Error("天梯檔案格式或版本不符。");
      for (const [key, id] of Object.entries(data.current)) { if (!ids.has(id)) throw Error("目前帳戶不存在。"); current[key] = id; }
    }
    return {...emptyStore(), current, accounts, entries};
  }
  const serialize = store => JSON.stringify({type:"good-trader-ladder", version:3, current:store.current, accounts:store.accounts, entries:store.entries});
  function load(storage) {
    const raw = storage.getItem(KEY);
    try { return {store:parseStore(raw), error:null, raw}; }
    catch (error) { return {store:emptyStore(), error:error.message, raw}; }
  }
  function save(storage, store) { storage.setItem(KEY, serialize(store)); }

  // ---- 帳戶 ----
  // 每一場是一個交易日。任何一天虧損 ≤ −$3,000 即爆倉；「今天」是正在進行的那一場。
  function accountState(store, accountId, live = []) {
    const account = store.accounts.find(item => item.id === accountId);
    if (!account) return null;
    const finished = new Set(store.entries.map(entry => entry.sessionId));
    const settled = store.entries.filter(entry => entry.accountId === accountId);
    const open = live.filter(entry => entry.accountId === accountId && !finished.has(entry.sessionId));
    const days = [...settled, ...open].map(entry => entry.net);
    const pnl = days.reduce((sum, value) => sum + value, 0);
    const todayPnl = open.reduce((sum, entry) => sum + entry.net, 0);
    const worstDay = Math.min(0, ...days);
    return {account, label:accountLabel(account), equity:cents(account.startingBalance + pnl), pnl:cents(pnl), profit:cents(pnl), tradingDays:days.length,
      todayPnl:cents(todayPnl), worstDay:cents(worstDay), todayRoom:cents(Math.max(0, account.maxDailyLoss + todayPnl)), todaySettledRoom:account.maxDailyLoss,
      sessions:settled.length, live:open.length, blown:account.blownAt !== null || worstDay <= -account.maxDailyLoss + EPS};
  }
  // 爆倉時間寫入後不會恢復。
  function refreshBlown(store, live = [], now = new Date().toISOString()) {
    const blown = [];
    for (const account of store.accounts) {
      if (account.blownAt !== null) continue;
      if (accountState(store, account.id, live).blown) { account.blownAt = now; blown.push(account.id); }
    }
    return blown;
  }
  function ensureCurrent(store, player, lane, now = new Date().toISOString()) {
    const key = slotKey(player, lane);
    const current = store.accounts.find(account => account.id === store.current[key]);
    if (current && current.blownAt === null) return {account:current, created:false};
    if (store.accounts.length >= MAX_ACCOUNTS) {
      const used = new Set(store.entries.map(entry => entry.accountId));
      const index = store.accounts.findIndex(account => !used.has(account.id));
      if (index < 0) throw Error("天梯帳戶超過上限，請先匯出後清除。");
      store.accounts.splice(index, 1);
    }
    const account = newAccount(player, lane, now);
    store.accounts.push(account); store.current[key] = account.id;
    return {account, created:true};
  }
  // 回放開始前呼叫：取得這個玩家在這個模式的帳戶（爆倉或第一次使用時開新帳戶）。
  function currentAccount(storage, identity = {}, now = new Date().toISOString()) {
    if (typeof identity === "string") { now = identity; identity = {}; }
    const player = cleanPlayer(identity.player ?? LEGACY_PLAYER), lane = identity.lane ?? "exam";
    if (!player) return {error:"名字需要 1～" + PLAYER_MAX + " 個字。"};
    if (!Object.hasOwn(LANES, lane)) return {error:"不明的交易模式。"};
    const {store, error} = load(storage);
    if (error) return {error};
    let result;
    try { result = ensureCurrent(store, player, lane, now); } catch (failure) { return {error:failure.message}; }
    const {account, created} = result;
    if (created) save(storage, store);
    return {error:null, created, state:accountState(store, account.id, loadLive(storage))};
  }
  function accountStatus(storage, accountId) {
    const {store, error} = load(storage);
    return error ? null : accountState(store, accountId, loadLive(storage));
  }

  // ---- 排名 ----
  const groupKey = entry => [entry.datasetHash, entry.instrument, entry.dailyLimit, entry.commissionPerSide].join("|");
  // 淨損益高者在前；同分時未觸發日損、回撤較小、較早完成者在前。
  function compare(a, b) {
    return b.net - a.net || Number(a.dailyLossHit) - Number(b.dailyLossHit) || a.maxDrawdown - b.maxDrawdown || Date.parse(a.savedAt) - Date.parse(b.savedAt) || (a.sessionId < b.sessionId ? -1 : 1);
  }
  const ranked = list => [...list].sort(compare).map((entry, index) => ({...entry, rank:index + 1}));

  // 只有未爆倉帳戶的場次列入天梯；爆倉帳戶整個移除。
  function board(store, live = []) {
    const active = new Set(store.accounts.filter(account => !accountState(store, account.id, live).blown).map(account => account.id));
    const finished = new Set(store.entries.map(entry => entry.sessionId));
    const groups = new Map();
    for (const entry of [...store.entries, ...live.filter(item => !finished.has(item.sessionId))]) {
      if (!active.has(entry.accountId)) continue;
      const key = groupKey(entry);
      if (!groups.has(key)) groups.set(key, {key, scenario:entry.scenario, scenarioTitle:entry.scenarioTitle, datasetSource:entry.datasetSource, datasetHash:entry.datasetHash, instrument:entry.instrument, dailyLimit:entry.dailyLimit, commissionPerSide:entry.commissionPerSide, first:[], repeat:[], live:0, lastSavedAt:entry.savedAt});
      const group = groups.get(key);
      if (entry.live) group.live++;
      (entry.repeat ? group.repeat : group.first).push(entry);
      if (Date.parse(entry.savedAt) > Date.parse(group.lastSavedAt)) group.lastSavedAt = entry.savedAt;
    }
    const list = [...groups.values()].map(group => {
      const chronological = group.repeat.filter(entry => !entry.live).sort((a, b) => Date.parse(a.savedAt) - Date.parse(b.savedAt));
      return {...group, first:ranked(group.first), repeat:ranked(group.repeat), sessions:group.first.length + group.repeat.length, latestRepeat:chronological.at(-1) || null};
    }).sort((a, b) => Date.parse(b.lastSavedAt) - Date.parse(a.lastSavedAt));
    const accounts = store.accounts.map(account => accountState(store, account.id, live));
    // 帳戶天梯：未爆倉帳戶依累計盈利排名；同分時交易天數多、較早開戶者在前。
    const ranking = accounts.filter(state => !state.blown).sort((a, b) => b.profit - a.profit || b.tradingDays - a.tradingDays || Date.parse(a.account.createdAt) - Date.parse(b.account.createdAt)).map((state, index) => ({...state, rank:index + 1}));
    return {groups:list, accounts, active:ranking, blownAccounts:accounts.filter(state => state.blown)};
  }
  function placement(store, sessionId, live = []) {
    const entry = store.entries.find(item => item.sessionId === sessionId) || live.find(item => item.sessionId === sessionId);
    if (!entry) return null;
    const group = board(store, live).groups.find(item => item.key === groupKey(entry));
    if (!group) return null;
    const list = entry.repeat ? group.repeat : group.first;
    const rank = list.find(item => item.sessionId === sessionId).rank;
    return {board:entry.repeat ? "repeat" : "first", rank, total:list.length, personalBest:rank === 1, group};
  }

  // ---- 寫入 ----
  function record(storage, sessionRecord, savedAt = new Date().toISOString()) {
    const current = load(storage);
    if (current.error) return {saved:false, reason:"既有天梯資料無法讀取，未覆寫。請到天梯頁下載原始資料。"};
    const store = current.store;
    let accountId = sessionRecord?.accountId;
    if (!store.accounts.some(account => account.id === accountId)) {
      const player = cleanPlayer(sessionRecord?.player ?? LEGACY_PLAYER), lane = laneOf(sessionRecord);
      if (!player || !Object.hasOwn(LANES, lane)) return {saved:false, reason:"找不到本局帳戶。"};
      try { accountId = ensureCurrent(store, player, lane, savedAt).account.id; } catch (failure) { return {saved:false, reason:failure.message}; }
    }
    const {entry, reason} = entryFromRecord(sessionRecord, savedAt, {accountId});
    if (entry && store.accounts.find(account => account.id === accountId).lane !== entry.lane) return {saved:false, reason:"本局模式和帳戶不符。"};
    if (!entry) return {saved:false, reason};
    const existing = store.entries.find(item => item.sessionId === entry.sessionId);
    if (!existing) {
      store.entries.push(entry);
      store.entries.sort((a, b) => Date.parse(a.savedAt) - Date.parse(b.savedAt));
      if (store.entries.length > MAX_ENTRIES) store.entries.splice(0, store.entries.length - MAX_ENTRIES);
    }
    refreshBlown(store, [], savedAt);
    save(storage, store);
    const state = accountState(store, accountId);
    return {saved:true, added:!existing, blownUp:state.blown, account:state, placement:state.blown ? null : placement(store, entry.sessionId)};
  }

  // ---- 進行中場次（每個練習欄位一筆） ----
  function readLive(storage) {
    try {
      const data = JSON.parse(storage.getItem(LIVE_KEY) || "null");
      return data?.type === "good-trader-ladder-live" && data.version === 1 && data.slots && typeof data.slots === "object" ? data.slots : {};
    } catch { return {}; }
  }
  function writeLive(storage, slots) {
    if (Object.keys(slots).length) storage.setItem(LIVE_KEY, JSON.stringify({type:"good-trader-ladder-live", version:1, slots}));
    else storage.removeItem(LIVE_KEY);
  }
  function loadLive(storage, now = Date.now()) {
    const out = [];
    for (const entry of Object.values(readLive(storage))) {
      try { validateEntry(entry); if (entry.live === true && now - Date.parse(entry.savedAt) <= LIVE_TTL_MS) out.push(entry); } catch {}
    }
    return out;
  }
  function setLive(storage, slot, sessionRecord, savedAt = new Date().toISOString()) {
    const current = load(storage);
    if (current.error) return {live:false, reason:"既有天梯資料無法讀取。"};
    const store = current.store;
    const slots = readLive(storage);
    if (!store.accounts.some(account => account.id === sessionRecord?.accountId)) { delete slots[slot]; writeLive(storage, slots); return {live:false, reason:"找不到本局帳戶。"}; }
    const {entry, reason} = entryFromRecord(sessionRecord, savedAt, {live:true});
    if (!entry) { delete slots[slot]; writeLive(storage, slots); return {live:false, reason}; }
    slots[slot] = entry; writeLive(storage, slots);
    const live = loadLive(storage, Date.parse(savedAt));
    if (refreshBlown(store, live, savedAt).length) save(storage, store);
    const state = accountState(store, entry.accountId, live);
    if (state.blown) { delete slots[slot]; writeLive(storage, slots); return {live:false, blownUp:true, account:state}; }
    return {live:true, blownUp:false, account:state, placement:placement(store, entry.sessionId, live)};
  }
  function clearLive(storage, slot) {
    const slots = readLive(storage);
    if (Object.hasOwn(slots, slot)) { delete slots[slot]; writeLive(storage, slots); }
  }

  // ---- 匯入合併：相同 id 保留既有內容，衝突只回報 ----
  function merge(existing, incoming) {
    const store = {...existing, current:{...existing.current}, accounts:[...existing.accounts], entries:[...existing.entries]};
    const accountIds = new Map(store.accounts.map(account => [account.id, account]));
    for (const account of incoming.accounts) if (!accountIds.has(account.id)) { store.accounts.push(account); accountIds.set(account.id, account); }
    const byId = new Map(store.entries.map(entry => [entry.sessionId, entry]));
    let added = 0, duplicates = 0, conflicts = 0;
    for (const entry of incoming.entries) {
      const current = byId.get(entry.sessionId);
      if (!current) { byId.set(entry.sessionId, entry); added++; }
      else if (JSON.stringify(current) === JSON.stringify(entry)) duplicates++;
      else conflicts++;
    }
    const entries = [...byId.values()].sort((a, b) => Date.parse(a.savedAt) - Date.parse(b.savedAt));
    const dropped = Math.max(0, entries.length - MAX_ENTRIES);
    store.entries = entries.slice(dropped);
    if (store.accounts.length > MAX_ACCOUNTS) throw Error("天梯帳戶超過上限。");
    for (const [key, id] of Object.entries(incoming.current || {})) if (!Object.hasOwn(store.current, key)) store.current[key] = id;
    refreshBlown(store);
    return {store, added, duplicates, conflicts, dropped};
  }

  // ---- 玩家名字（這個瀏覽器目前的玩家） ----
  const PLAYER_KEY = "goodTrader.player.v1";
  function getPlayer(storage) { try { return cleanPlayer(storage.getItem(PLAYER_KEY)); } catch { return null; } }
  function setPlayer(storage, value) {
    const name = cleanPlayer(value);
    if (!name) return {ok:false, reason:"名字需要 1～" + PLAYER_MAX + " 個字，不能含 < 或 >。"};
    storage.setItem(PLAYER_KEY, name);
    return {ok:true, player:name};
  }

  root.GoodTraderLadder = {KEY, LIVE_KEY, PLAYER_KEY, PLAYER_MAX, LANES, LIVE_TTL_MS, STARTING_BALANCE, MAX_DAILY_LOSS, MAX_ENTRIES,
    cleanPlayer, laneLabel, accountLabel, getPlayer, setPlayer,
    entryFromRecord, validateEntry, parseStore, serialize, load, save, emptyStore,
    accountState, currentAccount, accountStatus, groupKey, board, placement, record, loadLive, setLive, clearLive, merge};
})(globalThis);
