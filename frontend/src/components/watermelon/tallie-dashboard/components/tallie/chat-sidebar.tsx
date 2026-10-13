import { useEffect, useRef, useState } from "react";
import { SendIcon, XIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { cn } from "@/lib/utils";

type Message = { role: "user" | "bot"; text: string };

export function ChatSidebar({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [draft, setDraft] = useState("");
  const [sending, setSending] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "end" });
  }, [messages, sending]);

  const send = async () => {
    const text = draft.trim();
    if (!text || sending) return;
    setMessages((m) => [...m, { role: "user", text }]);
    setDraft("");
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
    setMessages((m) => [...m, { role: "bot", text: reply }]);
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

        <div className="flex-1 space-y-3 overflow-y-auto p-4">
          {messages.length === 0 && (
            <p className="text-sm text-muted-foreground">
              Ask me anything about your environment data.
            </p>
          )}
          {messages.map((m, i) => (
            <div
              key={i}
              className={cn(
                "max-w-[85%] whitespace-pre-wrap rounded-lg px-3 py-2 text-sm",
                m.role === "user"
                  ? "ml-auto bg-primary text-primary-foreground"
                  : "bg-secondary",
              )}
            >
              {m.text}
            </div>
          ))}
          {sending && (
            <div className="w-fit rounded-lg bg-secondary px-3 py-2 text-sm text-muted-foreground">
              Thinking…
            </div>
          )}
          <div ref={endRef} />
        </div>

        <form
          className="flex shrink-0 items-end gap-2 border-t p-3"
          onSubmit={(e) => {
            e.preventDefault();
            send();
          }}
        >
          <Textarea
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                send();
              }
            }}
            rows={1}
            placeholder="Message"
            aria-label="Chat message"
            className="min-h-9 resize-none"
          />
          <Button type="submit" size="icon" aria-label="Send" disabled={sending}>
            <SendIcon />
          </Button>
        </form>
      </div>
    </aside>
  );
}
