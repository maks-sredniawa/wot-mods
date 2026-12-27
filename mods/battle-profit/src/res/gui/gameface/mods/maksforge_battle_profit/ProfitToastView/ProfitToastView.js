import { getSize } from "../../libs/common.js";
import { ModelObserver } from "../../libs/model.js";

const MODEL_NAME = "maksforge_battle_profit.ProfitToastView";
const ROWS_BELOW = ['[class*="Page_loadoutPanel_"]', '[class*="Page_carousel_"]'];
const GAP_ABOVE_ROWS = 16;
const FALLBACK_BOTTOM = 420;
const ENTER_MS = 240;
const EXIT_MS = 400;

const model = ModelObserver(MODEL_NAME);

let box = null;
let shownId = null;
let timers = [];

function send(command, args) {
    const target = model.model;
    if (target && typeof target[command] === "function") target[command](args);
}

function log(level, msg) {
    try { send("onJsLog", { level: level, msg: String(msg) }); } catch (e) {}
}

function el(className, text) {
    const node = document.createElement("div");
    node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
}

function digits(value) {
    return String(Math.abs(value)).replace(/\B(?=(\d{3})+$)/g, ",");
}

function minus(value) {
    return (value ? "\u2212" : "") + digits(value);
}

function line(label, value, kind) {
    const row = el("mfbp-line" + (kind ? " mfbp-line--" + kind : ""));
    row.appendChild(el("mfbp-label", label));
    row.appendChild(el("mfbp-value", value));
    return row;
}

function rows(content) {
    const list = el("mfbp-rows");
    list.appendChild(line("Earned", digits(content.earned)));
    if (content.profit === null) {
        list.appendChild(line("Costs", "counting", "pending"));
        return list;
    }
    const split = content.split || {};
    const parts = [["Repair", split.repair], ["Ammunition", split.ammunition], ["Consumables", split.consumables]]
        .filter(function (part) { return part[1]; });
    if (!parts.length) list.appendChild(line("Costs", minus(content.costs)));
    parts.forEach(function (part) { list.appendChild(line(part[0], minus(part[1]), "part")); });
    return list;
}

function total(content) {
    const row = el("mfbp-total");
    if (content.profit === null) {
        const inBattle = content.place === "battle";
        if (!inBattle) row.appendChild(el("mfbp-word", "PROFIT"));
        row.appendChild(el("mfbp-counting", "Counting costs"));
        if (inBattle) row.appendChild(line("Earned", digits(content.earned), "beside"));
        return row;
    }
    row.appendChild(el("mfbp-word", content.profit < 0 ? "LOSS" : "PROFIT"));
    const sum = el("mfbp-sum");
    const value = content.about ? Math.round(content.profit / 1000) * 1000 : content.profit;
    if (content.about) sum.appendChild(el("mfbp-about", "about"));
    sum.appendChild(el("mfbp-amount", value > 0 ? "+" + digits(value) : minus(value)));
    sum.appendChild(el("mfbp-coin"));
    row.appendChild(sum);
    return row;
}

function experience(content) {
    const row = el("mfbp-xp");
    row.appendChild(el("mfbp-xp-label", content.place === "battle" ? "XP" : "EXPERIENCE"));
    const sum = el("mfbp-sum");
    sum.appendChild(el("mfbp-xp-amount", digits(content.xp)));
    sum.appendChild(el("mfbp-xp-icon"));
    row.appendChild(sum);
    return row;
}

function build(content) {
    const outcome = content.profit === null ? "unknown" : content.profit < 0 ? "loss" : "profit";
    const toast = el("mfbp-toast mfbp-toast--" + content.place + " mfbp-toast--" + outcome);
    toast.setAttribute("role", "status");
    toast.style.fontSize = 10 * scale() + "rem";
    const head = el("mfbp-head");
    head.appendChild(el("mfbp-tank", content.tank));
    head.appendChild(el("mfbp-outcome", content.outcome));
    toast.appendChild(head);
    if (content.place === "garage") toast.appendChild(rows(content));
    toast.appendChild(total(content));
    toast.appendChild(experience(content));
    return toast;
}

// The sizes are drawn for 1080p; the game's own screens grow by a third at 1440p, and so does the pop-up.
function scale() {
    const size = getSize("rem");
    return Math.min(4 / 3, Math.max(1, Math.min(size.width / 1920, size.height / 1080)));
}

function placeInGarage(toast) {
    const tops = ROWS_BELOW.map(function (row) { return document.querySelector(row); })
        .filter(Boolean)
        .map(function (row) { return row.getBoundingClientRect().top; })
        .filter(function (top) { return top > window.innerHeight / 2; });
    toast.style.bottom = tops.length
        ? "calc(" + (window.innerHeight - Math.min.apply(null, tops)) + "px + " + GAP_ABOVE_ROWS + "rem)"
        : FALLBACK_BOTTOM + "rem";
}

function clear() {
    timers.forEach(clearTimeout);
    timers = [];
    if (box && box.parentNode) box.parentNode.removeChild(box);
    box = null;
}

function later(ms, action) {
    timers.push(setTimeout(action, ms));
}

function logPlace(place) {
    const at = box.getBoundingClientRect();
    log("info", "visible in the " + place + " at " + [at.left, at.top, at.width, at.height].map(Math.round).join(" ")
        + " of " + window.innerWidth + "x" + window.innerHeight);
}

function show(content) {
    const sameBattle = box && shownId === content.id;
    clear();
    shownId = content.id;
    box = build(content);
    if (content.place === "garage") placeInGarage(box);
    document.body.appendChild(box);
    if (sameBattle) {
        box.classList.add("mfbp-toast--in");
    } else {
        later(30, function () { box.classList.add("mfbp-toast--in"); });
    }
    later(ENTER_MS + 100, function () {
        send("onShown", { id: content.id });
        logPlace(content.place);
    });
    later(ENTER_MS + content.seconds * 1000, function () { box.classList.add("mfbp-toast--out"); });
    later(ENTER_MS + content.seconds * 1000 + EXIT_MS, function () {
        clear();
        send("onDone", { id: content.id });
    });
}

let shownContent = "";

function render() {
    const content = (model.model && model.model.content) || "";
    if (content === shownContent) return;
    shownContent = content;
    if (content) show(JSON.parse(content));
    else clear();
}

function safeRender() {
    try { render(); } catch (e) { log("error", "render failed: " + e); }
}

engine.whenReady.then(function () {
    if (window.__mfbpProfitToast) return;
    window.__mfbpProfitToast = true;
    model.onUpdate(safeRender);
    model.subscribe();
    safeRender();
    log("info", "pop-up ready");
});
