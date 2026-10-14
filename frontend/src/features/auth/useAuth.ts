import { createContext, useContext } from "react";
import type { User } from "./types";

export type AuthState = { user: User | null };

export const AuthContext = createContext<AuthState | null>(null);

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}

// For code that only renders for a signed-in user (everything under <ProtectedRoute>).
export function useUser(): User {
  const { user } = useAuth();
  if (!user) throw new Error("useUser needs a signed-in user; render it under <ProtectedRoute>");
  return user;
}
