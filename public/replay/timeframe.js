// Only completed one-minute bars enter this view. Gaps invalidate a whole bucket.
globalThis.GoodTraderTimeframe = {
  completedFiveMinuteBars(bars, cursor) {
    const buckets = new Map();
    for (const bar of bars.slice(0, cursor)) {
      const start = Math.floor(bar.m / 5) * 5;
      if (!buckets.has(start)) buckets.set(start, []);
      buckets.get(start).push(bar);
    }
    const result = [];
    for (const [start, group] of buckets) {
      if (group.length !== 5 || group.some((bar, i) => bar.m !== start + i)) continue;
      result.push({m:start,o:group[0].o,h:Math.max(...group.map(b=>b.h)),l:Math.min(...group.map(b=>b.l)),c:group[4].c});
    }
    return result;
  }
};
