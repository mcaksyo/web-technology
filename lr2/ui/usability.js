import {dateInput, daysBetween, notice, profileId} from "./view.js";

const storageKey = "game-shelf-usability";
const clock = () => performance.timeOrigin + performance.now();
let run = JSON.parse(sessionStorage.getItem(storageKey) ?? "null");
let savedCount = 0;
let saving = false;
let saveFailed = false;
let render = () => {};

export function measurementFor(...scenarios) {
    return run && !run.events.at(-1).result && scenarios.includes(run.scenario) ? run : null;
}

export function recordMeasurement(measurement, action, result) {
    if (!measurement || measurement !== measurementFor(measurement.scenario)) return;
    const previous = measurement.events.at(-1);
    measurement.events.push({
        action, timestamp: new Date().toISOString(),
        elapsed_ms: Math.max(previous.elapsed_ms, Math.round(clock() - measurement.started)),
        result,
    });
    store();
}

function store() {
    sessionStorage.setItem(storageKey, JSON.stringify(run));
    flush();
}

async function flush() {
    if (saving || !run || savedCount === run.events.length) return;
    saving = true;
    saveFailed = false;
    render();
    try {
        while (savedCount < run.events.length) {
            const count = run.events.length;
            const response = await fetch(`/usability/runs/${run.id}`, {
                method: "PUT",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify({scenario: run.scenario, events: run.events}),
                signal: AbortSignal.timeout(8000),
            });
            if (!response.ok) throw new Error(`HTTP ${response.status}`);
            savedCount = count;
        }
    } catch {
        saveFailed = true;
    } finally {
        saving = false;
        render();
    }
}

export function setupMeasurements(prepare) {
    const panel = document.querySelector("#usability");
    const form = panel.querySelector("form");
    const scenario = form.elements.scenario;
    const startDate = form.elements.start_date;
    const endDate = form.elements.end_date;
    const start = form.querySelector('button[type="submit"]');
    const stop = panel.querySelector("#stop-measurement");
    const retry = panel.querySelector("#retry-measurement");
    const dates = panel.querySelector("#measurement-dates");
    const status = panel.querySelector(".notice");
    let preparing = false;

    startDate.min = dateInput();
    startDate.value = run?.target?.start_date ?? dateInput(1);
    endDate.value = run?.target?.end_date ?? dateInput(3);
    if (run) scenario.value = run.scenario;
    render = () => {
        const last = run?.events.at(-1);
        const active = Boolean(last && !last.result);
        const pending = Boolean(run && savedCount < run.events.length);
        start.disabled = active || preparing || pending;
        scenario.disabled = startDate.disabled = endDate.disabled = active || preparing;
        stop.hidden = !active;
        retry.hidden = !saveFailed;
        dates.hidden = scenario.value !== "booking";
        startDate.required = endDate.required = !dates.hidden;

        if (preparing) notice(status, "Готовим каталог…");
        else if (saveFailed) notice(status, "Журнал ждёт сохранения. Повторите отправку.", "bad");
        else if (active) notice(status, pending ? "Замер идёт. Сохраняем журнал…" : "Замер идёт.");
        else if (last) {
            const label = last.result === "completed" ? "Сценарий выполнен" : "Замер остановлен";
            const seconds = (last.elapsed_ms / 1000).toLocaleString("ru-RU", {maximumFractionDigits: 3});
            notice(status, `${label} за ${seconds} с. ${pending ? "Сохраняем журнал…" : `Журнал сохранён · ${run.id}`}`,
                pending ? "" : "good");
        }
    };

    scenario.addEventListener("change", render);
    stop.addEventListener("click", () => recordMeasurement(run, "stopped", "stopped"));
    retry.addEventListener("click", flush);
    window.addEventListener("online", flush);
    form.addEventListener("submit", async event => {
        event.preventDefault();
        if (start.disabled) return;
        const selected = scenario.value;
        const target = selected === "booking" ? {start_date: startDate.value, end_date: endDate.value} : null;
        if (target && !daysBetween(target.start_date, target.end_date)) {
            notice(status, "Дата окончания должна быть позже даты начала.", "bad");
            return;
        }
        if (selected !== "search" && !profileId()) {
            notice(status, "Сначала выберите демонстрационный профиль.", "bad");
            return;
        }
        preparing = true;
        render();
        try {
            await prepare();
        } catch {
            preparing = false;
            render();
            notice(status, "Не удалось открыть каталог для замера.", "bad");
            return;
        }
        preparing = false;
        run = {
            id: crypto.randomUUID(), scenario: selected, target, started: clock(),
            events: [{action: "started", timestamp: new Date().toISOString(), elapsed_ms: 0}],
        };
        savedCount = 0;
        store();
    });
    if (run) panel.open = true;
    render();
    flush();
}
