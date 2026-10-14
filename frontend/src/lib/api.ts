// Thin fetch wrapper for the backend. Paths are same-origin ("/admin/users"); Vite proxies them
// (see vite.config.ts), so the httponly auth cookie works without CORS.
// Returns the raw Response so callers keep their own r.ok / r.status handling.
// ponytail: no global 401 redirect on purpose; /auth/me and /chat/stream treat 401 as a normal answer.
const send = (method: string, url: string, body?: unknown) =>
  fetch(
    url,
    body === undefined
      ? { method }
      : { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) },
  );

export const api = {
  get: (url: string) => send("GET", url),
  post: (url: string, body?: unknown) => send("POST", url, body),
  put: (url: string, body?: unknown) => send("PUT", url, body),
  del: (url: string) => send("DELETE", url),
};

// FastAPI sends a list of objects for 422 validation errors; only plain-string details can render.
export const errorDetail = async (r: Response, fallback: string) => {
  const d = (await r.json().catch(() => ({}))).detail;
  return typeof d === "string" ? d : fallback;
};
