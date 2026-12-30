import { StrictMode, useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { api, ApiError, Config, Me, useTelegramSession } from "./api";
import { EnterFromBot, Login } from "./auth";
import { Mascot, Wordmark } from "./brand";
import { Account, Devices, Payments, Referral, Subscription, TelegramButton } from "./dashboard";
import { Icon } from "./icons";
import { backButton, inTelegram, setupTelegram, signIn } from "./telegram";
import { ErrorText, useLoad } from "./ui";
import "./styles.css";

const TABS = { sub: "Подписка", devices: "Устройства", payments: "Платежи", referral: "Рефералка", account: "Аккаунт" } as const;
type Tab = keyof typeof TABS;

const ERRORS: Record<string, string> = {
  telegram: "Не удалось войти через Telegram. Попробуйте ещё раз.",
  telegram_off: "Вход через Telegram пока не настроен.",
  conflict: "Эти аккаунты нельзя объединить автоматически. Мы сообщили администратору.",
  blocked: "Доступ к сервису ограничен. Если это ошибка, напишите в поддержку.",
};

if (inTelegram) {
  useTelegramSession();
  setupTelegram();
}

async function loadMe(): Promise<Me> {
  if (!inTelegram) return api<Me>("/me");
  await signIn();
  return api<Me>("/me").catch(async (e: ApiError) => {
    if (e.status !== 401) throw e;
    await signIn(true);
    return api<Me>("/me");
  });
}

function App() {
  const config = useLoad<Config>("/config");
  const [me, setMe] = useState<Me | null | undefined>(undefined);
  const [error, setError] = useState(() => ERRORS[new URLSearchParams(location.search).get("error") ?? ""] ?? "");
  const [path, setPath] = useState(location.pathname);
  const [tab, setTab] = useState<Tab>("sub");
  const [blocked, setBlocked] = useState("");
  const [loadError, setLoadError] = useState("");

  const reload = useCallback(() => {
    loadMe().then((data) => { setMe(data); setLoadError(""); }).catch((e: ApiError) => {
      if (e.status === 401) setMe(null);
      else if (e.status === 403) setBlocked(e.message);
      else setLoadError(e.message);
    });
  }, []);
  useEffect(reload, [reload]);
  useEffect(() => { if (location.search) history.replaceState(null, "", location.pathname); }, []);

  // Человек мог оплатить или что-то сделать в боте, пока кабинет был свёрнут
  useEffect(() => {
    if (!inTelegram) return;
    const refresh = () => { if (document.visibilityState === "visible") reload(); };
    document.addEventListener("visibilitychange", refresh);
    return () => document.removeEventListener("visibilitychange", refresh);
  }, [reload]);
  useEffect(() => {
    if (inTelegram && tab !== "sub") return backButton(() => { setTab("sub"); scrollTo(0, 0); });
  }, [tab]);

  const entered = () => { history.replaceState(null, "", "/"); setPath("/"); setTab("sub"); reload(); };

  const banner = <ErrorText error={error || loadError || config.error} />;

  if (config.data && me && !blocked && path !== "/enter") {
    return (
      <div className="lg:flex lg:items-start">
        <div className="px-4 pt-4 lg:sticky lg:top-0 lg:flex lg:h-dvh lg:w-30 lg:shrink-0 lg:flex-col lg:items-center lg:gap-6 lg:overflow-y-auto lg:bg-rail lg:px-2 lg:py-6">
          <Wordmark compact />
          <nav aria-label="Разделы кабинета"
               className="fixed inset-x-0 bottom-0 z-10 grid grid-cols-5 bg-rail px-1 pt-2 pb-[max(0.5rem,env(safe-area-inset-bottom),var(--tg-safe-area-inset-bottom,0px))] lg:static lg:flex lg:flex-col lg:gap-4 lg:p-0">
            {(Object.keys(TABS) as Tab[]).map((key) => (
              <button key={key} onClick={() => { setTab(key); scrollTo(0, 0); }} aria-current={tab === key ? "page" : undefined}
                      className="group flex min-h-12 min-w-0 cursor-pointer flex-col items-center gap-1 rounded-2xl text-[0.7rem] font-extrabold text-soft hover:text-text aria-[current]:text-sun lg:text-[0.82rem]">
                <span className="rounded-full px-3.5 py-1 text-text group-aria-[current]:bg-sun group-aria-[current]:text-ink lg:px-5 lg:py-1.5">
                  <Icon name={key} />
                </span>
                {TABS[key]}
              </button>
            ))}
          </nav>
        </div>
        <main className="mx-auto w-full max-w-xl min-w-0 space-y-6 px-4 pt-6 pb-32 lg:max-w-5xl lg:px-10 lg:py-12">
          {banner}
          {!me.tgId && tab !== "account" && tab !== "referral" && (
            <div className="panel flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <p>
                {me.trial === "need_telegram"
                  ? "Прикрепите Telegram: это откроет пробный период и поможет вернуть доступ."
                  : "Прикрепите Telegram, чтобы вернуть доступ, если забудете пароль."}
              </p>
              <div className="shrink-0 sm:w-64"><TelegramButton config={config.data} /></div>
            </div>
          )}
          {tab === "sub" && <Subscription me={me} config={config.data} reload={reload} />}
          {tab === "devices" && <Devices config={config.data} />}
          {tab === "payments" && <Payments />}
          {tab === "referral" && <Referral config={config.data} />}
          {tab === "account" && <Account me={me} config={config.data} reload={reload} onLogout={() => setMe(null)} />}
        </main>
      </div>
    );
  }

  let content = (
    <div className="grid justify-items-center gap-4">
      <Mascot className="h-auto w-32" />
      {!(error || loadError || config.error) && <p role="status">Загружаем кабинет…</p>}
    </div>
  );
  if (blocked) {
    content = (
      <div className="panel mx-auto w-full max-w-md space-y-4 text-center">
        <Mascot className="mx-auto h-auto w-32" />
        <p role="alert">{blocked}</p>
        {!inTelegram && (
          <button className="btn-secondary" onClick={() => api("/auth/logout", "POST").finally(() => location.assign("/"))}>
            Выйти
          </button>
        )}
      </div>
    );
  } else if (inTelegram && me === null) {
    content = (
      <div className="panel mx-auto w-full max-w-md space-y-4 text-center">
        <Mascot className="mx-auto h-auto w-32" />
        <h2 className="title">Не получилось войти</h2>
        <p>Закройте кабинет и откройте его из бота ещё раз. Если не поможет, нажмите в боте «Открыть в браузере».</p>
      </div>
    );
  } else if (config.data && !inTelegram) {
    if (path === "/enter") content = <EnterFromBot onDone={entered} />;
    else if (me === null) content = <Login config={config.data} onDone={entered} />;
  }

  return (
    <div className="mx-auto flex min-h-dvh max-w-6xl flex-col gap-6 p-4 pb-10 lg:p-8">
      <header><Wordmark className="justify-center lg:justify-start" /></header>
      <main className="flex flex-1 flex-col justify-center gap-4">
        {banner}
        {content}
      </main>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
