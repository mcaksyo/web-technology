import {pay} from "./catalog.js";
import {measurementFor, recordMeasurement} from "./usability.js";
import {api, badge, bindForm, cover, dateInput, displayDate, e, empty, feedback, gameResolver,
    money, notice, profileId, setProfile, statusText, title} from "./view.js";

const today = () => dateInput();
const byId = (records) => new Map(records.map(record => [record.id, record]));
const indexBy = (records, key) => new Map(records.map(record => [record[key], record]));
const update = (service, path, data, method = "PATCH") => api(service, path, {method, data});
const create = (service, path, data) => update(service, path, data, "POST");

function options(items, current) {
    return items.map(value => `<option value="${e(value)}" ${value === current ? "selected" : ""}>${e(statusText(value))}</option>`).join("");
}

function nextDate(value) {
    const date = new Date(Date.parse(value) + 86_400_000);
    return date.toISOString().slice(0, 10);
}

function profileFields(profile = {}, password = false) {
    return `<label>Имя <input name="name" autocomplete="name" maxlength="100" value="${e(profile.name)}" required></label>
        <label>Электронная почта <input name="email" type="email" autocomplete="email" maxlength="255" value="${e(profile.email)}" required></label>
        <label>Телефон <input name="phone" type="tel" autocomplete="tel" maxlength="20" value="${e(profile.phone)}"></label>
        ${password ? '<label>Пароль <input name="password" type="password" autocomplete="new-password" minlength="8" maxlength="128" required></label>' : ""}`;
}

export async function profilePage(view, _id, query) {
    const users = await api("users", "/users/");
    const current = users.find(user => user.id === profileId());
    const next = query.get("next");
    const render = () => {
        view.innerHTML = `${title("Профиль")}
            <div class="profile flow">
                <section class="panel stack">
                    <h2>Профиль для демонстрации</h2>
                    <p class="muted">Выберите пользователя для бронирования и просмотра его аренд.</p>
                    <form id="choose" class="stack">
                        <label>Пользователь <select name="id" aria-label="Пользователь" required>
                            <option value="">Выберите профиль</option>
                            ${users.map(user => `<option value="${user.id}" ${user.id === profileId() ? "selected" : ""}>${e(user.name)} · ${e(user.email)}</option>`).join("")}
                        </select></label>
                        ${feedback}<button class="button fit" type="submit">Выбрать профиль</button>
                    </form>
                </section>
                ${current ? `<form id="edit-profile" class="panel stack">
                    <h2>Данные профиля</h2>${profileFields(current)}${feedback}
                    <button class="button fit" type="submit">Сохранить</button>
                </form>` : ""}
                <form id="register" class="panel stack"><h2>Регистрация</h2>${profileFields({}, true)}
                    ${feedback}<button class="button fit" type="submit">Создать профиль</button>
                </form>
            </div>`;
        bindForm(view.querySelector("#choose"), async ({id}) => {
            setProfile(Number(id));
            if (next) location.hash = next;
            else await profilePage(view, null, query);
        });
        bindForm(view.querySelector("#register"), async (data) => {
            const user = await create("users", "/users/", {...data, phone: data.phone || null});
            setProfile(user.id);
            if (next) location.hash = next;
            else await profilePage(view, null, query);
        });
        const editor = view.querySelector("#edit-profile");
        if (editor) bindForm(editor, async (data, box) => {
            await update("users", `/users/${current.id}`, {...data, phone: data.phone || null}, "PUT");
            notice(box, "Данные профиля сохранены.", "good");
        });
    };
    render();
}

function bookingStatus(booking, rental, payment) {
    if (booking.status === "cancelled") return "cancelled";
    if (rental) return rental.status;
    return payment?.status ?? "awaiting_payment";
}

function rentalCard({record, game, rental, payment, review, extensions}) {
    const status = bookingStatus(record, rental, payment);
    let buttons = "";
    let form = "";
    if (rental?.status === "issued" && !extensions.some(item => item.status === "pending")) {
        buttons = '<button class="button" type="button" data-expand>Продлить аренду</button>';
        const min = nextDate(rental.due_date < today() ? today() : rental.due_date);
        form = `<form class="flow" data-extension="${rental.id}" data-next-day="${nextDate(rental.due_date)}" hidden>
            <label>Новая дата возврата <input type="date" name="requested_date" min="${min}" value="${min}" required></label>
            ${feedback}<button class="button fit" type="submit">Отправить запрос</button></form>`;
    } else if (rental?.status === "returned" && !review) {
        buttons = '<button class="button secondary" type="button" data-expand>Оставить отзыв</button>';
        form = `<form class="flow" data-review="${rental.id}" hidden>
            <label>Оценка <select name="rating" aria-label="Оценка">${[5, 4, 3, 2, 1].map(i => `<option>${i}</option>`).join("")}</select></label>
            <label>Отзыв <textarea name="comment" rows="3" maxlength="1000" required></textarea></label>
            ${feedback}<button class="button fit" type="submit">Опубликовать отзыв</button></form>`;
    } else if (!rental && record.status === "confirmed") {
        form = `<form class="flow" data-order="${record.id}">${feedback}<div class="actions">
            ${payment ? "" : '<button class="button" name="action" value="pay" type="submit">Оплатить</button>'}
            ${!payment || payment.status === "refunded" ? '<button class="button secondary" name="action" value="cancel" type="submit">Отменить бронь</button>' : ""}
            </div></form>`;
    }
    const last = extensions.at(-1);
    const dates = rental ? `Возврат: ${displayDate(rental.return_date ?? rental.due_date)}`
        : `${displayDate(record.start_date)} — ${displayDate(record.end_date)}`;
    return `<article class="panel rental-card">
        ${cover(game)}
        <div class="stack"><h2><a href="#game/${game.id}">${e(game.name)}</a></h2>
            ${badge(status)}<p>${dates} · ${money(record.total_price)}</p>
            ${last ? `<p class="muted">Продление до ${displayDate(last.requested_date)} · ${e(statusText(last.status))}</p>` : ""}
            ${review ? `<p class="muted">Оценка в отзыве: ${review.rating}/5</p>` : ""}
        </div>
        <div class="actions">${buttons}</div>
        ${form}
    </article>`;
}

export async function rentalsPage(view, _id, query) {
    const userId = profileId();
    if (!userId) {
        view.innerHTML = `${title("Мои аренды", "Текущие и завершённые заказы")}
            <div class="panel"><a class="button" href="#profile?next=rentals">Выбрать профиль</a></div>`;
        return;
    }
    const filter = {query: {user_id: userId}};
    const [orders, rentals, payments, reviews] = await Promise.all([
        api("bookings", "/bookings/", filter), api("rentals", "/rentals/", filter),
        api("payments", "/payments/", filter), api("rentals", "/reviews/", filter),
    ]);
    const byBooking = indexBy(rentals, "booking_id");
    const byPayment = indexBy(payments, "booking_id");
    const byReview = indexBy(reviews, "rental_id");
    const resolve = gameResolver();
    const records = await Promise.all(orders.toReversed().map(async record => {
        const rental = byBooking.get(record.id);
        const {game} = await resolve(record.game_copy_id);
        const extensions = rental ? await api("rentals", `/rentals/${rental.id}/extensions`) : [];
        return {record, game, rental, payment: byPayment.get(record.id), review: byReview.get(rental?.id), extensions};
    }));
    view.innerHTML = `${title("Мои аренды", "Текущие и завершённые заказы")}
        <div class="flow">${records.map(rentalCard).join("") || empty("У профиля пока нет бронирований.")}</div>`;
    for (const card of view.querySelectorAll(".rental-card")) {
        const form = card.querySelector("form");
        if (!form) continue;
        const expand = card.querySelector("[data-expand]");
        expand?.addEventListener("click", () => {
            form.hidden = !form.hidden;
            if (form.dataset.extension && !form.hidden) {
                recordMeasurement(measurementFor("extension"), "extension_opened");
            }
        });
        if (form.dataset.extension) {
            form.elements.requested_date.addEventListener("change", () => {
                recordMeasurement(measurementFor("extension"), "extension_date_set");
            });
        }
        if (form.dataset.order) {
            form.addEventListener("submit", event => { form.dataset.action = event.submitter?.value; });
        }
        bindForm(form, async (data) => {
            if (form.dataset.extension) {
                const measurement = measurementFor("extension");
                recordMeasurement(measurement, "extension_submitted");
                const extension = await create("rentals", `/rentals/${form.dataset.extension}/extensions`, data);
                await rentalsPage(view, null, query);
                if (view.isConnected && extension.status === "pending") {
                    const matched = extension.requested_date === form.dataset.nextDay;
                    recordMeasurement(measurement, "extension_confirmed", matched ? "completed" : undefined);
                }
                return;
            }
            else if (form.dataset.review) {
                await create("rentals", `/rentals/${form.dataset.review}/review`, {...data, user_id: userId});
            } else if (form.dataset.action === "pay") await pay(form.dataset.order);
            else if (form.dataset.action === "cancel") await update("bookings", `/bookings/${form.dataset.order}/cancel`);
            await rentalsPage(view, null, query);
        });
    }
}

function dashboard(view, heading, tabs, current) {
    view.innerHTML = `${title(heading)}
        <div class="dashboard">
            <nav class="panel side-menu" aria-label="Разделы панели">
                ${tabs.map(([key, label]) => `<button type="button" data-tab="${key}" aria-pressed="${key === current}">${label}</button>`).join("")}
            </nav>
            <section class="panel" id="list-panel"></section>
            <section class="panel tinted" id="editor-panel"></section>
        </div>`;
    return [view.querySelector("#list-panel"), view.querySelector("#editor-panel")];
}

function recordsPanel(panel, heading, records, show, {search = "", add} = {}) {
    panel.innerHTML = `<div class="section-head"><h2>${heading}</h2>
            ${add ? '<button class="button" type="button" id="add-record">Добавить игру</button>' : ""}</div>
        ${search ? `<label>Поиск бронирования <input type="search" placeholder="${search}"></label>` : ""}
        <div class="record-list"></div>`;
    let selected = records[0]?.id;
    function render(query = "") {
        const visible = records.filter(record => `${record.id} ${record.name} ${record.subtitle}`.toLocaleLowerCase("ru").includes(query));
        if (!visible.some(record => record.id === selected)) selected = visible[0]?.id;
        const list = panel.querySelector(".record-list");
        if (!list) return;
        list.innerHTML = visible.map(record => `<button type="button" data-id="${record.id}" aria-current="${record.id === selected}">
            <strong>№ ${record.id}</strong><span>${e(record.name)}<small class="muted">${e(record.subtitle)}</small></span>
            </button>`).join("") || empty("Записи не найдены.");
        list.onclick = event => {
            const entry = event.target.closest("[data-id]");
            if (!entry) return;
            selected = Number(entry.dataset.id);
            render(query);
        };
        show(visible.find(record => record.id === selected));
    }
    panel.querySelector("input")?.addEventListener("input", event => render(event.target.value.trim().toLocaleLowerCase("ru")));
    panel.querySelector("#add-record")?.addEventListener("click", () => show(null, true));
    render();
}

export async function staffPage(view, _id, query, active = "bookings") {
    const [orders, users, rentals, payments] = await Promise.all([
        api("bookings", "/bookings/"), api("users", "/users/"), api("rentals", "/rentals/"), api("payments", "/payments/"),
    ]);
    const people = byId(users);
    const byRental = indexBy(rentals, "booking_id");
    const byPayment = indexBy(payments, "booking_id");
    const resolve = gameResolver();
    const rows = await Promise.all(orders.map(async order => {
        const {game} = await resolve(order.game_copy_id);
        const rental = byRental.get(order.id);
        const payment = byPayment.get(order.id);
        const client = people.get(order.user_id)?.name ?? `Пользователь №${order.user_id}`;
        return {id: order.id, name: game.name, subtitle: `${client} · ${statusText(bookingStatus(order, rental, payment))}`,
            order, rental, payment, client};
    }));
    const tabs = [["bookings", "Бронирования"], ["issue", "Выдача игры"], ["return", "Возврат игры"], ["payments", "Платежи"]];
    const headings = {bookings: "Заказы клиентов", issue: "Заказы на выдачу", return: "Активные аренды", payments: "Оплата заказов"};
    const filters = {
        bookings: () => true,
        issue: row => row.order.status === "confirmed" && !row.rental,
        return: row => row.rental?.status === "issued",
        payments: row => !!row.payment,
    };
    function render(tab) {
        const [list, editor] = dashboard(view, "Журнал бронирований", tabs, tab);
        let revision = 0;
        for (const button of view.querySelectorAll("[data-tab]")) {
            button.addEventListener("click", () => render(button.dataset.tab));
        }
        recordsPanel(list, headings[tab], rows.filter(filters[tab]), async row => {
            const version = ++revision;
            if (!row) {
                editor.innerHTML = `<h2>Карточка заказа</h2>${empty("Выберите заказ из списка.")}`;
                return;
            }
            editor.innerHTML = '<p class="muted">Загрузка заказа…</p>';
            try {
                const [extensions, refunds] = await Promise.all([
                    row.rental ? api("rentals", `/rentals/${row.rental.id}/extensions`) : [],
                    row.payment && tab === "payments" ? api("payments", `/payments/${row.payment.id}/refunds`) : [],
                ]);
                if (version !== revision) return;
                staffEditor(editor, row, tab, extensions, refunds, () => staffPage(view, null, query, tab));
            } catch (error) {
                if (version === revision) editor.innerHTML = `<p class="notice bad">${e(error.message)}</p>`;
            }
        }, {search: "Номер заказа или клиент"});
    }
    render(active);
}

function staffEditor(editor, row, tab, extensions, refunds, refresh) {
    const {order, rental, payment} = row;
    const pending = extensions.find(request => request.status === "pending");
    let controls = "";
    if (tab === "payments") {
        controls = `<p>${money(payment.amount)} · ${e(payment.payment_method)}</p>
            ${refunds.length ? `<ul class="refund-list">${refunds.map(item => `<li>${money(item.amount)} · ${e(item.reason)}</li>`).join("")}</ul>` : ""}
            ${payment.status === "refunded" ? "" : `<form class="stack" data-staff-action="refund">
                <label>Сумма возврата, ₽ <input type="number" name="amount" min=".01" step=".01" required></label>
                <label>Причина <input name="reason" maxlength="500" required></label>
                ${feedback}<button class="button full" type="submit">Зарегистрировать возврат</button></form>`}`;
    } else if (rental?.status === "issued") {
        controls = `<p>Выдана ${displayDate(rental.issue_date)} · Срок ${displayDate(rental.due_date)}</p>
            ${pending ? `<form class="stack" data-staff-action="extension">
                <p>Продление до ${displayDate(pending.requested_date)}</p>
                ${feedback}<div class="actions"><button class="button" type="submit" value="approve">Одобрить</button>
                <button class="button secondary" type="submit" value="reject">Отклонить</button></div></form>` : ""}
            <form class="stack" data-staff-action="return">
                <label>Состояние при возврате <input name="condition" maxlength="50" required></label>
                ${feedback}<button class="button full" type="submit">Принять возврат</button>
            </form>`;
    } else if (!rental && order.status === "confirmed") {
        controls = `<form class="stack" data-staff-action="issue">
            <label class="check"><input type="checkbox" required> Комплектность проверена</label>
            ${feedback}<button class="button full" type="submit">Выдать игру</button>
        </form>`;
    } else if (rental?.status === "returned") {
        controls = `<p>Возвращена ${displayDate(rental.return_date)} · ${e(rental.return_condition)}</p>`;
    }
    editor.innerHTML = `<div class="flow"><h2>Карточка заказа</h2><h3>№ ${order.id} · ${e(row.name)}</h3>
        <p class="muted">Клиент: ${e(row.client)}</p>
        <p>${displayDate(order.start_date)} — ${displayDate(order.end_date)}</p>
        ${badge(tab === "payments" ? payment.status : bookingStatus(order, rental, payment))}
        ${controls}</div>`;
    for (const form of editor.querySelectorAll("form")) {
        form.addEventListener("submit", event => { form.dataset.decision = event.submitter?.value; });
        bindForm(form, async (data) => {
            const action = form.dataset.staffAction;
            if (action === "refund") await create("payments", `/payments/${payment.id}/refunds`, data);
            if (action === "extension") {
                await update("rentals", `/rentals/${rental.id}/extensions/${pending.id}`, {
                    approved: form.dataset.decision === "approve",
                });
            }
            if (action === "return") await update("rentals", `/rentals/${rental.id}/return`, data);
            if (action === "issue") await create("rentals", `/rentals/from-booking/${order.id}`);
            await refresh();
        });
    }
}

function gameFields(game = {}, tariffOnly = false) {
    const price = `<label>Цена за сутки, ₽ <input type="number" name="rental_price" min=".01" max="99999999.99" step=".01" value="${e(game.rental_price)}" required></label>`;
    if (tariffOnly) return price;
    const details = `<label>Категория <input name="genre" maxlength="100" value="${e(game.genre)}" required></label>
        <label>Описание <textarea name="description" rows="3" required>${e(game.description)}</textarea></label>
        <div class="two-fields">
            <label>Игроков от <input type="number" name="min_players" min="1" value="${e(game.min_players)}" required></label>
            <label>Игроков до <input type="number" name="max_players" min="1" value="${e(game.max_players)}" required></label>
        </div>
        <label>Возраст от <input type="number" name="min_age" min="0" value="${e(game.min_age)}" required></label>
        <label>Ссылка на изображение <input name="image_url" maxlength="500" value="${e(game.image_url)}"></label>`;
    return `<label>Название <input name="name" maxlength="255" value="${e(game.name)}" required></label>
        ${price}${game.id ? `<details><summary>Описание и характеристики</summary><div class="stack">${details}</div></details>` : details}`;
}

export async function adminPage(view, _id, query, active = "catalog", saved = "") {
    const [games, archivedGames, users] = await Promise.all([
        api("catalog", "/games/"),
        api("catalog", "/games/", {query: {archived: true}}),
        api("users", "/users/"),
    ]);
    const tabs = [["users", "Пользователи"], ["catalog", "Каталог игр"], ["archive", "Архив"], ["prices", "Тарифы"]];
    const refresh = (tab, message) => adminPage(view, null, query, tab, message);
    function render(tab) {
        const [list, editor] = dashboard(view, "Панель администратора", tabs, tab);
        if (saved) view.insertAdjacentHTML("beforeend", `<p class="notice good" role="status">${e(saved)}</p>`);
        for (const button of view.querySelectorAll("[data-tab]")) {
            button.addEventListener("click", () => { saved = ""; render(button.dataset.tab); });
        }
        let revision = 0;
        if (tab === "users") {
            const profiles = byId(users);
            const rows = users.map(user => ({id: user.id, name: user.name, subtitle: `${user.email} · ${statusText(user.status)}`}));
            recordsPanel(list, "Пользователи", rows, row => {
                if (!row) { editor.innerHTML = empty("Пользователей пока нет."); return; }
                const user = profiles.get(row.id);
                editor.innerHTML = `<h2>Доступ пользователя</h2><form class="stack">
                    <h3>${e(user.name)}</h3>
                    <label>Роль <select name="role" aria-label="Роль">${options(["customer", "staff", "admin"], user.role)}</select></label>
                    <label>Статус <select name="status" aria-label="Статус">${options(["active", "blocked"], user.status)}</select></label>
                    ${feedback}<button class="button full" type="submit">Сохранить</button></form>`;
                bindForm(editor.querySelector("form"), async data => {
                    await update("users", `/users/${user.id}/access`, data);
                    await refresh(tab, "Доступ пользователя сохранён.");
                });
            });
            return;
        }
        const archived = tab === "archive";
        const visibleGames = archived ? archivedGames : games;
        const catalog = byId(visibleGames);
        const prices = tab === "prices";
        const rows = visibleGames.map(game => ({id: game.id, name: game.name, subtitle: money(game.rental_price) + "/сутки"}));
        if (archived) {
            recordsPanel(list, "Архивные игры", rows, row => {
                if (!row) {
                    editor.innerHTML = empty("Архивных игр пока нет.");
                    return;
                }
                editor.innerHTML = `<h2>${e(row.name)}</h2><form class="stack">
                    ${badge("archived")}${feedback}
                    <button class="button full" type="submit">Восстановить</button></form>`;
                bindForm(editor.querySelector("form"), async () => {
                    await update("catalog", `/games/${row.id}/restore`);
                    await refresh(tab, "Игра возвращена в каталог.");
                });
            });
            return;
        }
        recordsPanel(list, prices ? "Стоимость аренды" : "Управление каталогом игр", rows, async (row, adding = false) => {
            const version = ++revision;
            if (!row && !adding) { editor.innerHTML = empty("Выберите игру или добавьте новую."); return; }
            const game = catalog.get(row?.id);
            const path = game ? `/games/${game.id}` : "/games/";
            editor.innerHTML = `<h2>${adding ? "Добавление игры" : prices ? "Изменение тарифа" : "Редактирование игры"}</h2>
                <form id="game-form" class="stack">
                    ${prices ? `<h3>${e(game.name)}</h3>` : ""}${gameFields(game, prices)}
                    ${adding ? copyCountField(1, "copy_count") : ""}
                    ${feedback}
                    <button class="button full" type="submit">Сохранить</button>
                    ${game && !prices ? '<button class="button secondary full" type="submit" value="archive" formnovalidate>В архив</button>' : ""}
                </form>
                ${game && !prices ? '<div id="copies" class="flow"></div>' : ""}`;
            const form = editor.querySelector("#game-form");
            form.addEventListener("submit", event => { form.dataset.action = event.submitter?.value; });
            bindForm(form, async (data) => {
                if (form.dataset.action === "archive") await api("catalog", path, {method: "DELETE"});
                else if (prices) await update("catalog", path, {...game, rental_price: data.rental_price}, "PUT");
                else if (game) await update("catalog", path, {...data, image_url: data.image_url || null, status: game.status}, "PUT");
                else await create("catalog", path, {...data, image_url: data.image_url || null});
                if (form.dataset.action === "archive") await refresh("archive", "Игра перемещена в архив.");
                else await refresh(tab, "Изменения сохранены.");
            });
            if (game && !prices) {
                const panel = editor.querySelector("#copies");
                try {
                    const copies = await api("catalog", `${path}/copies`);
                    if (version === revision) copyCountEditor(panel, path, copies);
                } catch (error) {
                    if (version === revision) panel.innerHTML = `<p class="notice bad">${e(error.message)}</p>`;
                }
            }
        }, {add: !prices});
    }
    render(active);
}

function copyCountField(count, name = "count") {
    return `<label>Количество экземпляров <input type="number" name="${name}" min="0" step="1" value="${count}" required></label>`;
}

function copyCountEditor(panel, path, copies, message = "") {
    const active = copies.filter(copy => copy.status !== "retired");
    panel.innerHTML = `<h3>Экземпляры</h3>
        <form class="stack">
            ${copyCountField(active.length)}
            <p class="muted">${active.length ? active.map(copy => e(copy.inventory_number)).join(" · ") : "Экземпляров пока нет."}</p>
            ${feedback}<button type="submit" class="button secondary full">Сохранить количество</button>
        </form>`;
    const form = panel.querySelector("form");
    if (message) notice(form.querySelector(".notice"), message, "good");
    bindForm(form, async ({count}) => {
        const updated = await update("catalog", `${path}/copy-count`, {count: Number(count)}, "PUT");
        copyCountEditor(panel, path, updated, "Количество сохранено.");
    });
}
