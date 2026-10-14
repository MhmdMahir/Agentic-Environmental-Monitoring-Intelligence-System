import { api } from "@/lib/api";
import type { User } from "./types";

export const me = () => api.get<User>("/auth/me");

export const changePassword = (oldPassword: string, newPassword: string) =>
  api.post("/auth/password", { old_password: oldPassword, new_password: newPassword });
