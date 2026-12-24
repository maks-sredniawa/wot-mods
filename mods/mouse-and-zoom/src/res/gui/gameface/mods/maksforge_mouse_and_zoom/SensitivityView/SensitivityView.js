const EDGE = 16;
const RIGHT_OF_CENTRE = 190;
const HOLD_MS = 400;
const REPEAT_MS = 80;
const DRAG_SEND_MS = 100;
const DOM_WAIT_MS = 300;
const HEADING = { role: "heading", "aria-level": "2" };

let zoom = null;
let placed = "";
let drag = null;
let hold = null;

function send(command, args) {
    if (window.model && typeof window.model[command] === "function") window.model[command](args);
}

function log(level, msg) {
    try { send("onJsLog", { level: level, msg: String(msg) }); } catch (e) {}
}

function el(className, parent, text, tag) {
    const node = document.createElement(tag || "div");
    node.className = className;
    if (text !== undefined) node.textContent = text;
    parent.appendChild(node);
    return node;
}

function describe(node, attributes) {
    Object.keys(attributes).forEach(function (name) { node.setAttribute(name, attributes[name]); });
}

function leaveKeyboard() {
    const focused = document.activeElement;
    if (focused && focused !== document.body && typeof focused.blur === "function") focused.blur();
}

function pressable(node, attributes, action) {
    describe(node, Object.assign({ role: "button", tabindex: "0" }, attributes));
    node.addEventListener("mousedown", function (event) {
        event.preventDefault();
        leaveKeyboard();
    });
    node.addEventListener("click", function () {
        leaveKeyboard();
        action(false);
    });
    node.addEventListener("keydown", function (event) {
        if (event.keyCode !== 13 && event.keyCode !== 32) return;
        event.preventDefault();
        if (!event.repeat) action(true);
    });
}

function rounded(row, value) {
    return Math.round(value * row.parts) / row.parts;
}

function enable(node, disabledClass, on) {
    node.classList.toggle(disabledClass, !on);
    node.setAttribute("aria-disabled", String(!on));
}

function draw(row) {
    const share = Math.min(1, (row.value - row.lowest) / (row.highest - row.lowest)) * 100 + "%";
    row.fill.style.width = share;
    row.thumb.style.left = share;
    row.input.value = row.name ? row.value.toFixed(2) : String(row.value);
    enable(row.minus, "mfmz-step--disabled", row.value > row.lowest);
    enable(row.plus, "mfmz-step--disabled", row.value < row.top);
}

function change(row, value, quiet) {
    const next = rounded(row, Math.min(row.top, Math.max(row.lowest, value)));
    if (next !== row.value) {
        row.value = next;
        row.unsent = true;
    }
    draw(row);
    if (row.unsent && !quiet) {
        row.unsent = false;
        if (row.name) send("onSet", { name: row.name, value: row.value });
    }
}

function dragTo(event) {
    if (!drag || typeof event.clientX !== "number") return;
    const rail = drag.row.rail.getBoundingClientRect();
    const share = Math.min(1, Math.max(0, (event.clientX - rail.left - drag.row.thumb.getBoundingClientRect().width / 2) / rail.width));
    const now = Date.now();
    const quiet = now - drag.sentAt < DRAG_SEND_MS;
    if (!quiet) drag.sentAt = now;
    const value = drag.row.lowest + share * (drag.row.highest - drag.row.lowest);
    change(drag.row, drag.row.name ? value : Math.round(value), quiet);
}

function trackOutside(on) {
    if (typeof viewEnv.setTrackMouseOnStage === "function") viewEnv.setTrackMouseOnStage(on);
}

function startDrag(row, event) {
    stop();
    drag = { row: row, sentAt: 0 };
    row.control.classList.add("mfmz-control--drag");
    trackOutside(true);
    dragTo(event);
}

function startHold(row, direction) {
    stop();
    trackOutside(true);
    const step = function () { change(row, row.value + direction * row.step); };
    step();
    hold = setTimeout(function repeat() {
        step();
        hold = setTimeout(repeat, REPEAT_MS);
    }, HOLD_MS);
}

function stop() {
    if (hold || drag) trackOutside(false);
    if (hold) clearTimeout(hold);
    hold = null;
    if (!drag) return;
    const row = drag.row;
    drag = null;
    row.control.classList.remove("mfmz-control--drag");
    change(row, row.value);
}

function typed(row) {
    const value = parseFloat(row.input.value.replace(",", "."));
    change(row, isFinite(value) ? value : row.value);
}

function key(row, parent, direction, name) {
    const node = el("mfmz-step mfmz-step--" + name, parent);
    describe(node, { role: "button", "aria-label": (direction > 0 ? "Raise " : "Lower ") + row.label });
    el("mfmz-step-off", node);
    el("mfmz-step-h", node);
    if (direction > 0) el("mfmz-step-v", node);
    node.addEventListener("mousedown", function (event) {
        event.preventDefault();
        row.input.blur();
        startHold(row, direction);
    });
    return node;
}

function addRow(parent, item) {
    const node = el("mfmz-row" + (item.used ? " mfmz-row--last-used" : ""), parent);
    describe(node, { role: "group", "aria-label": item.label });
    if (item.used) node.setAttribute("aria-current", "true");
    el("mfmz-mark", node);
    el("mfmz-label", node, item.label);
    const row = { name: item.name, label: item.label, value: item.value, lowest: item.lowest, highest: item.highest, top: item.top, step: item.step,
        parts: item.parts, unsent: false };
    row.control = el("mfmz-control", node);
    const bar = el("mfmz-bar", row.control);
    bar.setAttribute("aria-hidden", "true");
    el("mfmz-track", bar);
    row.rail = el("mfmz-rail", bar);
    row.fill = el("mfmz-fill", row.rail);
    row.thumb = el("mfmz-thumb", row.rail);
    el("mfmz-grip", row.thumb);
    row.minus = key(row, row.control, -1, "minus");
    row.input = el("mfmz-value", row.control, undefined, "input");
    row.input.type = "text";
    row.input.setAttribute("aria-label", item.label);
    row.input.maxLength = 5;
    row.plus = key(row, row.control, 1, "plus");
    el("mfmz-edge", row.control);
    bar.addEventListener("mousedown", function (event) {
        event.preventDefault();
        row.input.blur();
        startDrag(row, event);
    });
    row.input.addEventListener("focus", function () {
        row.control.classList.add("mfmz-control--focus");
        row.input.select();
        log("info", "a number field has the keyboard");
    });
    row.input.addEventListener("blur", function () {
        row.control.classList.remove("mfmz-control--focus");
        typed(row);
    });
    row.input.addEventListener("keydown", function (event) {
        if (event.keyCode === 13) row.input.blur();
    });
    draw(row);
    row.node = node;
    return row;
}

function sendZoom() {
    send("onZoom", { on: zoom.on, steps: zoom.steps.join(", ") });
}

function drawZoom() {
    const tabindex = zoom.on ? "0" : "-1";
    zoom.section.classList.toggle("mfmz-zoom--off", !zoom.on);
    zoom.toggle.setAttribute("aria-checked", String(zoom.on));
    zoom.row.input.setAttribute("tabindex", tabindex);
    zoom.add.setAttribute("tabindex", tabindex);
    zoom.tiles.textContent = "";
    zoom.steps.forEach(function (step) {
        const tile = el("mfmz-tile", zoom.tiles);
        const tooHigh = step > zoom.highest;
        el("mfmz-tile-text", tile, "x" + step + (tooHigh ? " = x" + zoom.highest : ""));
        tile.classList.toggle("mfmz-tile--too-high", tooHigh);
        if (zoom.steps.length < 2) return;
        const remove = el("mfmz-tile-remove", tile);
        el("mfmz-cross mfmz-cross--a", remove);
        el("mfmz-cross mfmz-cross--b", remove);
        pressable(remove, { "aria-label": "Remove x" + step, "aria-disabled": String(!zoom.on), tabindex: tabindex }, function (byKeyboard) {
            removeStep(step, byKeyboard);
        });
    });
    const full = zoom.steps.length >= zoom.most;
    zoom.add.classList.toggle("mfmz-add--disabled", full);
    zoom.add.setAttribute("aria-disabled", String(full || !zoom.on));
    later(place);
}

function removeStep(step, byKeyboard) {
    if (!zoom.on) return;
    const index = zoom.steps.indexOf(step);
    zoom.steps = zoom.steps.filter(function (other) { return other !== step; });
    drawZoom();
    sendZoom();
    if (!byKeyboard) return;
    const left = zoom.tiles.querySelectorAll(".mfmz-tile-remove");
    (left[Math.min(index, left.length - 1)] || zoom.add).focus();
}

function addStep() {
    typed(zoom.row);
    const step = zoom.row.value;
    if (!zoom.on || zoom.steps.length >= zoom.most || zoom.steps.indexOf(step) >= 0) return;
    zoom.steps = zoom.steps.concat(step).sort(function (a, b) { return a - b; });
    drawZoom();
    sendZoom();
}

function buildZoom(box, content) {
    zoom = { on: content.on, steps: content.steps, most: content.most, highest: content.highest };
    zoom.section = el("mfmz-zoom", box);
    zoom.toggle = el("mfmz-toggle", zoom.section);
    const check = el("mfmz-check", zoom.toggle);
    el("mfmz-check-mark", check);
    el("mfmz-toggle-text", zoom.toggle, "Use my own zoom steps");
    pressable(zoom.toggle, { role: "checkbox", "aria-label": "Use my own zoom steps" }, function () {
        zoom.on = !zoom.on;
        drawZoom();
        sendZoom();
    });
    zoom.body = el("mfmz-zoom-body", zoom.section);
    zoom.tiles = el("mfmz-tiles", zoom.body);
    zoom.row = addRow(zoom.body, { label: "New step", value: Math.min(30, content.highest), lowest: content.lowest, highest: content.highest, top: content.highest, step: 1, parts: 10 });
    zoom.row.input.maxLength = 5;
    zoom.add = el("mfmz-add", zoom.row.node, "Add");
    pressable(zoom.add, { "aria-label": "Add the new step" }, addStep);
    el("mfmz-limit", zoom.body, "Your field of view (" + content.view + ") allows a real zoom of up to x" + content.highest
        + (content.highest < content.top ? ". A wider field of view in the game's settings allows more." : "."));
}

function build(content) {
    const box = el("mfmz-window", document.body);
    const header = el("mfmz-header", box);
    describe(el("mfmz-title", header, "Mouse sensitivity"), HEADING);
    el("mfmz-source", header, "Mouse and Zoom");
    el("mfmz-divider", box);
    const list = el("mfmz-rows", box);
    content.sights.forEach(function (sight) {
        addRow(list, Object.assign({ step: 0.01, parts: 100 }, sight));
    });
    el("mfmz-divider", box);
    const zoomHeader = el("mfmz-header", box);
    describe(el("mfmz-title", zoomHeader, "Sniper zoom"), HEADING);
    el("mfmz-divider", box);
    buildZoom(box, content.zoom);
    el("mfmz-divider", box);
    el("mfmz-note", box, "Same sensitivity as in the game's options. Changes apply at once.");
    el("mfmz-window-border", box);
    drawZoom();
}

function later(action) {
    requestAnimationFrame(function () { requestAnimationFrame(action); });
}

// Without a size of its own the page is empty for Gameface, which then draws nothing of it.
function resize(width, height) {
    [document.documentElement, document.body].forEach(function (node) {
        node.style.width = width + "px";
        node.style.height = height + "px";
    });
    viewEnv.resizeViewPx(width, height);
}

function place() {
    const panel = document.querySelector(".mfmz-window").getBoundingClientRect();
    const edge = viewEnv.remToPx(EDGE);
    const width = Math.ceil(panel.width + 2 * edge);
    const height = Math.ceil(panel.height + 2 * edge);
    if (panel.height < 1 || width + "x" + height === placed) return;
    placed = width + "x" + height;
    resize(width, height);
    const screen = viewEnv.getClientSizePx();
    send("onPlace", {
        x: Math.round(screen.width / 2 + viewEnv.remToPx(RIGHT_OF_CENTRE) - edge),
        y: Math.round((screen.height - height) / 2),
    });
    log("info", "panel " + placed + " of " + screen.width + "x" + screen.height);
}

// Gameface doesn't move the focus with Tab by itself.
function moveFocus(event) {
    if (event.keyCode !== 9) return;
    event.preventDefault();
    const stops = Array.prototype.filter.call(document.querySelectorAll("input, [tabindex]"), function (node) {
        return node.getAttribute("tabindex") !== "-1";
    });
    const now = stops.indexOf(document.activeElement);
    const next = event.shiftKey ? (now <= 0 ? stops.length : now) - 1 : (now + 1) % stops.length;
    stops[next].focus();
    log("info", "Tab moved the keyboard");
}

let clicked = false;

function start() {
    try {
        resize(viewEnv.remToPx(480), viewEnv.remToPx(800));
        build(JSON.parse(window.model.content));
        document.addEventListener("mousemove", dragTo);
        document.addEventListener("mouseup", stop);
        document.addEventListener("keydown", moveFocus);
        engine.on("mousemove", dragTo);
        engine.on("mouseup", stop);
        document.addEventListener("mousedown", function () {
            if (!clicked) log("info", "the panel takes clicks");
            clicked = true;
        });
    } catch (e) {
        log("error", "the window failed: " + e);
    }
}

const domBuilt = window.isDomBuilt ? Promise.resolve() : new Promise(function (resolve) {
    engine.on("self.onDomBuilt", resolve);
    setTimeout(resolve, DOM_WAIT_MS);
});
Promise.all([engine.whenReady, domBuilt]).then(start);
