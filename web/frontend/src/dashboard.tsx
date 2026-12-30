import { QRCodeSVG } from "qrcode.react";
import { useEffect, useRef, useState } from "react";
import { api, Config, Device, Me, Payment, Referrals, Tariff } from "./api";
import { Mascot } from "./brand";
import { Icon } from "./icons";
import { inTelegram, openOutside, openPage } from "./telegram";
import { ConfirmDialog, copy, CopyField, ErrorText, useAction, useLoad } from "./ui";

const date = (value: string) => new Date(value).toLocaleDateString("ru-RU", { day: "2-digit", month: "2-digit", year: "numeric" });

/** plural(2, "день", "дня", "дней") -> "2 дня" */
const plural = (n: number, one: string, few: string, many: string) => {
  const d = n % 10, h = n % 100;
  return `${n} ${d === 1 && h !== 11 ? one : d >= 2 && d <= 4 && (h < 12 || h > 14) ? few : many}`;
};

const PERIODS: Record<string, [string, string, string]> = {
  MONTH: ["месяц", "месяца", "месяцев"], WEEKS: ["неделя", "недели", "недель"], DAYS: ["день", "дня", "дней"],
};
const planName = (plan: string) => {
  const [unit, count] = plan.split("_");
  return PERIODS[unit] ? plural(Number(count), ...PERIODS[unit]) : plan;
};

export function TelegramButton({ config }: { config: Config }) {
  return config.telegram
    ? <a className="btn-telegram" href="/api/auth/telegram/start?link=1">Прикрепить Telegram</a>
    : <p className="muted">Привязка Telegram пока не настроена.</p>;
}

function Reissue({ reload }: { reload: () => void }) {
  const { busy, error, run } = useAction();
  const [confirming, setConfirming] = useState(false);
  const [done, setDone] = useState<"" | "all" | "devices-left">("");

  return (
    <>
      {done && (
        <p className="row text-sm" role="status">
          Ссылка перевыпущена. Добавьте новую в приложении на всех устройствах.
          {done === "devices-left" && " Список устройств очистить не получилось: удалите лишние в разделе «Устройства»."}
        </p>
      )}
      <button className="link min-h-11 text-sm" onClick={() => setConfirming(true)}>Перевыпустить ссылку</button>
      {confirming && (
        <ConfirmDialog title="Перевыпустить ссылку?" confirm={busy ? "Перевыпускаем…" : "Да, перевыпустить"}
                       busy={busy} error={error} onClose={() => setConfirming(false)}
                       onConfirm={() => run(async () => {
                         const { devicesCleared } = await api<{ devicesCleared: boolean }>("/reissue", "POST");
                         setDone(devicesCleared ? "all" : "devices-left");
                         setConfirming(false);
                         reload();
                       })}>
          <p>Старая ссылка и настройки, добавленные по ней, перестанут работать.</p>
          <p>Список устройств очистится, и новую ссылку нужно будет добавить заново на каждом из них.</p>
        </ConfirmDialog>
      )}
    </>
  );
}

function ResetTraffic({ disabled, pay }: { disabled: boolean; pay: () => Promise<void> }) {
  const { data } = useLoad<{ price: number | null }>("/reset-price");
  const { busy, error, run } = useAction();
  const [confirming, setConfirming] = useState(false);
  const price = data?.price;
  return (
    <>
      <button className="link min-h-11 text-sm" disabled={disabled} onClick={() => setConfirming(true)}>Сбросить лимит трафика</button>
      {confirming && (
        <ConfirmDialog title={price ? `Сбросить трафик за ${price}\u00a0₽?` : "Сбросить трафик?"}
                       confirm={busy ? "Открываем оплату…" : "Перейти к оплате"}
                       busy={busy} error={error} onClose={() => setConfirming(false)}
                       onConfirm={() => run(async () => { await pay(); setConfirming(false); })}>
          <p>Счётчик использованного трафика обнулится, и лимит снова станет полным. Срок подписки не изменится.</p>
          <p className="muted">Это платная услуга. Откроется страница оплаты, трафик сбросится после неё.</p>
        </ConfirmDialog>
      )}
    </>
  );
}

function SubscriptionQr({ url }: { url: string }) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  // На телефоне код раскрывается ниже экрана: прокручиваем к нему
  useEffect(() => { if (open) box.current?.scrollIntoView({ block: "nearest" }); }, [open]);
  return (
    <>
      <button className="btn-secondary" aria-expanded={open} onClick={() => setOpen(!open)}>
        {open ? "Скрыть QR" : "Показать QR"}
      </button>
      {open && (
        <div ref={box} className="row scroll-mb-28 space-y-3 text-center">
          {/* Всегда тёмный на белом с полями: иначе камеры его не читают */}
          <QRCodeSVG value={url} size={260} level="M" marginSize={4} title="QR-код подписки"
                     bgColor="#ffffff" fgColor="#000000" className="mx-auto h-auto w-full max-w-65 rounded-2xl" />
          <p className="text-sm">Отсканируйте код в VPN-приложении на другом устройстве.</p>
          <p className="muted">Не показывайте его посторонним: по нему можно подключиться к вашей подписке.</p>
        </div>
      )}
    </>
  );
}

function Status({ me, reload }: { me: Me; reload: () => void }) {
  const { busy, error, run } = useAction();
  const sub = me.subscription;
  const left = sub ? new Date(sub.expireAt).getTime() - Date.now() : 0;
  const days = Math.ceil(left / 86_400_000);
  const state = !sub ? "none" : !sub.isActive ? "blocked" : left > 0 ? "active" : "expired";
  const heading = {
    none: "У вас пока нет подписки", blocked: "Подписка заблокирована",
    active: "Подписка активна", expired: "Подписка закончилась",
  }[state];
  const chip = state === "active" ? "bg-sun text-ink" : "bg-cheek text-ink";

  return (
    <section className="sticker space-y-4">
      <div className="flex items-center justify-between gap-3">
        <div className="min-w-0 space-y-2">
          {sub ? (
            <>
              <h2 className={`inline-block rounded-2xl border-[2.5px] border-line px-3 py-1 text-xs min-[360px]:text-sm ${chip}`}>{heading}</h2>
              {state === "active" && <p className="text-4xl font-black sm:text-5xl">{plural(days, "день", "дня", "дней")}</p>}
              <p className="muted">
                {state === "active" ? "Действует до " : state === "expired" ? "Действовала до " : "Срок: до "}{date(sub.expireAt)}
              </p>
            </>
          ) : (
            <h2 className="title">{heading}</h2>
          )}
        </div>
        <Mascot className="h-auto w-20 shrink-0 min-[360px]:w-24 sm:w-32" />
      </div>
      {sub && (
        <>
          {/* Страница подписки Remnawave: там приложения и инструкции для каждой системы */}
          {state === "active" && (
            <a className="btn" href={sub.url} target="_blank" rel="noopener noreferrer" onClick={openOutside}>Подключить устройство</a>
          )}
          <p className="muted">
            {state === "active" ? "Или добавьте ссылку в VPN-приложение сами." : "Ссылка для VPN-приложения."}
          </p>
          {/* key: после перевыпуска кнопка снова пишет «Скопировать» */}
          <CopyField key={sub.url} value={sub.url} label="Ссылка на подписку" />
          <SubscriptionQr url={sub.url} />
          {sub.isActive && <Reissue reload={reload} />}
        </>
      )}
      {me.trial === "available" && (
        <button className="btn" disabled={busy} onClick={() => run(async () => { await api("/trial", "POST"); reload(); })}>
          Активировать пробный период (3&nbsp;дня)
        </button>
      )}
      {me.trial === "need_telegram" && (
        <>
          <p>Пробный период на 3 дня доступен после привязки Telegram.</p>
          <button className="btn" disabled>Активировать пробный период</button>
        </>
      )}
      <ErrorText error={error} />
    </section>
  );
}

function Promo({ me, config, onApplied }: { me: Me; config: Config; onApplied: () => void }) {
  const { busy, error, run } = useAction();
  const [code, setCode] = useState("");
  const [result, setResult] = useState("");

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    setResult("");
    run(async () => {
      const { message } = await api<{ message: string }>("/promo", "POST", { code: code.trim() });
      setResult(message);
      setCode("");
      onApplied();
    });
  };

  return (
    <section className="panel space-y-3">
      <h2 className="title">Промокод</h2>
      {me.tgId === null ? (
        <>
          <p className="muted">Промокоды доступны после привязки Telegram.</p>
          <TelegramButton config={config} />
        </>
      ) : (
        <form className="space-y-3" onSubmit={submit}>
          <input className="input uppercase placeholder:normal-case" required maxLength={32} placeholder="Введите код"
                 aria-label="Промокод" autoCapitalize="characters" autoComplete="off" spellCheck={false}
                 value={code} onChange={(e) => setCode(e.target.value)} />
          {/* Над кнопкой: под ней на телефоне сообщение уходит под нижнюю панель */}
          <ErrorText error={error} />
          {result && <p className="row text-sm whitespace-pre-line" role="status">{result}</p>}
          <button className="btn-secondary" disabled={busy || !code.trim()}>{busy ? "Проверяем…" : "Применить"}</button>
          <p className="muted">Каждый код действует один раз. Скидка по промокоду не суммируется со скидкой за приглашение.</p>
        </form>
      )}
    </section>
  );
}

export function Subscription({ me, config, reload }: { me: Me; config: Config; reload: () => void }) {
  const tariffs = useLoad<Tariff[]>("/tariffs");
  const { busy, error, run } = useAction();
  const sub = me.subscription;
  // Пока человек не выбрал период, отмечен первый
  const [plan, setPlan] = useState<string>();
  const selected = tariffs.data?.find((t) => t.plan === plan) ?? tariffs.data?.[0];
  const discount = tariffs.data?.[0]?.discountPercent;
  const promoCode = tariffs.data?.[0]?.promoCode;
  // Только в Telegram: оплата открыта отдельно, а кабинет ждёт. before - срок подписки до оплаты
  const [payment, setPayment] = useState<{ type: string; before?: string; done?: boolean } | null>(null);
  const waiting = payment?.type === "subscription" && !payment.done;
  const pay = async (type: string, plan?: string) => {
    setPayment(null);
    const { url } = await api<{ url: string }>("/pay", "POST", { type, plan });
    if (await openPage(url)) setPayment({ type, before: sub?.expireAt });
  };
  useEffect(() => {
    if (!waiting) return;
    const started = Date.now();
    const timer = setInterval(() => {
      if (Date.now() - started > 15 * 60_000) clearInterval(timer);
      else if (document.visibilityState === "visible") reload();
    }, 10_000);
    return () => clearInterval(timer);
  }, [waiting, reload]);
  useEffect(() => {
    if (!waiting || !sub || sub.expireAt === payment?.before) return;
    setPayment({ ...payment!, done: true });
    tariffs.reload();
  }, [waiting, sub, payment, tariffs]);

  return (
    // Порядок на телефоне: статус, оплата, промокод. На широком экране промокод встаёт под статус
    <div className="grid grid-cols-1 gap-6 xl:grid-cols-2 xl:grid-rows-[auto_1fr] xl:items-start">
      <Status me={me} reload={reload} />
      <section className="panel space-y-4 xl:row-span-2">
        <h2 className="title">{sub ? "Продлить" : "Купить подписку"}</h2>
        <p className="muted">До {config.devicesLimit} устройств. Оплата через СБП.</p>
        {discount && (
          <p className="row text-sm">
            {promoCode
              ? `Скидка ${discount}% по промокоду ${promoCode} на продление. Не суммируется со скидкой за приглашение.`
              : `Вы пришли по приглашению: скидка ${discount}% на первую оплату подписки.`}
          </p>
        )}
        <fieldset className="space-y-2">
          <legend className="sr-only">Период подписки</legend>
          {tariffs.data?.map((t) => (
            <label key={t.plan} className={`row flex min-h-12 cursor-pointer items-center gap-3 border-[2.5px] ${selected?.plan === t.plan ? "border-line" : "border-transparent"}`}>
              <input type="radio" name="plan" className="size-5 shrink-0 accent-(--focus)"
                     checked={selected?.plan === t.plan} onChange={() => setPlan(t.plan)} />
              <span className="min-w-0 flex-1 break-words">{t.name}</span>
              {/* col-reverse: на экране старая цена сверху, а читается «цена вместо старой» */}
              <span className="flex flex-col-reverse items-end whitespace-nowrap">
                <span className="rounded-xl bg-sun px-3 py-0.5 text-ink">{t.discountPrice ?? t.price} ₽</span>
                {t.discountPrice !== undefined && <s className="text-xs text-soft"><span className="sr-only">вместо </span>{t.price} ₽</s>}
              </span>
            </label>
          ))}
        </fieldset>
        {/* Над кнопкой: под ней на телефоне сообщение уходит под нижнюю панель */}
        <ErrorText error={error || tariffs.error} />
        {payment && (
          <p className="row text-sm" role="status">
            {payment.done
              ? "Готово: подписка продлена."
              : payment.type === "subscription"
                ? "Оплатите на открывшейся странице и вернитесь сюда. Подписка обновится сама."
                : "Оплатите на открывшейся странице. Трафик сбросится сам после оплаты."}
          </p>
        )}
        {selected && (
          <button className="btn" disabled={busy} onClick={() => run(() => pay("subscription", selected.plan))}>
            Оплатить {selected.discountPrice ?? selected.price}&nbsp;₽
          </button>
        )}
        {sub && <ResetTraffic disabled={busy} pay={() => pay("reset-traffic")} />}
      </section>
      <Promo me={me} config={config} onApplied={() => { reload(); tariffs.reload(); }} />
    </div>
  );
}

export function Devices({ config }: { config: Config }) {
  const { data, setData, error, reload } = useLoad<{ devices: Device[] }>("/devices");
  const action = useAction();
  return (
    <section className="panel space-y-4">
      <div>
        <h2 className="title">Устройства</h2>
        {data && <p className="muted">Подключено {data.devices.length} из {config.devicesLimit}</p>}
      </div>
      {data?.devices.length === 0 && <p>Подключённых устройств нет. Добавьте ссылку на подписку в VPN-приложение, и устройство появится здесь.</p>}
      <ul className="grid grid-cols-1 gap-3 md:grid-cols-2">
        {data?.devices.map((d) => (
          <li key={d.hwid} className="row flex min-w-0 items-center gap-3">
            <Icon name="devices" className="size-8 shrink-0" />
            <div className="min-w-0 flex-1">
              <p className="font-extrabold [overflow-wrap:anywhere]">{d.deviceModel || "Устройство"}</p>
              <p className="muted [overflow-wrap:anywhere]">{[d.platform, d.osVersion].filter(Boolean).join(" ")}</p>
            </div>
            <button className="link min-h-11 text-sm" disabled={action.busy}
                    onClick={() => action.run(async () => setData(await api("/devices", "DELETE", { hwid: d.hwid })))}>
              Удалить
            </button>
          </li>
        ))}
      </ul>
      <button className="btn-secondary sm:!w-auto" onClick={reload}>Обновить список</button>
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
    <section className="panel space-y-4">
      <h2 className="title">Платежи</h2>
      {data?.items.length === 0 && <p>Платежей пока нет. Они появятся здесь после первой оплаты.</p>}
      <div className="space-y-3">
        {data?.items.map((p) => (
          <details key={p.id} className="row">
            <summary className="flex min-h-8 cursor-pointer flex-wrap items-center gap-x-3 gap-y-1">
              <span>{date(p.date)}</span>
              <span className={`rounded-lg px-2 text-sm ${p.status === "confirmed" ? "bg-sun text-ink" : "bg-cheek text-ink"}`}>
                {STATUS[p.status] ?? p.status}
              </span>
              <span className="ml-auto font-extrabold whitespace-nowrap">{p.price} {CURRENCY[p.currency] ?? p.currency.toUpperCase()}</span>
            </summary>
            <dl className="muted mt-2 grid grid-cols-[auto_1fr] gap-x-4">
              <dt>За что</dt>
              <dd>{p.type === "reset-traffic" ? "Сброс трафика" : p.plan ? `Подписка, ${planName(p.plan)}` : "Подписка"}</dd>
              <dt>Через</dt><dd>{p.system === "tribute" ? "Tribute" : "Platega"}</dd>
              <dt>Номер</dt><dd>{p.id}</dd>
            </dl>
          </details>
        ))}
      </div>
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
    <div className="grid grid-cols-1 gap-6 xl:grid-cols-2 xl:items-start">
      <section className="sticker space-y-4">
        <h2 className="title">Скидка другу, дни вам</h2>
        {data && (
          <>
            <p>Друг, пришедший по вашей ссылке, получает скидку {data.discount_percent}% на первую оплату подписки. Вы получаете {plural(data.days_per_month, "день", "дня", "дней")} за каждый оплаченный им месяц, с каждой его оплаты.</p>
            <p className="muted">
              1 месяц друга — {plural(data.days_per_month, "день", "дня", "дней")}, 3 месяца — {plural(data.days_per_month * 3, "день", "дня", "дней")}, 6 месяцев — {plural(data.days_per_month * 6, "день", "дня", "дней")}. Пробный период и сброс трафика не считаются.
            </p>
          </>
        )}
        {data?.link && <CopyField value={data.link} label="Реферальная ссылка" />}
        {data?.needTelegram && (
          <>
            <p className="muted">Реферальная ссылка появится после привязки Telegram.</p>
            <TelegramButton config={config} />
          </>
        )}
        <ErrorText error={error} />
      </section>
      {data && (
        <section className="panel space-y-4">
          <h2 className="title">Ваши результаты</h2>
          <dl className="space-y-2">
            {([
              ["Активных рефералов", data.active], ["Приглашено", data.invited], ["Оплатили подписку", data.paid],
              ["Получено дней", data.earned_days], ["Ожидают начисления", data.pending_days],
            ] as const).map(([label, value]) => (
              <div key={label} className="row flex items-center justify-between gap-3">
                <dt>{label}</dt>
                <dd className="text-xl font-black">{value}</dd>
              </div>
            ))}
          </dl>
        </section>
      )}
    </div>
  );
}

function PasswordSettings({ me, reload }: { me: Me; reload: () => void }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [repeat, setRepeat] = useState("");
  const [oldPassword, setOldPassword] = useState("");
  const [saved, setSaved] = useState(false);
  const { busy, error, run } = useAction();
  const needOld = me.hasPassword && !me.tgId;

  return (
    <form className="space-y-3" onSubmit={(event) => {
      event.preventDefault();
      setSaved(false);
      run(async () => {
        if (password !== repeat) throw new Error("Пароли не совпадают");
        await api("/auth/password", "POST", { password, email: me.email ? null : email, old_password: needOld ? oldPassword : null });
        setPassword(""); setRepeat(""); setOldPassword(""); setSaved(true); reload();
      });
    }}>
      <h2 className="title">{!me.email ? "Вход по email и паролю" : me.hasPassword ? "Сменить пароль" : "Задать пароль"}</h2>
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
      <input className="input" type="password" required maxLength={128} placeholder="Повторите новый пароль"
             aria-label="Повторите новый пароль" autoComplete="new-password" value={repeat} onChange={(e) => setRepeat(e.target.value)} />
      {/* Над кнопкой: под ней на телефоне сообщение уходит под нижнюю панель */}
      <ErrorText error={error} />
      {saved && <p className="muted" role="status">Сохранено</p>}
      <button className="btn-secondary" disabled={busy}>Сохранить</button>
    </form>
  );
}

function Support({ config }: { config: Config }) {
  const [copied, setCopied] = useState(false);
  const { supportEmail: email, supportUrl: telegram } = config;
  if (!email && !telegram) return null;
  return (
    <section className="panel space-y-4">
      <div className="space-y-1">
        <h2 className="title">Поддержка</h2>
        <p className="muted">Не работает VPN, не прошла оплата или есть вопрос? Напишите нам.</p>
      </div>
      {telegram && (
        <a className="btn-telegram" href={telegram} target="_blank" rel="noopener noreferrer" onClick={openOutside}>
          Написать в Telegram
        </a>
      )}
      {email && (
        <>
          <a className="btn-secondary" href={`mailto:${email}`}>Написать на почту</a>
          {/* Почтовой программы может не быть, а в Telegram такие ссылки открываются не везде */}
          <div className="row flex flex-wrap items-center justify-between gap-x-3">
            <span className="min-w-0 [overflow-wrap:anywhere]">{email}</span>
            <button className="link min-h-11 text-sm" onClick={() => copy(email).then(setCopied)}>
              {copied ? "Скопировано" : "Скопировать"}
            </button>
          </div>
        </>
      )}
    </section>
  );
}

function EmailRow({ me, reload }: { me: Me; reload: () => void }) {
  const [open, setOpen] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [saved, setSaved] = useState(false);
  const { busy, error, setError, run } = useAction();
  const close = () => { setOpen(false); setEmail(""); setPassword(""); setError(""); };

  return (
    <div className="row space-y-3">
      <div className="flex items-center justify-between gap-3">
        <dl className="min-w-0">
          <dt className="muted">Email</dt>
          <dd className="break-all">{me.email ?? "Не привязан"}</dd>
        </dl>
        {me.email && !open && (
          <button className="link min-h-11 text-sm" onClick={() => { setSaved(false); setOpen(true); }}>Изменить</button>
        )}
      </div>
      {open && (
        <form className="space-y-3" onSubmit={(event) => {
          event.preventDefault();
          run(async () => {
            await api("/auth/email/change", "POST", { email, password: me.hasPassword ? password : null });
            close(); setSaved(true); reload();
          });
        }}>
          <input className="input" type="email" required autoFocus maxLength={254} placeholder="Новая почта" aria-label="Новая почта"
                 autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} />
          {me.hasPassword && (
            <input className="input" type="password" required maxLength={128} placeholder="Пароль от кабинета" aria-label="Пароль от кабинета"
                   autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
          )}
          <p className="muted">Проверьте адрес: письмо для подтверждения мы не отправляем, а входить нужно будет с ним.</p>
          <ErrorText error={error} />
          <button className="btn-secondary" disabled={busy}>Сменить почту</button>
          <button type="button" className="btn-secondary" disabled={busy} onClick={close}>Отмена</button>
        </form>
      )}
      {saved && <p className="muted" role="status">Почта изменена. Теперь входите с ней.</p>}
    </div>
  );
}

export function Account({ me, config, reload, onLogout }: { me: Me; config: Config; reload: () => void; onLogout: () => void }) {
  const { busy, error, run } = useAction();
  return (
    // На телефоне поддержка последняя, на широком экране встаёт под «Аккаунт»
    <div className="grid grid-cols-1 gap-6 xl:grid-cols-2 xl:grid-rows-[auto_1fr] xl:items-start">
      <section className="panel space-y-4">
        <h2 className="title">Аккаунт</h2>
        <div className="space-y-2">
          <dl className="row"><dt className="muted">Telegram</dt><dd>{me.tgId ? `Прикреплён, ID ${me.tgId}` : "Не прикреплён"}</dd></dl>
          <EmailRow me={me} reload={reload} />
        </div>
        {!me.tgId && <TelegramButton config={config} />}
        {/* Внутри Telegram вход автоматический, выходить некуда */}
        {!inTelegram && (
          <button className="btn-secondary" disabled={busy} onClick={() => run(async () => { await api("/auth/logout", "POST"); onLogout(); })}>
            Выйти
          </button>
        )}
        <ErrorText error={error} />
      </section>
      <section className="panel xl:row-span-2">
        <PasswordSettings me={me} reload={reload} />
      </section>
      <Support config={config} />
    </div>
  );
}
