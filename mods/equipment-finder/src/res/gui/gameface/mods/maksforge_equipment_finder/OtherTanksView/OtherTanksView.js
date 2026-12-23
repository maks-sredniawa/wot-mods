import { ModelObserver } from "../../libs/model.js";

const MODEL_NAME = "maksforge_equipment_finder.OtherTanksView";
const CARD = '[class*="BaseCard_content_"]';
const INSTALLED = '[class*="BaseCard_content__installed_"]';
const LARGE = '[class*="BaseCard_content__large_"]';
const HUGE = '[class*="BaseCard_content__huge_"]';
const DISABLED = '[class*="BaseCard_content__disabled_"]';
const CARD_ID = /^(\d+)-device$/;
const OPTIONS = '[class*="BaseCard_options_"]';
const PRICE = '[class*="Price_base_"]';
const WARNING = '[class*="BaseCard_locked_"]';
const LOOK_MS = 100;
const MAX_NAMES = 20;
const MAX_ROWS = 2;
const ROW = 16;
const NAME_GAP = 4;
const DETAILS_GAP = 8;
const OPTIONS_GAP = 10;
const UPGRADE_BUTTON = 47;

const model = ModelObserver(MODEL_NAME);
let content = "{}";
let tanks = {};
let reported = false;

function log(level, msg) {
    try { model.model.onJsLog({ level: level, msg: String(msg) }); } catch (e) {}
}

function el(className, text) {
    const node = document.createElement("div");
    node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
}

function namesFor(card) {
    const id = CARD_ID.exec(card.id);
    return id && !card.matches(INSTALLED) && card.querySelector(OPTIONS) ? tanks[id[1]] : undefined;
}

function look(card, rem) {
    const edge = card.getBoundingClientRect();
    const options = card.querySelector(OPTIONS).getBoundingClientRect();
    const details = document.getElementById(card.id + "-bonuses");
    const kinds = [
        ["large", card.matches(LARGE) || card.matches(HUGE)],
        ["price", !!card.querySelector(PRICE)],
        ["locked", !!card.parentNode.querySelector(WARNING)],
        ["disabled", card.matches(DISABLED)],
    ];
    return {
        className: "mfef-tanks" + kinds.map(function (kind) { return kind[1] ? " mfef-tanks--" + kind[0] : ""; }).join(""),
        right: Math.round((edge.right - options.right) / rem + Math.max(options.width / rem, UPGRADE_BUTTON) + OPTIONS_GAP),
        detailsBottom: details ? Math.round((details.getBoundingClientRect().bottom - edge.top) / rem) : null,
    };
}

function build(names, place) {
    const label = el(place.className);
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
    const width = function (node) { return node.getBoundingClientRect().width / rem + NAME_GAP; };
    const widths = nodes.map(width);
    const room = box.getBoundingClientRect().width / rem;
    if (room <= 0 || widths[0] <= NAME_GAP) return;
    const bottom = (label.getBoundingClientRect().bottom - card.getBoundingClientRect().top) / rem;
    const free = place.detailsBottom === null ? ROW : bottom - place.detailsBottom - DETAILS_GAP;
    const rows = Math.max(1, Math.min(MAX_ROWS, Math.floor(free / ROW)));
    let shown = nodes.length;
    while (shown > 1 && rowsNeeded(widths.slice(0, shown).concat(shown < total ? [width(more)] : []), room) > rows) shown -= 1;
    nodes.slice(shown).forEach(function (node) { box.removeChild(node); });
    nodes[shown - 1].textContent = nodes[shown - 1].textContent.replace(/,$/, "");
    if (shown < total) more.textContent = "+" + (total - shown);
    else box.removeChild(more);
    box.style.maxHeight = rows * ROW + "rem";
    label.classList.add("mfef-tanks--fitted");
}

function drawCard(card, rem) {
    const names = namesFor(card);
    let label = card.querySelector(".mfef-tanks");
    if (!names) {
        if (label) card.removeChild(label);
        return;
    }
    const place = look(card, rem);
    const state = JSON.stringify([card.id, names, place, rem]);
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
    const latest = (model.model && model.model.tanks) || "{}";
    if (latest !== content) {
        tanks = JSON.parse(latest);
        content = latest;
    }
    const rem = parseFloat(getComputedStyle(document.documentElement).fontSize) || 1;
    const cards = document.querySelectorAll(CARD);
    for (let i = 0; i < cards.length; i++) drawCard(cards[i], rem);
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
    safeDraw();
    setInterval(safeDraw, LOOK_MS);
});
