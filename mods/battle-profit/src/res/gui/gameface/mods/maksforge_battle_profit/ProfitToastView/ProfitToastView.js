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

function accent(about) {
    const line = el("mfbp-accent");
    if (!about) line.appendChild(el("mfbp-dash mfbp-dash--whole"));
    else for (let i = 0; i < 4; i++) line.appendChild(el("mfbp-dash"));
    return line;
}

function cost(label, value) {
    const pair = el("mfbp-cost");
    pair.appendChild(el("mfbp-label", label));
    pair.appendChild(el("mfbp-value", digits(value)));
    return pair;
}

function amount(content) {
    const main = el("mfbp-main");
    if (content.profit === null) {
        main.appendChild(el("mfbp-counting", "Counting costs"));
        return main;
    }
    const value = content.about ? Math.round(content.profit / 1000) * 1000 : content.profit;
    if (content.about) main.appendChild(el("mfbp-about", "about"));
    main.appendChild(el("mfbp-amount", (value < 0 ? "\u2212" : value ? "+" : "") + digits(value)));
    return main;
}

function build(content) {
    const known = content.profit !== null;
    const loss = known && content.profit < 0;
    const inBattle = content.place === "battle";
    const toast = el("mfbp-toast mfbp-toast--" + content.place + " mfbp-toast--" + (known ? (loss ? "loss" : "profit") : "unknown"));
    toast.style.fontSize = 10 * scale() + "rem";
    toast.appendChild(accent(content.about));

    const body = el("mfbp-body");
    const head = el("mfbp-row");
    head.appendChild(el("mfbp-word", loss ? "LOSS" : "PROFIT"));
    const title = el("mfbp-title");
    if (content.tank) title.appendChild(el("mfbp-tank", content.tank));
    title.appendChild(el("mfbp-outcome", (content.tank ? "\u00a0\u00b7 " : "") + content.outcome));
    head.appendChild(title);
    body.appendChild(head);
    body.appendChild(amount(content));
    if (!inBattle || !known) {
        const costs = el("mfbp-costs");
        costs.appendChild(cost("Earned", content.earned));
        if (known) costs.appendChild(cost("Costs", content.costs));
        body.appendChild(costs);
    }
    toast.appendChild(body);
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
    send("onShown", { id: content.id });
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
