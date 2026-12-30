import { QRCodeSVG } from "qrcode.react";
import { useEffect, useRef, useState } from "react";
import { api, Config, Device, Me, Payment, Referrals, Tariff } from "./api";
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
  const left = active ? (new Date(sub!.expireAt).getTime() - Date.now()) / 86_400_000 : 0;
  const [count, unit] = plural(Math.ceil(left), "день", "дня", "дней").split(" ");
  // «180» и «3650» при том же размере не поместились бы в корпус
  const size = count.length < 3 ? "text-[5.5rem] xl:text-[7rem]" : count.length === 3 ? "text-[4rem] xl:text-[5rem]" : "text-[2.75rem] lg:text-[3rem] xl:text-[3.75rem]";
  // Концы дужки, примерно по 7% длины, закрыты корпусом: остаток считаем по видимой части
  const dash = left >= FULL_DAYS ? 100 : 7 + (left / FULL_DAYS) * 86;

  return (
    <section className="mx-auto w-full max-w-72 lg:max-w-96">
      <svg viewBox="0 0 420 290" aria-hidden="true" className="-mb-8 block h-auto w-full lg:-mb-10" fill="none" strokeWidth="52">
        <path d={active || state === "blocked" ? CLOSED : OPENED} strokeLinecap={active ? "butt" : "round"}
              className={state === "blocked" ? "stroke-cheek" : active ? "stroke-track" : "stroke-[#2b567d]"} />
        {active && <path d={CLOSED} pathLength="100" strokeDasharray={`${dash} 100`} strokeLinecap={dash < 100 ? "round" : "butt"} className="stroke-sky" />}
      </svg>
      <div className={`relative flex flex-col items-center gap-3 rounded-[2.75rem] px-4 py-7 text-center lg:rounded-[3.75rem] lg:px-8 lg:py-10 ${active ? "bg-sun text-ink" : "bg-panel"}`}>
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

function Actions({ sub, reload }: { sub: NonNullable<Me["subscription"]>; reload: () => void }) {
  const { busy, error, run } = useAction();
  const [qr, setQr] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [done, setDone] = useState<"" | "all" | "devices-left">("");
  const box = useRef<HTMLDivElement>(null);
  // На телефоне код раскрывается ниже экрана: прокручиваем к нему
  useEffect(() => { if (qr) box.current?.scrollIntoView({ block: "nearest" }); }, [qr]);

  return (
    <section className="space-y-3">
      {/* Страница подписки Remnawave: там приложения и инструкции для каждой системы */}
      {stateOf(sub) === "active" && (
        <a className="btn min-h-14 lg:min-h-16" href={sub.url} target="_blank" rel="noopener noreferrer" onClick={openOutside}>Подключить устройство</a>
      )}
      <div className={`grid gap-2 sm:gap-3 ${sub.isActive ? "grid-cols-2" : "grid-cols-1"}`}>
        <button className="tile" aria-expanded={qr} onClick={() => setQr(!qr)}><Icon name="qr" />{qr ? "Скрыть QR" : "Показать QR"}</button>
        {sub.isActive && (
          <button className="tile" aria-label="Перевыпустить ссылку" onClick={() => setConfirming(true)}><Icon name="refresh" />Перевыпустить</button>
        )}
      </div>
      {done && (
        <p className="row text-sm" role="status">
          Ссылка перевыпущена. Добавьте новую в приложении на всех устройствах.
          {done === "devices-left" && " Список устройств очистить не получилось: удалите лишние в разделе «Устройства»."}
        </p>
      )}
      {qr && (
        <div ref={box} className="panel scroll-mb-4 space-y-3 text-center">
          {/* Всегда тёмный на белом с полями: иначе камеры его не читают */}
          <QRCodeSVG value={sub.url} size={260} level="M" marginSize={4} title="QR-код подписки"
                     bgColor="#ffffff" fgColor="#000000" className="mx-auto h-auto w-full max-w-65 rounded-3xl" />
          <p className="text-sm">Отсканируйте код в VPN-приложении на другом устройстве.</p>
          <p className="muted">Не показывайте код посторонним: по нему можно подключиться к вашей подписке.</p>
        </div>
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
        <button className="btn min-h-14 lg:min-h-16" disabled={busy} onClick={() => run(async () => { await api("/trial", "POST"); reload(); })}>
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
    <section className="space-y-3 border-t-2 border-track pt-7">
      <h2 className="sr-only">Промокод</h2>
      {me.tgId === null ? (
        <p className="muted">Промокоды доступны после привязки Telegram.</p>
      ) : (
        <form className="space-y-3" onSubmit={submit}>
          <div className="flex gap-2">
            <input className="input flex-1 uppercase placeholder:normal-case" required maxLength={32} placeholder="Промокод"
                   aria-label="Промокод" autoCapitalize="characters" autoComplete="off" spellCheck={false}
                   value={code} onChange={(e) => setCode(e.target.value)} />
            <button className="btn-secondary !w-auto !min-h-12 !px-5" disabled={busy || !code.trim()}>{busy ? "Проверяем…" : "Применить"}</button>
          </div>
          <ErrorText error={error} />
          {result && <p className="row text-sm whitespace-pre-line" role="status">{result}</p>}
          <p className="muted">Каждый код действует один раз. Скидка по промокоду не суммируется со скидкой за приглашение.</p>
        </form>
      )}
    </section>
  );
}

/** Цена в пересчёте на месяц. Пусто, если период не в месяцах или месяц один. */
const perMonth = (plan: string, price: number) => {
  const [unit, count] = plan.split("_");
  if (unit !== "MONTH" || Number(count) < 2) return "";
  const month = price / Number(count);
  return `${Number.isInteger(month) ? "" : "около "}${Math.round(month)} ₽ в месяц`;
};
// До трёх периодов стоят в одну строку, дальше переносятся
const COLUMNS: Record<number, string> = { 1: "grid-cols-1", 2: "grid-cols-2", 4: "grid-cols-2" };

export function Subscription({ me, config, reload }: { me: Me; config: Config; reload: () => void }) {
  const tariffs = useLoad<Tariff[]>("/tariffs");
  const { busy, error, run } = useAction();
  const sub = me.subscription;
  // Пока человек не выбрал период, отмечен первый
  const [plan, setPlan] = useState<string>();
  const selected = tariffs.data?.find((t) => t.plan === plan) ?? tariffs.data?.[0];
  const price = selected ? selected.discountPrice ?? selected.price : 0;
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
    <div className="grid grid-cols-1 gap-9 lg:grid-cols-[minmax(0,20rem)_minmax(0,1fr)] lg:items-start lg:gap-12 xl:grid-cols-[minmax(0,24rem)_minmax(0,1fr)] xl:gap-14">
      <div className="space-y-6 lg:space-y-8 [@media(min-width:64rem)_and_(min-height:50rem)]:sticky [@media(min-width:64rem)_and_(min-height:50rem)]:top-12">
        <Lock sub={sub} />
        {sub && (
          <section className="mx-auto w-full max-w-md space-y-2.5 text-center">
            <h2 className="font-sans text-base font-extrabold">Ссылка на подписку</h2>
            {/* key: после перевыпуска кнопка снова пишет «Скопировать» */}
            <CopyField key={sub.url} value={sub.url} label="Ссылка на подписку" />
          </section>
        )}
      </div>
      <div className="space-y-9">
        {sub && <Actions sub={sub} reload={reload} />}
        <Trial me={me} reload={reload} />
        <section className="space-y-4">
          <div className="flex flex-wrap items-baseline justify-between gap-x-5 gap-y-1">
            <h2 className="title lg:text-2xl">{sub ? "Продлить" : "Купить подписку"}</h2>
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
            <fieldset className={`grid gap-1 rounded-[2rem] bg-panel p-1.5 ${COLUMNS[tariffs.data.length] ?? "grid-cols-3"}`}>
              <legend className="sr-only">Период подписки</legend>
              {tariffs.data.map((t) => (
                <label key={t.plan} className="relative flex min-h-13 min-w-0 cursor-pointer items-center justify-center rounded-[1.65rem] px-2 text-center text-[0.95rem] leading-tight font-black has-checked:bg-text has-checked:text-ink has-[:focus-visible]:outline-3 has-[:focus-visible]:outline-sun sm:text-base">
                  <input type="radio" name="plan" className="sr-only" checked={selected?.plan === t.plan} onChange={() => setPlan(t.plan)} />
                  <span className="min-w-0 break-words">{t.name}</span>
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
            <div className="flex items-center justify-between gap-4">
              <div className="min-w-0">
                <p className="flex flex-wrap items-baseline gap-x-3 font-display text-3xl leading-tight font-extrabold whitespace-nowrap lg:text-4xl">
                  {price}&nbsp;₽
                  {selected.discountPrice !== undefined && <s className="font-sans text-lg font-bold text-soft"><span className="sr-only">вместо </span>{selected.price}&nbsp;₽</s>}
                </p>
                <p className="muted">{perMonth(selected.plan, price)}</p>
              </div>
              <button className="btn min-h-14 !w-auto shrink-0 !px-8 lg:!px-12" disabled={busy} onClick={() => run(() => pay("subscription", selected.plan))}>
                Оплатить<span className="sr-only"> {price}&nbsp;₽</span>
              </button>
            </div>
          )}
        </section>
        <Promo me={me} onApplied={() => { reload(); tariffs.reload(); }} />
        {sub && <div className="text-center lg:text-left"><ResetTraffic disabled={busy} pay={() => pay("reset-traffic")} /></div>}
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
                  <span key={i} className={`h-3 max-w-14 flex-1 rounded-full ${i < data.devices.length ? "bg-sky" : "bg-track"}`} />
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
            <Icon name="devices" className="size-8 shrink-0 text-sky-light" />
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
      <section className="space-y-5">
        <h2 className="title lg:text-2xl">Скидка другу, дни вам</h2>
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
