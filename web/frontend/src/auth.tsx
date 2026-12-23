import { FormEvent, useState } from "react";
import { api, Config } from "./api";
import { ErrorText, useAction } from "./ui";

/** Вход по коду из письма. С attach=true привязывает почту к уже открытому аккаунту. */
export function EmailForm({ attach = false, onDone }: { attach?: boolean; onDone: () => void }) {
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [sent, setSent] = useState(false);
  const { busy, error, run } = useAction();

  const submit = (event: FormEvent) => {
    event.preventDefault();
    run(async () => {
      if (!sent) {
        await api("/auth/email/start", "POST", { email, attach });
        setSent(true);
      } else {
        await api("/auth/email/verify", "POST", { email, code, attach });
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

export function Login({ config, onDone }: { config: Config; onDone: () => void }) {
  return (
    <div className="card space-y-4">
      <h2 className="text-lg font-semibold">Вход и регистрация</h2>
      {config.telegram && <a className="btn-telegram" href="/api/auth/telegram/start">Войти через Telegram</a>}
      {config.email && <EmailForm onDone={onDone} />}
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
