import { ReactNode, useCallback, useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { api } from "./api";

export function ErrorText({ error }: { error: string }) {
  const text = useRef<HTMLParagraphElement>(null);
  // На телефоне сообщение могло появиться под нижним меню или за краем экрана
  useEffect(() => { text.current?.scrollIntoView({ block: "nearest" }); }, [error]);
  return error
    ? <p ref={text} role="alert" className="scroll-my-4 rounded-3xl border-2 border-cheek bg-page px-5 py-2.5 text-sm text-text">{error}</p>
    : null;
}

export function useLoad<T>(path: string) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  const reload = useCallback(() => {
    setError("");
    api<T>(path).then(setData).catch((e: Error) => setError(e.message));
  }, [path]);
  useEffect(reload, [reload]);
  return { data, setData, error, reload };
}

/** Оборачивает действие кнопки: не даёт нажать дважды и показывает ошибку. */
export function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const run = async (action: () => Promise<unknown>) => {
    setBusy(true);
    setError("");
    try { await action(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  };
  return { busy, error, setError, run };
}

/** Во фрейме веб-версии Telegram новый способ копирования может быть запрещён, тогда копируем по-старому. */
export async function copy(value: string) {
  try {
    await navigator.clipboard.writeText(value);
    return true;
  } catch {
    const field = document.createElement("textarea");
    field.value = value;
    document.body.append(field);
    field.select();
    const done = document.execCommand("copy");
    field.remove();
    return done;
  }
}

export function CopyField({ value, label }: { value: string; label: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <div className="flex rounded-full bg-(--field) p-1 has-[input:focus-visible]:outline-3 has-[input:focus-visible]:outline-text">
      <input className="min-h-11 w-full min-w-0 bg-transparent pr-2 pl-4 outline-none" readOnly value={value} aria-label={label} onFocus={(e) => e.target.select()} />
      <button className="min-h-11 shrink-0 cursor-pointer rounded-full bg-raised px-4 text-sm font-black hover:bg-[#28608f] sm:text-base" onClick={() => copy(value).then(setCopied)}>
        {copied ? "Скопировано" : "Скопировать"}
      </button>
    </div>
  );
}

interface ConfirmProps {
  title: string; children: ReactNode; confirm: string; busy: boolean; error: string;
  onConfirm: () => void; onClose: () => void;
}

/** Окно подтверждения. Фокус внутри окна, Esc и фон страницы берёт на себя сам браузер. */
export function ConfirmDialog({ title, children, confirm, busy, error, onConfirm, onClose }: ConfirmProps) {
  const dialog = useRef<HTMLDialogElement>(null);
  const cancel = useRef<HTMLButtonElement>(null);
  const titleId = useId();
  useLayoutEffect(() => {
    const element = dialog.current!;
    element.showModal();
    // Случайный Enter должен отменить действие, а не выполнить его
    cancel.current?.focus();
    return () => element.close();
  }, []);
  const close = () => { if (!busy) onClose(); };

  return (
    <dialog ref={dialog} aria-labelledby={titleId}
            className="panel m-auto text-left max-h-[calc(100dvh-2rem)] w-[calc(100%-2rem)] max-w-md overflow-y-auto backdrop:bg-[#010c17]/75"
            onCancel={(event) => { event.preventDefault(); close(); }}
            onClick={(event) => {
              // Нажатие на фон приходит самому окну, но мимо его прямоугольника
              const box = event.currentTarget.getBoundingClientRect();
              const { clientX: x, clientY: y, target } = event;
              if (target === event.currentTarget && (x < box.left || x > box.right || y < box.top || y > box.bottom)) close();
            }}>
      <div className="space-y-4">
        <h2 id={titleId} className="title">{title}</h2>
        {children}
        <ErrorText error={error} />
        <div className="space-y-4">
          <button className="btn" disabled={busy} onClick={onConfirm}>{confirm}</button>
          <button ref={cancel} className="btn-secondary" disabled={busy} onClick={close}>Отмена</button>
        </div>
      </div>
    </dialog>
  );
}
