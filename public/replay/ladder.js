// 本機練習天梯。
// 帳戶：每個帳戶都從 $50,000 開始，手動練習的損益（含進行中場次的未平倉）累計在同一個帳戶。
// 爆倉：同一天（台北日期）虧損達 $3,000，帳戶立即爆倉、不能再交易，帳戶和它的所有場次從天梯移除；下一場開新帳戶。
// 這份規則會與雲端競賽伺服器共用，見 docs/ONLINE-LADDER-DESIGN.md。
// 排名：同一行情、商品、日損額度與手續費為一組，首次練習與已知結局的重練分開排名。
// 資料只存在這個瀏覽器。
(function(root) {
  const KEY = "goodTrader.ladder.v1";
  const LIVE_KEY = "goodTrader.ladder.live.v1";
  const LIVE_TTL_MS = 12 * 60 * 60 * 1000;
  const STARTING_BALANCE = 50000;
  const MAX_DAILY_LOSS = 3000;
  const DAY_TIME_ZONE = "Asia/Taipei";
  const dayFormat = new Intl.DateTimeFormat("en-CA", {timeZone:DAY_TIME_ZONE, year:"numeric", month:"2-digit", day:"2-digit"});
  const dayKey = value => dayFormat.format(new Date(value));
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
  const emptyStore = () => ({type:"good-trader-ladder", version:2, currentAccountId:null, accounts:[], entries:[]});

  function entryFromRecord(record, savedAt = new Date().toISOString(), {live = false, accountId = record?.accountId} = {}) {
    if (record?.type !== "good-trader-session" || record.version !== 1 || (!live && record.ended !== true)) return {entry:null,reason:"本局尚未結算。"};
    if (record.mode !== "exam") return {entry:null,reason:"教學與全 AI 是示範，不計入練習天梯。"};
    const stats = root.GoodTraderStats.summarize(record.closed);
    const entry = {
      version:1, sessionId:record.sessionId, parentSessionId:record.parentSessionId || null, accountId, savedAt,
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
    if (!text(entry.scenario, 100) || !entry.scenario || !text(entry.scenarioTitle, 200)) throw Error("天梯紀錄情境無效。");
    if (typeof entry.repeat !== "boolean" || !Number.isInteger(entry.attempt) || entry.attempt < 1 || entry.repeat !== entry.attempt > 1) throw Error("天梯紀錄的首次／重練標示不一致。");
    if (!["NQ","MNQ"].includes(entry.instrument) || !HASH.test(entry.datasetHash || "") || !["synthetic","user-file"].includes(entry.datasetSource)) throw Error("天梯紀錄商品或行情來源無效。");
    if (!finite(entry.dailyLimit) || entry.dailyLimit <= 0 || !finite(entry.commissionPerSide) || entry.commissionPerSide < 0) throw Error("天梯紀錄風控或成本無效。");
    if (![entry.trades,entry.wins,entry.losses,entry.breakeven].every(count) || entry.wins + entry.losses + entry.breakeven !== entry.trades) throw Error("天梯紀錄筆數不一致。");
    if (!finite(entry.net) || !finite(entry.maxDrawdown) || entry.maxDrawdown < 0 || typeof entry.dailyLossHit !== "boolean") throw Error("天梯紀錄損益無效。");
    return entry;
  }
  function validateAccount(account) {
    if (!account || !UUID.test(account.id || "") || !time(account.createdAt) || account.startingBalance !== STARTING_BALANCE || account.maxDailyLoss !== MAX_DAILY_LOSS || (account.blownAt !== null && !time(account.blownAt))) throw Error("天梯帳戶資料無效。");
    return account;
  }
  const newAccount = (createdAt = new Date().toISOString()) => ({id:uuid(), createdAt, startingBalance:STARTING_BALANCE, maxDailyLoss:MAX_DAILY_LOSS, blownAt:null});

  // ---- 儲存格式 v2；v1（無帳戶）自動搬到一個新帳戶 ----
  function parseStore(raw) {
    if (raw === null || raw === undefined) return emptyStore();
    const data = typeof raw === "string" ? JSON.parse(raw) : raw;
    if (data?.type !== "good-trader-ladder" || !Array.isArray(data.entries) || data.entries.length > MAX_ENTRIES) throw Error("天梯檔案格式或版本不符。");
    if (data.version === 1) {
      const account = newAccount(data.entries.map(entry => entry.savedAt).filter(time).sort()[0] || new Date().toISOString());
      const store = {...emptyStore(), currentAccountId:account.id, accounts:[account], entries:data.entries.map(entry => validateEntry({...entry, accountId:account.id}))};
      refreshBlown(store, [], account.createdAt);
      return store;
    }
    if (data.version !== 2 || !Array.isArray(data.accounts) || data.accounts.length > MAX_ACCOUNTS) throw Error("天梯檔案格式或版本不符。");
    const accounts = data.accounts.map(validateAccount);
    const ids = new Set(accounts.map(account => account.id));
    if (ids.size !== accounts.length) throw Error("天梯帳戶重複。");
    const entries = data.entries.map(validateEntry);
    if (entries.some(entry => !ids.has(entry.accountId))) throw Error("天梯紀錄指向不存在的帳戶。");
    if (data.currentAccountId !== null && !ids.has(data.currentAccountId)) throw Error("目前帳戶不存在。");
    return {...emptyStore(), currentAccountId:data.currentAccountId, accounts, entries};
  }
  const serialize = store => JSON.stringify({type:"good-trader-ladder", version:2, currentAccountId:store.currentAccountId, accounts:store.accounts, entries:store.entries});
  function load(storage) {
    const raw = storage.getItem(KEY);
    try { return {store:parseStore(raw), error:null, raw}; }
    catch (error) { return {store:emptyStore(), error:error.message, raw}; }
  }
  function save(storage, store) { storage.setItem(KEY, serialize(store)); }

  // ---- 帳戶 ----
  // 依台北日期加總每天的損益；當天合計 ≤ −$3,000 即爆倉。
  function accountState(store, accountId, live = [], now = new Date().toISOString()) {
    const account = store.accounts.find(item => item.id === accountId);
    if (!account) return null;
    const finished = new Set(store.entries.map(entry => entry.sessionId));
    const settled = store.entries.filter(entry => entry.accountId === accountId);
    const open = live.filter(entry => entry.accountId === accountId && !finished.has(entry.sessionId));
    const days = new Map();
    for (const entry of [...settled, ...open]) days.set(dayKey(entry.savedAt), (days.get(dayKey(entry.savedAt)) || 0) + entry.net);
    const today = dayKey(now);
    const todaySettled = settled.filter(entry => dayKey(entry.savedAt) === today).reduce((sum, entry) => sum + entry.net, 0);
    const pnl = [...days.values()].reduce((sum, value) => sum + value, 0);
    const todayPnl = days.get(today) || 0;
    const worstDay = Math.min(0, ...days.values());
    return {account, equity:cents(account.startingBalance + pnl), pnl:cents(pnl), todayPnl:cents(todayPnl), worstDay:cents(worstDay),
      todayRoom:cents(Math.max(0, account.maxDailyLoss + todayPnl)), todaySettledRoom:cents(Math.max(0, account.maxDailyLoss + todaySettled)),
      sessions:settled.length, live:open.length, blown:account.blownAt !== null || worstDay <= -account.maxDailyLoss + EPS};
  }
  // 爆倉時間寫入後不會恢復。
  function refreshBlown(store, live = [], now = new Date().toISOString()) {
    const blown = [];
    for (const account of store.accounts) {
      if (account.blownAt !== null) continue;
      if (accountState(store, account.id, live, now).blown) { account.blownAt = now; blown.push(account.id); }
    }
    return blown;
  }
  function ensureCurrent(store, now = new Date().toISOString()) {
    const current = store.accounts.find(account => account.id === store.currentAccountId);
    if (current && current.blownAt === null) return {account:current, created:false};
    if (store.accounts.length >= MAX_ACCOUNTS) store.accounts.shift();
    const account = newAccount(now);
    store.accounts.push(account); store.currentAccountId = account.id;
    return {account, created:true};
  }
  // 回放開始前呼叫：取得目前帳戶（爆倉或第一次使用時開新帳戶）。
  function currentAccount(storage, now = new Date().toISOString()) {
    const {store, error} = load(storage);
    if (error) return {error};
    const {account, created} = ensureCurrent(store, now);
    if (created) save(storage, store);
    return {error:null, created, state:accountState(store, account.id, loadLive(storage), now)};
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
    return {groups:list, accounts, active:accounts.filter(state => !state.blown), blownAccounts:accounts.filter(state => state.blown)};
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
    const accountId = store.accounts.some(account => account.id === sessionRecord?.accountId) ? sessionRecord.accountId : ensureCurrent(store, savedAt).account.id;
    const {entry, reason} = entryFromRecord(sessionRecord, savedAt, {accountId});
    if (!entry) return {saved:false, reason};
    const existing = store.entries.find(item => item.sessionId === entry.sessionId);
    if (!existing) {
      store.entries.push(entry);
      store.entries.sort((a, b) => Date.parse(a.savedAt) - Date.parse(b.savedAt));
      if (store.entries.length > MAX_ENTRIES) store.entries.splice(0, store.entries.length - MAX_ENTRIES);
    }
    refreshBlown(store, [], savedAt);
    save(storage, store);
    const state = accountState(store, accountId, [], savedAt);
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
    const state = accountState(store, entry.accountId, live, savedAt);
    if (state.blown) { delete slots[slot]; writeLive(storage, slots); return {live:false, blownUp:true, account:state}; }
    return {live:true, blownUp:false, account:state, placement:placement(store, entry.sessionId, live)};
  }
  function clearLive(storage, slot) {
    const slots = readLive(storage);
    if (Object.hasOwn(slots, slot)) { delete slots[slot]; writeLive(storage, slots); }
  }

  // ---- 匯入合併：相同 id 保留既有內容，衝突只回報 ----
  function merge(existing, incoming) {
    const store = {...existing, accounts:[...existing.accounts], entries:[...existing.entries]};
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
    if (!store.currentAccountId) store.currentAccountId = incoming.currentAccountId;
    refreshBlown(store);
    return {store, added, duplicates, conflicts, dropped};
  }

  root.GoodTraderLadder = {KEY, LIVE_KEY, LIVE_TTL_MS, STARTING_BALANCE, MAX_DAILY_LOSS, DAY_TIME_ZONE, dayKey, MAX_ENTRIES,
    entryFromRecord, validateEntry, parseStore, serialize, load, save, emptyStore,
    accountState, currentAccount, accountStatus, groupKey, board, placement, record, loadLive, setLive, clearLive, merge};
})(globalThis);
