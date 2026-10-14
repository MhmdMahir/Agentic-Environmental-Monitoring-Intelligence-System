import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import DataTable6, { type Column } from "@/components/watermelon/data-table-6";

type Row = Record<string, unknown> & { status: string };
type Field = {
  key: string;
  label: string;
  type?: "number" | "date" | "textarea";
  required?: boolean;
};
type Level = {
  title: string;
  noun: string;
  idKey: string;
  nameKey: string;
  fields: Field[];
  shown: string[]; // field keys (besides the name) shown as table columns
  list: (parentId: number) => string; // GET and POST
  item: (id: number) => string; // PUT and DELETE
};

const LEVELS: Level[] = [
  {
    title: "Locations",
    noun: "location",
    idKey: "location_id",
    nameKey: "location_name",
    fields: [
      { key: "location_name", label: "Name", required: true },
      { key: "address", label: "Address" },
      { key: "latitude", label: "Latitude", type: "number" },
      { key: "longitude", label: "Longitude", type: "number" },
      { key: "description", label: "Description", type: "textarea" },
    ],
    shown: ["address"],
    list: () => "/inventory/locations",
    item: (id) => `/inventory/locations/${id}`,
  },
  {
    title: "Devices",
    noun: "device",
    idKey: "device_id",
    nameKey: "device_name",
    fields: [
      { key: "device_name", label: "Name", required: true },
      { key: "serial_no", label: "Serial no." },
      { key: "device_type", label: "Type" },
      { key: "firmware_version", label: "Firmware" },
      { key: "installation_date", label: "Installed", type: "date" },
    ],
    shown: ["serial_no", "device_type"],
    list: (id) => `/inventory/locations/${id}/devices`,
    item: (id) => `/inventory/devices/${id}`,
  },
  {
    title: "Sensors",
    noun: "sensor",
    idKey: "sensor_id",
    nameKey: "sensor_name",
    fields: [
      { key: "sensor_name", label: "Name", required: true },
      { key: "sensor_type", label: "Type", required: true },
      { key: "unit", label: "Unit" },
      { key: "calibration_date", label: "Calibrated", type: "date" },
    ],
    shown: ["sensor_type", "unit"],
    list: (id) => `/inventory/devices/${id}/sensors`,
    item: (id) => `/inventory/sensors/${id}`,
  },
];

const json = (method: string, body: unknown) => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

// Form strings -> API body: blank becomes null, number fields become numbers.
const toBody = (fields: Field[], v: Record<string, string>, status: string) => ({
  ...Object.fromEntries(
    fields.map((f) => {
      const s = (v[f.key] ?? "").trim();
      return [f.key, s === "" ? null : f.type === "number" ? Number(s) : s];
    }),
  ),
  status,
});

// API row -> form strings (dates are ISO timestamps; <input type="date"> wants YYYY-MM-DD).
const fromRow = (fields: Field[], r: Row) =>
  Object.fromEntries(
    fields.map((f) => {
      const s = String(r[f.key] ?? "");
      return [f.key, f.type === "date" ? s.slice(0, 10) : s];
    }),
  );

export default function SensorsPage() {
  const [trail, setTrail] = useState<Row[]>([]); // chosen location, then device
  const [rows, setRows] = useState<Row[]>([]);
  const [reload, setReload] = useState(0);
  const [error, setError] = useState("");
  const [showInactive, setShowInactive] = useState(false);
  const [editing, setEditing] = useState<Row | "new" | null>(null);
  const [values, setValues] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const dialogRef = useRef<HTMLDialogElement>(null);

  const level = LEVELS[trail.length];
  const parent = trail.length ? trail[trail.length - 1] : undefined;
  const parentId = parent ? Number(parent[LEVELS[trail.length - 1].idKey]) : 0;
  const url = level.list(parentId);
  const idOf = (r: Row) => Number(r[level.idKey]);

  useEffect(() => {
    let stale = false; // a slow response from the previous level must not overwrite this one
    setRows([]);
    fetch(url).then(async (r) => {
      if (stale) return;
      if (!r.ok) {
        // 403 means not an admin, or no company for this org; the server's detail says which.
        const d = (await r.json().catch(() => ({}))).detail;
        return setError(typeof d === "string" ? d : "Failed to load");
      }
      setError("");
      setRows(await r.json());
    });
    return () => {
      stale = true;
    };
  }, [url, reload]);

  useEffect(() => {
    if (editing) dialogRef.current?.showModal();
    else dialogRef.current?.close();
  }, [editing]);

  const openForm = (r: Row | "new") => {
    setValues(r === "new" ? {} : fromRow(level.fields, r));
    setEditing(r);
  };

  const failure = async (r: Response, fallback: string) => {
    // 422 detail is a list of objects; only a plain string can be shown.
    const d = (await r.json().catch(() => ({}))).detail;
    toast.error(typeof d === "string" ? d : fallback);
  };

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editing || busy) return;
    setBusy(true);
    try {
      const isNew = editing === "new";
      const r = await fetch(
        isNew ? url : level.item(idOf(editing)),
        json(
          isNew ? "POST" : "PUT",
          toBody(level.fields, values, isNew ? "active" : editing.status),
        ),
      );
      if (!r.ok) return failure(r, "Save failed");
      toast.success(`${level.noun} ${isNew ? "created" : "saved"}`);
      setEditing(null);
      setReload((n) => n + 1);
    } finally {
      setBusy(false);
    }
  };

  const setActive = async (r: Row, active: boolean) => {
    if (busy) return;
    setBusy(true);
    try {
      const res = active
        ? await fetch(
            level.item(idOf(r)),
            json("PUT", toBody(level.fields, fromRow(level.fields, r), "active")),
          )
        : await fetch(level.item(idOf(r)), { method: "DELETE" });
      if (!res.ok) return failure(res, "Update failed");
      setReload((n) => n + 1);
    } finally {
      setBusy(false);
    }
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
                onClick={() => setTrail([...trail, r])}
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
          onClick={() => setTrail([])}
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
              onClick={() => setTrail(trail.slice(0, i + 1))}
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
        <form onSubmit={save} className="flex flex-col gap-4">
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
