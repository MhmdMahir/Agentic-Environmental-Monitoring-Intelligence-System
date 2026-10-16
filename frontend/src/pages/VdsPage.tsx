import { useState, type FormEvent, type KeyboardEvent } from "react";
import { ArrowUpIcon, SparklesIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { Message, MessageContent } from "@/components/ui/message";
import {
  MessageScroller,
  MessageScrollerButton,
  MessageScrollerContent,
  MessageScrollerItem,
  MessageScrollerProvider,
  MessageScrollerViewport,
} from "@/components/ui/message-scroller";
import {
  InputGroup,
  InputGroupAddon,
  InputGroupButton,
  InputGroupTextarea,
} from "@/components/ui/input-group";

const suggestions = [
  "What can you help me with?",
  "Summarize today's sensor readings",
  "Explain how VDS works",
];

const questions = [
  { label: "What's your goal?", options: ["Learn", "Troubleshoot", "Get a summary"] },
  { label: "How much detail?", options: ["Brief", "Detailed"] },
  { label: "Preferred format?", options: ["Bullets", "Paragraph", "Table"] },
];

type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
  questionnaire?: boolean;
};

function Questionnaire({ onSubmit }: { onSubmit: (summary: string) => void }) {
  const [answers, setAnswers] = useState<string[]>([]);
  const [done, setDone] = useState(false);
  const complete = questions.every((_, i) => answers[i]);

  function submit() {
    setDone(true);
    onSubmit(questions.map((q, i) => `${q.label} ${answers[i]}`).join("\n"));
  }

  return (
    <div className="flex w-full flex-col gap-4 rounded-xl border bg-zinc-50 p-4 dark:bg-card">
      {questions.map((q, i) => (
        <fieldset key={q.label} disabled={done} className="flex flex-col gap-2">
          <legend className="mb-2 text-sm font-medium">{q.label}</legend>
          <div className="flex flex-wrap gap-2">
            {q.options.map((option) => (
              <button
                key={option}
                type="button"
                aria-pressed={answers[i] === option}
                onClick={() =>
                  setAnswers((prev) => Object.assign([...prev], { [i]: option }))
                }
                className={cn(
                  "rounded-lg border px-3 py-1.5 text-sm transition-colors hover:bg-muted disabled:pointer-events-none",
                  answers[i] === option && "border-primary bg-muted font-medium",
                )}
              >
                {option}
              </button>
            ))}
          </div>
        </fieldset>
      ))}
      <Button className="w-fit" disabled={!complete || done} onClick={submit}>
        {done ? "Submitted" : "Submit"}
      </Button>
    </div>
  );
}

// Frontend-only: no model behind this. A prompt gets a clarifying questionnaire, then a canned reply.
export default function VdsPage() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");

  function reply(message: Omit<ChatMessage, "id" | "role">) {
    setTimeout(
      () =>
        setMessages((prev) => [
          ...prev,
          { id: crypto.randomUUID(), role: "assistant", ...message },
        ]),
      600,
    );
  }

  function addUser(content: string) {
    setMessages((prev) => [
      ...prev,
      { id: crypto.randomUUID(), role: "user", content },
    ]);
  }

  function send(event?: FormEvent, text = input) {
    event?.preventDefault();
    const content = text.trim();
    if (!content) return;
    addUser(content);
    setInput("");
    reply({
      content: "Before I answer, a few quick questions:",
      questionnaire: true,
    });
  }

  function answerQuestionnaire(summary: string) {
    addUser(summary);
    reply({ content: "Thanks! This is a demo reply. A real model isn't connected yet." });
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) send(event);
  }

  return (
    <div className="mx-auto flex h-full w-full max-w-3xl flex-col gap-4 px-4 py-6 md:px-8">
      {messages.length === 0 ? (
        <div className="flex flex-1 flex-col items-center justify-center gap-3 text-center">
          <SparklesIcon className="size-8 text-muted-foreground" />
          <h1 className="font-serif text-3xl leading-snug tracking-tight">
            Hi, how can I help?
          </h1>
          <p className="text-lg text-muted-foreground">
            Ask me anything to get started.
          </p>
          <div className="mt-4 grid w-full gap-3 sm:grid-cols-3">
            {suggestions.map((question) => (
              <button
                key={question}
                type="button"
                onClick={() => send(undefined, question)}
                className="rounded-xl border bg-zinc-50 p-4 text-left text-sm transition-colors hover:bg-muted dark:bg-card dark:hover:bg-muted"
              >
                {question}
              </button>
            ))}
          </div>
        </div>
      ) : (
        <MessageScrollerProvider autoScroll defaultScrollPosition="last-anchor">
          <MessageScroller className="flex-1">
            <MessageScrollerViewport>
              <MessageScrollerContent>
                {messages.map((message) => (
                  <MessageScrollerItem
                    key={message.id}
                    messageId={message.id}
                    scrollAnchor={message.role === "user"}
                  >
                    <Message align={message.role === "user" ? "end" : "start"}>
                      <MessageContent>
                        <div
                          className={
                            message.role === "user"
                              ? "w-fit self-end rounded-2xl bg-muted px-4 py-2.5 whitespace-pre-wrap"
                              : "w-fit py-2.5 whitespace-pre-wrap"
                          }
                        >
                          {message.content}
                        </div>
                        {message.questionnaire ? (
                          <Questionnaire onSubmit={answerQuestionnaire} />
                        ) : null}
                      </MessageContent>
                    </Message>
                  </MessageScrollerItem>
                ))}
              </MessageScrollerContent>
            </MessageScrollerViewport>
            <MessageScrollerButton />
          </MessageScroller>
        </MessageScrollerProvider>
      )}

      <form onSubmit={send}>
        <InputGroup className="rounded-2xl">
          <InputGroupTextarea
            value={input}
            onChange={(event) => setInput(event.target.value)}
            onKeyDown={onKeyDown}
            placeholder="Send a message…"
            aria-label="Message"
            rows={1}
          />
          <InputGroupAddon align="block-end" className="justify-end">
            <InputGroupButton
              type="submit"
              variant="default"
              size="icon-sm"
              className="rounded-full"
              disabled={!input.trim()}
              aria-label="Send"
            >
              <ArrowUpIcon />
            </InputGroupButton>
          </InputGroupAddon>
        </InputGroup>
      </form>
    </div>
  );
}
