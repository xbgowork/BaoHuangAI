// Copyright (c) 2027 xb (BaoHuangAI)
// SPDX-License-Identifier: LicenseRef-MITNC-1.0
"use strict";
const $ = id => document.getElementById(id);
const icon = name => `<svg aria-hidden="true"><use href="#${name}"/></svg>`;
const places = ["", "头科", "二科", "三科", "二落", "大落"];
const outcomes = {royal: "皇保获胜", rebel: "反贼获胜", tie: "双方战平", draw: "无人登基，流局"};
const models = {"v72-series": "V7.2 五局版", v42: "V4.2"};
const people = ["南山", "听潮", "照月", "望岳", "青岚"];
let state, busy = false, auto = false, paused = false, timer, tipTimer, noticeTimer;
let chosen = new Set(), archive = [], review = 0, scoring = false;
let cachedTips = null, selectedTip = null, previousHand = "", previousBoard = "";
const player = s => s === 0 && !state.watch ? "你" : people[s];
const human = () => !state.watch && state.actor === 0 && !auto;
const canPlay = () => human() && state.phase === "play";
const modal = () => document.querySelector("dialog[open]");
const role = (s, info = state) => s === info.emperor ? "皇帝" : s === info.guard ? "侍卫" : info.guard == null ? "待定" : "反贼";
const signed = n => n > 0 ? `+${n}` : String(n);
const badge = name => `<span class="badge ${name === "皇帝" ? "emperor" : name === "侍卫" ? "guard" : ""}">${name}</span>`;
const logCard = name => `<strong class="${/^[♥♦]|大王/.test(name) ? "red" : ""}">${name}</strong>`;

// Small landscapes drawn specifically for these four seats.
function portrait(s) {
  const images = [
    "",
    `<rect width="68" height="68" fill="#ede6cd"/><circle cx="45" cy="20" r="10" fill="#dc7751"/>
     <path d="M0 39Q16 22 32 37T68 36V68H0" fill="#7aa49c"/><path d="M0 48Q12 38 28 47T68 40V68H0" fill="#326974"/>
     <path d="M7 49q11-4 21 1t27-1M16 56q10-2 20 2t17-1M34 33h24M39 36h13" stroke="#f2e7bb" fill="none"/>
     <path d="M12 37h21l-5 4H16zm9-17v16h-8zm2 4v12h7z" fill="#193f4d"/>`,
    `<rect width="68" height="68" fill="#2f4b66"/><circle cx="37" cy="27" r="19" fill="#ffe8af"/>
     <path d="M0 48 18 34l7 5 16-11 12 10 14-6v36H0" fill="#63828a"/>
     <path d="M0 42q14-2 35 7l33-8v27H0" fill="#1c3c4e"/>
     <path d="M8 44q5-21 10-34m-6 20 16-13M10 37 2 23" stroke="#172f3a" stroke-width="2" fill="none"/>
     <path d="m4 16 27-5-4 4-9 3zm10 7 22-4-5 5H20zM1 27l16-4-6 6z" fill="#172f3a"/><path d="M34 54h19m-23 4h12" stroke="#f7dc94"/>`,
    `<rect width="68" height="68" fill="#efd6ad"/><circle cx="24" cy="23" r="12" fill="#c96447"/>
     <path d="M0 44 22 21l7 8L46 9l22 36v23H0" fill="#9c9477"/>
     <path d="m17 30 5-9 8 11-8-5zm16-5L46 9l11 18-11-9-3 5-2-3z" fill="#fff0ce"/>
     <path d="M0 53 18 34l13 10 15-15 22 14v25H0" fill="#546757"/>
     <path d="M0 45q15-5 39 9l29-11v25H0" fill="#264842"/><path d="m6 42 5-9 5 9zm40 14 6-16 7 16z" fill="#203935"/>`,
    `<rect width="68" height="68" fill="#d2dfbb"/><circle cx="24" cy="22" r="13" fill="#f8f0cb"/>
     <path d="M0 49 15 32l13 8 8-8 32 13v23H0" fill="#89a98a"/><path d="M0 51q31-12 49 1l19-11v27H0" fill="#457763"/>
     <path d="m48 70 5-72M32 63 44-3M24 14l30 9M32 44l35-19" fill="none" stroke="#254f40" stroke-width="2"/>
     <path d="M42 19Q26-1 19 3q8 13 23 16Q25 11 12 20q17 4 30-1m11 14Q70 9 59 4l-6 29q11-19 18-14-6 11-18 14m-13 7Q20 26 14 31q7 8 26 9-20-4-23 7 10 1 23-7" fill="#254f40"/>`
  ];
  return `<svg class="portrait" viewBox="0 0 68 68" aria-hidden="true">${images[s]}</svg>`;
}

function card(name, id) {
  const normal = "♣♦♥♠".includes(name[0]);
  const red = /^[♥♦]/.test(name) || name === "大王";
  const tag = id == null ? "span" : "button";
  const mark = normal ? name[0] : name === "皇牌" ? icon("crown") : name === "侍卫牌" ? "⚜" : "★";
  const rank = normal ? name.slice(1) : name.replace("牌", "");
  const events = tag === "button" ? `data-id="${id}" aria-pressed="false" aria-label="${name}"` : "";
  return `<${tag} class="card ${red ? "red" : ""} ${normal ? "" : "special"} ${["皇牌","侍卫牌"].includes(name) ? "royal" : ""}" ${events}>
    <span class="index"><b>${rank}</b><i>${mark}</i></span><i class="pip">${mark}</i></${tag}>`;
}

function notify(text, stay = false) {
  clearTimeout(noticeTimer);
  $("notice").textContent = text;
  $("notice").hidden = false;
  if (!stay) noticeTimer = setTimeout(() => $("notice").hidden = true, 3200);
}
async function read(path, body) {
  const res = await fetch(path, body ? {method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify(body)} : {});
  const value = await res.json();
  if (!res.ok) throw new Error(value.error || "操作失败");
  return value;
}
function reportError(e) {
  paused = true;
  auto = false;
  const network = e instanceof TypeError;
  notify(network ? "牌桌连接中断，请检查启动窗口，恢复后刷新页面。" : e.message, true);
  if (state) render();
}
async function act(op, extra = {}) {
  if (busy || !state) return;
  clearTimeout(timer);
  clearTimeout(tipTimer);
  busy = true;
  $("notice").hidden = true;
  try {
    const next = await read("/act", {op, revision: state.revision, ...extra});
    if (op === "new" || op === "next") {
      archive = op === "new" ? [] : [...archive, state.events];
      auto = paused = scoring = false;
      review = 0;
      $("feed").scrollTop = 0;
    }
    state = next;
    cachedTips = selectedTip = null;
    chosen.clear();
    render();
    if (state.phase === "done" && !modal()) result();
  } catch (e) {
    reportError(e);
  } finally {
    busy = false;
    schedule();
  }
}
function forcedPass() {
  return canPlay() && $("skip").checked && state.moves.length === 1 && !state.moves[0].length;
}
function schedule() {
  clearTimeout(timer);
  if (!state || modal() || paused || busy || state.phase === "done") return;
  if (!human() || forcedPass()) {
    const last = state.events.at(-1);
    const delay = last?.kind === "pass" ? 520 : last?.kind === "clear" ? 740 : 1050;
    timer = setTimeout(() => act("bot"), delay / Number($("speed").value));
  }
}

function renderSeats() {
  $("seats").innerHTML = [1, 2, 3, 4].map(s => {
    const active = state.actor === s;
    const place = places[state.ranks[s]];
    const action = state.passed[s] ? "不出" : active ? "思考中" : "";
    return `<div class="seat seat${s} ${active ? "turn" : ""} ${place ? "out" : ""}">
      <div class="frame">${portrait(s)}</div>
      <div class="seatText"><div><b>${player(s)}</b>${badge(role(s))}</div>
      <div class="size">${place || `${icon("cardsIcon")}${state.sizes[s]} 张`}<em>${action}</em></div></div></div>`;
  }).join("");
  $("me").innerHTML = `<b>${player(0)}</b>${badge(role(0))}<span>${places[state.ranks[0]] || state.sizes[0] + " 张"}</span>`;
}
function renderCenter() {
  const {phase, actor, leader, board, number, results} = state;
  const last = state.events.at(-1);
  const key = `${number}|${leader}|${board.join()}|${phase}`;
  const done = phase === "done";
  $("boardName").textContent = done ? `第 ${number} 局` : board.length ?
    `${player(leader)} 出牌  ·  ${board.length} 张` : phase === "play" ?
    (state.called ? `叫保 ${state.called}` : "明保") : "开局";
  if (key !== previousBoard) {
    $("board").innerHTML = done ? `<strong>${outcomes[results.at(-1).winner]}</strong>` :
      board.length ? board.map(n => card(n)).join("") : `<div class="stamp">${icon("crown")}</div>`;
    previousBoard = key;
  }
  const who = actor == null ? "" : player(actor);
  let prompt = "";
  if (phase === "crown") prompt = `${who}持有皇牌，等待定皇`;
  if (phase === "call") prompt = `${who}登基，选择叫保牌`;
  if (phase === "play") {
    prompt = human() ? (board.length ? "轮到你跟牌" : "轮到你领出") : `${who}${board.length ? " 跟牌" : " 领出"}`;
    if (last?.kind === "pass" && !human()) prompt = `${player(last.actor)}不出　·　轮到${who}`;
    if (last?.kind === "men") prompt = `${player(last.actor)}闷住了${player(last.other)}`;
    if (last?.kind === "rank") prompt = `${player(last.actor)}走${places[last.rank]}`;
    if (forcedPass()) prompt = "没有可跟的牌";
  }
  if (paused && !done) prompt = "已暂停　·　" + prompt;
  $("prompt").textContent = prompt;
  $("prompt").className = human() ? "yourTurn" : "";
}

function renderControls() {
  const done = state.phase === "done";
  const botMode = state.watch || auto || !!state.ranks[0];
  $("auto").hidden = done || state.watch || !!state.ranks[0];
  $("auto").textContent = auto ? "取消托管" : "托管";
  $("pause").hidden = done || (!botMode && !paused);
  $("pause").textContent = paused ? "继续" : "暂停";
  $("step").hidden = !paused || done || human();
  $("skipLabel").hidden = botMode || done;
  $("help").disabled = state.watch;
  let html;
  if (done) {
    html = `<button id="seeResult" class="ghost">查看结算</button>
            <button id="more" class="gold">${state.number < state.deals ? "下一局" : "再来一桌"}</button>`;
  } else if (human() && state.opening.length) {
    html = state.opening.map((label, i) =>
      `<button data-open="${i}" class="${i || state.phase === "call" ? "gold" : "ghost"}">${label}</button>`).join("");
  } else if (canPlay()) {
    html = `<button id="reset" class="ghost">${icon("restart")}重选</button>
      <button id="pass" class="ghost" ${state.board.length ? "" : "disabled"}>不出</button>
      <button id="put" class="gold" disabled>出牌</button>`;
  } else {
    html = `<span class="wait">${state.watch ? "AI 旁观 · 南山视角" : state.ranks[0] ? "你已定名次，正在观战" : auto ? "AI 托管中" : "等待其他玩家"}</span>`;
  }
  if ($("controls").innerHTML !== html) $("controls").innerHTML = html;
}

function renderHand() {
  const width = $("hand").clientWidth;
  const ids = state.hand.map(c => c.id);
  const key = `${ids.join()}|${width}`;
  if (key !== previousHand) {
    const compact = width < 600;
    const cardWidth = compact ? 48 : 68;
    const max = Math.max(1, Math.floor((width - cardWidth) / (compact ? 17 : 20)) + 1);
    const rows = Math.max(1, Math.ceil(ids.length / max));
    const perRow = Math.ceil(ids.length / rows);
    const step = Math.min(cardWidth - 3, (width - cardWidth - 2) / Math.max(1, perRow - 1));
    $("hand").style.setProperty("--step", `${step}px`);
    $("hand").className = rows > 1 ? "stacked" : "";
    $("hand").innerHTML = Array.from({length: rows}, (_, r) => `<div class="cardRow">${
      state.hand.slice(r*perRow, (r+1)*perRow).map(c => card(c.name, c.id)).join("")}</div>`).join("");
    previousHand = key;
  }
  $("hand").classList.toggle("enabled", canPlay());
  $("hand").querySelectorAll("button").forEach(el => el.disabled = !canPlay());
  selection();
}
function selection() {
  $("hand").querySelectorAll("button").forEach(el => {
    const on = chosen.has(Number(el.dataset.id));
    el.classList.toggle("picked", on);
    el.setAttribute("aria-pressed", String(on));
  });
  if ($("put")) {
    const ranks = state.hand.filter(c => chosen.has(c.id)).map(c => c.rank).sort((a, b) => a - b);
    const legal = ranks.length && state.moves.some(m => m.join() === ranks.join());
    $("put").disabled = !legal;
    $("reset").disabled = !ranks.length;
    $("selected").textContent = ranks.length ? (legal ? `已选 ${ranks.length} 张` : "请调整选牌") :
      selectedTip === 0 ? "建议不出，点「不出」确认" : "";
  } else $("selected").textContent = "";
}

function showTips() {
  const tips = $("tips");
  clearTimeout(tipTimer);
  const empty = text => tips.innerHTML = `<p class="muted">${text}</p>`;
  if (state.watch) return empty("正在旁观五位 AI 对局。可以暂停后单步查看每一手牌。");
  if (!$("help").checked) return empty("建议已关闭，你可以独立决定每一手牌。");
  if (!canPlay()) return empty(state.phase === "done" ? "本局已经结束，战绩中可以查看各家名次。" :
    state.ranks[0] ? "你已定名次，可加快速度观看余下对局。" :
    auto ? "托管已开启，AI 会替你出牌。" : "轮到你出牌时，这里会显示模型的候选出法。");
  if (!cachedTips) {
    empty("正在比较合法出法…");
    const revision = state.revision;
    tipTimer = setTimeout(async () => {
      try {
        const data = await read("/act", {op: "hints", revision});
        if (state.revision === revision && canPlay()) {
          cachedTips = data.tips;
          showTips();
        }
      } catch (e) {
        if (state.revision === revision && !busy) empty("建议暂不可用，仍可手动出牌。");
      }
    }, 20);
    return;
  }
  tips.innerHTML = cachedTips.map(({cards, probability}, i) =>
    `<button class="tip" data-tip="${i}" style="--p:${probability*100}%">
      <b>${cards.slice().reverse().join(" ") || "不出"}</b><span>${(probability*100).toFixed(1)}%</span></button>`).join("")
    + '<small>点击预选 · 百分比为策略概率，并非胜率</small>';
}

function describe(e) {
  const who = e.actor == null ? "" : player(e.actor);
  const to = e.other == null ? "" : player(e.other);
  const faces = e.cards.map(logCard).join(" ");
  switch (e.kind) {
    case "buy": return e.payment ? `用 ${logCard(e.payment)} 向${to}买三` : `收到${to}赠送的 3`;
    case "la_tribute": return faces ? `向${to}交拉贡 ${faces}` : "无 2，免交拉贡";
    case "men_tribute": return faces ? `向${to}交闷贡 ${faces}` : "无王和 2，免交闷贡";
    case "yield": return `让位给${to}` + (e.added ? `，贴 ${logCard(e.added)}` : "");
    case "ascend": return "登基";
    case "call": return `叫保，亮出三张 ${logCard(e.cards[0])}`;
    case "declare": return "亮明侍卫身份";
    case "draw": return "两轮无人登基，流局";
    case "play": return faces;
    case "pass": return "不出";
    case "clear": return "清桌，重新领出";
    case "rank": return `定为${places[e.rank]}`;
    case "men": return `闷住${to}，${to}为${places[e.rank]}`;
    case "finish": return "本局结束";
    default: return who;
  }
}
function totals() {
  const rows = people.map((_, s) => {
    let win = 0, loss = 0, points = 0;
    for (const r of state.results) {
      points += r.scores[s];
      if (["royal", "rebel"].includes(r.winner)) {
        if ((r.winner === "royal") === [r.emperor, r.guard].includes(s)) win++;
        else loss++;
      }
    }
    return `<tr><td>${player(s)}</td><td>${win}</td><td>${loss}</td><td>${state.results.length-win-loss}</td><td>${signed(points)}</td></tr>`;
  });
  return `<h3>累计 ${state.results.length} 局</h3><table><thead><tr><th>玩家</th><th>胜</th><th>负</th><th>平 / 流</th><th>名次分</th></tr></thead><tbody>${rows.join("")}</tbody></table>`;
}
function scores(r) {
  if (r.winner === "draw") return '<p class="muted">本局不计名次分，下一局没有进贡。</p>';
  const rows = [1,2,3,4,5].map(n => {
    const s = r.ranks.indexOf(n);
    return `<tr><td>${places[n]}</td><td>${player(s)}</td><td>${role(s, r)}</td><td>${signed(r.scores[s])}</td></tr>`;
  });
  return `<table><thead><tr><th>名次</th><th>玩家</th><th>身份</th><th>名次分</th></tr></thead><tbody>${rows.join("")}</tbody></table>`;
}
function records() {
  $("historyTab").classList.toggle("active", !scoring);
  $("scoreTab").classList.toggle("active", scoring);
  $("feed").hidden = scoring;
  $("score").hidden = !scoring;
  $("past").hidden = scoring || state.number === 1;
  if ($("past").options.length !== state.number) {
    $("past").innerHTML = `<option value="0">本局</option>` +
      archive.map((_, i) => `<option value="${i+1}">第 ${i+1} 局</option>`).join("");
    $("past").value = String(review);
  }
  if (scoring) {
    $("score").innerHTML = !state.results.length ? '<p class="muted">第一局结束后会显示各家的胜负和名次分。</p>' :
      totals() + state.results.map((r, i) => `<h3>第 ${i+1} 局 · ${outcomes[r.winner]}</h3>${scores(r)}`).reverse().join("");
  } else {
    const events = review ? archive[review-1] : state.events;
    const feed = $("feed");
    const offset = feed.scrollTop > 10 ? feed.scrollHeight - feed.scrollTop : 0;
    const html = events.map((e, i) => `<div class="line ${e.kind}"><small>${i+1}</small>
      <b>${e.actor == null ? "结算" : player(e.actor)}</b><span>${describe(e)}</span></div>`).reverse().join("");
    feed.innerHTML = html || '<p class="muted">发牌完毕，等待定皇。</p>';
    feed.scrollTop = offset ? feed.scrollHeight - offset : 0;
  }
}
function render() {
  $("deal").textContent = state.deals === 1 ? "明保 · 单局" : `明保 · 第 ${state.number} / 5 局`;
  $("model").textContent = models[state.model];
  renderSeats();
  renderCenter();
  renderControls();
  renderHand();
  showTips();
  records();
}
function showDialog(id) {
  clearTimeout(timer);
  $(id).showModal();
}
function result() {
  const r = state.results.at(-1);
  const final = state.number === state.deals;
  $("outcome").textContent = `第 ${state.number} 局 · ${outcomes[r.winner]}`;
  $("resultBody").innerHTML = scores(r) + (state.deals === 5 ? totals() : "");
  $("continue").textContent = final ? "再来一桌" : "下一局";
  showDialog("result");
}
function more() {
  if ($("result").open) $("result").close();
  if (state.number < state.deals) act("next");
  else settings();
}
function modelNote() {
  $("modelNote").textContent = $("setup").elements.model.value === "v42" ?
    "V4.2 读取出牌历史，适合单局。五局连打时不会专门分析进贡记录。" :
    "V7.2 五局版会读取买三、让位和进贡记录，也能打单局。";
}
function settings() {
  if (!state) return;
  const fields = $("setup").elements;
  fields.model.value = state.model;
  fields.deals.value = String(state.deals);
  fields.seat.value = state.watch ? "watch" : "human";
  modelNote();
  showDialog("settings");
}
$("setup").onchange = modelNote;
$("setup").onsubmit = e => {
  e.preventDefault();
  if (busy) return;
  const fields = $("setup").elements;
  $("settings").close();
  act("new", {model: fields.model.value, deals: Number(fields.deals.value), watch: fields.seat.value === "watch"});
};
$("newButton").onclick = settings;
$("rulesButton").onclick = () => showDialog("rules");
$("continue").onclick = more;
document.querySelectorAll("[data-close]").forEach(b => b.onclick = () => b.closest("dialog").close());
document.querySelectorAll("dialog").forEach(d => d.onclose = schedule);
$("historyTab").onclick = () => { scoring = false; records(); };
$("scoreTab").onclick = () => { scoring = true; records(); };
$("past").onchange = e => { review = Number(e.target.value); $("feed").scrollTop = 0; records(); };
$("auto").onclick = () => { auto = !auto; paused = false; chosen.clear(); render(); schedule(); };
$("pause").onclick = () => { paused = !paused; render(); schedule(); };
$("step").onclick = () => act("bot");
$("speed").onchange = schedule;
$("skip").onchange = () => { renderCenter(); schedule(); };
$("help").onchange = showTips;
$("tips").onclick = e => {
  const el = e.target.closest("[data-tip]");
  if (!el || !canPlay() || !cachedTips) return;
  const ids = cachedTips[Number(el.dataset.tip)].ids;
  selectedTip = ids.length;
  chosen = new Set(ids);
  selection();
};
function reset() { chosen.clear(); selectedTip = null; selection(); }
$("controls").onclick = e => {
  const b = e.target.closest("button");
  if (!b || b.disabled || busy) return;
  if (b.dataset.open != null) act("open", {index: Number(b.dataset.open)});
  if (b.id === "pass") act("play", {cards: []});
  if (b.id === "put") act("play", {cards: [...chosen]});
  if (b.id === "reset") reset();
  if (b.id === "seeResult") result();
  if (b.id === "more") more();
};
let drag = null;
function pick(id, on) {
  selectedTip = null;
  if (on) chosen.add(id);
  else chosen.delete(id);
  selection();
}
$("hand").addEventListener("pointerdown", e => {
  const el = e.target.closest("[data-id]");
  if (!el || e.button !== 0 || !canPlay() || busy) return;
  e.preventDefault();
  const id = Number(el.dataset.id);
  drag = {on: !chosen.has(id), seen: new Set([id]), revision: state.revision};
  pick(id, drag.on);
});
document.addEventListener("pointermove", e => {
  if (!drag || !canPlay() || state.revision !== drag.revision) return;
  const el = document.elementFromPoint(e.clientX, e.clientY)?.closest("[data-id]");
  if (!el) return;
  const id = Number(el.dataset.id);
  if (!drag.seen.has(id)) { drag.seen.add(id); pick(id, drag.on); }
});
for (const event of ["pointerup", "pointercancel", "blur"]) window.addEventListener(event, () => drag = null);
$("hand").onclick = e => {
  const el = e.target.closest("[data-id]");
  if (el && e.detail === 0 && canPlay()) {
    const id = Number(el.dataset.id);
    pick(id, !chosen.has(id));
  }
};
document.addEventListener("keydown", e => {
  if (!state || busy || modal() || !canPlay() || e.repeat || e.altKey || e.ctrlKey || e.metaKey) return;
  if (e.key === "Escape") reset();
  if (e.target.closest("input,select,button")) return;
  if (e.key === "Enter") $("put")?.click();
  if (e.code === "Space") { e.preventDefault(); $("pass")?.click(); }
});
new ResizeObserver(() => { if (state) renderHand(); }).observe($("hand"));
(async () => {
  const initial = await read("/state");
  if (initial.number > 1) archive = await read("/archive");
  state = initial;
  render();
  if (state.phase === "done") result();
  schedule();
})().catch(reportError);
