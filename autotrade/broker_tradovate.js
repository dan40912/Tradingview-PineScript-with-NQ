// Tradovate REST 下單：市價進場＋券商端 OCO（TP 限價、SL 停損）。預設模擬帳戶。
const { frontContract } = require("./calendar.js");
const URLS = { demo: "https://demo.tradovateapi.com/v1", live: "https://live.tradovateapi.com/v1" };
class Tradovate {
    constructor(env, cred, url) { this.env = env; this.base = url || URLS[env]; this.cred = cred; this.token = null; this.contracts = {}; }
    async req(method, p, body, retry = true) {
        const h = { "Content-Type": "application/json", Accept: "application/json" };
        if (p !== "/auth/accesstokenrequest") { await this.auth(); h.Authorization = "Bearer " + this.token; }
        const r = await fetch(this.base + p, { method, headers: h, body: body ? JSON.stringify(body) : undefined, signal: AbortSignal.timeout(8000) });
        if (r.status === 401 && retry && method === "GET") { this.token = null; return this.req(method, p, body, false); }   // 只重試查詢，下單絕不自動重送
        const t = await r.text(); let j; try { j = JSON.parse(t); } catch { throw new Error(`${p} HTTP ${r.status} 回應不是 JSON`); }
        if (!r.ok) throw new Error(`${p} HTTP ${r.status}：${j.errorText || t.slice(0, 200)}`);
        return j;
    }
    async auth() {
        if (this.token && Date.now() < this.exp - 15 * 60000) return;
        const j = await this.req("POST", "/auth/accesstokenrequest", this.cred);
        if (!j.accessToken) throw new Error("登入失敗：" + (j.errorText || (j["p-ticket"] ? "被要求等待／驗證（p-ticket）" : "沒有拿到 token")));
        this.token = j.accessToken; this.exp = Date.parse(j.expirationTime);
    }
    async init(accountName) {
        const a = (await this.req("GET", "/account/list")).filter((x) => x.active !== false);
        this.account = accountName ? a.find((x) => x.name === accountName) : a.length === 1 ? a[0] : null;
        if (!this.account) throw new Error(`找不到要用的帳戶，請設定 TRADOVATE_ACCOUNT（可用：${a.map((x) => x.name).join("、")}）`);
        return this.account.name;
    }
    symbol(key) { const c = frontContract(key); return "MNQ" + c[0] + c[2]; }        // H27 → MNQH7
    async contractId(sym) { return (this.contracts[sym] = this.contracts[sym] || (await this.req("GET", "/contract/find?name=" + sym)).id); }
    async position(sym) {
        const id = await this.contractId(sym), p = await this.req("GET", "/position/list");
        return p.filter((x) => x.accountId === this.account.id && x.contractId === id).reduce((s, x) => s + x.netPos, 0);
    }
    async anyPosition() { return (await this.req("GET", "/position/list")).some((x) => x.accountId === this.account.id && x.netPos !== 0); }
    async enter(d, sym) {
        const act = d.dir === 1 ? "Buy" : "Sell", back = d.dir === 1 ? "Sell" : "Buy";
        const j = await this.req("POST", "/order/placeoso", {
            accountSpec: this.account.name, accountId: this.account.id, action: act, symbol: sym, orderQty: d.qty, orderType: "Market", timeInForce: "Day", isAutomated: true,
            bracket1: { action: back, orderType: "Limit", price: d.tp, timeInForce: "GTC" },
            bracket2: { action: back, orderType: "Stop", stopPrice: d.sl, timeInForce: "GTC" }
        });
        if (j.failureReason && j.failureReason !== "Success" || !j.orderId) throw new Error(`下單被拒：${j.failureText || j.failureReason || "沒有 orderId"}`);
        return j.orderId;
    }
    async working(sym) {
        const id = await this.contractId(sym);
        return (await this.req("GET", "/order/list")).filter((o) => o.accountId === this.account.id && o.contractId === id && ["Working", "Suspended", "PendingNew"].includes(o.ordStatus));
    }
    // 平倉，再撤掉剩下的 TP／SL，避免之後反向開倉（呼叫端會重複檢查到歸零為止）
    async flatten(sym) {
        if (await this.position(sym)) await this.req("POST", "/order/liquidateposition", { accountId: this.account.id, contractId: await this.contractId(sym), admin: false });
        for (const o of await this.working(sym)) await this.req("POST", "/order/cancelorder", { orderId: o.id, isAutomated: true }).catch(() => {});
    }
}
module.exports = { Tradovate };
