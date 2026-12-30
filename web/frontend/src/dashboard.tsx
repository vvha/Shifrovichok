import { QRCodeSVG } from "qrcode.react";
import { useEffect, useRef, useState } from "react";
import { api, Config, Device, Me, Payment, Referrals, Tariff } from "./api";
import { Mascot } from "./brand";
import { Icon } from "./icons";
import { inTelegram, openOutside, openPage } from "./telegram";
import { ConfirmDialog, copy, CopyField, ErrorText, Loading, Skeleton, useAction, useLoad } from "./ui";

const date = (value: string) => new Date(value).toLocaleDateString("ru-RU", { day: "2-digit", month: "2-digit", year: "numeric" });

const dateTime = (value: string) =>
  `${date(value)}, ${new Date(value).toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" })}`;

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

/** Полная дужка - 30 дней и больше. */
const FULL_DAYS = 30;
const CLOSED = "M92 290V148a118 118 0 0 1 236 0V290";
const OPENED = "M92 290V148a118 118 0 0 1 236 0V196";

/** Статус в виде замка: дужка показывает остаток, а без действующей подписки замок открыт. */
function Lock({ sub }: { sub: Me["subscription"] }) {
  const state = stateOf(sub);
  const active = state === "active";
  const closed = active || state === "blocked";
  const shackle = closed ? CLOSED : OPENED;
  const left = active ? (new Date(sub!.expireAt).getTime() - Date.now()) / 86_400_000 : 0;
  const [count, unit] = plural(Math.ceil(left), "день", "дня", "дней").split(" ");
  // «180» и «3650» при том же размере не поместились бы в корпус
  const size = count.length < 3 ? "text-[5.5rem] xl:text-[7rem]" : count.length === 3 ? "text-[4rem] xl:text-[5rem]" : "text-[2.75rem] lg:text-[3rem] xl:text-[3.75rem]";
  // Концы дужки, примерно по 7% длины, закрыты корпусом: остаток считаем по видимой части
  const dash = left >= FULL_DAYS ? 100 : 7 + (left / FULL_DAYS) * 86;

  return (
    <section className="mx-auto w-full max-w-75 lg:max-w-100">
      <div className="relative -mb-8 lg:-mb-10">
        <svg viewBox="0 -10 420 300" aria-hidden="true" className="block h-auto w-full" fill="none" strokeWidth="52">
          {/* Кремовый кант, как у наклейки */}
          <path d={shackle} strokeWidth="72" strokeLinecap={closed ? "butt" : "round"} className="stroke-cream" />
          <path d={shackle} strokeLinecap={closed ? "butt" : "round"}
                className={state === "blocked" ? "stroke-cheek" : active ? "stroke-track" : "stroke-[#2b567d]"} />
          {active && <path d={CLOSED} pathLength="100" strokeDasharray={`${dash} 100`} strokeLinecap={dash < 100 ? "round" : "butt"} className="stroke-sky" />}
        </svg>
        {/* Выглядывает из-за корпуса */}
        <Mascot className="absolute top-[38%] left-[32%] h-auto w-[36%]" />
      </div>
      <div className={`relative flex flex-col items-center gap-3 rounded-[2.875rem] border-6 border-cream px-2.5 py-6 text-center lg:rounded-[3.75rem] lg:border-7 lg:px-6 lg:py-8 ${active ? "bg-sun text-ink" : "bg-panel"}`}>
        <h2 className={active ? "font-sans text-base font-black lg:text-lg" : "text-xl leading-snug font-extrabold lg:text-2xl"}>{HEADING[state]}</h2>
        {active && (
          <p className="flex items-baseline justify-center gap-2.5 font-display leading-[0.9] font-black">
            <span className={`tracking-[-0.05em] ${size}`}>{count}</span>
            <span className={count.length < 3 ? "text-2xl xl:text-3xl" : "text-xl xl:text-2xl"}>{unit}</span>
          </p>
        )}
        {sub && (
          <p className={active ? "lg:text-lg" : "muted"}>
            {active ? "Действует до " : state === "expired" ? "Действовала до " : "Срок: до "}{longDate(sub.expireAt)}
          </p>
        )}
      </div>
    </section>
  );
}

function Actions({ sub }: { sub: NonNullable<Me["subscription"]> }) {
  const [qr, setQr] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  // На телефоне код раскрывается ниже экрана: прокручиваем к нему
  useEffect(() => { if (qr) box.current?.scrollIntoView({ block: "nearest" }); }, [qr]);

  return (
    <section className="space-y-5">
      <div className="flex flex-col gap-4 sm:flex-row sm:gap-3.5">
        {/* Страница подписки Remnawave: там приложения и инструкции для каждой системы */}
        {stateOf(sub) === "active" && (
          <a className="btn min-h-14 sm:flex-1" href={sub.url} target="_blank" rel="noopener noreferrer" onClick={openOutside}>Подключить устройство</a>
        )}
        <button className="btn-light sm:min-h-14 sm:w-auto sm:px-7 sm:text-lg lg:px-5 xl:px-7" aria-expanded={qr} onClick={() => setQr(!qr)}>
          {qr ? "Скрыть QR" : "Показать QR"}
        </button>
      </div>
      {qr && (
        <div ref={box} className="panel scroll-mb-4 space-y-3 text-center">
          {/* Всегда тёмный на белом с полями: иначе камеры его не читают */}
          <QRCodeSVG value={sub.url} size={260} level="M" marginSize={4} title="QR-код подписки"
                     bgColor="#ffffff" fgColor="#000000" className="mx-auto h-auto w-full max-w-65 rounded-3xl" />
          <p className="text-sm">Отсканируйте код в VPN-приложении на другом устройстве.</p>
          <p className="muted">Не показывайте код посторонним: по нему можно подключиться к вашей подписке.</p>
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
    <section className="panel space-y-3 sm:p-5 xl:p-6">
      <h2 className="title text-[1.0625rem] xl:text-lg">Ссылка на подписку</h2>
      {/* key: после перевыпуска кнопка снова пишет «Скопировать» */}
      <CopyField key={sub.url} value={sub.url} label="Ссылка на подписку" />
      {sub.isActive && <button className="link -mb-2 min-h-11" onClick={() => setConfirming(true)}>Перевыпустить ссылку</button>}
      {done && (
        <p className="row text-sm" role="status">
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

function Trial({ me, reload }: { me: Me; reload: () => void }) {
  const { busy, error, run } = useAction();
  if (me.trial === "used") return null;
  return (
    <section className="space-y-3">
      {me.trial === "available" ? (
        <button className="btn min-h-14" disabled={busy} onClick={() => run(async () => { await api("/trial", "POST"); reload(); })}>
          Активировать пробный период (3&nbsp;дня)
        </button>
      ) : (
        <>
          <p>Пробный период на 3 дня доступен после привязки Telegram.</p>
          <button className="btn" disabled>Активировать пробный период</button>
        </>
      )}
      <ErrorText error={error} />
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
            <button className="btn-inline" disabled={busy || !code.trim()}>{busy ? "Проверяем…" : "Применить"}</button>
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
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,22rem)_minmax(0,1fr)] lg:items-start lg:gap-10 xl:grid-cols-[minmax(0,25rem)_minmax(0,1fr)] xl:gap-16">
      <div className="space-y-6">
        <Lock sub={sub} />
        {sub && <SubscriptionLink sub={sub} reload={reload} />}
      </div>
      <div className="space-y-6 lg:space-y-7">
        {sub && <Actions sub={sub} />}
        <Trial me={me} reload={reload} />
        <section className="panel space-y-4">
          <div className="flex flex-wrap items-baseline justify-between gap-x-5">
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
                <label key={t.plan} className="flex min-h-16 cursor-pointer items-center gap-3 rounded-[1.25rem] bg-[#1a4366] px-4 py-2 has-checked:bg-cream has-checked:text-ink has-[:focus-visible]:outline-3 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-text">
                  <input type="radio" name="plan" className="size-5 shrink-0 scheme-light accent-ink outline-none" checked={selected?.plan === t.plan} onChange={() => setPlan(t.plan)} />
                  <span className="min-w-0 flex-1 leading-tight">
                    <span className="block text-[1.0625rem] font-extrabold break-words">{t.name}</span>
                    <span className="text-sm">{perMonth(t.plan, t.discountPrice ?? t.price)}</span>
                  </span>
                  <span className="text-right leading-tight whitespace-nowrap">
                    <span className="block font-display text-xl font-extrabold">{t.discountPrice ?? t.price}&nbsp;₽</span>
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
  const { data, setData, error, loading, reload } = useLoad<{ devices: Device[] }>("/devices");
  const count = data?.devices.length ?? 0;
  const action = useAction();
  return (
    <section className="panel space-y-4">
      <div className="space-y-3">
        <h2 className="title">Устройства</h2>
        {(data || loading) && (
          <>
            <p>{data ? <span className="font-display text-4xl font-extrabold">{count}</span> : <Skeleton className="!inline-block h-10 w-12 !rounded-xl align-bottom" />} <span className="text-soft">из {config.devicesLimit} подключено</span></p>
            {/* По делению на каждое место. При большом лимите деления стали бы нечитаемыми */}
            {config.devicesLimit <= 16 && (
              <div className="flex gap-1.5" aria-hidden="true">
                {Array.from({ length: config.devicesLimit }, (_, i) => (
                  <span key={i} className={`h-3 max-w-14 flex-1 rounded-full ${i < count ? "bg-sky" : "bg-track"}`} />
                ))}
              </div>
            )}
          </>
        )}
      </div>
      {data?.devices.length === 0 && <p>Подключённых устройств нет. Добавьте ссылку на подписку в VPN-приложение, и устройство появится здесь.</p>}
      {!data && loading && (
        <Loading className="grid grid-cols-1 gap-3 md:grid-cols-2">
          {["w-32", "w-40"].map((width) => (
            <div key={width} className="row space-y-2">
              <div className="flex min-h-11 items-center gap-3">
                <Icon name="devices" className="size-8 shrink-0 text-raised" />
                <div className="space-y-2"><Skeleton className={`h-4 ${width}`} /><Skeleton className="h-3 w-20" /></div>
              </div>
              <div className="space-y-2.5 py-1"><Skeleton className="h-3 w-36" /><Skeleton className="h-3 w-52" /><Skeleton className="h-3 w-44" /></div>
            </div>
          ))}
        </Loading>
      )}
      <ul className="grid grid-cols-1 gap-3 md:grid-cols-2" hidden={!data}>
        {data?.devices.map((d) => (
          <li key={d.hwid} className="row min-w-0 space-y-2">
            <div className="flex items-center gap-3">
              <Icon name="devices" className="size-8 shrink-0 text-sky-light" />
              <div className="min-w-0 flex-1">
                <p className="font-extrabold [overflow-wrap:anywhere]">{d.deviceModel || "Устройство"}</p>
                <p className="muted [overflow-wrap:anywhere]">{[d.platform, d.osVersion].filter(Boolean).join(" ")}</p>
              </div>
              <button className="link min-h-11 text-sm" disabled={action.busy}
                      onClick={() => action.run(async () => setData(await api("/devices", "DELETE", { hwid: d.hwid })))}>
                Удалить
              </button>
            </div>
            <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-0.5 text-sm">
              <dt className="text-soft">Приложение</dt><dd className="font-extrabold [overflow-wrap:anywhere]">{d.app ?? "Неизвестно"}</dd>
              <dt className="text-soft">Добавлено</dt><dd>{dateTime(d.createdAt)}</dd>
              <dt className="text-soft">HWID</dt><dd className="[overflow-wrap:anywhere]">{d.hwid.length > 16 ? `${d.hwid.slice(0, 16)}…` : d.hwid}</dd>
            </dl>
          </li>
        ))}
      </ul>
      <button className="btn-secondary sm:!w-auto sm:!px-8" disabled={loading} onClick={reload}>
        {data && loading ? "Обновляем…" : "Обновить список"}
      </button>
      <div className="muted space-y-1">
        <p>Устройство — это отдельное приложение: два VPN-приложения на одном телефоне считаются двумя устройствами.</p>
        <p>Если на удалённом устройстве обновить подписку, оно снова появится в списке.</p>
      </div>
      <ErrorText error={error || action.error} />
    </section>
  );
}

const STATUS: Record<string, string> = { confirmed: "Оплачен", canceled: "Отменён", chargebacked: "Возврат" };
const CURRENCY: Record<string, string> = { rub: "₽", eur: "€", usd: "$" };

export function Payments() {
  const [page, setPage] = useState(0);
  const { data, error, loading } = useLoad<{ items: Payment[]; page: number; pages: number }>(`/payments?page=${page}`);
  // При листании заглушек столько же, сколько было строк: страница не прыгает
  const waiting = loading && data?.page !== page;
  return (
    <section className="panel space-y-4">
      <h2 className="title">Платежи</h2>
      {data?.items.length === 0 && <p>Платежей пока нет. Они появятся здесь после первой оплаты.</p>}
      {waiting && (
        <Loading className="space-y-3">
          {Array.from({ length: data?.items.length || 3 }, (_, i) => (
            <div key={i} className="row flex min-h-14 flex-wrap items-center gap-x-3 gap-y-1">
              <Skeleton className="h-4 w-24" /><Skeleton className="h-6 w-20" /><Skeleton className="my-1 ml-auto h-4 w-14" />
            </div>
          ))}
        </Loading>
      )}
      <div className="space-y-3" hidden={waiting || !data}>
        {data?.items.map((p) => (
          <details key={p.id} className="row">
            <summary className="flex min-h-8 cursor-pointer flex-wrap items-center gap-x-3 gap-y-1">
              <span>{date(p.date)}</span>
              <span className={`rounded-full px-3 py-0.5 text-sm font-extrabold ${p.status === "confirmed" ? "bg-track text-sky-light" : "bg-cheek text-page"}`}>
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
          <button className="btn-secondary" disabled={loading || data.page === 0} onClick={() => setPage(data.page - 1)}>Назад</button>
          <span className="muted whitespace-nowrap">{data.page + 1} из {data.pages}</span>
          <button className="btn-secondary" disabled={loading || data.page + 1 >= data.pages} onClick={() => setPage(data.page + 1)}>Далее</button>
        </div>
      )}
      <ErrorText error={error} />
    </section>
  );
}

export function Referral({ config }: { config: Config }) {
  const { data, error, loading } = useLoad<Referrals>("/referrals");
  return (
    <div className="grid grid-cols-1 gap-6 xl:grid-cols-2 xl:items-start">
      <section className="space-y-5">
        <h2 className="title lg:text-2xl">Скидка другу, дни вам</h2>
        {!data && loading && (
          <Loading className="space-y-5">
            <div className="grid grid-cols-2 gap-3">
              <Skeleton className="h-38 !rounded-4xl !bg-panel sm:h-36" /><Skeleton className="h-38 !rounded-4xl !bg-panel sm:h-36" />
            </div>
            <div className="space-y-3"><Skeleton className="h-4 w-full" /><Skeleton className="h-4 w-2/3" /></div>
            <div className="space-y-2.5"><Skeleton className="h-3 w-full" /><Skeleton className="h-3 w-4/5" /></div>
            <Skeleton className="h-12 !rounded-2xl !bg-panel" />
          </Loading>
        )}
        {data && (
          <>
            <div className="grid grid-cols-2 gap-3 text-ink">
              <p className="rounded-4xl bg-sun p-5 leading-snug font-extrabold"><span className="block font-display text-4xl leading-tight font-black sm:text-5xl">{data.discount_percent}%</span>скидка другу на первую оплату</p>
              <p className="rounded-4xl bg-sky p-5 leading-snug font-extrabold"><span className="block font-display text-4xl leading-tight font-black whitespace-nowrap sm:text-5xl">+{data.days_per_month}</span>{plural(data.days_per_month, "день", "дня", "дней").split(" ")[1]} вам за каждый его месяц</p>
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
      {(data || loading) && (
        <section className="panel space-y-4">
          <h2 className="title">Ваши результаты</h2>
          <dl className="space-y-2">
            {([
              ["Активных рефералов", data?.active], ["Приглашено", data?.invited], ["Оплатили подписку", data?.paid],
              ["Получено дней", data?.earned_days], ["Ожидают начисления", data?.pending_days],
            ] as const).map(([label, value]) => (
              <div key={label} className="row flex items-center justify-between gap-3">
                <dt>{label}</dt>
                <dd className="text-xl font-black">{value ?? <Skeleton className="my-1.5 h-4 w-8" />}</dd>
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
