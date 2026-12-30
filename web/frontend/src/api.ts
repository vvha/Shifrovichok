export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

// По заголовку сервер отличает сессию Mini App от сессии браузера
const mode: Record<string, string> = {};
export const useTelegramSession = () => { mode["X-Telegram"] = "1"; };

export async function api<T = unknown>(path: string, method = "GET", body?: unknown): Promise<T> {
  const response = await fetch(`/api${path}`, {
    method,
    headers: { "X-Cabinet": "1", ...mode, ...(body ? { "Content-Type": "application/json" } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new ApiError(response.status, typeof data.detail === "string" ? data.detail : "Что-то пошло не так");
  }
  return data as T;
}

export interface Config {
  email: boolean; telegram: boolean; devicesLimit: number; botUrl: string | null;
  supportEmail: string | null; supportUrl: string | null;
}
export interface Me {
  clientId: number; tgId: number | null; email: string | null; hasPassword: boolean;
  subscription: { url: string; expireAt: string; isActive: boolean } | null;
  trial: "available" | "need_telegram" | "used";
}
// discountPrice и discountPercent приходят, только когда клиенту положена скидка
export interface Tariff {
  plan: string; price: number; name: string; discountPrice?: number; discountPercent?: number;
  discountSource?: "referral" | "promo"; promoCode?: string;
}
export interface Device {
  hwid: string; platform: string | null; osVersion: string | null; deviceModel: string | null;
  app: string | null; createdAt: string;
}
export interface Payment {
  id: number; price: number; status: string; type: string; plan: string | null;
  currency: string; system: string; date: string;
}
export interface Referrals {
  invited: number; paid: number; active: number; earned_days: number; pending_days: number;
  days_per_month: number; discount_percent: number;
  link: string | null; needTelegram: boolean;
}
