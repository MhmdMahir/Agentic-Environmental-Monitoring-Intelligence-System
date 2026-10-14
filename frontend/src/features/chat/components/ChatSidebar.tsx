import { XIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Chat } from "@/components/ui/chat";
import { cn } from "@/lib/utils";
import { useChatStream } from "../hooks/useChatStream";

export function ChatSidebar({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  const { messages, input, setInput, sending, send } = useChatStream();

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
