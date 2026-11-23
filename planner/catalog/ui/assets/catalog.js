const api = "/api/games/";
const editor = document.querySelector("#editor");
const form = document.querySelector("#game-form");
const save = document.querySelector("#save");
const cancel = document.querySelector("#cancel");
const details = document.querySelector("#details");
const fields = document.querySelector("#fields");
const list = document.querySelector("#games");
const listMessage = document.querySelector("#list-message");
const notice = document.querySelector("#notice");
const formError = document.querySelector("#form-error");

const labels = {
    id: "ID",
    name: "Название",
    description: "Описание",
    genre: "Жанр",
    min_players: "Минимум игроков",
    max_players: "Максимум игроков",
    min_age: "Минимальный возраст",
    rental_price: "Аренда за сутки, ₽",
    image_url: "Ссылка на изображение",
    status: "Статус",
};

let games = [];
let selected = null;
let editing = null;

function message(element, value) {
    element.textContent = value;
    element.hidden = !value;
}

function selectGame(game) {
    selected = game;
    document.querySelector("#game-title").textContent = game.name;
    fields.replaceChildren();
    for (const [key, label] of Object.entries(labels)) {
        const term = document.createElement("dt");
        const value = document.createElement("dd");
        term.textContent = label;
        value.textContent = game[key] === "" ? "—" : game[key];
        value.dataset.field = key;
        fields.append(term, value);
    }
    details.hidden = false;
    for (const button of list.querySelectorAll("button")) {
        button.setAttribute("aria-pressed", String(button.dataset.gameId === game.id));
    }
}

function renderList() {
    list.replaceChildren();
    message(listMessage, games.length ? "" : "В каталоге пока нет игр.");
    for (const game of games) {
        const item = document.createElement("li");
        const button = document.createElement("button");
        button.type = "button";
        button.dataset.gameId = game.id;
        button.setAttribute("aria-pressed", String(selected?.id === game.id));
        button.textContent = game.name;
        button.addEventListener("click", () => selectGame(game));
        item.append(button);
        list.append(item);
    }
}

function openEditor(game) {
    editing = game;
    form.reset();
    for (const control of form.querySelectorAll("[name]")) {
        control.value = game?.[control.name] ?? "";
    }
    document.querySelector("#editor-title").textContent = game ? "Редактирование игры" : "Добавление игры";
    message(formError, "");
    editor.showModal();
}

document.querySelector("#add").addEventListener("click", () => openEditor(null));
document.querySelector("#edit").addEventListener("click", () => openEditor(selected));
cancel.addEventListener("click", () => editor.close());
editor.addEventListener("cancel", (event) => {
    if (save.disabled) event.preventDefault();
});

form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const body = Object.fromEntries(new FormData(form));
    message(formError, "");
    save.disabled = cancel.disabled = true;
    try {
        const response = await fetch(editing ? api + editing.id : api, {
            method: editing ? "PUT" : "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify(body),
        });
        if (response.status === 422) {
            const {detail} = await response.json();
            const field = labels[detail[0]?.loc.at(-1)];
            message(formError, field
                ? `Проверьте поле «${field}».`
                : "Проверьте, что минимум игроков не превышает максимум.");
            return;
        }
        if (!response.ok) throw new Error();
        const game = await response.json();
        games = editing
            ? games.map((existing) => existing.id === game.id ? game : existing)
            : [game, ...games];
        renderList();
        selectGame(game);
        message(notice, editing ? "Изменения сохранены." : "Игра добавлена в каталог.");
        editor.close();
    } catch {
        message(formError, "Сохранение не подтверждено. Проверьте список игр перед повторной попыткой.");
    } finally {
        save.disabled = cancel.disabled = false;
    }
});

async function loadCatalog() {
    const add = document.querySelector("#add");
    add.disabled = true;
    try {
        const response = await fetch(api);
        if (!response.ok) throw new Error();
        games = await response.json();
        renderList();
        if (games.length) selectGame(games[0]);
        add.disabled = false;
    } catch {
        message(listMessage, "Не удалось загрузить каталог. Обновите страницу.");
    }
}

loadCatalog();
