const sections = {
    catalog: {
        title: "Каталог", path: "/games/", record: "Игра",
        fields: {
            id: "ID игры", name: "Название", genre: "Жанр", description: "Описание",
            min_players: "Минимум игроков", max_players: "Максимум игроков", min_age: "Возраст от",
            rental_price: "Цена за сутки, ₽", image_url: "Ссылка на изображение", status: "Статус",
        },
        child: {
            record: "Экземпляр", path: (id) => `/games/${id}/copies`,
            fields: {id: "ID экземпляра", game_id: "ID игры", inventory_number: "Инвентарный номер",
                condition: "Состояние", status: "Статус", created_at: "Добавлен"},
        },
    },
    users: {
        title: "Пользователи", path: "/overview/users", record: "Пользователь",
        fields: {id: "ID пользователя", name: "Имя", email: "Электронная почта", phone: "Телефон",
            role: "Роль", status: "Статус", created_at: "Дата регистрации"},
    },
    bookings: {
        title: "Бронирования", path: "/overview/bookings", record: "Бронирование",
        fields: {id: "ID бронирования", user_id: "ID пользователя", game_copy_id: "ID экземпляра",
            start_date: "Начало", end_date: "Окончание", status: "Статус",
            total_price: "Стоимость, ₽", created_at: "Дата создания"},
    },
    rentals: {
        title: "Аренда", path: "/overview/rentals", record: "Аренда",
        fields: {id: "ID аренды", booking_id: "ID бронирования", user_id: "ID пользователя",
            game_copy_id: "ID экземпляра", issue_date: "Дата выдачи", due_date: "Срок возврата",
            return_date: "Дата возврата", return_condition: "Состояние при возврате", status: "Статус"},
        child: {
            record: "Продление", path: (id) => `/overview/rentals/${id}/extensions`,
            fields: {id: "ID запроса", rental_id: "ID аренды", requested_date: "Запрошенная дата",
                status: "Статус", created_at: "Дата запроса", reviewed_at: "Дата рассмотрения"},
        },
    },
    payments: {
        title: "Платежи", path: "/overview/payments", record: "Платёж",
        fields: {id: "ID платежа", booking_id: "ID бронирования", user_id: "ID пользователя",
            amount: "Сумма", currency: "Валюта", payment_method: "Способ оплаты",
            transaction_id: "ID транзакции", status: "Статус", created_at: "Дата записи", paid_at: "Дата оплаты"},
        child: {
            record: "Возврат средств", path: (id) => `/overview/payments/${id}/refunds`,
            fields: {id: "ID возврата", payment_id: "ID платежа", amount: "Сумма, ₽", reason: "Причина",
                transaction_id: "ID транзакции", status: "Статус", created_at: "Дата записи",
                completed_at: "Дата завершения"},
        },
    },
};

const status = document.querySelector("#status");
const records = document.querySelector("#records");
let load;

function element(tag, text) {
    const node = document.createElement(tag);
    node.textContent = text;
    return node;
}

async function read(path, signal) {
    const response = await fetch(path, {signal});
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.json();
}

function card(record, section, level) {
    const node = document.createElement("section");
    node.append(element(level, `${section.record} №${record.id}`));
    const details = document.createElement("dl");
    for (const [field, label] of Object.entries(section.fields)) {
        const pair = document.createElement("div");
        pair.append(element("dt", label), element("dd", record[field] ?? "—"));
        details.append(pair);
    }
    node.append(details);
    return node;
}

async function show() {
    load?.abort();
    load = new AbortController();
    const {signal} = load;
    const requested = location.hash.slice(1);
    const key = Object.hasOwn(sections, requested) ? requested : "catalog";
    const section = sections[key];
    document.querySelector("#section-title").textContent = section.title;
    document.querySelector("#swagger").href = key === "catalog" ? "/docs" : `/overview/docs/${key}`;
    for (const a of document.querySelectorAll("nav a")) {
        if (a.hash === "#" + key) a.setAttribute("aria-current", "page");
        else a.removeAttribute("aria-current");
    }
    records.replaceChildren();
    status.textContent = "Загрузка…";
    try {
        const result = await read(section.path, signal);
        const cards = await Promise.all(result.map(async (record) => {
            const node = card(record, section, "h3");
            if (section.child) {
                const related = await read(section.child.path(record.id), signal);
                node.append(...related.map((item) => card(item, section.child, "h4")));
            }
            return node;
        }));
        if (signal.aborted) return;
        records.replaceChildren(...cards);
        status.textContent = cards.length ? "" : "Записей пока нет.";
    } catch (error) {
        if (!signal.aborted) status.textContent = `Не удалось загрузить записи (${error.message}).`;
    }
}

window.addEventListener("hashchange", show);
show();
