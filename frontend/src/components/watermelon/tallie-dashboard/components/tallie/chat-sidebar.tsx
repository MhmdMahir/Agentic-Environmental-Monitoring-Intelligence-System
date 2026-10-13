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

  const send = async (text: string) => {
    text = text.trim();
    if (!text || sending) return;
    const id = () => crypto.randomUUID();
    setMessages((m) => [...m, { id: id(), role: "user", content: text }]);
    setInput("");
    setSending(true);
    let reply = "Something went wrong. Try again.";
    try {
      const r = await fetch("/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text }),
      });
      if (r.ok) reply = (await r.json()).reply;
      else if (r.status === 401) reply = "Please log in again.";
    } catch {
      // keep the generic error reply
    }
    setMessages((m) => [...m, { id: id(), role: "assistant", content: reply }]);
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
