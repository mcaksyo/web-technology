import {catalogPage, detailPage, checkoutPage} from "./catalog.js";
import {adminPage, profilePage, rentalsPage, staffPage} from "./operations.js";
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
    const navigation = ["game", "booking"].includes(page) ? "catalog" : page;
    for (const link of document.querySelectorAll(".topbar nav a, .account a")) {
        if (link.hash === "#" + navigation) link.setAttribute("aria-current", "page");
        else link.removeAttribute("aria-current");
    }
    document.querySelector("#role").textContent = {
        staff: "Сотрудник проката", admin: "Администратор",
    }[page] ?? "Клиент";

    const view = document.createElement("div");
    try {
        await pages[page](view, Number(id), query);
    } catch (error) {
        view.innerHTML = '<h1>Не удалось открыть страницу</h1><p class="notice" role="alert"></p>';
        notice(view.querySelector(".notice"), error.message, "bad");
    }
    if (current === generation) app.replaceChildren(view);
}

window.addEventListener("hashchange", show);
show();
