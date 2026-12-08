import "../public/replay/contest-rules.js";
const rules=globalThis.GoodTraderContestRules;
export const LANES=Object.freeze(Object.fromEntries(Object.entries(rules.LANES).filter(([key])=>key!=="ai-external")));
export const {cleanPlayer,accountLabel,START_BALANCE,DAILY_LOSS,isBlown,compareAccounts}=rules;
