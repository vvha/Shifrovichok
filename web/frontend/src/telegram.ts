import type { WebApp } from "@twa-dev/types";
import { api } from "./api";

// Telegram передаёт подписанные данные в #фрагменте. Одного фрагмента мало: ссылку с чужими данными мог бы
// прислать кто угодно, и человек вошёл бы в чужой аккаунт. Поэтому проверяем, что вокруг правда Telegram.
const initData = new URLSearchParams(location.hash.slice(1)).get("tgWebAppData") ?? "";
const host = window as unknown as {
  TelegramWebviewProxy?: unknown; external?: object; Telegram?: { WebApp?: WebApp };
};
const insideTelegram = host.TelegramWebviewProxy !== undefined
  || (!!host.external && "notify" in host.external)
  || window.parent !== window; // фрейм CSP разрешает только web.telegram.org

export const inTelegram = initData !== "" && insideTelegram;

/** Официальный скрипт Telegram. Лежит в нашей сборке и грузится только внутри Telegram. */
const sdk: Promise<WebApp | null> = inTelegram
  ? import("@twa-dev/sdk").then(() => host.Telegram?.WebApp ?? null).catch(() => null)
  : Promise.resolve(null);

let login: Promise<unknown> | null = null;
/** Вход по данным Telegram, один на открытие. again - сессия кончилась, войти заново. */
export function signIn(again = false) {
  if (!login || again) {
    login = api("/auth/webapp", "POST", { init_data: initData });
    login.catch(() => { login = null; });
  }
  return login;
}

export function setupTelegram() {
  sdk.then((app) => {
    if (!app) return;
    // Кабинет тёмный при любой теме Telegram: красим его шапку в цвет страницы, а низ - в цвет меню
    try {
      app.setHeaderColor("#061a2e");
      app.setBackgroundColor("#061a2e");
      app.setBottomBarColor("#0c2640");
    } catch { /* старый клиент */ }
    app.ready();
    app.expand();
  });
}

/** Показывает стрелку «Назад» Telegram. Возвращает функцию, которая её убирает. */
export function backButton(onBack: () => void) {
  let active = true;
  sdk.then((app) => { if (active) app?.BackButton.onClick(onBack).show(); });
  return () => {
    active = false;
    sdk.then((app) => app?.BackButton.offClick(onBack).hide());
  };
}

/** Внешняя страница: из Telegram открываем в браузере, кабинет остаётся открытым. false - ушли со страницы. */
export async function openPage(url: string): Promise<boolean> {
  const app = await sdk;
  if (!app) { location.assign(url); return false; }
  app.openLink(url);
  return true;
}

/** Для обычных ссылок target="_blank": в браузере откроется новая вкладка, внутри Telegram - средствами Telegram. */
export function openOutside(event: { preventDefault: () => void; currentTarget: HTMLAnchorElement }) {
  if (!inTelegram) return;
  event.preventDefault();
  const url = event.currentTarget.href;
  sdk.then((app) => {
    if (!app) location.assign(url);
    else if (url.startsWith("https://t.me/")) app.openTelegramLink(url);
    else app.openLink(url);
  });
}
