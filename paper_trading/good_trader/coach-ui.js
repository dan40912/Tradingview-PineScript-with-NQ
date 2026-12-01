"use strict";

window.createCoachUI = function (bridge) {
  const $ = selector => document.querySelector(selector);
  const escape = value => String(value).replace(/[&<>"']/g, character => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[character]));
  const number = value => Number(value).toLocaleString("en-US", { maximumFractionDigits: 2 });
  const dollars = value => (value < 0 ? "−$" : "$") + number(Math.abs(value));
  const time = minute => String(Math.floor(minute / 60)).padStart(2, "0") + ":" + String(Math.floor(minute % 60)).padStart(2, "0");
  let currentReview = null, tutorialStep = 0, lastCoachKey = "";
  const reviewChart = window.createTradeReviewChart({
    canvas: $("#reviewCanvas"), range: $("#reviewRange"), time: $("#reviewChartTime"),
    entry: $("#reviewAtEntry"), exit: $("#reviewAtExit")
  });
  const lessons = [
    { mentor:["master-policy","挑戰規則導師"],title:"挑戰看的是累積結果",body:"<p>先累積至少 5 個扣費淨利達到目標的日子，再看最大單日獲利占本輪總淨利的比例。15% 模式的等額獲利日通常需要 7 天才可能符合。</p><p>未達標日也會計入總淨利。只有總淨利為正且本輪沒有觸及日損鎖定，才會判定資格。</p>"},
    { mentor:["safety","風險邊界導師"],title:"這是歷史行情紙上練習",body:"<p>這裡使用歷史一分鐘 K 棒與模擬撮合，不連接券商，也不會真的下單或支付獎勵。</p><div class='coach-warning'>價差、手續費和跳價可能讓實際損益超過設定的每日虧損額度。</div>"},
    { mentor:["authorization","決策導師"],title:"自主考試由你決定",body:"<p>自主考試預設不顯示價值區提示。教學提示是可選參考，任何訂單仍要由你決定是否送出。</p><p>尚未讀完教學不會阻擋練習。你可以隨時回到圖表下方切換模式。</p>"},
    { mentor:["market-scan","市場觀察員"],title:"先看當下已形成的行情",body:"<p>可在圖表下方切換 1、5、15 分鐘檢視。當下提示只依已完成的 K 棒計算，不讀取未來走勢。</p><p>價值區教練預設關閉；開啟後遇到前日合約未核對或資料不足，會清楚顯示限制。</p>"},
    { mentor:["risk-manager","風控教練"],title:"口數會放大每一點損益",body:"<p>NQ 每點 $20，MNQ 每點 $2。預設 TP／SL 開啟時，下單面板會按商品、口數與雙邊手續費估算金額。</p><p>未設定 SL 時，最大風險未知。估值不是保證損失上限。</p>"},
    { mentor:["tp-sl","交易計畫教練"],title:"送單前先看止盈與止損",body:"<p>可在下單面板開啟「新單套用預設 TP／SL」，設定正數且符合 0.25 點跳動的距離。新單收到的是送單當下的設定。</p><p>關閉總開關只影響之後送出的新單，已有持倉與掛單維持原計畫。</p>"},
    { mentor:["position-manager","持倉教練"],title:"分清商品與帳戶曝險",body:"<p>NQ 與 MNQ 可同時持倉，帳戶權益與每日虧損額度採合計。平掉目前商品只會處理所選商品；「全帳戶平倉」才會處理全部商品。</p><p>分批平倉會依實際成交紀錄分開列在複盤中。</p>"},
    { mentor:["execution","訂單教練"],title:"委託成立不代表已成交",body:"<p>市價單以當下買賣價成交；限價單與停損單可能先等待觸發。成交、等待、取消會在委託和事件區分別顯示。</p><p>成交音效只在新成交時播放。</p>"},
    { mentor:["heartbeat-reporter","複盤教練"],title:"複盤看已平倉資料",body:"<p>複盤卡片依已平倉紀錄列出商品、進出場與扣費淨損益。舊版只有成交明細的紀錄會標明資料不足，不推測逐筆配對。</p><p>記下一個值得保留的決策，以及下次只改一件事。</p>"}
  ];

  function openTutorial() {
    bridge.pause();
    tutorialStep = 0;
    showLesson();
    $("#onboarding").showModal();
  }
  function showLesson() {
    const lesson = lessons[tutorialStep];
    $("#lessonProgress").textContent = "教學 " + (tutorialStep + 1) + " / " + lessons.length;
    const mentor=lesson.mentor;
    $("#lessonMentor").innerHTML='<img src="assets/agents/'+mentor[0]+'-agent.png" alt=""><span>'+mentor[1]+'</span>';
    $("#lessonTitle").textContent = lesson.title;
    $("#lessonBody").innerHTML = lesson.body;
    $("#lessonBack").hidden = tutorialStep === 0;
    $("#lessonNext").textContent = tutorialStep === lessons.length - 1 ? "我準備好了，開始看盤" : "下一步";
  }
  $("#helpCoach").onclick = openTutorial;
  $("#lessonBack").onclick = () => { tutorialStep--; showLesson(); };
  $("#lessonNext").onclick = () => {
    if (tutorialStep < lessons.length - 1) { tutorialStep++; showLesson(); }
    else {
    bridge.store.set("tutorialSeen", true);
      $("#onboarding").close();
      $("#cwrap").scrollIntoView({ block: "center" });
    }
  };
  $("#skipLesson").onclick = () => $("#onboarding").close();

  $("#coachMode").onchange = () => {
    bridge.setMode($("#coachMode").value);
    lastCoachKey = "";
    render();
    bridge.redraw();
  };
  $("#coachWhy").onclick = () => {
    bridge.pause();
    const result = bridge.signal();
    $("#whyTitle").textContent = result.title;
    $("#whyBody").innerHTML = '<p>' + escape(result.detail) + '</p><dl class="coach-levels"><div><dt>VAL 下緣</dt><dd>' + number(result.levels.VAL) + '</dd></div><div><dt>POC</dt><dd>' + number(result.levels.POC) + '</dd></div><div><dt>VAH 上緣</dt><dd>' + number(result.levels.VAH) + '</dd></div></dl>'
      + (result.signal ? '<p>參考開盤時間 ' + time(result.signal.minute) + ' ET。v1 參考止盈 55 點、止損 145 點，12:29 ET 結束觀察。</p>' : '<p>這裡顯示的是等待條件，條件成立後才會標出參考點。</p>')
      + '<p class="coach-muted">本遊戲依 I2 v1 規則標註。其他交易仍由你自行判斷。</p>';
    $("#whyCoach").showModal();
  };
  for (const button of document.querySelectorAll("[data-close-coach]")) {
    button.onclick = () => $("#" + button.dataset.closeCoach).close();
  }

  function render() {
    const context = bridge.context();
    if (!context.day) return;
    const teaching = context.mode === "teach";
    $(".coach-section").hidden = !teaching;
    $("#currentReviewButton").hidden = !context.ended;
    $("#coachMode").value = teaching ? "teach" : "exam";
    $("#coachCard").hidden = !teaching;
    const result = bridge.signal();
    const key = result.phase + result.count + result.direction;
    if (key !== lastCoachKey) {
      $("#coachTitle").textContent = result.title + (result.signal ? " · " + time(result.signal.minute) + " ET" : "");
      $("#coachDetail").textContent = result.detail;
      $("#coachCard").dataset.phase = result.phase;
      lastCoachKey = key;
    }
    let warning = "";
    if (context.ended) {
      warning = context.locked ? "本輪已結算。行情繼續播放，成績保持在結算時刻。" : "本日已結算，可先複盤再進入下一天。";
    } else {
      const positions = Object.values(context.portfolio);
      const unprotected = positions.filter(account => account.pos.qty && account.pos.sl == null).map(account => account.inst);
      const plannedRisk = context.plannedRisk;
      if (unprotected.length) warning = unprotected.join("、") + " 持倉尚未設定 SL。先想好在哪裡認錯離場。";
      else if (plannedRisk != null && plannedRisk > context.remainingRisk) warning = "這張單的停損預估 " + dollars(plannedRisk) + "，大於今日剩餘虧損額度 " + dollars(context.remainingRisk) + "。";
      else if (context.pnl >= context.goal) warning = "今日獲利已達目標。可以按「今天收手」結算，接著複盤或進入下一天。";
    }
    $("#riskNotice").hidden = !warning;
    $("#riskNotice").textContent = warning;
    $("#riskNotice").dataset.kind = context.ended ? "neutral" : "attention";
  }

  function buildRecord(record) {
    const context = bridge.context();
    const signal = bridge.signal();
    const fills = context.fills.map(fill => ({ ...fill }));
    const openingOrders = context.decisions.filter(decision => decision.ok);
    return {
      ...record,
      mode: context.mode,
      goal: context.goal,
      endMinute: context.minute,
      fills,
      closedTrades: context.closed.map(trade => ({ ...trade })),
      barAtEnd: { ...context.barAtEnd },
      valueArea: { ...signal.levels },
      reference: signal.signal ? { ...signal.signal } : null,
      referenceStatus: signal.title,
      referenceDetail: signal.detail,
      noStopOrders: openingOrders.filter(decision => !decision.sl).length,
      submittedOrders: openingOrders.length,
      reflection: "",
      nextAction: ""
    };
  }

  function persistReview(record) {
    const reviews = bridge.store.get("reviews", []);
    const index = reviews.findIndex(item => item.at === record.at && item.td === record.td);
    if (index < 0) reviews.unshift(record);
    else reviews[index] = record;
    return bridge.store.set("reviews", reviews);
  }

  function showInsights(record) {
    const list = $("#reviewInsights");
    list.replaceChildren();
    const cards = [];
    const add = (id,title,body,minute) => cards.push({id,title,body,minute});
    const trades = (record.closedTrades || []).filter(t => Number.isFinite(t.pnl) && Number.isFinite(t.comm));
    const fills = (record.fills || []).slice().sort((a,b) => a.t-b.t || a.id-b.id);
    const net = t => t.pnl-t.comm;
    const dollars = value => (value < 0 ? "−$" : "$") + number(Math.abs(value));

    if (record.locked) add("daily-loss","觸及每日虧損上限",
      "回到最後一次增加曝險的位置。若價格再走到原定停損，當時剩餘的日損空間足夠嗎？");
    else if (record.goal > 0 && record.pnl >= record.goal) add("daily-goal","達成每日目標",
      "收手時淨利 " + dollars(record.pnl) + "，超過目標 " + dollars(record.pnl-record.goal) + "。是哪個條件讓你決定今天停止承擔風險？");

    if (record.noStopOrders > 0) add("no-initial-stop","進場委託未附初始停損",
      "有 " + record.noStopOrders + " 筆委託沒有初始 SL。挑一筆回到進場前，指出你當時打算在哪裡承認這個想法失效。");

    if (fills.length > 1) {
      const additions=[];
      for (const fill of fills) {
        if (fill.why === "平倉" || fill.why === "停損" || fill.why === "停利" || fill.why === "當日結算") continue;
        const previous=fills.slice(0,fills.indexOf(fill)).reverse().find(item=>item.inst===fill.inst);
        if (previous && previous.side===fill.side && (fill.side>0 ? fill.price<previous.price : fill.price>previous.price)) additions.push({fill,previous});
      }
      if (additions.length) {
        const item=additions.at(-1);
        add("adverse-add","同方向部位在不利價格增加",
          item.fill.inst+" 在 "+time(item.fill.t)+" ET 再次"+(item.fill.side>0?"買進":"賣出")+"，成交價 "+number(item.fill.price)+"，前一筆 "+number(item.previous.price)+"。這次加碼前，除了價格變得更有利，圖上新增了什麼證據？",item.fill.t);
      }
      const reversals=[];
      for(let i=1;i<fills.length;i++) if(fills[i].inst===fills[i-1].inst && fills[i].side!==fills[i-1].side && fills[i].t-fills[i-1].t<=2) reversals.push(fills[i]);
      if(reversals.length) {
        const fill=reversals.at(-1);
        add("rapid-reversal","短時間內改變交易方向",
          fill.inst+" 在 "+time(fill.t)+" ET 反向成交，距前一筆方向相反的成交不超過 2 分鐘。這次反向依據是新形成的價格訊號，還是前一筆交易的結果？",fill.t);
      }
    }

    if (trades.length) {
      const worst=trades.reduce((a,b)=>net(a)<=net(b)?a:b);
      const best=trades.reduce((a,b)=>net(a)>=net(b)?a:b);
      if(net(worst)<0) add("largest-loss","最大單筆淨損",
        time(worst.tOut)+" ET 出場的 "+worst.inst+" "+worst.qty+" 口，扣費淨損 "+dollars(net(worst))+"。回看這筆：進場理由在哪個價位失效？",worst.tIn);
      if(net(best)>0 && trades.length>1 && record.pnl-net(best)<=0) add("profit-concentration","當日獲利集中在一筆",
        time(best.tOut)+" ET 的 "+best.inst+" 獲利 "+dollars(net(best))+"。扣除這筆後其餘交易合計 "+dollars(record.pnl-net(best))+"。兩種進場當時的條件有何不同？",best.tIn);
      const gross=trades.reduce((sum,t)=>sum+t.pnl,0),fees=trades.reduce((sum,t)=>sum+t.comm,0);
      if(gross>0 && gross-fees<=0) add("fees-consumed-edge","毛利被交易成本抵銷",
        "價格損益 "+dollars(gross)+"，費用 "+dollars(fees)+"。挑一筆預期空間最小的交易，估算進場前至少要有多少點空間才值得承擔成本。");
    } else if(!fills.length) {
      add("no-trade","今天沒有成交",
        "記下一個你等待的進場條件，以及盤面少了哪項證據。下次遇到相似走勢時，可以對照這次選擇。");
    } else {
      add("fills-only","成交紀錄缺少完整平倉配對",
        "這份舊紀錄無法可靠還原每次進出場。先選一筆成交，記下當時看見的依據與原定失效價。");
    }

    if (!cards.length) add("review-one","挑一筆交易重看",
      "選擇一筆交易，先停在進場時刻，寫下當時能看到的理由，再播放到出場核對。");
    for(const card of cards.slice(0,3)) {
      const item=document.createElement("li");
      const title=document.createElement("strong");
      title.textContent=card.title;
      const body=document.createElement("p");
      body.textContent=card.body;
      item.append(title,body);
      if(Number.isFinite(card.minute)) {
        const button=document.createElement("button");
        button.type="button";button.textContent="回到進場前";
        button.onclick=()=>reviewChart.seek(card.minute);
        item.append(button);
      }
      list.append(item);
    }
  }

  function openReview(record) {
    if (!record) return;
    bridge.pause();
    const context = bridge.context();
    // Older saved records contain fills only. Use matching current-session closed
    // trades when available, otherwise show the stored fills without guessing pairs.
    if (!record.closedTrades && record.td === context.day.td && record.fills?.length === context.fills.length &&
        record.fills.every((fill,index) => ["t","inst","side","qty","price"].every(key => fill[key] === context.fills[index][key]))) {
      record.closedTrades = context.closed.map(trade => ({ ...trade }));
      record.barAtEnd = { ...context.barAtEnd };
      persistReview(record);
    }
    currentReview = record;
    showInsights(record);
    $("#reviewTitle").textContent = record.td + " · 交易複盤";
    $("#reviewSummary").innerHTML = '<div class="review-stat"><span>扣費損益</span><b>' + dollars(record.pnl) + '</b></div><div class="review-stat"><span>最大回撤</span><b>' + dollars(record.dd) + '</b></div><div class="review-stat"><span>獲利平倉比例</span><b>' + (record.n ? Math.round(record.wins / record.n * 100) + "%" : "尚無交易") + '</b></div>';
    $("#reviewFacts").textContent = (record.locked ? "本輪已觸及每日虧損上限。" : "本日已結算。") + " 點選一筆交易，在圖上對照進出場。";
    const trades = record.closedTrades || [];
    const fills = record.fills || [];
    const legacy = !record.closedTrades && fills.length > 0;
    const selections = legacy ? fills.map(fill => ({ inst: fill.inst, side: fill.side, qty: fill.qty, entry: fill.price, exit: null, tIn: fill.t, tOut: fill.t, why: fill.why })) : trades;
    $("#reviewTradesTitle").textContent = legacy ? "舊紀錄成交明細" : "已平倉交易 · " + trades.length + " 筆";
    $("#reviewLegacyNotice").hidden = !legacy;
    $("#reviewChartPanel").hidden = !selections.length;
    $("#reviewSelected").hidden = !selections.length;
    $("#reviewFills").innerHTML = selections.length ? selections.map((trade,index) => {
      const net = legacy ? null : trade.pnl - trade.comm;
      return '<li><button type="button" class="review-trade" data-review-trade="' + index + '" aria-pressed="false"><span class="trade-top"><b>' + escape(trade.inst) + " · " + (trade.side > 0 ? "多單" : "空單") + " · " + trade.qty + ' 口</b><strong class="' + (net == null ? "" : net >= 0 ? "up" : "dn") + '">' + (net == null ? "成交" : dollars(net)) + '</strong></span><span class="trade-time">' + time(trade.tIn) + (legacy ? "" : " — " + time(trade.tOut)) + ' ET</span><span class="trade-prices">' + number(trade.entry) + (legacy ? "" : " ／ " + number(trade.exit)) + '</span><span class="trade-reason">' + escape(trade.why) + '</span></button></li>';
    }).join("") : '<li class="review-empty">本日沒有已平倉交易。你仍可以記下等待的理由。</li>';
    const chartRecord = { ...record, endMinute: record.endMinute ?? Math.max(0,...fills.map(fill => fill.t)) };
    reviewChart.setRecord(chartRecord,bridge.getDay(record.td));
    function selectTrade(index) {
      const trade = selections[index];
      for (const button of document.querySelectorAll("[data-review-trade]")) button.setAttribute("aria-pressed",String(Number(button.dataset.reviewTrade) === index));
      const duration = Math.max(0,Math.round((trade.tOut - trade.tIn) * 60));
      const durationText = Math.floor(duration/60) + " 分 " + duration%60 + " 秒";
      $("#reviewSelected").innerHTML = '<strong>' + escape(trade.inst) + " · " + (trade.side > 0 ? "多單" : "空單") + " " + trade.qty + ' 口</strong><dl><div><dt>進場均價</dt><dd>' + number(trade.entry) + '</dd></div><div><dt>出場價</dt><dd>' + (legacy ? "—" : number(trade.exit)) + '</dd></div><div><dt>持有時間</dt><dd>' + (legacy ? "—" : durationText) + '</dd></div><div><dt>出場原因</dt><dd>' + escape(trade.why) + '</dd></div></dl>';
      reviewChart.select(trade);
      $("#reviewAtExit").disabled = legacy;
    }
    for (const button of document.querySelectorAll("[data-review-trade]")) button.onclick = () => selectTrade(Number(button.dataset.reviewTrade));
    $("#reviewReflection").value = record.reflection || "";
    $("#reviewNextAction").value = record.nextAction || "";
    $("#reviewSaved").textContent = record.reflection || record.nextAction ? "已保存在這個瀏覽器" : "";
    $("#reviewRetry").hidden=true;
    $("#reviewDialog").showModal();
    if (selections.length) selectTrade(selections.length - 1);
    requestAnimationFrame(reviewChart.draw);
  }
  $("#currentReviewButton").onclick = () => {
    const context=bridge.context();
    const record=bridge.store.get("reviews",[]).find(item=>item.td===context.day.td);
    openReview(record);
  };

  for (const input of [$("#reviewReflection"), $("#reviewNextAction")]) input.oninput = () => {
    if (!currentReview) return;
    currentReview.reflection = $("#reviewReflection").value;
    currentReview.nextAction = $("#reviewNextAction").value;
    const ok=persistReview(currentReview);
    $("#reviewSaved").textContent = ok ? "已保存在這個瀏覽器" : "儲存失敗；內容仍保留在此欄位。";
    $("#reviewRetry").hidden=ok;
  };
  $("#reviewRetry").onclick=()=>{if(!currentReview)return;const ok=persistReview(currentReview);$("#reviewSaved").textContent=ok?"已保存在這個瀏覽器":"仍未儲存，請確認瀏覽器本機儲存空間後重試。";$("#reviewRetry").hidden=ok;};

  $("#reviewArchiveButton").onclick = () => {
    bridge.pause();
    const reviews = bridge.store.get("reviews", []);
    $("#reviewArchiveList").innerHTML = reviews.length ? reviews.map((record, index) =>
      '<button type="button" data-archive-index="' + index + '">' + escape(record.td) + ' · ' + dollars(record.pnl) + ' · ' + (record.locked ? "爆倉" : "已結算") + '</button>').join("") : '<p>結算後，複盤紀錄會保存在這裡。</p>';
    for (const button of document.querySelectorAll("[data-archive-index]")) button.onclick = () => {
      $("#reviewArchive").close();
      openReview(reviews[Number(button.dataset.archiveIndex)]);
    };
    $("#reviewArchive").showModal();
  };

  function requestRestart() {
    bridge.pause();
    $("#restartSummary").textContent = "重新開始會清空本輪資金與達標進度。已結算的複盤紀錄會保留在這個瀏覽器。";
    $("#restartConfirm").showModal();
  }
  $("#restartCancel").onclick = () => $("#restartConfirm").close();
  $("#restartAccept").onclick = () => {
    $("#restartConfirm").close();
    if ($("#dEnd").open) $("#dEnd").close();
    bridge.restart();
  };

  return { render, openTutorial, buildRecord, persistReview, openReview, requestRestart };
};
