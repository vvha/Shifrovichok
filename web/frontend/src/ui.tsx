import { useCallback, useEffect, useState } from "react";
import { api } from "./api";

export function ErrorText({ error }: { error: string }) {
  return error ? <p role="alert" className="text-sm text-red-600 dark:text-red-400">{error}</p> : null;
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
  return { busy, error, run };
}

export function CopyField({ value, label }: { value: string; label: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <div className="space-y-2">
      <input className="input text-sm" readOnly value={value} aria-label={label} onFocus={(e) => e.target.select()} />
      <button className="btn-secondary" onClick={() => navigator.clipboard.writeText(value).then(() => setCopied(true))}>
        {copied ? "Скопировано" : "Скопировать"}
      </button>
    </div>
  );
}
