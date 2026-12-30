import { ReactNode, useCallback, useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { api } from "./api";

export function ErrorText({ error }: { error: string }) {
  const text = useRef<HTMLParagraphElement>(null);
  // На телефоне сообщение могло появиться под нижним меню или за краем экрана
  useEffect(() => { text.current?.scrollIntoView({ block: "nearest" }); }, [error]);
  return error
    ? <p ref={text} role="alert" className="scroll-my-4 rounded-2xl border-3 border-cheek bg-page px-4 py-2 text-sm text-[#f4f8fc]">{error}</p>
    : null;
}

export function useLoad<T>(path: string) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const reload = useCallback(() => {
    setError("");
    setLoading(true);
    api<T>(path).then(setData).catch((e: Error) => setError(e.message)).finally(() => setLoading(false));
  }, [path]);
  useEffect(reload, [reload]);
  return { data, setData, error, loading, reload };
}

/** Серая полоска на месте текста, который ещё не загрузился. */
export function Skeleton({ className }: { className: string }) {
  return <span aria-hidden="true" className={`skeleton ${className}`} />;
}

/** Заглушки вместо данных. Появляются с задержкой: при быстром ответе они бы только мелькнули. */
export function Loading({ className = "", children }: { className?: string; children: ReactNode }) {
  return (
    <div className={`loading ${className}`}>
      <span className="sr-only" role="status">Загружаем…</span>
      {children}
    </div>
  );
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
    <div className="flex gap-2">
      <input className="input" readOnly value={value} aria-label={label} onFocus={(e) => e.target.select()} />
      <button className="btn-inline" onClick={() => copy(value).then(setCopied)}>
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
