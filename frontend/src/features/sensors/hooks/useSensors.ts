import { useEffect, useState } from "react";
import { toast } from "sonner";
import { errorMessage, toastError } from "@/lib/errors";
import { LEVELS, fromRow, toBody } from "../levels";
import * as sensors from "../services/sensorsService";
import type { Row } from "../types";

export function useSensors() {
  const [trail, setTrail] = useState<Row[]>([]); // chosen location, then device
  const [rows, setRows] = useState<Row[]>([]);
  const [reload, setReload] = useState(0);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const levelIndex = trail.length;
  const level = LEVELS[levelIndex];
  const parent = trail[trail.length - 1];
  const parentId = parent ? Number(parent[LEVELS[levelIndex - 1].idKey]) : 0;
  const idOf = (r: Row) => Number(r[level.idKey]);

  useEffect(() => {
    let stale = false; // a slow response from the previous level must not overwrite this one
    setRows([]);
    sensors.list(levelIndex, parentId).then(
      (data) => {
        if (stale) return;
        setError("");
        setRows(data);
      },
      (e) => {
        // 403 means not an admin, or no company for this org; the server's detail says which.
        if (!stale) setError(errorMessage(e, "Failed to load"));
      },
    );
    return () => {
      stale = true;
    };
  }, [levelIndex, parentId, reload]);

  // Resolves true when the request succeeded. Ignored while another request is in flight.
  const run = async (request: () => Promise<unknown>, failed: string, done?: string) => {
    if (busy) return false;
    setBusy(true);
    try {
      await request();
      if (done) toast.success(done);
      setReload((n) => n + 1);
      return true;
    } catch (e) {
      toastError(e, failed);
      return false;
    } finally {
      setBusy(false);
    }
  };

  const save = (editing: Row | "new", values: Record<string, string>) => {
    const row = editing === "new" ? null : editing;
    const body = toBody(level.fields, values, row ? row.status : "active");
    return run(
      () => (row ? sensors.update(levelIndex, idOf(row), body) : sensors.create(levelIndex, parentId, body)),
      "Save failed",
      `${level.noun} ${row ? "saved" : "created"}`,
    );
  };

  const setActive = (r: Row, active: boolean) =>
    run(
      () =>
        active
          ? sensors.update(levelIndex, idOf(r), toBody(level.fields, fromRow(level.fields, r), "active"))
          : sensors.remove(levelIndex, idOf(r)),
      "Update failed",
    );

  const openRow = (r: Row) => setTrail([...trail, r]);
  const goTo = (depth: number) => setTrail(trail.slice(0, depth));

  return { trail, level, rows, error, busy, idOf, openRow, goTo, save, setActive };
}
