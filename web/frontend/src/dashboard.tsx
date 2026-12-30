import { QRCodeSVG } from "qrcode.react";
import { useEffect, useRef, useState } from "react";
import { api, Config, Device, Me, Payment, Referrals, Tariff } from "./api";
import { Mascot } from "./brand";
import { Icon } from "./icons";
import { inTelegram, openOutside, openPage } from "./telegram";
import { ConfirmDialog, copy, CopyField, ErrorText, useAction, useLoad } from "./ui";

const date = (value: string) => new Date(value).toLocaleDateString("ru-RU", { day: "2-digit", month: "2-digit", year: "numeric" });

const longDate = (value: string) =>
  new Date(value).toLocaleDateString("ru-RU", { day: "numeric", month: "long", year: "numeric" }).replace(/\s*г\.$/, "");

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

function ResetTraffic({ disabled, pay }: { disabled: boolean; pay: () => Promise<void> }) {
  const { data } = useLoad<{ price: number | null }>("/reset-price");
  const { busy, error, run } = useAction();
  const [confirming, setConfirming] = useState(false);
  const price = data?.price;
  return (
    <>
      <button className="link min-h-11" disabled={disabled} onClick={() => setConfirming(true)}>Сбросить лимит трафика</button>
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

type State = "none" | "blocked" | "active" | "expired";
const HEADING: Record<State, string> = {
  none: "У вас пока нет подписки", blocked: "Подписка заблокирована",
  active: "Подписка активна", expired: "Подписка закончилась",
};
const stateOf = (sub: Me["subscription"]): State =>
  !sub ? "none" : !sub.isActive ? "blocked" : new Date(sub.expireAt).getTime() > Date.now() ? "active" : "expired";

/** Размер числа дней: «180» и «3650» при полном размере не поместились бы рядом с маскотом. */
const digits = (count: string) =>
  count.length < 3 ? "text-[6.5rem] lg:text-[7.5rem] xl:text-[10rem]"
    : count.length === 3 ? "text-[4.75rem] lg:text-[5.5rem] xl:text-[7.5rem]" : "text-[3.25rem] xl:text-[5.5rem]";

function Status({ me, reload }: { me: Me; reload: () => void }) {
  const { busy, error, run } = useAction();
  const [qr, setQr] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  // На телефоне код раскрывается ниже экрана: прокручиваем к нему
  useEffect(() => { if (qr) box.current?.scrollIntoView({ block: "nearest" }); }, [qr]);
  const sub = me.subscription;
  const state = stateOf(sub);
  const active = state === "active";
  const days = active ? Math.ceil((new Date(sub!.expireAt).getTime() - Date.now()) / 86_400_000) : 0;
  const [count, unit] = plural(days, "день", "дня", "дней").split(" ");

  return (
    <section className="night sticker relative mt-12 space-y-5 xl:space-y-6">
      <Mascot className={`pointer-events-none absolute -top-16 -right-1 h-auto rotate-7 sm:right-2 xl:right-4 ${active ? "w-28 min-[380px]:w-35 sm:w-40 xl:w-59" : "w-24 min-[380px]:w-28 sm:w-36 xl:w-46"}`} />
      <h2 className={`leading-tight font-extrabold sm:max-w-[60%] ${active ? "max-w-[52%] text-[0.95rem] sm:text-xl" : "max-w-[68%] text-[0.95rem] min-[380px]:text-lg sm:text-2xl xl:text-3xl"}`}>
        {HEADING[state]}
      </h2>
      {active && (
        <p className="space-y-4 sm:flex sm:items-end sm:gap-5 sm:space-y-0">
          <span className={`block font-display leading-[0.8] font-black tracking-[-0.05em] text-sun ${digits(count)}`}>{count}</span>{" "}
          <span className="flex flex-wrap items-baseline gap-x-3 gap-y-1 sm:block">
            <span className="font-display text-[1.75rem] leading-none font-extrabold text-sun sm:block xl:text-[2.5rem]">{unit}</span>{" "}
            <span className="sm:mt-1 sm:block xl:text-lg">до {longDate(sub!.expireAt)}</span>
          </span>
        </p>
      )}
      {sub && !active && <p>{state === "expired" ? "Действовала до " : "Срок: до "}{longDate(sub.expireAt)}</p>}
      {me.trial === "need_telegram" && <p>Пробный период на 3 дня доступен после привязки Telegram.</p>}
      {(sub || me.trial !== "used") && (
        <div className="flex flex-col gap-4 sm:flex-row sm:flex-wrap sm:gap-3">
          {/* Страница подписки Remnawave: там приложения и инструкции для каждой системы */}
          {active && (
            <a className="btn min-h-14 sm:w-auto sm:px-7" href={sub!.url} target="_blank" rel="noopener noreferrer" onClick={openOutside}>Подключить устройство</a>
          )}
          {me.trial === "available" && (
            <button className={`${active ? "btn-secondary" : "btn"} min-h-14 sm:w-auto sm:px-7`} disabled={busy}
                    onClick={() => run(async () => { await api("/trial", "POST"); reload(); })}>
              Активировать пробный период (3&nbsp;дня)
            </button>
          )}
          {me.trial === "need_telegram" && <button className="btn min-h-14 sm:w-auto sm:px-7" disabled>Активировать пробный период</button>}
          {sub && (
            <button className="btn-secondary sm:min-h-14 sm:w-auto sm:px-7 sm:text-lg" aria-expanded={qr} onClick={() => setQr(!qr)}>
              {qr ? "Скрыть QR" : "Показать QR"}
            </button>
          )}
        </div>
      )}
      <ErrorText error={error} />
      {sub && qr && (
        <div ref={box} className="flex scroll-mb-28 flex-col items-center gap-4 pt-1 text-center sm:flex-row sm:gap-6 sm:text-left">
          {/* Всегда тёмный на белом с полями: иначе камеры его не читают */}
          <QRCodeSVG value={sub.url} size={240} level="M" marginSize={4} title="QR-код подписки"
                     bgColor="#ffffff" fgColor="#000000" className="h-auto w-full max-w-60 shrink-0 rounded-3xl" />
          <div className="space-y-2">
            <p>Отсканируйте код в VPN-приложении на другом устройстве.</p>
            <p className="muted">Не показывайте код посторонним: по нему можно подключиться к вашей подписке.</p>
          </div>
        </div>
      )}
    </section>
  );
}

function SubscriptionLink({ sub, reload }: { sub: NonNullable<Me["subscription"]>; reload: () => void }) {
  const { busy, error, run } = useAction();
  const [confirming, setConfirming] = useState(false);
  const [done, setDone] = useState<"" | "all" | "devices-left">("");
  return (
    <section className="panel flex flex-wrap items-center gap-x-5 gap-y-3 sm:py-6">
      <h2 className="title text-[1.0625rem] xl:text-lg">Ссылка на подписку</h2>
      <div className="min-w-0 flex-[1_1_100%] xl:flex-[1_1_20rem]">
        {/* key: после перевыпуска кнопка снова пишет «Скопировать» */}
        <CopyField key={sub.url} value={sub.url} label="Ссылка на подписку" />
      </div>
      {sub.isActive && <button className="link -my-1 min-h-11" onClick={() => setConfirming(true)}>Перевыпустить ссылку</button>}
      {done && (
        <p className="row basis-full text-sm" role="status">
          Ссылка перевыпущена. Добавьте новую в приложении на всех устройствах.
          {done === "devices-left" && " Список устройств очистить не получилось: удалите лишние в разделе «Устройства»."}
        </p>
      )}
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
    </section>
  );
}

function Promo({ me, onApplied }: { me: Me; onApplied: () => void }) {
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
    <section className="ticket space-y-3">
      <h2 className="title text-[1.0625rem] xl:text-lg">Есть промокод?</h2>
      {me.tgId === null ? (
        <p>Промокоды доступны после привязки Telegram.</p>
      ) : (
        <form className="space-y-3" onSubmit={submit}>
          <div className="flex gap-2">
            <input className="input flex-1 uppercase placeholder:normal-case" required maxLength={32} placeholder="Введите код"
                   aria-label="Промокод" autoCapitalize="characters" autoComplete="off" spellCheck={false}
                   value={code} onChange={(e) => setCode(e.target.value)} />
            <button className="btn-ink" disabled={busy || !code.trim()}>{busy ? "Проверяем…" : "Применить"}</button>
          </div>
          <ErrorText error={error} />
          {result && <p className="row text-sm whitespace-pre-line" role="status">{result}</p>}
          <p className="muted">Каждый код действует один раз. Скидка по промокоду не суммируется со скидкой за приглашение.</p>
        </form>
      )}
    </section>
  );
}

/** Цена в пересчёте на месяц. Пусто, если период считается не в месяцах. */
const perMonth = (plan: string, price: number) => {
  const [unit, count] = plan.split("_");
  if (unit !== "MONTH" || !Number(count)) return "";
  const month = price / Number(count);
  return `${Number.isInteger(month) ? "" : "около "}${Math.round(month)} ₽ в месяц`;
};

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
    <div className="grid grid-cols-1 gap-5 lg:grid-cols-[minmax(0,1fr)_22rem] lg:items-start lg:gap-8 xl:grid-cols-[minmax(0,1fr)_24rem]">
      <div className="space-y-5 lg:space-y-8">
        <Status me={me} reload={reload} />
        {sub && <SubscriptionLink sub={sub} reload={reload} />}
      </div>
      <div className="space-y-5 lg:mt-12 lg:space-y-8">
        <section className="panel space-y-4">
          <div>
            <h2 className="title xl:text-2xl">{sub ? "Продлить" : "Купить подписку"}</h2>
            <p className="muted">До {config.devicesLimit} устройств, оплата через СБП</p>
          </div>
          {discount && (
            <p className="row text-sm">
              {promoCode
                ? `Скидка ${discount}% по промокоду ${promoCode} на продление. Не суммируется со скидкой за приглашение.`
                : `Вы пришли по приглашению: скидка ${discount}% на первую оплату подписки.`}
            </p>
          )}
          {!!tariffs.data?.length && (
            <fieldset className="space-y-2">
              <legend className="sr-only">Период подписки</legend>
              {tariffs.data.map((t) => (
                <label key={t.plan} className="group flex min-h-16 cursor-pointer items-center gap-3 rounded-[1.25rem] bg-tint px-4 py-2 has-checked:bg-ink has-checked:text-[#f4f8fc]">
                  <input type="radio" name="plan" className="size-5 shrink-0 accent-sun" checked={selected?.plan === t.plan} onChange={() => setPlan(t.plan)} />
                  <span className="min-w-0 flex-1 leading-tight">
                    <span className="block text-[1.0625rem] font-extrabold break-words">{t.name}</span>
                    <span className="text-sm">{perMonth(t.plan, t.discountPrice ?? t.price)}</span>
                  </span>
                  <span className="text-right leading-tight whitespace-nowrap">
                    <span className="block font-display text-xl font-extrabold group-has-checked:text-sun">{t.discountPrice ?? t.price}&nbsp;₽</span>
                    {t.discountPrice !== undefined && <s className="text-sm"><span className="sr-only">вместо </span>{t.price}&nbsp;₽</s>}
                  </span>
                </label>
              ))}
            </fieldset>
          )}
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
            <button className="btn min-h-14" disabled={busy} onClick={() => run(() => pay("subscription", selected.plan))}>
              Оплатить {selected.discountPrice ?? selected.price}&nbsp;₽
            </button>
          )}
          {sub && <div className="text-center"><ResetTraffic disabled={busy} pay={() => pay("reset-traffic")} /></div>}
        </section>
        <Promo me={me} onApplied={() => { reload(); tariffs.reload(); }} />
      </div>
    </div>
  );
}

export function Devices({ config }: { config: Config }) {
  const { data, setData, error, reload } = useLoad<{ devices: Device[] }>("/devices");
  const action = useAction();
  return (
    <section className="panel space-y-4">
      <div className="space-y-3">
        <h2 className="title">Устройства</h2>
        {data && (
          <>
            <p><span className="font-display text-4xl font-extrabold">{data.devices.length}</span> <span className="text-soft">из {config.devicesLimit} подключено</span></p>
            {/* По делению на каждое место. При большом лимите деления стали бы нечитаемыми */}
            {config.devicesLimit <= 16 && (
              <div className="flex gap-1.5" aria-hidden="true">
                {Array.from({ length: config.devicesLimit }, (_, i) => (
                  <span key={i} className={`h-3 max-w-14 flex-1 rounded-full ${i < data.devices.length ? "bg-ink" : "bg-tint"}`} />
                ))}
              </div>
            )}
          </>
        )}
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
      <button className="btn-secondary sm:!w-auto sm:!px-8" onClick={reload}>Обновить список</button>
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
              <span className={`rounded-full px-3 py-0.5 text-sm font-extrabold ${p.status === "confirmed" ? "bg-ink text-sun" : "bg-cheek text-[#001a2b]"}`}>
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
      <section className="panel space-y-5">
        <h2 className="title xl:text-2xl">Скидка другу, дни вам</h2>
        {data && (
          <>
            <div className="grid grid-cols-2 gap-3">
              <p className="rounded-3xl bg-sun p-4 sm:p-5 leading-snug font-extrabold"><span className="block font-display text-3xl leading-tight font-black min-[370px]:text-4xl sm:text-5xl">{data.discount_percent}%</span>скидка другу на первую оплату</p>
              <p className="night rounded-3xl p-4 leading-snug font-extrabold sm:p-5"><span className="block font-display text-3xl leading-tight font-black min-[370px]:text-4xl whitespace-nowrap text-sun sm:text-5xl">+{data.days_per_month}</span>{plural(data.days_per_month, "день", "дня", "дней").split(" ")[1]} вам за каждый его месяц</p>
            </div>
            <p>Друг должен прийти по вашей ссылке. Дни начисляются с каждой его оплаты.</p>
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
      <button className="btn" disabled={busy}>Сохранить</button>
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
          <button className="btn" disabled={busy}>Сменить почту</button>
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
