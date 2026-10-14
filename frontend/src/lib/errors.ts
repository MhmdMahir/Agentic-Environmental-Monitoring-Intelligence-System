import { toast } from "sonner";
import { ApiError } from "./api";

// FastAPI 422s send a list of { loc: [...], msg } objects; turn them into one sentence.
const flatten422 = (detail: unknown): string | undefined => {
  if (!Array.isArray(detail)) return undefined;
  const parts = detail
    .map((d) => {
      if (typeof d?.msg !== "string") return undefined;
      const field = Array.isArray(d.loc) ? d.loc.filter((x: unknown) => x !== "body").join(".") : "";
      return field ? `${field}: ${d.msg}` : d.msg;
    })
    .filter(Boolean);
  return parts.length ? parts.join("; ") : undefined;
};

// The one place a status becomes user-facing text. Returns "" for 401: the redirect is the response.
export function errorMessage(e: unknown, fallback: string): string {
  if (!(e instanceof ApiError)) return fallback;
  const text = typeof e.detail === "string" ? e.detail : undefined;
  if (e.status === 401) return "";
  if (e.status === 0) return "Can't reach the server";
  if (e.status >= 500) return "Something went wrong. Try again.";
  if (e.status === 403) return text ?? "You don't have access";
  if (e.status === 422) return flatten422(e.detail) ?? text ?? fallback;
  return text ?? fallback;
}

export function toastError(e: unknown, fallback: string) {
  const message = errorMessage(e, fallback);
  if (message) toast.error(message);
}
