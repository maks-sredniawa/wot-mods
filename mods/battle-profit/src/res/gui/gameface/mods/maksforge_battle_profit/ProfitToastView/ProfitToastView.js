import { ModelObserver } from "../../libs/model.js";

const MODEL_NAME = "maksforge_battle_profit.ProfitToastView";
const ROWS_BELOW = ['[class*="Page_loadoutPanel_"]', '[class*="Page_carousel_"]'];
const GAP_ABOVE_ROWS = 16;
const FALLBACK_BOTTOM = 420;
const ENTER_MS = 260;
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

function amountSize(amount) {
    if (amount.length > 8) return "millions";
    return amount.length > 7 ? "hundred-thousands" : "short";
}

function row(label, value, quiet) {
    const line = el("mfbp-row");
    line.appendChild(el("mfbp-label", label));
    line.appendChild(el(quiet ? "mfbp-label" : "mfbp-value", value));
    return line;
}

function build(content) {
    const known = content.profit !== null;
    const loss = known && content.profit < 0;
    const toast = el("mfbp-toast mfbp-toast--" + (known ? (loss ? "loss" : "profit") : "unknown"));

    const block = el("mfbp-block");
    block.appendChild(el("mfbp-word", loss ? "LOSS" : "PROFIT"));
    if (known) {
        const amount = (loss ? "\u2013" : "+") + digits(content.profit);
        block.appendChild(el("mfbp-amount mfbp-amount--" + amountSize(amount), amount));
    } else {
        block.appendChild(el("mfbp-counting", "Counting costs"));
    }
    toast.appendChild(block);

    const side = el("mfbp-side");
    const title = el("mfbp-title");
    if (content.tank) title.appendChild(el("mfbp-tank", content.tank));
    title.appendChild(el("mfbp-outcome", (content.tank ? "\u00a0\u00b7 " : "") + content.outcome));
    side.appendChild(title);
    side.appendChild(row("Earned", digits(content.earned)));
    side.appendChild(known ? row("Costs", (content.costs ? "\u2013" : "") + digits(content.costs))
        : row("Costs", "not known yet", true));
    toast.appendChild(side);
    return toast;
}

function place(toast) {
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
    place(box);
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
