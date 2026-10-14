// Backend client. Paths are same-origin ("/admin/users"); Vite proxies them (see vite.config.ts),
// so the httponly auth cookie works without CORS. Services call this; nothing else should.
export class ApiError extends Error {
  status: number; // 0 = the request never reached the server
  detail: unknown; // the backend's `detail` field as sent: string, list (422), or undefined
  constructor(status: number, detail?: unknown) {
    super(typeof detail === "string" ? detail : `Request failed (${status})`);
    this.status = status;
    this.detail = detail;
  }
}

let onUnauthorized: (() => void) | undefined;
// AuthProvider registers this so any 401 (except from /auth/me) signs the user out.
export const setUnauthorizedHandler = (fn?: () => void) => {
  onUnauthorized = fn;
};

const init = (method: string, body?: unknown): RequestInit =>
  body === undefined
    ? { method }
    : { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };

// Resolves with an OK Response; every other outcome throws ApiError.
const request = async (method: string, url: string, body?: unknown): Promise<Response> => {
  let r: Response;
  try {
    r = await fetch(url, init(method, body));
  } catch {
    throw new ApiError(0);
  }
  if (!r.ok) {
    const detail = (await r.json().catch(() => ({}))).detail;
    if (r.status === 401 && url !== "/auth/me") onUnauthorized?.();
    throw new ApiError(r.status, detail);
  }
  return r;
};

// Parsed JSON body, or undefined for an empty one.
const json = async <T>(method: string, url: string, body?: unknown): Promise<T> => {
  const text = await (await request(method, url, body)).text();
  return (text ? JSON.parse(text) : undefined) as T;
};

export const api = {
  get: <T>(url: string) => json<T>("GET", url),
  post: <T = void>(url: string, body?: unknown) => json<T>("POST", url, body),
  put: <T = void>(url: string, body?: unknown) => json<T>("PUT", url, body),
  del: <T = void>(url: string) => json<T>("DELETE", url),
  // Raw Response for streaming (/chat/stream). Still throws ApiError on a non-OK status.
  stream: (url: string, body?: unknown) => request("POST", url, body),
};

// --- Temporary: old Response-returning client. Each feature task migrates off it; Task 6 deletes it. ---
export const apiRaw = {
  get: (url: string) => fetch(url, init("GET")),
  post: (url: string, body?: unknown) => fetch(url, init("POST", body)),
  put: (url: string, body?: unknown) => fetch(url, init("PUT", body)),
  del: (url: string) => fetch(url, init("DELETE")),
};

export const errorDetail = async (r: Response, fallback: string) => {
  const d = (await r.json().catch(() => ({}))).detail;
  return typeof d === "string" ? d : fallback;
};
