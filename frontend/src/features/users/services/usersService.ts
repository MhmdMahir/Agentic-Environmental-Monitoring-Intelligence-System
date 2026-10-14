import { api } from "@/lib/api";
import type { NewUser, UsersData } from "../types";

const userPath = (name: string) => `/admin/users/${encodeURIComponent(name)}`;

export const list = () => api.get<UsersData>("/admin/users");
export const invite = (u: NewUser) => api.post("/admin/users", { ...u, features: [] });
export const setFeatures = (name: string, features: string[]) =>
  api.put(`${userPath(name)}/features`, { features });
export const setRole = (name: string, role: string) => api.put(`${userPath(name)}/role`, { role });
export const setSuspended = (name: string, suspended: boolean) =>
  api.put(`${userPath(name)}/suspended`, { suspended });
export const remove = (name: string) => api.del(userPath(name));
