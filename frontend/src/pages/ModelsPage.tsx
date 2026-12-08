import { useEffect, useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { currentUser } from "@/components/watermelon/tallie-dashboard/data";
import { cn } from "@/lib/utils";

// Backend: backend/src/vds/router.py (MLflow registry via backend/vds/tasks.py).
type Version = {
  name: string;
  version: string;
  status: "pending_review" | "approved" | "rejected" | null;
  verdict: string | null;
  reviewed_by: string | null;
  reviewed_at: string | null;
  created_at: string;
  run_id: string | null;
  experiment_id: string | null;
  error_model: number | null;
  error_baseline: number | null;
  question: string | null;
};
type Decision = "approved" | "rejected";

const MLFLOW_UI = "http://localhost:5001";
const TABS = [
  { key: "pending_review", label: "Pending review" },
  { key: "approved", label: "Approved" },
  { key: "rejected", label: "Rejected" },
  { key: "all", label: "All" },
] as const;
const STATUS: Record<string, string> = { pending_review: "Pending review", approved: "Approved", rejected: "Rejected" };

async function api<T>(url: string, init?: RequestInit): Promise<T> {
  const r = await fetch(url, init);
  if (!r.ok) {
    const detail = await r.json().then((b) => b.detail, () => null);
    throw new Error(typeof detail === "string" ? detail : `Request failed (${r.status})`);
  }
  return r.json();
}

function Badge({ tone, children }: { tone: "green" | "amber" | "red" | "muted"; children: ReactNode }) {
  return (
    <span
      className={cn(
        "inline-flex w-fit items-center rounded-full px-2 py-0.5 text-xs font-medium whitespace-nowrap",
        tone === "green" && "bg-emerald-500/10 text-emerald-700 dark:text-emerald-400",
        tone === "amber" && "bg-amber-500/10 text-amber-700 dark:text-amber-400",
        tone === "red" && "bg-destructive/10 text-destructive",
        tone === "muted" && "bg-muted text-muted-foreground",
      )}
    >
      {children}
    </span>
  );
}

function Model({ v }: { v: Version }) {
  const href = v.run_id && v.experiment_id ? `${MLFLOW_UI}/#/experiments/${v.experiment_id}/runs/${v.run_id}` : null;
  return (
    <div className="flex min-w-0 flex-col gap-0.5">
      {href ? (
        <a href={href} target="_blank" rel="noreferrer" className="font-medium break-words hover:underline">
          {v.name} <span className="text-muted-foreground">v{v.version}</span>
        </a>
      ) : (
        <span className="font-medium break-words">
          {v.name} <span className="text-muted-foreground">v{v.version}</span>
        </span>
      )}
      {v.question ? <span className="text-xs break-words text-muted-foreground">“{v.question}”</span> : null}
    </div>
  );
}

function Result({ v }: { v: Version }) {
  if (v.error_model === null || v.error_baseline === null) return <span className="text-muted-foreground">—</span>;
  const beat = v.error_model < v.error_baseline;
  return (
    <div className="flex flex-col gap-1">
      <Badge tone={beat ? "green" : "amber"}>{beat ? "Beat the simple guess" : "Didn't beat it"}</Badge>
      <span className="text-xs text-muted-foreground">
        Typical error {v.error_model.toFixed(1)} vs {v.error_baseline.toFixed(1)}
      </span>
    </div>
  );
}

function Status({ v }: { v: Version }) {
  const tone = v.status === "approved" ? "green" : v.status === "rejected" ? "red" : "muted";
  return (
    <div className="flex flex-col gap-1">
      <Badge tone={tone}>{STATUS[v.status ?? ""] ?? "Unknown"}</Badge>
      {v.reviewed_by ? <span className="text-xs text-muted-foreground">by {v.reviewed_by}</span> : null}
    </div>
  );
}

const trained = (v: Version) => new Date(v.created_at).toLocaleString();

export default function ModelsPage() {
  const [versions, setVersions] = useState<Version[] | null>(null);
  const [tab, setTab] = useState<(typeof TABS)[number]["key"]>("pending_review");
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState("");
  const canReview = currentUser.permissions.includes("review_models");

  const load = () =>
    api<Version[]>("/vds/models").then(
      (v) => {
        setVersions(v);
        setError("");
      },
      (e: Error) => setError(e.message),
    );

  useEffect(() => {
    load();
  }, []);

  async function review(v: Version, decision: Decision) {
    const key = `${v.name}/${v.version}`;
    setBusy(key);
    setError("");
    try {
      await api(`/vds/models/${encodeURIComponent(v.name)}/versions/${v.version}/review`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ decision }),
      });
      await load(); // approving can also move another version back to pending, so take the server's view
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(null);
    }
  }

  function actions(v: Version) {
    if (!canReview) return null;
    const disabled = busy !== null;
    return (
      <div className="flex gap-2">
        {v.status !== "approved" ? (
          <Button size="sm" disabled={disabled} onClick={() => review(v, "approved")}>
            Approve
          </Button>
        ) : null}
        {v.status !== "rejected" ? (
          <Button size="sm" variant="outline" disabled={disabled} onClick={() => review(v, "rejected")}>
            Reject
          </Button>
        ) : null}
      </div>
    );
  }

  const count = (key: string) => (versions ?? []).filter((v) => key === "all" || v.status === key).length;
  const shown = (versions ?? []).filter((v) => tab === "all" || v.status === tab);

  return (
    <div className="flex w-full flex-col gap-6 p-4 md:p-8">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Model Management</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Models trained from VDS chats. Approve one version per model for deployment.
        </p>
      </div>

      <div role="tablist" className="flex flex-wrap gap-2">
        {TABS.map((t) => (
          <Button
            key={t.key}
            role="tab"
            aria-selected={tab === t.key}
            size="sm"
            variant={tab === t.key ? "default" : "outline"}
            onClick={() => setTab(t.key)}
          >
            {t.label} <span className="opacity-70">{count(t.key)}</span>
          </Button>
        ))}
      </div>

      {error ? (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      ) : null}

      {versions === null ? (
        error ? null : <p className="text-sm text-muted-foreground">Loading…</p>
      ) : shown.length === 0 ? (
        <p className="rounded-xl border p-6 text-center text-sm text-muted-foreground">
          {versions.length === 0
            ? "No models yet. Approve a hypothesis in VDS to train one."
            : `Nothing in ${TABS.find((t) => t.key === tab)?.label.toLowerCase()}.`}
        </p>
      ) : (
        <>
          <div className="hidden rounded-xl border lg:block">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Model</TableHead>
                  <TableHead>Result</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Trained</TableHead>
                  {canReview ? <TableHead className="text-right">Review</TableHead> : null}
                </TableRow>
              </TableHeader>
              <TableBody>
                {shown.map((v) => (
                  <TableRow key={`${v.name}/${v.version}`}>
                    <TableCell className="max-w-80 whitespace-normal">
                      <Model v={v} />
                    </TableCell>
                    <TableCell>
                      <Result v={v} />
                    </TableCell>
                    <TableCell>
                      <Status v={v} />
                    </TableCell>
                    <TableCell className="text-muted-foreground">{trained(v)}</TableCell>
                    {canReview ? (
                      <TableCell>
                        <div className="flex justify-end">
                          {actions(v)}
                        </div>
                      </TableCell>
                    ) : null}
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>

          <ul className="flex flex-col gap-3 lg:hidden">
            {shown.map((v) => (
              <li key={`${v.name}/${v.version}`} className="flex flex-col gap-3 rounded-xl border p-4">
                <Model v={v} />
                <div className="flex flex-wrap items-start gap-4">
                  <Result v={v} />
                  <Status v={v} />
                </div>
                <span className="text-xs text-muted-foreground">Trained {trained(v)}</span>
                {actions(v)}
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}
