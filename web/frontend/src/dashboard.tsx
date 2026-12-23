import { useState } from "react";
import { api, Config, Device, Me, Payment, Referrals, Tariff } from "./api";
import { CopyField, ErrorText, useAction, useLoad } from "./ui";

const date = (value: string) => new Date(value).toLocaleDateString("ru-RU", { day: "2-digit", month: "2-digit", year: "numeric" });

export function TelegramButton({ config }: { config: Config }) {
  return config.telegram
    ? <a className="btn-telegram" href="/api/auth/telegram/start?link=1">Прикрепить Telegram</a>
    : <p className="muted">Привязка Telegram пока не настроена.</p>;
}

export function Subscription({ me, config, reload }: { me: Me; config: Config; reload: () => void }) {
  const tariffs = useLoad<Tariff[]>("/tariffs");
  const { busy, error, run } = useAction();
  const sub = me.subscription;
  const pay = (type: string, plan?: string) => run(async () => {
    const { url } = await api<{ url: string }>("/pay", "POST", { type, plan });
    location.assign(url);
  });

  return (
    <>
      <section className="card space-y-3">
        {sub ? (
          <>
            <h2 className="text-lg font-semibold">
              {!sub.isActive ? "Подписка заблокирована" : new Date(sub.expireAt) > new Date() ? "Подписка активна" : "Подписка закончилась"}
            </h2>
            <p className="muted">Действует до {date(sub.expireAt)}</p>
            <CopyField value={sub.url} label="Ссылка на подписку" />
          </>
        ) : (
          <h2 className="text-lg font-semibold">У вас пока нет подписки</h2>
        )}
        {me.trial === "available" && (
          <button className="btn" disabled={busy} onClick={() => run(async () => { await api("/trial", "POST"); reload(); })}>
            Активировать пробный период (3 дня)
          </button>
        )}
        {me.trial === "need_telegram" && (
          <>
            <p>Пробный период на 3 дня доступен после привязки Telegram.</p>
            <button className="btn" disabled>Активировать пробный период</button>
          </>
        )}
      </section>

      <section className="card space-y-3">
        <h2 className="text-lg font-semibold">{sub ? "Продлить" : "Купить подписку"}</h2>
        <p className="muted">До {config.devicesLimit} устройств. Оплата через СБП.</p>
        {tariffs.data?.map((t) => (
          <button key={t.plan} className="btn-secondary" disabled={busy} onClick={() => pay("subscription", t.plan)}>
            {t.name} — {t.price} ₽
          </button>
        ))}
        {sub && <button className="btn-secondary" disabled={busy} onClick={() => pay("reset-traffic")}>Сбросить лимит трафика</button>}
        <ErrorText error={error || tariffs.error} />
      </section>
    </>
  );
}

export function Devices() {
  const { data, setData, error, reload } = useLoad<{ devices: Device[] }>("/devices");
  const action = useAction();
  return (
    <section className="card space-y-3">
      <h2 className="text-lg font-semibold">Устройства</h2>
      {data?.devices.length === 0 && <p className="muted">Подключённых устройств нет.</p>}
      {data?.devices.map((d) => (
        <div key={d.hwid} className="flex items-center justify-between gap-3">
          <div>
            <p>{d.deviceModel || "Устройство"}</p>
            <p className="muted">{[d.platform, d.osVersion].filter(Boolean).join(" ")}</p>
          </div>
          <button className="cursor-pointer text-sm text-red-600 dark:text-red-400" disabled={action.busy}
                  onClick={() => action.run(async () => setData(await api("/devices", "DELETE", { hwid: d.hwid })))}>
            Удалить
          </button>
        </div>
      ))}
      <button className="btn-secondary" onClick={reload}>Обновить список</button>
      <ErrorText error={error || action.error} />
    </section>
  );
}

const STATUS: Record<string, string> = { confirmed: "Оплачен", canceled: "Отменён", chargebacked: "Возврат" };
const CURRENCY: Record<string, string> = { rub: "₽", eur: "€", usd: "$" };

export function Payments() {
  const [page, setPage] = useState(0);
  const { data, error } = useLoad<{ items: Payment[]; page: number; pages: number }>(`/payments?page=${page}`);
  return (
    <section className="card space-y-3">
      <h2 className="text-lg font-semibold">Платежи</h2>
      {data?.items.length === 0 && <p className="muted">Платежей пока нет.</p>}
      {data?.items.map((p) => (
        <details key={p.id} className="border-b border-slate-200 pb-2 dark:border-slate-800">
          <summary className="flex cursor-pointer justify-between">
            <span>{date(p.date)} · {STATUS[p.status] ?? p.status}</span>
            <span>{p.price} {CURRENCY[p.currency] ?? p.currency.toUpperCase()}</span>
          </summary>
          <p className="muted mt-1">
            {p.type === "reset-traffic" ? "Сброс трафика" : "Подписка"}
            {p.plan ? ` · ${p.plan.replace("MONTH_", "месяцев: ").replace("WEEKS_", "недель: ").replace("DAYS_", "дней: ")}` : ""}
            {` · ${p.system === "tribute" ? "Tribute" : "Platega"} · № ${p.id}`}
          </p>
        </details>
      ))}
      {data && data.pages > 1 && (
        <div className="flex items-center gap-3">
          <button className="btn-secondary" disabled={data.page === 0} onClick={() => setPage(data.page - 1)}>Назад</button>
          <span className="muted whitespace-nowrap">{data.page + 1} из {data.pages}</span>
          <button className="btn-secondary" disabled={data.page + 1 >= data.pages} onClick={() => setPage(data.page + 1)}>Далее</button>
        </div>
      )}
      <ErrorText error={error} />
    </section>
  );
}

export function Referral({ config }: { config: Config }) {
  const { data, error } = useLoad<Referrals>("/referrals");
  return (
    <section className="card space-y-3">
      <h2 className="text-lg font-semibold">Рефералка</h2>
      {data && (
        <>
          <dl className="grid grid-cols-2 gap-y-1">
            <dt>Активных рефералов</dt><dd className="text-right font-semibold">{data.active}</dd>
            <dt>Приглашено</dt><dd className="text-right">{data.invited}</dd>
            <dt>Оплатили подписку</dt><dd className="text-right">{data.paid}</dd>
            <dt>Получено дней</dt><dd className="text-right">{data.earned_days}</dd>
            <dt>Ожидают начисления</dt><dd className="text-right">{data.pending_days}</dd>
          </dl>
          {data.link && <CopyField value={data.link} label="Реферальная ссылка" />}
          {data.needTelegram && (
            <>
              <p className="muted">Реферальная ссылка появится после привязки Telegram.</p>
              <TelegramButton config={config} />
            </>
          )}
          <p className="muted">Реферал засчитывается, когда он оплатил подписку. За каждый оплаченный им месяц вы получаете 1 неделю.</p>
        </>
      )}
      <ErrorText error={error} />
    </section>
  );
}

function PasswordSettings({ me, reload }: { me: Me; reload: () => void }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [oldPassword, setOldPassword] = useState("");
  const [saved, setSaved] = useState(false);
  const { busy, error, run } = useAction();
  const needOld = me.hasPassword && !me.tgId;

  return (
    <form className="space-y-3" onSubmit={(event) => {
      event.preventDefault();
      setSaved(false);
      run(async () => {
        await api("/auth/password", "POST", { password, email: me.email ? null : email, old_password: needOld ? oldPassword : null });
        setPassword(""); setOldPassword(""); setSaved(true); reload();
      });
    }}>
      <h3 className="font-medium">{!me.email ? "Вход по email и паролю" : me.hasPassword ? "Сменить пароль" : "Задать пароль"}</h3>
      {!me.email && (
        <input className="input" type="email" required placeholder="Ваш email" aria-label="Email" autoComplete="username"
               value={email} onChange={(e) => setEmail(e.target.value)} />
      )}
      {needOld && (
        <input className="input" type="password" required placeholder="Текущий пароль" aria-label="Текущий пароль"
               autoComplete="current-password" value={oldPassword} onChange={(e) => setOldPassword(e.target.value)} />
      )}
      <input className="input" type="password" required minLength={8} maxLength={128} placeholder="Новый пароль (от 8 символов)"
             aria-label="Новый пароль" autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} />
      <button className="btn-secondary" disabled={busy}>Сохранить</button>
      {saved && <p className="muted" role="status">Сохранено</p>}
      <ErrorText error={error} />
    </form>
  );
}

export function Account({ me, config, reload, onLogout }: { me: Me; config: Config; reload: () => void; onLogout: () => void }) {
  const { busy, error, run } = useAction();
  return (
    <section className="card space-y-4">
      <h2 className="text-lg font-semibold">Аккаунт</h2>
      <p>Telegram: {me.tgId ? `прикреплён (ID ${me.tgId})` : "не прикреплён"}</p>
      {!me.tgId && <TelegramButton config={config} />}
      <p>Email: {me.email ?? "не привязан"}</p>
      <PasswordSettings me={me} reload={reload} />
      <button className="btn-secondary" disabled={busy} onClick={() => run(async () => { await api("/auth/logout", "POST"); onLogout(); })}>
        Выйти
      </button>
      <ErrorText error={error} />
    </section>
  );
}
