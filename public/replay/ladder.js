// 本機練習天梯：手動練習依相同行情與風控條件分組排名，首次練習與已知結局的重練分開排名。
// 進行中的場次即時列入（含未平倉損益）；觸發本局日損上限（爆倉）的場次立即移出排名。
// 資料只存在這個瀏覽器。
(function(root) {
  const KEY = "goodTrader.ladder.v1";
  const LIVE_KEY = "goodTrader.ladder.live.v1";
  const LIVE_TTL_MS = 12 * 60 * 60 * 1000;
  const MAX_ENTRIES = 2000;
  const UUID = /^[a-f0-9-]{36}$/i;
  const HASH = /^[a-f0-9]{64}$/i;
  const finite = value => typeof value === "number" && Number.isFinite(value);
  const count = value => Number.isInteger(value) && value >= 0;
  const text = (value, max) => typeof value === "string" && value.length <= max;

  function entryFromRecord(record, savedAt = new Date().toISOString(), {live = false} = {}) {
    if (record?.type !== "good-trader-session" || record.version !== 1 || (!live && record.ended !== true)) return {entry:null,reason:"本局尚未結算。"};
    if (record.mode !== "exam") return {entry:null,reason:"教學與全 AI 是示範，不計入個人天梯。"};
    const stats = root.GoodTraderStats.summarize(record.closed);
    const source = record.dataset?.source?.type;
    const entry = {
      version:1, sessionId:record.sessionId, parentSessionId:record.parentSessionId || null, savedAt,
      scenario:record.scenario, scenarioTitle:record.scenarioTitle || record.scenario,
      repeat:!!record.repeat, attempt:record.attempt,
      instrument:record.instrument, datasetHash:record.dataset?.hash, datasetSource:source,
      dailyLimit:record.simulation?.dailyLimit, commissionPerSide:record.simulation?.commissionPerSide,
      trades:stats.trades, wins:stats.wins, losses:stats.losses, breakeven:stats.breakeven,
      net:Math.round((live && finite(record.equity) ? record.equity : stats.total)*100)/100,
      maxDrawdown:Math.round((record.maxDrawdown ?? 0)*100)/100,
      dailyLossHit:!!record.dailyLossHit
    };
    if (live) entry.live = true;
    validateEntry(entry);
    return {entry,reason:null};
  }

  function validateEntry(entry) {
    if (entry && Object.hasOwn(entry, "live") && entry.live !== true) throw Error("天梯即時標記無效。");
    if (!entry || entry.version !== 1 || !UUID.test(entry.sessionId || "") || (entry.parentSessionId !== null && !UUID.test(entry.parentSessionId || ""))) throw Error("天梯紀錄識別碼無效。");
    if (!text(entry.savedAt, 40) || Number.isNaN(Date.parse(entry.savedAt))) throw Error("天梯紀錄時間無效。");
    if (!text(entry.scenario, 100) || !entry.scenario || !text(entry.scenarioTitle, 200)) throw Error("天梯紀錄情境無效。");
    if (typeof entry.repeat !== "boolean" || !Number.isInteger(entry.attempt) || entry.attempt < 1 || entry.repeat !== entry.attempt > 1) throw Error("天梯紀錄的首次／重練標示不一致。");
    if (!["NQ","MNQ"].includes(entry.instrument) || !HASH.test(entry.datasetHash || "") || !["synthetic","user-file"].includes(entry.datasetSource)) throw Error("天梯紀錄商品或行情來源無效。");
    if (!finite(entry.dailyLimit) || entry.dailyLimit <= 0 || !finite(entry.commissionPerSide) || entry.commissionPerSide < 0) throw Error("天梯紀錄風控或成本無效。");
    if (![entry.trades,entry.wins,entry.losses,entry.breakeven].every(count) || entry.wins + entry.losses + entry.breakeven !== entry.trades) throw Error("天梯紀錄筆數不一致。");
    if (!finite(entry.net) || !finite(entry.maxDrawdown) || entry.maxDrawdown < 0 || typeof entry.dailyLossHit !== "boolean") throw Error("天梯紀錄損益無效。");
    return entry;
  }

  // 相同行情雜湊、商品、日損與費用才放在同一個天梯。
  const groupKey = entry => [entry.datasetHash, entry.instrument, entry.dailyLimit, entry.commissionPerSide].join("|");

  // 排名：淨損益高者在前；同分時未觸發日損、回撤較小、較早完成者在前。
  function compare(a, b) {
    return b.net - a.net || Number(a.dailyLossHit) - Number(b.dailyLossHit) || a.maxDrawdown - b.maxDrawdown || Date.parse(a.savedAt) - Date.parse(b.savedAt) || (a.sessionId < b.sessionId ? -1 : 1);
  }
  const ranked = list => [...list].sort(compare).map((entry, index) => ({...entry, rank:index + 1}));

  // 爆倉（觸發日損上限）的場次不排名，只計數。進行中的場次和已結算場次一起排名。
  function board(entries, live = []) {
    const groups = new Map();
    const finished = new Set(entries.map(entry => entry.sessionId));
    for (const entry of [...entries, ...live.filter(item => !finished.has(item.sessionId))]) {
      const key = groupKey(entry);
      if (!groups.has(key)) groups.set(key, {key, scenario:entry.scenario, scenarioTitle:entry.scenarioTitle, datasetSource:entry.datasetSource, datasetHash:entry.datasetHash, instrument:entry.instrument, dailyLimit:entry.dailyLimit, commissionPerSide:entry.commissionPerSide, first:[], repeat:[], blownUp:0, live:0, lastSavedAt:entry.savedAt});
      const group = groups.get(key);
      if (entry.dailyLossHit) { if (!entry.live) group.blownUp++; continue; }
      if (entry.live) group.live++;
      (entry.repeat ? group.repeat : group.first).push(entry);
      if (Date.parse(entry.savedAt) > Date.parse(group.lastSavedAt)) group.lastSavedAt = entry.savedAt;
    }
    return [...groups.values()].map(group => {
      const repeat = ranked(group.repeat);
      const chronological = group.repeat.filter(entry => !entry.live).sort((a, b) => Date.parse(a.savedAt) - Date.parse(b.savedAt));
      return {...group, first:ranked(group.first), repeat, sessions:group.first.length + group.repeat.length, latestRepeat:chronological.at(-1) || null};
    }).sort((a, b) => Date.parse(b.lastSavedAt) - Date.parse(a.lastSavedAt));
  }

  function placement(entries, sessionId, live = []) {
    const entry = entries.find(item => item.sessionId === sessionId) || live.find(item => item.sessionId === sessionId);
    if (!entry || entry.dailyLossHit) return null;
    const group = board(entries, live).find(item => item.key === groupKey(entry));
    const list = entry.repeat ? group.repeat : group.first;
    const rank = list.find(item => item.sessionId === sessionId).rank;
    return {board:entry.repeat ? "repeat" : "first", rank, total:list.length, personalBest:rank === 1, group};
  }

  // 合併紀錄：同一 sessionId 只保留一份；內容不同時保留既有紀錄並回報衝突。
  function merge(existing, incoming) {
    const byId = new Map(existing.map(entry => [entry.sessionId, entry]));
    let added = 0, duplicates = 0, conflicts = 0;
    for (const raw of incoming) {
      const entry = validateEntry(raw);
      const current = byId.get(entry.sessionId);
      if (!current) { byId.set(entry.sessionId, entry); added++; }
      else if (JSON.stringify(current) === JSON.stringify(entry)) duplicates++;
      else conflicts++;
    }
    const entries = [...byId.values()].sort((a, b) => Date.parse(a.savedAt) - Date.parse(b.savedAt));
    const dropped = Math.max(0, entries.length - MAX_ENTRIES);
    return {entries:entries.slice(dropped), added, duplicates, conflicts, dropped};
  }

  function parseStore(raw) {
    if (raw === null || raw === undefined) return [];
    const data = typeof raw === "string" ? JSON.parse(raw) : raw;
    if (data?.type !== "good-trader-ladder" || data.version !== 1 || !Array.isArray(data.entries) || data.entries.length > MAX_ENTRIES) throw Error("天梯檔案格式或版本不符。");
    return data.entries.map(validateEntry);
  }
  const serialize = entries => JSON.stringify({type:"good-trader-ladder", version:1, entries});

  function load(storage) {
    const raw = storage.getItem(KEY);
    try { return {entries:parseStore(raw), error:null, raw}; }
    catch (error) { return {entries:[], error:error.message, raw}; }
  }
  function save(storage, entries) { storage.setItem(KEY, serialize(entries)); }
  function record(storage, sessionRecord, savedAt) {
    const {entry, reason} = entryFromRecord(sessionRecord, savedAt);
    if (!entry) return {saved:false, reason};
    const current = load(storage);
    if (current.error) return {saved:false, reason:"既有天梯資料無法讀取，未覆寫。請到天梯頁下載原始資料。"};
    const result = merge(current.entries, [entry]);
    if (result.added) save(storage, result.entries);
    if (entry.dailyLossHit) return {saved:true, added:result.added > 0, blownUp:true, placement:null};
    return {saved:true, added:result.added > 0, blownUp:false, placement:placement(result.entries, entry.sessionId)};
  }

  // 進行中場次：每個練習欄位（slot）最多一筆，重練或重新開始時覆寫。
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
      try { validateEntry(entry); if (entry.live === true && !entry.dailyLossHit && now - Date.parse(entry.savedAt) <= LIVE_TTL_MS) out.push(entry); } catch {}
    }
    return out;
  }
  function setLive(storage, slot, sessionRecord, savedAt = new Date().toISOString()) {
    const {entry, reason} = entryFromRecord(sessionRecord, savedAt, {live:true});
    const slots = readLive(storage);
    if (!entry || entry.dailyLossHit) {
      delete slots[slot]; writeLive(storage, slots);
      return {live:false, blownUp:!!entry?.dailyLossHit, reason};
    }
    slots[slot] = entry; writeLive(storage, slots);
    const finished = load(storage);
    return {live:true, blownUp:false, placement:placement(finished.error ? [] : finished.entries, entry.sessionId, loadLive(storage, Date.parse(savedAt)))};
  }
  function clearLive(storage, slot) {
    const slots = readLive(storage);
    if (Object.hasOwn(slots, slot)) { delete slots[slot]; writeLive(storage, slots); }
  }

  root.GoodTraderLadder = {KEY, LIVE_KEY, LIVE_TTL_MS, loadLive, setLive, clearLive, MAX_ENTRIES, entryFromRecord, validateEntry, groupKey, board, placement, merge, parseStore, serialize, load, save, record};
})(globalThis);
