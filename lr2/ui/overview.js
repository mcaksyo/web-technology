import {catalogPage, detailPage, checkoutPage, resetCatalogFilters} from "./catalog.js";
import {adminPage, profilePage, rentalsPage, staffPage} from "./operations.js";
import {measurementFor, recordMeasurement, setupMeasurements} from "./usability.js";
import {notice} from "./view.js";

const app = document.querySelector("#app");
const pages = {
    catalog: catalogPage, game: detailPage, booking: checkoutPage,
    rentals: rentalsPage, profile: profilePage, staff: staffPage, admin: adminPage,
};
let generation = 0;

async function show() {
    const current = ++generation;
    const [route, id] = location.hash.slice(1).split("?")[0].split("/");
    const query = new URLSearchParams(location.hash.split("?")[1]);
    const page = Object.hasOwn(pages, route) ? route : "catalog";
    const measurement = page === "game" ? measurementFor("search", "booking")
        : page === "rentals" ? measurementFor("extension") : null;
    const navigation = ["game", "booking"].includes(page) ? "catalog" : page;
    for (const link of document.querySelectorAll(".topbar nav a, .account a")) {
        if (link.hash === "#" + navigation) link.setAttribute("aria-current", "page");
        else link.removeAttribute("aria-current");
    }
    document.querySelector("#role").textContent = {
        staff: "Сотрудник проката", admin: "Администратор",
    }[page] ?? "Клиент";

    const view = document.createElement("div");
    let data;
    let loaded = false;
    try {
        data = await pages[page](view, Number(id), query);
        loaded = true;
    } catch (error) {
        view.innerHTML = '<h1>Не удалось открыть страницу</h1><p class="notice" role="alert"></p>';
        notice(view.querySelector(".notice"), error.message, "bad");
    }
    if (current !== generation) return false;
    app.replaceChildren(view);
    if (loaded && measurement && page === "game") {
        const matched = measurement.scenario === "search"
            && data.min_players <= 4 && data.max_players >= 4 && Number(data.rental_price) <= 500;
        recordMeasurement(measurement, "game_opened", matched ? "completed" : undefined);
    }
    if (loaded && measurement && page === "rentals") {
        recordMeasurement(measurement, "rentals_opened");
    }
    return loaded;
}

setupMeasurements(async () => {
    resetCatalogFilters();
    if (location.hash !== "#catalog") history.pushState(null, "", "#catalog");
    if (!await show()) throw new Error("Каталог не загружен");
});
window.addEventListener("hashchange", show);
show();
