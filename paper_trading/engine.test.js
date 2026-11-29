const assert = require("node:assert/strict");
const test = require("node:test");
const E = require("./engine.js");

const bar = (m,o,h=o,l=o,c=o) => ({ m,o,h,l,c });
const spec = (overrides = {}) => ({
  type:"market",inst:"NQ",dir:1,qty:1,tp:null,sl:null,unit:"points",tEnd:1440,...overrides,
});
const advance = (book,b,limit=3000) => E.advanceBook(book,b,{ limit });

test("limit orders use the limit on a touch and a favorable gap open on either side", () => {
  for (const [dir, touch, gap, miss] of [
    [1,bar(600,105,109,100,106),bar(600,95,101,92,100),bar(600,105,106,101,103)],
    [-1,bar(600,95,100,91,98),bar(600,105,108,98,102),bar(600,95,99,90,93)],
  ]) {
    const order = spec({ type:"limit",dir,price:100 });
    assert.equal(E.orderFill(order,touch),100);
    assert.equal(E.orderFill(order,gap),gap.o);
    assert.equal(E.orderFill(order,miss),null);
  }
});

test("breakout stops use the trigger on a touch and an unfavorable gap open on either side", () => {
  for (const [dir,touch,gap,miss] of [
    [1,bar(600,95,100,91,98),bar(600,105,108,98,102),bar(600,95,99,90,93)],
    [-1,bar(600,105,109,100,106),bar(600,95,101,92,100),bar(600,105,106,101,103)],
  ]) {
    const order = spec({ type:"stop",dir,price:100 });
    assert.equal(E.orderFill(order,touch),100);
    assert.equal(E.orderFill(order,gap),gap.o);
    assert.equal(E.orderFill(order,miss),null);
  }
});

test("same-bar stop loss takes precedence over take profit", () => {
  const book = E.createBook();
  E.submit(book,spec({ sl:10,tp:10 }));
  advance(book,bar(600,100,120,80,104));
  assert.equal(book.closed[0].why,"止損");
  assert.equal(book.closed[0].exit,90);
});

test("daily limit counts marked loss and costs, flattens both products and cancels orders", () => {
  const book = E.createBook();
  E.submit(book,spec({ qty:2 }));
  E.submit(book,spec({ inst:"MNQ" }));
  advance(book,bar(600,20000));
  E.submit(book,spec({ type:"limit",price:19000 }));
  const events = advance(book,bar(601,20000,20005,19900,19900));
  assert.equal(book.locked.why,"每日最大停損");
  assert.equal(book.open.length,0);
  assert.equal(book.orders.length,0);
  assert.equal(book.closed.length,2);
  assert.equal(book.closed.every(t => t.exit === 19900),true);
  assert.equal(events.filter(e => e.kind === "lock").length,1);
  assert.equal(E.submit(book,spec()),null);
  assert.equal(advance(book,bar(602,20000)).length,0);
});

test("reverse closes at the next open and retains product and quantity", () => {
  const book = E.createBook();
  E.submit(book,spec({ qty:2 }));
  advance(book,bar(600,20000));
  book.action = { kind:"reverse",ticket:spec({ inst:"MNQ",sl:15 }),label:"反手平倉" };
  advance(book,bar(601,20005));
  assert.equal(book.closed[0].exit,20005);
  assert.deepEqual(E.positions(book).map(({inst,dir,qty,average}) => [inst,dir,qty,average]),[["NQ",-1,2,20005]]);
  assert.equal(book.open[0].sl,20020);
});

test("adding uses weighted average and reducing half keeps the rest", () => {
  const book = E.createBook();
  E.submit(book,spec({ qty:2 }));
  advance(book,bar(600,20000));
  E.submit(book,spec({ qty:2 }));
  advance(book,bar(601,20009));
  assert.equal(E.positions(book)[0].average,20004.5);
  book.action = { kind:"half",label:"減碼" };
  advance(book,bar(602,20010));
  assert.equal(book.closed[0].qty,2);
  assert.equal(E.positions(book)[0].qty,2);
  assert.equal(E.positions(book)[0].average,20009);
});

test("NQ and MNQ use their own point value and round-trip cost", () => {
  const trade = { dir:1,qty:2,entry:100,exit:110 };
  assert.equal(E.pnlUSD(trade,"NQ"),304);
  assert.equal(E.pnlUSD(trade,"MNQ"),30.4);
  assert.equal(E.pnlUSD({ ...trade,exit:trade.entry },"NQ"),-96);
  assert.equal(E.pnlUSD({ ...trade,exit:trade.entry },"MNQ"),-9.6);
});

test("time limit closes at the recorded close and day lock can trigger at an opening gap", () => {
  const book = E.createBook();
  E.submit(book,spec({tEnd:749}));
  advance(book,bar(748,20000));
  advance(book,bar(749,20020,20025,20019,20024));
  assert.equal(book.closed[0].exit,20024);
  assert.equal(book.closed[0].why,"時間到");
  E.submit(book,spec({qty:10}));
  advance(book,bar(750,20000),3000);
  advance(book,bar(751,19980,20000,19980,20000),3000);
  assert.equal(book.locked.why,"每日最大停損");
  assert.equal(book.closed[1].exit,19980);
});
