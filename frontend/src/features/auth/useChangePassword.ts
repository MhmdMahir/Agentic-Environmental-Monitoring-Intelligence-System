import { toast } from "sonner";
import { toastError } from "@/lib/errors";
import { changePassword } from "./authService";

// Returns a function so the form stays markup-only; it resolves true when the password changed.
export function useChangePassword() {
  return async (oldPassword: string, newPassword: string) => {
    try {
      await changePassword(oldPassword, newPassword);
      toast.success("Password changed");
      return true;
    } catch (e) {
      toastError(e, "Password change failed");
      return false;
    }
  };
}
