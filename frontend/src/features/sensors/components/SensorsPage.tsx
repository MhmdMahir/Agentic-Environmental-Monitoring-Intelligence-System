import { useEffect, useRef, useState } from "react";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import DataTable6, { type Column } from "@/components/watermelon/data-table-6";
import { useSensors } from "../hooks/useSensors";
import { LEVELS, fromRow } from "../levels";
import type { Field, Row } from "../types";

export default function SensorsPage() {
  const { trail, level, rows, error, busy, idOf, openRow, goTo, save, setActive } = useSensors();
  const [showInactive, setShowInactive] = useState(false);
  const [editing, setEditing] = useState<Row | "new" | null>(null);
  const [values, setValues] = useState<Record<string, string>>({});
  const dialogRef = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    if (editing) dialogRef.current?.showModal();
    else dialogRef.current?.close();
  }, [editing]);

  const openForm = (r: Row | "new") => {
    setValues(r === "new" ? {} : fromRow(level.fields, r));
    setEditing(r);
  };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (editing && (await save(editing, values))) setEditing(null);
  };

  const cell = (f: Field, r: Row) => {
    const s = String(r[f.key] ?? "");
    return s ? (f.type === "date" ? s.slice(0, 10) : s) : "—";
  };

  const columns: Column<Row>[] = [
    {
      key: "name",
      label: "Name",
      width: 240,
      cell: (r) => {
        const name = String(r[level.nameKey]);
        return (
          <span className="flex items-center gap-2 truncate font-medium">
            {trail.length < 2 ? (
              <button
                className="truncate text-left underline-offset-2 hover:underline"
                onClick={() => openRow(r)}
              >
                {name}
              </button>
            ) : (
              name
            )}
            {r.status === "inactive" && (
              <span className="rounded bg-muted px-2 py-0.5 text-xs font-normal text-(--status-exception)">
                Inactive
              </span>
            )}
          </span>
        );
      },
    },
    ...level.fields
      .filter((f) => level.shown.includes(f.key))
      .map((f) => ({
        key: f.key,
        label: f.label,
        width: 160,
        cell: (r: Row) => cell(f, r),
      })),
    {
      key: "actions",
      label: "Actions",
      width: 200,
      cell: (r) => (
        <div className="flex gap-2">
          <Button
            variant="outline"
            className="h-8.5 px-3.5 shadow-xs"
            disabled={busy}
            onClick={() => openForm(r)}
          >
            Edit
          </Button>
          <Button
            variant="outline"
            className="h-8.5 px-3.5 shadow-xs"
            disabled={busy}
            onClick={() => setActive(r, r.status !== "active")}
          >
            {r.status === "active" ? "Deactivate" : "Reactivate"}
          </Button>
        </div>
      ),
    },
  ];

  const visible = rows.filter((r) => showInactive || r.status === "active");

  return (
    <div className="flex flex-col gap-8 px-4 py-6 md:px-8 md:py-10">
      <div className="flex flex-col gap-1">
        <h1 className="font-serif text-3xl leading-snug tracking-tight">Sensors</h1>
        <p className="text-lg text-muted-foreground">
          Manage locations, their devices and each device's sensors
        </p>
      </div>

      {error && (
        <Alert variant="destructive">
          <AlertTitle>Error</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}

      <nav className="flex flex-wrap items-center gap-2 text-sm">
        <button
          className={trail.length ? "underline-offset-2 hover:underline" : "font-medium"}
          onClick={() => goTo(0)}
        >
          Locations
        </button>
        {trail.map((r, i) => (
          <span key={i} className="flex items-center gap-2">
            <span className="text-muted-foreground">›</span>
            <button
              className={
                i < trail.length - 1 ? "underline-offset-2 hover:underline" : "font-medium"
              }
              onClick={() => goTo(i + 1)}
            >
              {String(r[LEVELS[i].nameKey])}
            </button>
          </span>
        ))}
      </nav>

      <section className="flex flex-col gap-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-lg font-medium">{level.title}</h2>
          <div className="flex items-center gap-4">
            <label className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={showInactive}
                onChange={(e) => setShowInactive(e.target.checked)}
              />
              Show inactive
            </label>
            <Button onClick={() => openForm("new")}>Add {level.noun}</Button>
          </div>
        </div>
        <DataTable6 columns={columns} rows={visible} rowKey={(r) => String(idOf(r))} />
        {!visible.length && !error && (
          <p className="text-sm text-muted-foreground">No {level.title.toLowerCase()} yet.</p>
        )}
      </section>

      <dialog
        ref={dialogRef}
        onClose={() => setEditing(null)}
        className="m-auto w-full max-w-md rounded-xl border bg-card p-6 text-card-foreground backdrop:bg-black/50"
      >
        <form onSubmit={submit} className="flex flex-col gap-4">
          <h2 className="text-lg font-medium">
            {editing === "new" ? "Add" : "Edit"} {level.noun}
          </h2>
          {level.fields.map((f) => (
            <label key={f.key} className="flex flex-col gap-1 text-sm">
              {f.label}
              {f.type === "textarea" ? (
                <Textarea
                  value={values[f.key] ?? ""}
                  onChange={(e) => setValues({ ...values, [f.key]: e.target.value })}
                />
              ) : (
                <Input
                  type={f.type ?? "text"}
                  step={f.type === "number" ? "any" : undefined}
                  required={f.required}
                  value={values[f.key] ?? ""}
                  onChange={(e) => setValues({ ...values, [f.key]: e.target.value })}
                />
              )}
            </label>
          ))}
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setEditing(null)}>
              Cancel
            </Button>
            <Button type="submit" disabled={busy}>
              Save
            </Button>
          </div>
        </form>
      </dialog>
    </div>
  );
}
