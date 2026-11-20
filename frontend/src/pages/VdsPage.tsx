import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { ArrowUpIcon, CheckIcon, CircleCheckIcon, CircleXIcon, FlaskConicalIcon, LoaderCircleIcon, PlusIcon, SparklesIcon, Trash2Icon, TriangleAlertIcon } from "lucide-react";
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

// Backend: backend/src/vds/router.py. The agent behind it: backend/vds/HYPOTHESIS_AGENT.md.
const suggestions = [
  "What will PM2.5 be at KLCC tomorrow?",
  "Forecast pm1 for Mont Kiara for the next 6 hours",
  "Can we predict PM2.5 at TTDI 3 hours ahead?",
];

type ChatSummary = { id: string; title: string; state: string; updated_at: string };
type ChatMessage = { role: "user" | "assistant"; content: string };
// GET /vds/chats/{id}/runs: one training job per approved config, status read from MLflow (backend/vds/tasks.py).
type Run = {
  model_name: string;
  run_id: string;
  status: "queued" | "running" | "done" | "failed";
  stage: string | null;
  error: string | null;
  error_model: number | null;
  error_baseline: number | null;
};

const json = (method: string, body?: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: body === undefined ? undefined : JSON.stringify(body),
});

async function api<T>(url: string, init?: RequestInit): Promise<T> {
  const r = await fetch(url, init);
  if (!r.ok) {
    const detail = await r.json().then((b) => b.detail, () => null);
    throw new Error(typeof detail === "string" ? detail : `Request failed (${r.status})`);
  }
  return r.status === 204 ? (undefined as T) : r.json();
}

// The agent replies in plain text (backend/vds/hypothesis.py, build()). Its card is a fixed template:
//   "We believe   : …\nusing        : …\n…"  and a blocked draft is  "title\n  blocked: reason".
// ponytail: parsed here so stored chats render too; send structured cards from the API if the template grows.
type Block =
  | { kind: "card"; title: string; rows: [string, string][] }
  | { kind: "blocked"; title: string; reason: string }
  | { kind: "text"; text: string };

const LABELS: Record<string, string> = {
  using: "Using",
  "better than": "Better than",
  because: "Why",
  "success =": "Success means",
  warnings: "Warnings",
};

function parseReply(text: string): Block[] {
  return text.split("\n\n").map((block): Block => {
    const lines = block.split("\n");
    if (lines[0].startsWith("We believe")) {
      const fields = lines.map((line) => {
        const at = line.indexOf(":");
        return [line.slice(0, at).trim(), line.slice(at + 1).trim()] as [string, string];
      });
      return {
        kind: "card",
        title: fields[0][1],
        rows: fields.slice(1).map(([label, value]) => [LABELS[label] ?? label, value]),
      };
    }
    if (lines[1]?.trim().startsWith("blocked:")) {
      return { kind: "blocked", title: lines[0], reason: lines[1].trim().slice("blocked:".length).trim() };
    }
    return { kind: "text", text: block };
  });
}

function HypothesisCard({ block, onApprove }: { block: Extract<Block, { kind: "card" }>; onApprove?: () => void }) {
  return (
    <div className="flex w-full flex-col gap-4 rounded-xl border bg-zinc-50 p-4 dark:bg-card">
      <div className="flex items-start gap-3">
        <FlaskConicalIcon className="mt-0.5 size-5 shrink-0 text-muted-foreground" aria-hidden="true" />
        <div>
          <p className="text-xs font-medium tracking-wide text-muted-foreground uppercase">Hypothesis</p>
          <p className="font-medium">We believe {block.title}</p>
        </div>
      </div>
      <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 text-sm">
        {block.rows.map(([label, value]) => (
          <div key={label} className="contents">
            <dt className={cn("text-muted-foreground", label === "Warnings" && "text-amber-600 dark:text-amber-400")}>
              {label}
            </dt>
            <dd className={cn(label === "Warnings" && "text-amber-600 dark:text-amber-400")}>{value}</dd>
          </div>
        ))}
      </dl>
      {onApprove ? (
        <Button className="w-fit gap-2" onClick={onApprove}>
          <CheckIcon className="size-4" /> Looks good, save it
        </Button>
      ) : null}
    </div>
  );
}

function BlockedCard({ block }: { block: Extract<Block, { kind: "blocked" }> }) {
  return (
    <div className="flex w-full gap-3 rounded-xl border border-amber-500/40 bg-amber-500/5 p-4">
      <TriangleAlertIcon className="mt-0.5 size-5 shrink-0 text-amber-600 dark:text-amber-400" aria-hidden="true" />
      <div className="text-sm">
        <p className="font-medium">Can't forecast {block.title}</p>
        <p className="mt-1 text-muted-foreground">{block.reason}</p>
      </div>
    </div>
  );
}

function TrainingCard({ run }: { run: Run }) {
  const busy = run.status === "queued" || run.status === "running";
  const beat = run.error_model !== null && run.error_baseline !== null && run.error_model < run.error_baseline;
  const Icon = busy ? LoaderCircleIcon : run.status === "failed" ? CircleXIcon : CircleCheckIcon;
  return (
    <div className="flex w-full gap-3 rounded-xl border bg-zinc-50 p-4 dark:bg-card">
      <Icon
        className={cn(
          "mt-0.5 size-5 shrink-0",
          busy && "animate-spin text-muted-foreground",
          run.status === "failed" && "text-destructive",
          run.status === "done" && (beat ? "text-emerald-600 dark:text-emerald-400" : "text-amber-600 dark:text-amber-400"),
        )}
        aria-hidden="true"
      />
      <div className="text-sm">
        <p className="font-medium">{run.model_name}</p>
        <p className="mt-1 text-muted-foreground">
          {run.status === "queued" && "Queued: waiting for the training worker"}
          {run.status === "running" && `Training: ${run.stage ?? "starting"}`}
          {run.status === "failed" && `Training failed: ${run.error ?? "unknown error"}`}
          {run.status === "done" &&
            (run.error_model !== null && run.error_baseline !== null
              ? `Ready. Typical error ${run.error_model.toFixed(1)} vs ${run.error_baseline.toFixed(1)} for "same as now". ` +
                (beat ? "Beat the simple guess." : "Didn't beat the simple guess.")
              : "Ready.")}
        </p>
      </div>
    </div>
  );
}

export default function VdsPage() {
  const [chats, setChats] = useState<ChatSummary[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [state, setState] = useState("new");
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  // Bumped whenever the user switches view, so a reply that arrives late can't land in the wrong chat.
  const view = useRef(0);
  const [confirming, setConfirming] = useState<{ id: string; title: string } | null>(null);
  const dialogRef = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    if (confirming) dialogRef.current?.showModal();
    else dialogRef.current?.close();
  }, [confirming]);

  const refreshChats = () =>
    api<ChatSummary[]>("/vds/chats").then(setChats, (e: Error) => setError(e.message));

  useEffect(() => {
    refreshChats();
  }, []);

  function newChat() {
    view.current++;
    setActiveId(null);
    setMessages([]);
    setState("new");
    setError("");
  }

  async function openChat(id: string) {
    setError("");
    const mine = ++view.current;
    try {
      const chat = await api<{ messages: ChatMessage[]; state: string }>(`/vds/chats/${id}`);
      if (mine !== view.current) return;
      setActiveId(id);
      setMessages(chat.messages);
      setState(chat.state);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  async function deleteChat(id: string) {
    try {
      await api(`/vds/chats/${id}`, { method: "DELETE" });
      if (id === activeId) newChat();
      refreshChats();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  async function send(event?: FormEvent, text = input) {
    event?.preventDefault();
    const content = text.trim();
    if (!content || sending) return;
    setError("");
    setSending(true);
    setInput("");
    setMessages((prev) => [...prev, { role: "user", content }]);
    const mine = view.current;
    let id = activeId;
    try {
      // Like Claude: "New chat" only clears the screen; the chat is created on its first message.
      id ??= (await api<{ id: string }>("/vds/chats", json("POST"))).id;
      if (mine === view.current) setActiveId(id);
      const r = await api<{ reply: string; state: string }>(
        `/vds/chats/${id}/messages`,
        json("POST", { text: content }),
      );
      if (mine !== view.current) return; // user moved on; the reply is saved and shows when they reopen it
      setMessages((prev) => [...prev, { role: "assistant", content: r.reply }]);
      setState(r.state);
    } catch (e) {
      if (mine !== view.current) return;
      const message = (e as Error).message;
      if (id && /another tab|finished/.test(message)) {
        await openChat(id); // the server copy is newer: show it instead of our stale view
        setError(message);
        return;
      }
      // The backend didn't save this turn, so take the message back and let the user retry.
      setMessages((prev) => prev.slice(0, -1));
      setInput(content);
      setError(message);
    } finally {
      setSending(false);
      refreshChats();
    }
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) send(event);
  }

  const [runsOf, setRunsOf] = useState<{ chat: string; runs: Run[] }>({ chat: "", runs: [] });

  // A finished chat shows its training jobs; poll every 5 s until none is queued or running.
  // The cleanup stops the poll when the user switches chats, so a late response can't land in another chat.
  useEffect(() => {
    if (state !== "done" || !activeId) return;
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;
    const tick = () =>
      api<Run[]>(`/vds/chats/${activeId}/runs`).then(
        (r) => {
          if (stopped) return;
          setRunsOf({ chat: activeId, runs: r });
          if (r.some((x) => x.status === "queued" || x.status === "running")) timer = setTimeout(tick, 5000);
        },
        (e: Error) => !stopped && setError(e.message),
      );
    tick();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [activeId, state]);

  const done = state === "done";
  const runs = done && runsOf.chat === activeId ? runsOf.runs : [];

  return (
    <div className="flex h-full w-full">
      <aside className="hidden w-60 shrink-0 flex-col gap-2 border-r p-3 md:flex">
        <Button variant="outline" className="justify-start gap-2" onClick={newChat}>
          <PlusIcon className="size-4" /> New chat
        </Button>
        <nav aria-label="VDS chats" className="flex flex-col gap-0.5 overflow-y-auto">
          {chats.map((chat) => (
            <div
              key={chat.id}
              className={cn(
                "group flex items-center rounded-lg text-sm hover:bg-muted",
                chat.id === activeId && "bg-muted font-medium",
              )}
            >
              <button
                type="button"
                onClick={() => openChat(chat.id)}
                className="min-w-0 flex-1 truncate px-3 py-2 text-left"
                aria-current={chat.id === activeId ? "page" : undefined}
              >
                {chat.title || "New chat"}
              </button>
              <button
                type="button"
                onClick={() => setConfirming({ id: chat.id, title: chat.title })}
                className="mr-1 rounded p-1.5 text-muted-foreground opacity-0 hover:text-foreground focus:opacity-100 group-hover:opacity-100"
                aria-label={`Delete ${chat.title || "chat"}`}
              >
                <Trash2Icon className="size-3.5" />
              </button>
            </div>
          ))}
        </nav>
      </aside>

      <div className="mx-auto flex h-full w-full max-w-3xl flex-col gap-4 px-4 py-6 md:px-8">
        {/* Narrow screens: the sidebar is hidden, so past chats live in a native select. */}
        <div className="flex gap-2 md:hidden">
          <select
            aria-label="VDS chats"
            value={activeId ?? ""}
            onChange={(event) => (event.target.value ? openChat(event.target.value) : newChat())}
            className="min-w-0 flex-1 truncate rounded-lg border bg-background px-3 py-2 text-sm"
          >
            <option value="">New chat</option>
            {chats.map((chat) => (
              <option key={chat.id} value={chat.id}>
                {chat.title || "New chat"}
              </option>
            ))}
          </select>
          <Button variant="outline" size="icon" onClick={newChat} aria-label="New chat">
            <PlusIcon className="size-4" />
          </Button>
          {activeId ? (
            <Button
              variant="outline"
              size="icon"
              onClick={() =>
                setConfirming({
                  id: activeId,
                  title: chats.find((chat) => chat.id === activeId)?.title ?? "",
                })
              }
              aria-label="Delete this chat"
            >
              <Trash2Icon className="size-4" />
            </Button>
          ) : null}
        </div>
        {messages.length === 0 ? (
          <div className="flex flex-1 flex-col items-center justify-center gap-3 text-center">
            <SparklesIcon className="size-8 text-muted-foreground" />
            <h1 className="font-serif text-3xl leading-snug tracking-tight">
              What should we forecast?
            </h1>
            <p className="text-lg text-muted-foreground">
              Ask a forecast question and I'll turn it into a hypothesis you can train.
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
                  {[...messages, ...(sending ? [{ role: "assistant", content: "Thinking…" } as const] : [])].map(
                    (message, i) => (
                      <MessageScrollerItem
                        key={`${activeId}-${i}`}
                        messageId={`${activeId}-${i}`}
                        scrollAnchor={message.role === "user"}
                      >
                        <Message align={message.role === "user" ? "end" : "start"}>
                          <MessageContent>
                            {message.role === "user" ? (
                              <div className="w-fit self-end rounded-2xl bg-muted px-4 py-2.5 whitespace-pre-wrap">
                                {message.content}
                              </div>
                            ) : (
                              <div className="flex w-full flex-col gap-3 py-2.5">
                                {parseReply(message.content).map((block, j) =>
                                  block.kind === "card" ? (
                                    <HypothesisCard
                                      key={j}
                                      block={block}
                                      // Only the latest card can be approved, and only while the chat is in review.
                                      onApprove={
                                        state === "review" && !sending && i === messages.length - 1
                                          ? () => send(undefined, "looks good")
                                          : undefined
                                      }
                                    />
                                  ) : block.kind === "blocked" ? (
                                    <BlockedCard key={j} block={block} />
                                  ) : (
                                    <div
                                      key={j}
                                      className={cn(
                                        "w-fit whitespace-pre-wrap",
                                        sending && i === messages.length && "text-muted-foreground",
                                      )}
                                    >
                                      {block.text}
                                    </div>
                                  ),
                                )}
                              </div>
                            )}
                          </MessageContent>
                        </Message>
                      </MessageScrollerItem>
                    ),
                  )}
                </MessageScrollerContent>
              </MessageScrollerViewport>
              <MessageScrollerButton />
            </MessageScroller>
          </MessageScrollerProvider>
        )}

        {error ? (
          <p role="alert" className="text-sm text-destructive">
            {error}
          </p>
        ) : null}

        {runs.length ? (
          <div className="flex flex-col gap-2">
            {runs.map((run) => (
              <TrainingCard key={run.run_id} run={run} />
            ))}
          </div>
        ) : null}

        {done ? (
          <div className="flex items-center justify-between rounded-2xl border p-3 text-sm text-muted-foreground">
            This hypothesis is saved. Start a new chat for another one.
            <Button size="sm" onClick={newChat}>
              New chat
            </Button>
          </div>
        ) : (
          <form onSubmit={send}>
            <InputGroup className="rounded-2xl">
              <InputGroupTextarea
                value={input}
                onChange={(event) => setInput(event.target.value)}
                onKeyDown={onKeyDown}
                placeholder="Ask a forecast question…"
                aria-label="Message"
                rows={1}
              />
              <InputGroupAddon align="block-end" className="justify-end">
                <InputGroupButton
                  type="submit"
                  variant="default"
                  size="icon-sm"
                  className="rounded-full"
                  disabled={!input.trim() || sending}
                  aria-label="Send"
                >
                  <ArrowUpIcon />
                </InputGroupButton>
              </InputGroupAddon>
            </InputGroup>
          </form>
        )}
      </div>
      <dialog
        ref={dialogRef}
        onClose={() => setConfirming(null)}
        aria-labelledby="vds-delete-title"
        className="m-auto w-full max-w-sm rounded-xl border bg-card p-6 text-card-foreground backdrop:bg-black/50"
      >
        <h2 id="vds-delete-title" className="text-lg font-medium">
          Delete chat?
        </h2>
        <p className="mt-2 text-sm text-muted-foreground">
          “{confirming?.title || "New chat"}” and all its messages will be permanently deleted.
        </p>
        <div className="mt-6 flex justify-end gap-2">
          <Button variant="outline" autoFocus onClick={() => setConfirming(null)}>
            Cancel
          </Button>
          <Button
            variant="destructive"
            onClick={() => {
              if (confirming) deleteChat(confirming.id);
              setConfirming(null);
            }}
          >
            Delete
          </Button>
        </div>
      </dialog>
    </div>
  );
}
