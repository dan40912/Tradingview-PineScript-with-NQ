"use strict";

window.createTradeReviewChart = function (elements) {
  const canvas = elements.canvas;
  const context = canvas.getContext("2d");
  let record = null, bars = [], selected = null, cursor = 0, start = 0, end = 0;
  const format = value => Number(value).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const clock = minute => {
    const value = ((Math.floor(minute) % 1440) + 1440) % 1440;
    return String(Math.floor(value / 60)).padStart(2, "0") + ":" + String(value % 60).padStart(2, "0");
  };

  function knownBars() {
    const complete = bars.filter(bar => bar.m >= start && bar.m < Math.floor(cursor));
    const forming = bars.find(bar => bar.m === Math.floor(cursor));
    if (!forming) return complete;
    const fraction = cursor - Math.floor(cursor);
    const path = ExamSim.barPath(forming, 30).filter(point => point.f <= fraction + 1e-9);
    const prices = [forming.o, ...path.map(point => point.p)];
    let current = { ...forming, h: Math.max(...prices), l: Math.min(...prices), c: prices.at(-1), v: 0 };
    if (Math.abs(cursor - record.endMinute) < 1e-6 && record.barAtEnd?.m === forming.m) current = record.barAtEnd;
    complete.push(current);
    return complete;
  }

  const css = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  function draw() {
    const width = canvas.clientWidth, height = canvas.clientHeight;
    if (!width || !height) return;
    const scale = window.devicePixelRatio || 1;
    canvas.width = Math.round(width * scale);
    canvas.height = Math.round(height * scale);
    context.setTransform(scale, 0, 0, scale, 0, 0);
    context.fillStyle = css("--bg");
    context.fillRect(0, 0, width, height);
    if (!bars.length) {
      context.fillStyle = css("--muted");context.font = "14px system-ui";
      context.fillText("這個交易日的行情目前無法載入", 15, 40);
      return;
    }
    const visible = knownBars();
    if (!visible.length) return;
    const interval = visible.length > 500 ? 15 : visible.length > 150 ? 5 : 1;
    const candles = [];
    for (const bar of visible) {
      const minute = Math.floor(bar.m / interval) * interval;
      const previous = candles.at(-1);
      if (previous?.m === minute) {
        previous.h = Math.max(previous.h, bar.h);previous.l = Math.min(previous.l, bar.l);previous.c = bar.c;
      } else candles.push({ ...bar, m: minute });
    }
    const left = 9, right = width - 77, top = 26, bottom = height - 29;
    const values = candles.flatMap(bar => [bar.l, bar.h]);
    if (selected?.tIn <= cursor) values.push(selected.entry);
    if (selected?.tOut <= cursor && selected.exit != null) values.push(selected.exit);
    const min = Math.min(...values), max = Math.max(...values);
    const padding = Math.max(3, (max - min) * .15);
    const low = min - padding, high = max + padding;
    const y = price => top + (high - price) / (high - low) * (bottom - top);
    const slot = Math.max(1, (right - left) / Math.max(8, candles.length + 2));
    const x = index => left + (index + 1) * slot;
    function line(ax, ay, bx, by, color, dashed = false) {
      context.strokeStyle = color;context.lineWidth = 1;context.setLineDash(dashed ? [4, 4] : []);
      context.beginPath();context.moveTo(ax, ay);context.lineTo(bx, by);context.stroke();context.setLineDash([]);
    }
    context.font = "12px ui-monospace, monospace";context.textBaseline = "middle";
    for (let i = 0; i <= 4; i++) {
      const value = low + (high - low) * i / 4;
      line(left, y(value), right, y(value), css("--grid"));
      context.fillStyle = css("--muted");context.fillText(format(value), right + 6, y(value));
    }
    const spacing = Math.max(1, Math.ceil(78 / slot));
    candles.forEach((bar, index) => {
      const color = bar.c >= bar.o ? css("--buy") : css("--sell");
      const cx = x(index);
      line(cx, y(bar.h), cx, y(bar.l), color);
      context.fillStyle = color;
      context.fillRect(cx - Math.max(1, slot * .32), Math.min(y(bar.o), y(bar.c)), Math.max(2, slot * .64), Math.max(1.5, Math.abs(y(bar.o) - y(bar.c))));
      if (index % spacing === 0) {
        context.fillStyle = css("--muted");context.fillText(clock(bar.m), Math.max(3, cx - 17), height - 12);
      }
    });
    function marker(minute, price, label, color, offset) {
      if (minute > cursor || price == null) return;
      const index = candles.findIndex(bar => minute >= bar.m && minute < bar.m + interval);
      if (index < 0) return;
      const cx = x(index), cy = y(price);
      line(left, cy, right, cy, color, true);
      context.fillStyle = color;
      context.beginPath();context.arc(cx, cy, 5, 0, Math.PI * 2);context.fill();
      const labelY = Math.max(top + 8, Math.min(bottom - 8, cy + offset));
      context.font = "bold 12px system-ui";const labelWidth = context.measureText(label).width + 12;
      const labelX = Math.max(left, Math.min(right - labelWidth, cx - labelWidth / 2));
      context.fillRect(labelX, labelY - 10, labelWidth, 20);
      context.fillStyle = "#0d1b29";context.fillText(label, labelX + 6, labelY);
    }
    if (selected) {
      marker(selected.tIn, selected.entry, "進場均價 " + format(selected.entry), "#e4be60", -23);
      marker(selected.tOut, selected.exit, "出場 " + format(selected.exit), "#8fc2f5", 23);
    }
    context.fillStyle = css("--muted");context.font = "12px system-ui";context.fillText(interval + " 分 K · ET", 10, 12);
    elements.time.textContent = "回看至 " + clock(cursor) + " ET";
    elements.range.value = cursor;
  }

  function select(trade) {
    selected = trade;
    const lastMinute = Math.min(record.endMinute, bars.at(-1)?.m + .999 || record.endMinute);
    start = Math.max(bars[0]?.m || 0, Math.floor(trade.tIn) - 15);
    end = Math.max(start, Math.min(lastMinute, Math.ceil(trade.tOut) + 10));
    elements.range.min = start;elements.range.max = end;elements.range.step = ".01";
    cursor = Math.max(start, Math.min(end, trade.tOut));
    draw();
  }
  elements.range.oninput = () => { cursor = Number(elements.range.value);draw(); };
  elements.entry.onclick = () => { if (selected) { cursor = Math.max(start, selected.tIn);draw(); } };
  elements.exit.onclick = () => { if (selected) { cursor = Math.min(end, selected.tOut);draw(); } };
  new ResizeObserver(draw).observe(canvas);

  return {
    setRecord(next, day) {
      record = next;
      bars = day ? ExamSim.decode(day) : [];
    },
    select,
    seek(minute) { cursor=Math.max(start,Math.min(end,minute)); elements.range.value=String(cursor); draw(); },
    draw
  };
};
