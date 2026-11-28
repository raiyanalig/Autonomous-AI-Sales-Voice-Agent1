import { ApiError } from "@/lib/api/client";

/** Safe, user-facing messages for auth failures. */
export function authErrorMessage(
  error: unknown,
  context: "login" | "register" | "session" = "session",
): string {
  if (error instanceof ApiError) {
    if (error.kind === "network") {
      return "Cannot reach the SalesPilot API. Check that the backend is running.";
    }
    if (error.kind === "timeout") {
      return "The server took too long to respond. Please try again.";
    }
    if (error.status === 429) {
      return "Too many attempts. Please wait a moment and try again.";
    }
    if (error.status === 401) {
      return context === "login"
        ? "Invalid email or password."
        : "Your session has expired. Please sign in again.";
    }
    return error.message;
  }
  return "Something went wrong. Please try again.";
}
