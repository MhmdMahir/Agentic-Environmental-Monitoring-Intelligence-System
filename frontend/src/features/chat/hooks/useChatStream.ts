import { useState } from "react";
import type { Message } from "@/components/ui/chat-message";
import { errorMessage } from "@/lib/errors";
import * as chat from "../services/chatService";

export function useChatStream() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);

  const send = async (text: string) => {
    text = text.trim();
    if (!text || sending) return;
    const id = () => crypto.randomUUID();
    const replyId = id();
    setMessages((m) => [...m, { id: id(), role: "user", content: text }]);
    setInput("");
    setSending(true);
    // The reply bubble is created on the first chunk, so the typing indicator shows until then.
    let reply = "";
    let failure = "";
    const show = (content: string) =>
      setMessages((m) =>
        m.some((x) => x.id === replyId)
          ? m.map((x) => (x.id === replyId ? { ...x, content } : x))
          : [...m, { id: replyId, role: "assistant", content }],
      );
    try {
      const r = await chat.stream(text);
      const reader = r.body!.getReader();
      const decoder = new TextDecoder();
      let chunk = await reader.read();
      while (!chunk.done) {
        reply += decoder.decode(chunk.value, { stream: true });
        show(reply);
        chunk = await reader.read();
      }
    } catch (e) {
      // keep whatever streamed before the failure; a 401 has already signed the user out
      failure = errorMessage(e, "");
    }
    show(reply || failure || "Something went wrong. Try again.");
    setSending(false);
  };

  return { messages, input, setInput, sending, send };
}
