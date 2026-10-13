import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { currentUser } from "@/components/watermelon/tallie-dashboard/data";
import { Input } from "@/components/ui/input";
import DataTable6, { type Column } from "@/components/watermelon/data-table-6";

type Row = {
  name: string;
  email?: string;
  role: string;
  features: string[];
  suspended: boolean;
  isAdmin: boolean;
};

const json = (method: string, body: unknown) => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

// Column headers / toasts; anything not listed shows its raw name.
const FEATURE_LABELS: Record<string, string> = { users: "Users & Access" };
const featureLabel = (f: string) => FEATURE_LABELS[f] ?? f;

const selectClassName =
  "h-8.5 rounded-lg border bg-transparent px-2 text-sm disabled:opacity-50";

export default function UsersPage() {
  const [features, setFeatures] = useState<string[]>([]);
  const [roles, setRoles] = useState<string[]>([]);
  const [rows, setRows] = useState<Row[]>([]);
  const [error, setError] = useState("");
  const [canEdit, setCanEdit] = useState(false); // false = read-only (has the "users" feature but is not an admin)
  const [form, setForm] = useState({ email: "", name: "", role: "viewer" });
  const [busy, setBusy] = useState(false);
  const [target, setTarget] = useState<Row | null>(null);
  const [action, setAction] = useState<"suspend" | "delete">("suspend");
  const [typed, setTyped] = useState("");
  const dialogRef = useRef<HTMLDialogElement>(null);

  const closeConfirm = () => {
    setTarget(null);
    setTyped("");
  };

  useEffect(() => {
    if (target) dialogRef.current?.showModal();
    else dialogRef.current?.close();
  }, [target]);

  const load = () =>
    fetch("/admin/users").then(async (r) => {
      if (!r.ok)
        return setError(
          r.status === 403 ? "No access to this page" : "Failed to load",
        );
      const d = await r.json();
      setFeatures(d.features);
      setRoles(d.roles);
      setRows(d.users);
      setCanEdit(d.canEdit);
    });

  useEffect(() => {
    load();
  }, []);

  // One PUT at a time: each PUT replaces the whole feature list, so a click sent before the
  // previous PUT's reload finishes would overwrite that earlier change.
  const put = async (
    row: Row,
    what: "features" | "role" | "suspended",
    body: unknown,
    done: string,
  ) => {
    if (busy) return;
    setBusy(true);
    try {
      const r = await fetch(
        `/admin/users/${encodeURIComponent(row.name)}/${what}`,
        json("PUT", body),
      );
      if (r.ok) toast.success(done);
      else toast.error(`Couldn't update ${row.name}`);
      await load();
    } finally {
      setBusy(false);
    }
  };

  const remove = async (row: Row) => {
    setBusy(true);
    try {
      const r = await fetch(`/admin/users/${encodeURIComponent(row.name)}`, {
        method: "DELETE",
      });
      if (r.ok) toast.success(`${row.name} deleted`);
      else toast.error(`Couldn't delete ${row.name}`);
      await load();
    } finally {
      setBusy(false);
    }
  };

  const confirm = (row: Row, a: "suspend" | "delete") => {
    setAction(a);
    setTarget(row);
  };

  const toggle = (row: Row, f: string) => {
    const on = !row.features.includes(f);
    put(
      row,
      "features",
      {
        features: on
          ? [...row.features, f]
          : row.features.filter((x) => x !== f),
      },
      `${featureLabel(f)} ${on ? "enabled" : "disabled"} for ${row.name}`,
    );
  };

  const invite = async (e: React.FormEvent) => {
    e.preventDefault();
    const r = await fetch(
      "/admin/users",
      json("POST", { ...form, features: [] }),
    );
    // FastAPI sends a list of objects for 422 validation errors; only plain-string details can render.
    const detail = r.ok ? "" : (await r.json()).detail;
    if (r.ok)
      toast.success("Invitation sent", {
        description: `${form.email} has been invited.`,
      });
    else toast.error(typeof detail === "string" ? detail : "Invite failed");
    if (r.ok) setForm({ email: "", name: "", role: "viewer" });
    load();
  };

  const columns: Column<Row>[] = [
    {
      key: "user",
      label: "User",
      width: 240,
      cell: (row) => (
        <div className="flex flex-col gap-1">
          <span className="truncate font-medium">
            {row.name}
            {row.suspended && (
              <span className="ml-2 rounded bg-muted px-2 py-0.5 text-xs font-normal text-(--status-exception)">
                Suspended
              </span>
            )}
          </span>
          {row.email && (
            <span className="truncate text-xs text-muted-foreground">
              {row.email}
            </span>
          )}
        </div>
      ),
    },
    {
      key: "role",
      label: "Role",
      width: 130,
      cell: (row) =>
        row.isAdmin ? (
          <span className="text-sm font-medium">Admin</span>
        ) : (
          <select
            className={selectClassName}
            disabled={busy || !canEdit}
            value={row.role}
            onChange={(e) =>
              put(
                row,
                "role",
                { role: e.target.value },
                `${row.name} is now ${e.target.value}`,
              )
            }
          >
            {roles.map((x) => (
              <option key={x}>{x}</option>
            ))}
          </select>
        ),
    },
    ...features.map((f) => ({
      key: `feature:${f}`,
      label: featureLabel(f),
      width: 120,
      cell: (row: Row) => {
        // The chatbot comes with the operator role, so the box is locked on for them (as it is for admins).
        const implied =
          row.isAdmin || (f === "chatbot" && row.role === "operator");
        return (
          <input
            type="checkbox"
            // "users" is display-only: it can't be granted from this page.
            disabled={busy || implied || f === "users" || !canEdit}
            checked={implied || row.features.includes(f)}
            onChange={() => toggle(row, f)}
          />
        );
      },
    })),
    {
      key: "account",
      label: "Account",
      width: 220,
      cell: (row) => (
        <div className="flex gap-2">
          <Button
            variant="outline"
            className="h-8.5 px-3.5 shadow-xs"
            disabled={busy || !canEdit || row.name === currentUser.name}
            onClick={() =>
              row.suspended
                ? put(
                    row,
                    "suspended",
                    { suspended: false },
                    `${row.name} reactivated`,
                  )
                : confirm(row, "suspend")
            }
          >
            {row.suspended ? "Reactivate" : "Suspend"}
          </Button>
          {row.suspended && (
            <Button
              variant="destructive"
              className="h-8.5 px-3.5"
              disabled={busy}
              onClick={() => confirm(row, "delete")}
            >
              Delete
            </Button>
          )}
        </div>
      ),
    },
  ];

  return (
    <div className="flex flex-col gap-10 px-4 py-6 md:px-8 md:py-10">
      <div className="flex flex-col gap-1">
        <h1 className="font-serif text-3xl leading-snug tracking-tight">
          Users & Access
        </h1>
        <p className="text-lg text-muted-foreground">
          Invite members and manage their roles and features
        </p>
      </div>

      {error && (
        <Alert variant="destructive">
          <AlertTitle>Error</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}

      {canEdit && (
        <section className="flex flex-col gap-3">
          <h2 className="text-lg font-medium">Invite</h2>
          <form onSubmit={invite} className="flex flex-wrap items-center gap-2">
            <Input
              className="w-60"
              placeholder="Email"
              type="email"
              required
              value={form.email}
              onChange={(e) => setForm({ ...form, email: e.target.value })}
            />
            <Input
              className="w-48"
              placeholder="Username"
              required
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
            />
            <select
              className={selectClassName}
              value={form.role}
              onChange={(e) => setForm({ ...form, role: e.target.value })}
            >
              {roles.map((x) => (
                <option key={x}>{x}</option>
              ))}
            </select>
            <Button type="submit">Invite</Button>
          </form>
        </section>
      )}

      <section className="flex flex-col gap-3">
        <h2 className="text-lg font-medium">Members</h2>
        <DataTable6 columns={columns} rows={rows} rowKey={(r) => r.name} />
        <p className="text-sm text-muted-foreground">
          Changes apply at the member's next login.
        </p>
      </section>

      <dialog
        ref={dialogRef}
        onClose={closeConfirm}
        className="m-auto w-full max-w-md rounded-xl border bg-card p-6 text-card-foreground backdrop:bg-black/50"
      >
        <form
          method="dialog"
          className="flex flex-col gap-4"
          onSubmit={(e) => {
            e.preventDefault();
            if (target)
              action === "delete"
                ? remove(target)
                : put(
                    target,
                    "suspended",
                    { suspended: true },
                    `${target.name} suspended`,
                  );
            closeConfirm();
          }}
        >
          <h2 className="text-lg font-medium">
            {action === "delete" ? "Delete" : "Suspend"} {target?.name}?
          </h2>
          <p className="text-sm text-muted-foreground">
            {action === "delete"
              ? "This permanently deletes the account and can't be undone."
              : "They won't be able to log in until reactivated."}{" "}
            Type{" "}
            <span className="font-mono font-medium text-foreground">
              {target?.name}
            </span>{" "}
            to confirm.
          </p>
          <Input
            autoFocus
            value={typed}
            onChange={(e) => setTyped(e.target.value)}
            placeholder={target?.name}
          />
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={closeConfirm}>
              Cancel
            </Button>
            <Button
              type="submit"
              variant="destructive"
              disabled={typed !== target?.name}
            >
              {action === "delete" ? "Delete" : "Suspend"}
            </Button>
          </div>
        </form>
      </dialog>
    </div>
  );
}
