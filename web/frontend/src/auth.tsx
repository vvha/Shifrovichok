import { FormEvent, useState } from "react";
import { api, Config } from "./api";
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
  return (
    <div className="card space-y-4">
      <h2 className="text-lg font-semibold">Вход и регистрация</h2>
      {config.telegram && <a className="btn-telegram" href="/api/auth/telegram/start">Войти через Telegram</a>}
      {byCode ? <EmailForm onDone={onDone} /> : <PasswordForm onDone={onDone} />}
      {config.email && (
        <button type="button" className="muted cursor-pointer underline" onClick={() => setByCode(!byCode)}>
          {byCode ? "Войти по паролю" : "Забыли пароль? Войти по коду из письма"}
        </button>
      )}
      {!config.email && <p className="muted">Забыли пароль? Если прикреплён Telegram, войдите через него и задайте новый.</p>}
      {config.botUrl && (
        <p className="muted">Уже пользуетесь ботом? <a className="underline" href={config.botUrl}>Откройте его</a> и нажмите «Личный кабинет».</p>
      )}
    </div>
  );
}

/** Вход по одноразовой ссылке из бота. Токен в #фрагменте не попадает в логи сервера. */
export function EnterFromBot({ onDone }: { onDone: () => void }) {
  const [token] = useState(() => new URLSearchParams(location.hash.slice(1)).get("token") ?? "");
  const { busy, error, run } = useAction();
  return (
    <div className="card space-y-4">
      <p>Нажмите кнопку, чтобы войти в кабинет.</p>
      <button className="btn" disabled={busy || !token} onClick={() => run(async () => {
        await api("/auth/bot", "POST", { token });
        onDone();
      })}>Войти</button>
      <ErrorText error={token ? error : "Ссылка неполная. Получите новую в боте."} />
    </div>
  );
}
