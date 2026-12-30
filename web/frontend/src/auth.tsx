import { FormEvent, useState } from "react";
import { api, Config } from "./api";
import { Mascot } from "./brand";
import { Icon } from "./icons";
import { ErrorText, useAction } from "./ui";

/** Вход по коду из письма. Работает, когда настроен SMTP. */
function EmailForm({ onDone }: { onDone: () => void }) {
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [sent, setSent] = useState(false);
  const { busy, error, run } = useAction();

  const submit = (event: FormEvent) => {
    event.preventDefault();
    run(async () => {
      if (!sent) {
        await api("/auth/email/start", "POST", { email });
        setSent(true);
      } else {
        await api("/auth/email/verify", "POST", { email, code });
        onDone();
      }
    });
  };

  return (
    <form className="space-y-3" onSubmit={submit}>
      <input className="input" type="email" required placeholder="Ваш email" aria-label="Email"
             value={email} disabled={sent} onChange={(e) => setEmail(e.target.value)} />
      {sent && (
        <>
          <p className="muted">Отправили код на {email}. Проверьте и папку «Спам».</p>
          <input className="input" inputMode="numeric" autoComplete="one-time-code" maxLength={6} required autoFocus
                 placeholder="Код из письма" aria-label="Код из письма"
                 value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))} />
        </>
      )}
      <button className="btn" disabled={busy}>{sent ? "Подтвердить" : "Получить код"}</button>
      {sent && <button type="button" className="btn-secondary" onClick={() => { setSent(false); setCode(""); }}>Другой адрес</button>}
      <ErrorText error={error} />
    </form>
  );
}

function PasswordForm({ onDone }: { onDone: () => void }) {
  const [register, setRegister] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [repeat, setRepeat] = useState("");
  const { busy, error, run } = useAction();

  const submit = (event: FormEvent) => {
    event.preventDefault();
    run(async () => {
      if (register && password !== repeat) throw new Error("Пароли не совпадают");
      await api(register ? "/auth/register" : "/auth/login", "POST", { email, password });
      onDone();
    });
  };

  return (
    <form className="space-y-3" onSubmit={submit}>
      <input className="input" type="email" required placeholder="Ваш email" aria-label="Email" autoComplete="username"
             value={email} onChange={(e) => setEmail(e.target.value)} />
      <input className="input" type="password" required minLength={register ? 8 : undefined} maxLength={128}
             placeholder={register ? "Пароль, не короче 8 символов" : "Пароль"} aria-label="Пароль"
             autoComplete={register ? "new-password" : "current-password"}
             value={password} onChange={(e) => setPassword(e.target.value)} />
      {register && (
        <input className="input" type="password" required maxLength={128} placeholder="Повторите пароль"
               aria-label="Повторите пароль" autoComplete="new-password"
               value={repeat} onChange={(e) => setRepeat(e.target.value)} />
      )}
      <button className="btn" disabled={busy}>{register ? "Зарегистрироваться" : "Войти"}</button>
      <button type="button" className="btn-secondary" onClick={() => setRegister(!register)}>
        {register ? "У меня уже есть аккаунт" : "Создать аккаунт"}
      </button>
      <ErrorText error={error} />
    </form>
  );
}

export function Login({ config, onDone }: { config: Config; onDone: () => void }) {
  const [byCode, setByCode] = useState(false);
  const facts = [
    `До ${config.devicesLimit} устройств на одной подписке`,
    "3 дня бесплатно после привязки Telegram",
    // Числа те же, что в backend/services/ReferralService.py
    "Другу скидка 15%, вам 4 дня за каждый его месяц",
    "Оплата через СБП",
  ];
  return (
    <div className="grid justify-items-center gap-8 lg:grid-cols-[1fr_26rem] lg:items-center lg:gap-16">
      <section className="contents lg:block">
        <div className="order-1 text-center lg:text-left">
          <Mascot className="mx-auto h-auto w-40 sm:w-52 lg:mx-0 lg:w-[min(19rem,36vh)] short:w-40" />
          <h1 className="mt-4 text-[1.75rem] leading-tight font-extrabold sm:text-4xl lg:mt-8 lg:text-5xl short:mt-3 short:text-4xl">
            Ваш интернет под замочком
          </h1>
        </div>
        <ul className="order-3 w-full max-w-md space-y-2 lg:mt-6 lg:text-lg short:mt-4 short:space-y-1 short:text-base">
          {facts.map((fact) => (
            <li key={fact} className="flex items-start gap-3">
              <span className="mt-0.5 shrink-0 rounded-full bg-sun p-1 text-ink"><Icon name="done" className="size-4" /></span>
              {fact}
            </li>
          ))}
        </ul>
      </section>

      <div className="panel order-2 w-full max-w-md space-y-4">
        <h2 className="title">Вход и регистрация</h2>
        {config.telegram && <a className="btn-telegram" href="/api/auth/telegram/start">Войти через Telegram</a>}
        {byCode ? <EmailForm onDone={onDone} /> : <PasswordForm onDone={onDone} />}
        {config.email && (
          <button type="button" className="muted link" onClick={() => setByCode(!byCode)}>
            {byCode ? "Войти по паролю" : "Забыли пароль? Войти по коду из письма"}
          </button>
        )}
        {!config.email && <p className="muted">Забыли пароль? Если прикреплён Telegram, войдите через него и задайте новый.</p>}
        {config.botUrl && (
          <p className="muted">Уже пользуетесь ботом? <a className="link" href={config.botUrl}>Откройте его</a> и нажмите «Открыть в браузере».</p>
        )}
      </div>
    </div>
  );
}

/** Вход по одноразовой ссылке из бота. Токен в #фрагменте не попадает в логи сервера. */
export function EnterFromBot({ onDone }: { onDone: () => void }) {
  const [token] = useState(() => new URLSearchParams(location.hash.slice(1)).get("token") ?? "");
  const { busy, error, run } = useAction();
  return (
    <div className="panel mx-auto w-full max-w-md space-y-4 text-center">
      <Mascot className="mx-auto h-auto w-32" />
      <p>Нажмите кнопку, чтобы войти в кабинет.</p>
      <button className="btn" disabled={busy || !token} onClick={() => run(async () => {
        await api("/auth/bot", "POST", { token });
        onDone();
      })}>Войти</button>
      <ErrorText error={token ? error : "Ссылка неполная. Получите новую в боте."} />
    </div>
  );
}
