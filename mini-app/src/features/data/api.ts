import { telegram } from "@/lib/telegram";

export const CODE = {
  UNREACHABLE: 0,
  BROKEN: 1000,
  SIGNED_OUT: 2000,
  WRONG_KEYS: 2001,
  PASSWORD_SET: 2006,
  GONE: 3000,
  NO_MEMORY: 3003,
};
const SECOND = 1000;
const USUAL_MS = 20 * SECOND;
const SLOW_MS = 300 * SECOND;

/** What went wrong, in words that can be shown. */
export class ApiError extends Error {
  constructor(
    readonly code: number,
    message: string,
  ) {
    super(message);
  }
}
interface Refusal {
  code: number;
  messages: string[];
}

async function refusalOf(response: Response) {
  const list = (await response.json().catch(() => [])) as Refusal[];
  const first = Array.isArray(list) ? list[0] : undefined;
  return first
    ? new ApiError(first.code, first.messages[0] ?? "Something broke. Try again.")
    : new ApiError(CODE.UNREACHABLE, "Ghost does not answer right now");
}

async function call(path: string, options: RequestInit, wait = USUAL_MS): Promise<Response> {
  const proof = telegram()?.initData;
  const headers = new Headers(options.headers);
  if (proof) headers.set("X-Telegram-Init-Data", proof);
  let response: Response;
  try {
    response = await fetch(path, { ...options, headers, signal: AbortSignal.timeout(wait) });
  } catch {
    const text = navigator.onLine
      ? "Ghost does not answer right now"
      : "That did not go through: no internet";
    throw new ApiError(CODE.UNREACHABLE, text);
  }
  if (!response.ok) throw await refusalOf(response);
  return response;
}

const answerOf = async <T>(response: Response) =>
  (response.status === 204 ? undefined : await response.json()) as T;

export const get = async <T>(path: string, wait?: number) =>
  answerOf<T>(await call(path, {}, wait));
export const post = async <T = undefined>(path: string, body: object = {}) =>
  answerOf<T>(
    await call(path, {
      method: "POST",
      body: JSON.stringify(body),
      headers: { "Content-Type": "application/json" },
    }),
  );
/** A file or a recording, as it is. */
export const upload = async <T = undefined>(path: string, body: Blob) =>
  answerOf<T>(await call(path, { method: "POST", body }, SLOW_MS));

export const taskPath = (id: string, what: string) =>
  `/api/tasks/${encodeURIComponent(id)}/${what}`;
