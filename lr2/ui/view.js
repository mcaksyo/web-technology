const moneyFormat = new Intl.NumberFormat("ru-RU", {maximumFractionDigits: 2});
const dateFormat = new Intl.DateTimeFormat("ru-RU", {timeZone: "UTC"});
const labels = {
    active: "Активен", blocked: "Заблокирован", archived: "В архиве", available: "В наличии",
    maintenance: "Обслуживание", retired: "Списан", confirmed: "Подтверждено",
    cancelled: "Отменено", issued: "В аренде", returned: "Завершена", pending: "На рассмотрении",
    approved: "Одобрено", rejected: "Отклонено", paid: "Оплачено", awaiting_payment: "Ожидает оплаты",
    partially_refunded: "Частичный возврат", refunded: "Возвращено", completed: "Выполнен",
    customer: "Клиент", staff: "Сотрудник проката", admin: "Администратор",
};
const positive = new Set(["active", "available", "confirmed", "issued", "returned", "approved", "paid", "completed"]);
const negative = new Set(["blocked", "archived", "cancelled", "rejected", "retired"]);

export function e(value) {
    return String(value ?? "").replace(/[&<>"']/g, (character) => ({
        "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    })[character]);
}

export const money = (value) => moneyFormat.format(Number(value)) + " ₽";
export const displayDate = (value) => value ? dateFormat.format(new Date(value)) : "—";
export const empty = (message) => `<p class="empty">${e(message)}</p>`;
export const title = (heading, subtitle = "") => `<div class="intro"><h1>${e(heading)}</h1>${subtitle ? `<p>${e(subtitle)}</p>` : ""}</div>`;
export const statusText = (value) => labels[value] ?? value;

export function badge(value) {
    const tone = positive.has(value) ? " good" : negative.has(value) ? " bad" : "";
    return `<span class="badge${tone}">${e(statusText(value))}</span>`;
}

export function cover(game) {
    let image = "";
    if (game.image_url) {
        try {
            const url = new URL(game.image_url, location.origin);
            if (["http:", "https:"].includes(url.protocol)) {
                image = `<img src="${e(url.href)}" alt="" loading="lazy" referrerpolicy="no-referrer">`;
            }
        } catch { /* The placeholder stays visible for an invalid image URL. */ }
    }
    return `<div class="cover" data-tone="${((Number(game.id) || 1) - 1) % 4}"><span>${e(game.name)}</span>${image}</div>`;
}

document.addEventListener("error", (event) => {
    if (event.target instanceof HTMLImageElement && event.target.closest(".cover")) event.target.remove();
}, true);

export async function api(service, path, {method = "GET", data, query} = {}) {
    const prefix = service === "catalog" ? "" : `/web-api/${service}`;
    const url = prefix + path + (query ? "?" + new URLSearchParams(query) : "");
    const response = await fetch(url, {
        method, headers: data === undefined ? {} : {"Content-Type": "application/json"},
        body: data === undefined ? undefined : JSON.stringify(data),
    });
    if (response.status === 204) return null;
    const payload = await response.json().catch(() => null);
    if (!response.ok) {
        const detail = payload?.detail;
        const fields = Array.isArray(detail) ? detail.map(item => `${item.loc.at(-1)} — ${item.msg}`).join(". ") : "";
        throw new Error((typeof detail === "string" && detail) || fields || `Ошибка HTTP ${response.status}`);
    }
    return payload;
}

export function notice(element, text = "", tone = "") {
    element.textContent = text;
    element.className = `notice ${tone}`;
}

export function bindForm(form, action) {
    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        const feedback = form.querySelector(".notice");
        const button = event.submitter ?? form.querySelector("button[type=submit]");
        notice(feedback);
        if (button) button.disabled = true;
        try {
            await action(Object.fromEntries(new FormData(form)), feedback);
        } catch (error) {
            notice(feedback, error.message, "bad");
        } finally {
            if (button) button.disabled = false;
        }
    });
}

export const feedback = '<p class="notice" aria-live="polite"></p>';
export const profileId = () => Number(localStorage.getItem("game-shelf-profile")) || null;
export const setProfile = (id) => localStorage.setItem("game-shelf-profile", String(id));

export function dateInput(offset = 0) {
    const now = new Date();
    now.setDate(now.getDate() + offset);
    const local = new Date(now.getTime() - now.getTimezoneOffset() * 60_000);
    return local.toISOString().slice(0, 10);
}

export function daysBetween(start, end) {
    return Math.max(0, (Date.parse(end) - Date.parse(start)) / 86_400_000) || 0;
}

export function dateFields(start = dateInput(), end = dateInput(1)) {
    return `<label>Дата начала <input type="date" name="start_date" min="${dateInput()}" value="${e(start)}" required></label>
        <label>Дата окончания <input type="date" name="end_date" min="${dateInput()}" value="${e(end)}" required></label>`;
}

export function profileLink(next) {
    return "#profile?" + new URLSearchParams({next});
}

export function gameResolver() {
    const copies = new Map();
    const games = new Map();
    return async copyId => {
        if (!copies.has(copyId)) copies.set(copyId, api("catalog", `/copies/${copyId}`));
        const copy = await copies.get(copyId);
        if (!games.has(copy.game_id)) games.set(copy.game_id, api("catalog", `/games/${copy.game_id}`));
        return {copy, game: await games.get(copy.game_id)};
    };
}
