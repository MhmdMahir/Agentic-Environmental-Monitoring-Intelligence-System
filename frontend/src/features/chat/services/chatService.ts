import { api } from "@/lib/api";

// Streams the reply as plain text chunks.
export const stream = (message: string) => api.stream("/chat/stream", { message });
