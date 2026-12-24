import { ModelObserver } from "../../libs/model.js";

const MODEL_NAME = "maksforge_equipment_finder.OtherTanksView";
const ITEM = '[data-name="EquipmentsItem"]';
const CONTENT = '[class*="LoadoutItem_content_"]';
const DETAILS = '[class*="Bonuses_"]';
const OPTIONS = '[class*="LoadoutItem_options_"]';
const ACTIONS = '[class*="LoadoutItem_actions_"]';
const LOOK_MS = 100;
const MAX_NAMES = 20;
const MAX_ROWS = 2;
const ROW = 20;
const NAME_GAP = 5;
const DETAILS_GAP = 4;
const OPTIONS_GAP = 10;
const UPGRADE_BUTTON = 47;

const model = ModelObserver(MODEL_NAME);
let content = "{}";
let tanks = {};
let cardsShown = false;
let reported = false;

function send(command, args) {
    const target = model.model;
    if (!target || typeof target[command] !== "function") return false;
    target[command](args);
    return true;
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

function deviceId(item) {
    for (let node = item; node && node !== document.body; node = node.parentNode) {
        const id = node.getAttribute("data-test-id");
        if (id && /^\d+$/.test(id)) return id;
    }
    return null;
}

function widthOf(node) {
    return node ? node.getBoundingClientRect().width : 0;
}

function look(card, rem) {
    const edge = card.getBoundingClientRect();
    const taken = Math.max(widthOf(card.querySelector(OPTIONS)), widthOf(card.querySelector(ACTIONS))) / rem;
    const details = card.querySelector(DETAILS);
    return {
        width: Math.round(edge.width / rem),
        right: Math.round(Math.max(taken, UPGRADE_BUTTON) + OPTIONS_GAP),
        detailsBottom: details ? Math.round((details.getBoundingClientRect().bottom - edge.top) / rem) : null,
    };
}

function build(names, place) {
    const label = el("mfef-tanks");
    label.style.right = place.right + "rem";
    label.appendChild(el("mfef-icon"));
    label.appendChild(el("mfef-count", String(names.length)));
    const box = el("mfef-names");
    names.slice(0, MAX_NAMES).forEach(function (name, i) {
        box.appendChild(el("mfef-name", name + (i < names.length - 1 ? "," : "")));
    });
    box.appendChild(el("mfef-more", "+" + names.length));
    label.appendChild(box);
    return label;
}

function rowsNeeded(widths, room) {
    let rows = 1;
    let used = 0;
    widths.forEach(function (width) {
        if (used > 0 && used + width > room) {
            rows += 1;
            used = 0;
        }
        used += width;
    });
    return rows;
}

// Gameface lays out new elements only in a later frame, so every name is measured once and the fit is calculated.
function fit(card, label, total, rem, place) {
    const box = label.querySelector(".mfef-names");
    const more = box.querySelector(".mfef-more");
    const nodes = Array.prototype.slice.call(box.querySelectorAll(".mfef-name"));
    const spaced = function (node) { return widthOf(node) / rem + NAME_GAP; };
    const widths = nodes.map(spaced);
    const room = widthOf(box) / rem;
    if (room <= 0 || widths[0] <= NAME_GAP) return;
    const bottom = (label.getBoundingClientRect().bottom - card.getBoundingClientRect().top) / rem;
    const free = place.detailsBottom === null ? ROW : bottom - place.detailsBottom - DETAILS_GAP;
    const rows = Math.max(1, Math.min(MAX_ROWS, Math.floor(free / ROW)));
    let shown = nodes.length;
    while (shown > 1 && rowsNeeded(widths.slice(0, shown).concat(shown < total ? [spaced(more)] : []), room) > rows) shown -= 1;
    nodes.slice(shown).forEach(function (node) { box.removeChild(node); });
    nodes[shown - 1].textContent = nodes[shown - 1].textContent.replace(/,$/, "");
    if (shown < total) more.textContent = "+" + (total - shown);
    else box.removeChild(more);
    box.style.maxHeight = rows * ROW + "rem";
    if (free + DETAILS_GAP < ROW) label.classList.add("mfef-tanks--crowded");
    label.classList.add("mfef-tanks--fitted");
}

function drawCard(item, rem) {
    const card = item.querySelector(CONTENT);
    if (!card) return;
    const id = deviceId(item);
    const names = tanks[id];
    let label = card.querySelector(".mfef-tanks");
    if (!names) {
        if (label) card.removeChild(label);
        return;
    }
    const place = look(card, rem);
    const state = JSON.stringify([id, names, place, rem]);
    if (label && label.mfefState === state) {
        if (!label.classList.contains("mfef-tanks--fitted")) fit(card, label, names.length, rem, place);
        return;
    }
    if (label) card.removeChild(label);
    label = build(names, place);
    label.mfefState = state;
    card.appendChild(label);
    if (!reported) {
        reported = true;
        log("info", "other tanks are on the equipment cards");
    }
}

function draw() {
    const items = document.querySelectorAll(ITEM);
    const shown = items.length > 0;
    if (shown !== cardsShown && send("onCards", { shown: shown })) cardsShown = shown;
    if (!shown) return;
    const latest = model.model.tanks || "{}";
    if (latest !== content) {
        tanks = JSON.parse(latest);
        content = latest;
    }
    const rem = parseFloat(getComputedStyle(document.documentElement).fontSize) || 1;
    for (let i = 0; i < items.length; i++) drawCard(items[i], rem);
}

let failed = false;

function safeDraw() {
    if (failed) return;
    try {
        draw();
    } catch (e) {
        failed = true;
        log("error", "equipment cards failed: " + e);
    }
}

engine.whenReady.then(function () {
    if (window.__mfefTanks) return;
    window.__mfefTanks = true;
    log("info", "watching for equipment cards");
    safeDraw();
    setInterval(safeDraw, LOOK_MS);
});
