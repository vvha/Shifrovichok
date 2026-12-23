import { StrictMode, useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { api, ApiError, Config, Me } from "./api";
import { EnterFromBot, Login } from "./auth";
import { Account, Devices, Payments, Referral, Subscription, TelegramButton } from "./dashboard";
import { ErrorText, useLoad } from "./ui";
import "./styles.css";

const TABS = { sub: "Подписка", devices: "Устройства", payments: "Платежи", referral: "Рефералка", account: "Аккаунт" } as const;
type Tab = keyof typeof TABS;

const ERRORS: Record<string, string> = {
  telegram: "Не удалось войти через Telegram. Попробуйте ещё раз.",
  telegram_off: "Вход через Telegram пока не настроен.",
  conflict: "Эти аккаунты нельзя объединить автоматически. Мы сообщили администратору.",
};

function App() {
  const config = useLoad<Config>("/config");
  const [me, setMe] = useState<Me | null | undefined>(undefined);
  const [error, setError] = useState(() => ERRORS[new URLSearchParams(location.search).get("error") ?? ""] ?? "");
  const [path, setPath] = useState(location.pathname);
  const [tab, setTab] = useState<Tab>("sub");

  const reload = useCallback(() => {
    api<Me>("/me").then(setMe).catch((e: ApiError) => {
      if (e.status === 401) setMe(null);
      else setError(e.message);
    });
  }, []);
  useEffect(reload, [reload]);
  useEffect(() => { if (location.search) history.replaceState(null, "", location.pathname); }, []);

  const entered = () => { history.replaceState(null, "", "/"); setPath("/"); setTab("sub"); reload(); };

  let content = null;
  if (config.data) {
    if (path === "/enter") content = <EnterFromBot onDone={entered} />;
    else if (me === null) content = <Login config={config.data} onDone={entered} />;
    else if (me) content = (
      <>
        {!me.tgId && tab !== "account" && tab !== "referral" && <TelegramButton config={config.data} />}
        <nav className="flex flex-wrap gap-1">
          {(Object.keys(TABS) as Tab[]).map((key) => (
            <button key={key} onClick={() => setTab(key)} aria-current={tab === key}
                    className={`cursor-pointer whitespace-nowrap rounded-lg px-3 py-1.5 text-sm ${tab === key ? "bg-emerald-600 text-white" : "muted"}`}>
              {TABS[key]}
            </button>
          ))}
        </nav>
        {tab === "sub" && <Subscription me={me} config={config.data} reload={reload} />}
        {tab === "devices" && <Devices />}
        {tab === "payments" && <Payments />}
        {tab === "referral" && <Referral config={config.data} />}
        {tab === "account" && <Account me={me} config={config.data} reload={reload} onLogout={() => setMe(null)} />}
      </>
    );
  }

  return (
    <main className="mx-auto max-w-md space-y-4 p-4">
      <h1 className="text-2xl font-bold">Шифровичок</h1>
      <ErrorText error={error || config.error} />
      {content}
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
