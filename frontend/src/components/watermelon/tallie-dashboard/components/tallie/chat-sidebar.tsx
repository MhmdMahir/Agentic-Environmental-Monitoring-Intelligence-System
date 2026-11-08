import { useState } from "react";
import { XIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Chat } from "@/components/ui/chat";
import type { Message } from "@/components/ui/chat-message";
import { cn } from "@/lib/utils";

export function ChatSidebar({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  // New per page load, so a refresh starts a fresh conversation on the server too.
  const [chatId] = useState(() => crypto.randomUUID());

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
    const show = (content: string) =>
      setMessages((m) =>
        m.some((x) => x.id === replyId)
          ? m.map((x) => (x.id === replyId ? { ...x, content } : x))
          : [...m, { id: replyId, role: "assistant", content }],
      );
    try {
      const r = await fetch("/chat/stream", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text, chat_id: chatId }),
      });
      if (r.status === 401) reply = "Please log in again.";
      else if (r.ok) {
        const reader = r.body!.getReader();
        const decoder = new TextDecoder();
        let chunk = await reader.read();
        while (!chunk.done) {
          reply += decoder.decode(chunk.value, { stream: true });
          show(reply);
          chunk = await reader.read();
        }
      }
    } catch {
      // keep whatever streamed before the failure
    }
    show(reply || "Something went wrong. Try again.");
    setSending(false);
  };

  return (
    <aside
      aria-hidden={!open}
      inert={!open}
      className={cn(
        "hidden shrink-0 overflow-hidden border-l transition-[width] duration-200 md:block",
        open ? "w-88" : "w-0 border-l-0",
      )}
    >
      <div className="flex h-full w-88 flex-col">
        <div className="flex h-16 shrink-0 items-center justify-between border-b px-4 md:h-20">
          <h2 className="text-sm font-medium">Assistant</h2>
          <Button
            type="button"
            variant="ghost"
            size="icon"
            aria-label="Close chat"
            onClick={onClose}
          >
            <XIcon />
          </Button>
        </div>

        <Chat
          className="min-h-0 flex-1 p-3"
          messages={messages}
          input={input}
          handleInputChange={(e) => setInput(e.target.value)}
          handleSubmit={(e) => {
            e?.preventDefault?.();
            send(input);
          }}
          isGenerating={sending}
        />
      </div>
    </aside>
  );
}
