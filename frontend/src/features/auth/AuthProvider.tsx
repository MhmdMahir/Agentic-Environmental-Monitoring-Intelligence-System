import { useEffect, useState, type ReactNode } from "react";
import { setUnauthorizedHandler } from "@/lib/api";
import { me } from "./authService";
import { AuthContext } from "./useAuth";
import type { User } from "./types";

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    // Any 401 from the API (except /auth/me) signs the user out; ProtectedRoute then redirects to "/".
    setUnauthorizedHandler(() => setUser(null));
    me()
      .then(setUser)
      .catch(() => setUser(null))
      .finally(() => setLoading(false));
    return () => setUnauthorizedHandler(undefined);
  }, []);

  if (loading) return <p>Loading…</p>;
  return <AuthContext.Provider value={{ user }}>{children}</AuthContext.Provider>;
}
