import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { errorMessage, toastError } from "@/lib/errors";
import * as users from "../services/usersService";
import type { NewUser, UserRow } from "../types";

export function useUsers() {
  const [features, setFeatures] = useState<string[]>([]);
  const [roles, setRoles] = useState<string[]>([]);
  const [rows, setRows] = useState<UserRow[]>([]);
  const [canEdit, setCanEdit] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const d = await users.list();
      setFeatures(d.features);
      setRoles(d.roles);
      setRows(d.users);
      setCanEdit(d.canEdit);
      setError("");
    } catch (e) {
      setError(errorMessage(e, "Failed to load"));
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  // One request at a time: each PUT replaces the whole feature list, so a click sent before the
  // previous request's reload finishes would overwrite that earlier change.
  const mutate = async (run: () => Promise<unknown>, done: string, failed: string) => {
    if (busy) return;
    setBusy(true);
    try {
      try {
        await run();
        toast.success(done);
      } catch (e) {
        toastError(e, failed);
      }
      await load();
    } finally {
      setBusy(false);
    }
  };

  const setRole = (row: UserRow, role: string) =>
    mutate(() => users.setRole(row.name, role), `${row.name} is now ${role}`, `Couldn't update ${row.name}`);

  // `label` is the display name for the toast; the page owns display text.
  const toggleFeature = (row: UserRow, feature: string, label: string) => {
    const on = !row.features.includes(feature);
    const next = on ? [...row.features, feature] : row.features.filter((x) => x !== feature);
    return mutate(
      () => users.setFeatures(row.name, next),
      `${label} ${on ? "enabled" : "disabled"} for ${row.name}`,
      `Couldn't update ${row.name}`,
    );
  };

  const setSuspended = (row: UserRow, suspended: boolean) =>
    mutate(
      () => users.setSuspended(row.name, suspended),
      `${row.name} ${suspended ? "suspended" : "reactivated"}`,
      `Couldn't update ${row.name}`,
    );

  const remove = (row: UserRow) =>
    mutate(() => users.remove(row.name), `${row.name} deleted`, `Couldn't delete ${row.name}`);

  // Resolves true when the invite was sent, so the form can clear itself.
  const invite = async (u: NewUser) => {
    let ok = false;
    try {
      await users.invite(u);
      toast.success("Invitation sent", { description: `${u.email} has been invited.` });
      ok = true;
    } catch (e) {
      toastError(e, "Invite failed");
    }
    await load();
    return ok;
  };

  return { features, roles, rows, canEdit, error, busy, setRole, toggleFeature, setSuspended, remove, invite };
}
