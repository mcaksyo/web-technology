import {api, badge, bindForm, cover, dateFields, dateInput, daysBetween, e, empty, feedback, money,
    notice, profileId, profileLink, title} from "./view.js";
import {measurementFor, recordMeasurement} from "./usability.js";

let filters = {};
export function resetCatalogFilters() {
    filters = {};
}

const findCopies = (id) => api("catalog", `/games/${id}/copies`);
const gameLink = (id) => `#game/${id}`;
const playerRange = (game) => `${game.min_players}–${game.max_players} игроков`;

function rangeFilter(label, name, minimum, step) {
    return `<fieldset class="filter-range" data-measurement="${name}_set">
        <legend>${label}</legend>
        <div class="filter-bounds">
            <label><span>От</span><input name="${name}_from" type="number" min="${minimum}" step="${step}" aria-label="${label} — от"></label>
            <label><span>До</span><input name="${name}_to" type="number" min="${minimum}" step="${step}" aria-label="${label} — до"></label>
        </div>
    </fieldset>`;
}

function gameCard(game, copies) {
    return `<article class="panel game-card">
        ${cover(game)}
        <div class="stack">
            <h3><a href="${gameLink(game.id)}">${e(game.name)}</a></h3>
            <div class="muted">
                <p>Категория: ${e(game.genre)}</p>
                <p>${playerRange(game)}</p>
            </div>
            ${copies.some(copy => copy.status === "available") ? badge("available") : '<span class="badge">Нет экземпляров</span>'}
            <p class="price">${money(game.rental_price)}/сутки</p>
            <a class="button full" href="${gameLink(game.id)}">Подробнее</a>
        </div>
    </article>`;
}

export async function catalogPage(view) {
    const games = await api("catalog", "/games/");
    const copies = await Promise.all(games.map(game => findCopies(game.id)));
    const genres = [...new Set(games.map(game => game.genre))].sort((a, b) => a.localeCompare(b, "ru"));
    view.innerHTML = `${title("Каталог настольных игр", "Выберите игру для аренды")}
        <form class="panel filters" aria-label="Фильтры каталога">
            <label>Название игры <input name="name" type="search" placeholder="Название игры"></label>
            <label>Категория <select name="genre" aria-label="Категория"><option value="">Все категории</option>
                ${genres.map(genre => `<option>${e(genre)}</option>`).join("")}</select></label>
            ${rangeFilter("Количество игроков", "players", 1, 1)}
            ${rangeFilter("Цена за сутки, ₽", "price", 0, ".01")}
            <p class="notice filter-error" role="alert"></p>
            <button class="button" type="submit">Найти игры</button>
        </form>
        <div class="section-head"><h2>Доступные игры</h2><p id="counter" class="muted"></p></div>
        <div id="game-list" class="game-grid"></div>`;
    const form = view.querySelector("form");
    for (const [key, value] of Object.entries(filters)) form.elements[key].value = value;
    const error = form.querySelector(".filter-error");
    function showGames() {
        const values = Object.fromEntries(new FormData(form));
        const playersFrom = values.players_from === "" ? -Infinity : Number(values.players_from);
        const playersTo = values.players_to === "" ? Infinity : Number(values.players_to);
        const priceFrom = values.price_from === "" ? -Infinity : Number(values.price_from);
        const priceTo = values.price_to === "" ? Infinity : Number(values.price_to);
        const invalid = pricesOrPlayersError(playersFrom > playersTo, priceFrom > priceTo);
        notice(error, invalid, invalid ? "bad" : "");
        if (invalid) {
            form.elements[playersFrom > playersTo ? "players_to" : "price_to"].focus();
            return false;
        }
        filters = values;
        const name = values.name.trim().toLocaleLowerCase("ru");
        const cards = games.flatMap((game, index) => {
            const price = Number(game.rental_price);
            const matches = game.name.toLocaleLowerCase("ru").includes(name)
                && (!values.genre || game.genre === values.genre)
                && game.min_players <= playersTo && game.max_players >= playersFrom
                && price >= priceFrom && price <= priceTo;
            return matches ? [gameCard(game, copies[index])] : [];
        });
        view.querySelector("#counter").textContent = `Найдено: ${cards.length}`;
        view.querySelector("#game-list").innerHTML = cards.join("") || empty("Игры по выбранным параметрам не найдены.");
        return true;
    }
    form.addEventListener("change", (event) => {
        const range = event.target.closest("[data-measurement]");
        if (range) recordMeasurement(measurementFor("search"), range.dataset.measurement);
    });
    form.addEventListener("submit", event => {
        event.preventDefault();
        if (showGames()) recordMeasurement(measurementFor("search", "booking"), "filters_applied");
    });
    showGames();
}

function pricesOrPlayersError(playersReversed, priceReversed) {
    if (playersReversed) return "Количество игроков: значение «От» не должно быть больше значения «До».";
    if (priceReversed) return "Цена за сутки: значение «От» не должно быть больше значения «До».";
    return "";
}

export async function detailPage(view, id) {
    const [game, copies, games, reviews] = await Promise.all([
        api("catalog", `/games/${id}`), findCopies(id), api("catalog", "/games/"),
        api("rentals", "/reviews/", {query: {game_id: id}}),
    ]);
    const similar = games.filter(item => item.id !== id && item.genre === game.genre).slice(0, 3);
    const relatedCopies = await Promise.all(similar.map(item => findCopies(item.id)));
    const available = game.status === "active" && copies.some(copy => copy.status === "available");
    view.innerHTML = `<p class="crumbs"><a href="#catalog">Каталог</a> / Карточка игры</p>
        ${title(game.name)}
        <div class="detail-grid">
            <div class="panel stack">${cover(game)}<p class="muted">Настольная игра</p></div>
            <section class="panel stack">
                <h2>Описание и характеристики</h2>
                <p class="detail-description">${e(game.description)}</p>
                <p>Категория: ${e(game.genre)}</p>
                <p class="muted">${playerRange(game)} · ${game.min_age}+</p>
                ${available ? badge("available") : '<span class="badge">Недоступна</span>'}
            </section>
            <section class="panel tinted rent-panel">
                <h2>Арендовать игру</h2>
                <form class="flow">
                    ${dateFields()}
                    <div><p class="muted">Стоимость аренды</p><p id="estimate" class="price large"></p></div>
                    ${feedback}
                    <button class="button full" type="submit" ${available ? "" : "disabled"}>Забронировать</button>
                </form>
            </section>
        </div>
        <div class="section-head"><h2>Отзывы</h2></div>
        <section class="panel stack">${reviews.map(review => `<article class="review"><h3>Оценка ${review.rating} из 5</h3>
            <p class="detail-description">${e(review.comment)}</p></article>`).join("") || empty("У этой игры пока нет отзывов.")}</section>
        ${similar.length ? `<div class="section-head"><h2>Похожие игры</h2></div><div class="game-grid">
            ${similar.map((item, index) => gameCard(item, relatedCopies[index])).join("")}</div>` : ""}`;
    const form = view.querySelector("form");
    function estimate() {
        const fields = new FormData(form);
        const days = daysBetween(fields.get("start_date"), fields.get("end_date"));
        view.querySelector("#estimate").textContent = days ? money(days * +game.rental_price) : "—";
    }
    form.addEventListener("input", estimate);
    estimate();
    bindForm(form, async (dates) => {
        if (!daysBetween(dates.start_date, dates.end_date)) throw new Error("Дата окончания должна быть позже даты начала.");
        recordMeasurement(measurementFor("booking"), "dates_entered");
        location.hash = `booking/${id}?` + new URLSearchParams(dates);
    });
    return game;
}

export async function checkoutPage(view, id, query) {
    const pageMeasurement = measurementFor("booking");
    const [game, copies] = await Promise.all([api("catalog", `/games/${id}`), findCopies(id)]);
    const start = query.get("start_date") ?? dateInput();
    const end = query.get("end_date") ?? dateInput(1);
    const next = `booking/${id}?` + new URLSearchParams({start_date: start, end_date: end});
    view.innerHTML = `${title("Оформление бронирования")}
        <p class="crumbs"><a href="#catalog">Каталог</a> / <a href="${gameLink(id)}">${e(game.name)}</a> / Бронирование</p>
        <form class="checkout" aria-label="Бронирование">
            <section class="panel flow">
                <h2>Параметры аренды</h2>
                <div class="two-fields">${dateFields(start, end)}</div>
                <p id="availability" class="notice" aria-live="polite"></p>
                ${profileId() ? '<p class="muted">После подтверждения можно сразу оплатить бронирование.</p>' :
                    `<p><a href="${e(profileLink(next))}">Выберите профиль</a>, чтобы подтвердить бронирование.</p>`}
                ${feedback}
            </section>
            <section class="panel tinted checkout-summary">
                <h2>Ваш заказ</h2><h3>${e(game.name)}</h3>
                <p id="calculation" class="muted"></p>
                <p class="total"><span>К оплате</span><strong id="total" class="price"></strong></p>
                <button class="button full" type="submit" disabled>Подтвердить бронирование</button>
            </section>
        </form>`;
    const form = view.querySelector("form");
    const info = view.querySelector("#availability");
    const button = form.querySelector("button");
    let revision = 0;
    let copyId;
    async function check(measurement) {
        const current = ++revision;
        copyId = null;
        button.disabled = true;
        const dates = Object.fromEntries(new FormData(form));
        const days = daysBetween(dates.start_date, dates.end_date);
        view.querySelector("#calculation").textContent = days ? `${days} сут. × ${money(game.rental_price)}` : "";
        view.querySelector("#total").textContent = days ? money(days * +game.rental_price) : "—";
        const profile = view.querySelector('a[href^="#profile?"]');
        if (profile) profile.href = profileLink(`booking/${id}?` + new URLSearchParams(dates));
        if (!days || dates.start_date < dateInput()) {
            notice(info, "Укажите начало не раньше сегодняшнего дня и окончание после начала.", "bad");
            return;
        }
        notice(info, "Проверяем наличие экземпляра…");
        try {
            const checked = await Promise.all(copies.filter(copy => copy.status === "available").map(async copy => {
                const result = await api("bookings", "/bookings/availability", {query: {...dates, game_copy_id: copy.id}});
                return result.available ? copy.id : null;
            }));
            if (revision !== current) return;
            copyId = checked.find(Boolean);
            button.disabled = !copyId || !profileId();
            notice(info, copyId ? "Экземпляр доступен на выбранные даты." : "На выбранные даты нет свободного экземпляра.",
                copyId ? "good" : "bad");
            if (copyId && view.isConnected) recordMeasurement(measurement, "availability_confirmed");
        } catch (error) {
            if (revision === current) notice(info, error.message, "bad");
        }
    }
    form.addEventListener("change", () => {
        const measurement = measurementFor("booking");
        recordMeasurement(measurement, "dates_entered");
        check(measurement);
    });
    bindForm(form, async (dates) => {
        const measurement = measurementFor("booking");
        recordMeasurement(measurement, "booking_submitted");
        const booking = await api("bookings", "/bookings/", {
            method: "POST", data: {...dates, user_id: profileId(), game_copy_id: copyId},
        });
        paymentStep(view, game, booking);
        if (view.isConnected) recordMeasurement(measurement, "booking_confirmed");
    });
    check(pageMeasurement);
}

function paymentStep(view, game, booking) {
    view.innerHTML = `${title("Оплата бронирования")}
        <div class="checkout">
            <section class="panel flow"><h2>Бронирование №${booking.id}</h2>
                ${badge("awaiting_payment")}<p>${e(game.name)}</p>
                <p class="muted">Тестовый платёж регистрируется в приложении.</p>
                <a href="#rentals">Перейти к моим арендам</a>
            </section>
            <form class="panel tinted checkout-summary">
                <h2>Ваш заказ</h2>
                <p class="total"><span>К оплате</span><strong class="price">${money(booking.total_price)}</strong></p>
                <label>Способ оплаты <select name="payment_method" aria-label="Способ оплаты"><option value="карта">Карта</option><option value="СБП">СБП</option></select></label>
                ${feedback}<button type="submit" class="button full">Оплатить</button>
            </form>
        </div>`;
    const form = view.querySelector("form");
    bindForm(form, async (data) => {
        const measurement = measurementFor("booking");
        recordMeasurement(measurement, "payment_submitted");
        await pay(booking.id, data);
        view.innerHTML = `${title("Бронирование оплачено")}
            <section class="panel flow"><p>${e(game.name)} · ${money(booking.total_price)}</p>
            <a class="button fit" href="#rentals">Мои аренды</a></section>`;
        const target = measurement?.target;
        const matched = game.name.trim().toLocaleLowerCase("ru") === "каркассон"
            && booking.start_date === target?.start_date && booking.end_date === target?.end_date
            && data.payment_method === "карта";
        if (view.isConnected) {
            recordMeasurement(measurement, "payment_confirmed", matched ? "completed" : undefined);
        }
    });
}

export const pay = (id, data = {payment_method: "карта"}) => api("payments", `/payments/from-booking/${id}`, {method: "POST", data});
