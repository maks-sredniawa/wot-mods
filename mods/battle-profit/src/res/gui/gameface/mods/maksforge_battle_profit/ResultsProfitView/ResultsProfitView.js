import { ModelObserver } from "../../libs/model.js";

const MODEL_NAME = "maksforge_battle_profit.ResultsProfitView";
const ROW = '[class*="Overview_currencies_"]';
const CREDITS = ROW + ' [class*="Currency_base__credits_"]';
const LOOK_MS = 100;

const model = ModelObserver(MODEL_NAME);

function send(command, args) {
    try { model.model[command](args); } catch (e) {}
}

function log(level, msg) {
    send("onJsLog", { level: level, msg: String(msg) });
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

function build(battle, gameNumber) {
    const loss = battle.profit < 0;
    const result = el("mfbp-result");
    result.appendChild(el(gameNumber.className + " mfbp-result-number", (loss ? "\u2212" : "+") + digits(battle.profit)));
    result.appendChild(el("mfbp-result-text mfbp-result-word", loss ? "Loss" : "Profit"));
    const line = el("mfbp-result-text mfbp-result-line");
    [["Earned", battle.earned], ["\u00a0\u00a0\u00b7\u00a0\u00a0costs", battle.costs]].forEach(function (part) {
        line.appendChild(el("mfbp-result-label", part[0] + "\u00a0"));
        line.appendChild(el("mfbp-result-value", digits(part[1])));
    });
    result.appendChild(line);
    return result;
}

function draw() {
    const content = model.model && model.model.content;
    const credits = document.querySelector(CREDITS);
    if (!content || !credits) return;
    let result = credits.querySelector(".mfbp-result");
    if (!result) {
        const gameNumber = credits.querySelector('[class*="Currency_value_"]');
        if (!gameNumber) return;
        result = build(JSON.parse(content), gameNumber);
        gameNumber.parentNode.insertBefore(result, gameNumber);
        // Only out of sight: the game measures its number and waits for it to finish rolling.
        gameNumber.style.position = "absolute";
        gameNumber.style.opacity = "0";
        document.querySelector(ROW).classList.add("mfbp-result-room");
        log("info", "profit is on the results screen");
        send("onShown", {});
    }
    if (credits.querySelector('[class*="Currency_icon__visible_"]')) result.classList.add("mfbp-result--in");
}

let failed = false;

function safeDraw() {
    if (failed) return;
    try {
        draw();
    } catch (e) {
        failed = true;
        log("error", "results screen failed: " + e);
    }
}

engine.whenReady.then(function () {
    if (window.__mfbpResults) return;
    window.__mfbpResults = true;
    safeDraw();
    setInterval(safeDraw, LOOK_MS);
});
