import { Navigate, Route, Routes } from "react-router";
import MembersPage from "@/features/users/components/MembersPage";
import { useAuth } from "@/features/auth/useAuth";
import DashboardPage from "@/pages/DashboardPage";
import HeroPage from "@/pages/HeroPage";
import ProtectedRoute from "./ProtectedRoute";

export default function AppRoutes() {
  const { user } = useAuth();
  // Backend redirects to "/" after login/logout, so "/" sends signed-in users to the dashboard.
  return (
    <Routes>
      <Route path="/" element={user ? <Navigate to="/dashboard" replace /> : <HeroPage />} />
      <Route path="/dashboard/*" element={<ProtectedRoute><DashboardPage /></ProtectedRoute>} />
      <Route path="/account" element={<Navigate to="/dashboard/account" replace />} />
      <Route path="/members" element={<ProtectedRoute><MembersPage /></ProtectedRoute>} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
