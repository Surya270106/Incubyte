import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { ApiError } from "../../../lib/api/errors";
import { LoginPage } from "./LoginPage";
import { RegisterPage } from "./RegisterPage";

const authMocks = vi.hoisted(() => ({
  signIn: vi.fn(),
  signUp: vi.fn(),
  clearExpiredNotice: vi.fn(),
  restoreError: null as unknown,
}));

vi.mock("../../../app/auth-context", () => ({
  useAuth: () => ({
    signIn: authMocks.signIn,
    signUp: authMocks.signUp,
    clearExpiredNotice: authMocks.clearExpiredNotice,
    expired: false,
    error: authMocks.restoreError,
  }),
}));

function AuthRoutes({ initialEntry = "/register" }: { initialEntry?: string }) {
  return (
    <MemoryRouter initialEntries={[initialEntry]}>
      <Routes>
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/login" element={<LoginPage />} />
      </Routes>
    </MemoryRouter>
  );
}

describe("authentication pages", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    authMocks.restoreError = null;
  });

  it("explains a session restoration network failure on the login page", () => {
    authMocks.restoreError = new ApiError(0, "NETWORK_ERROR", "network down");
    render(<AuthRoutes initialEntry="/login" />);

    expect(screen.getByRole("alert")).toHaveTextContent(
      "We could not reach the service",
    );
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Your session could not be restored.",
    );
  });

  it("validates registration without sending an invalid password", async () => {
    const user = userEvent.setup();
    render(<AuthRoutes />);
    await user.type(screen.getByLabelText("Full name"), "Visitor Name");
    await user.type(screen.getByLabelText("Email"), "visitor@example.test");
    await user.type(screen.getByLabelText("Password"), "short");
    await user.click(screen.getByRole("button", { name: "Create account" }));

    expect(screen.getByRole("alert")).toHaveTextContent(
      "at least 12 characters",
    );
    expect(authMocks.signUp).not.toHaveBeenCalled();
  });

  it("routes a successful registration to login without creating a session", async () => {
    const user = userEvent.setup();
    authMocks.signUp.mockResolvedValue({
      id: "user-1",
      name: "Visitor Name",
      email: "visitor@example.test",
      role: "user",
    });
    render(<AuthRoutes />);
    await user.type(screen.getByLabelText("Full name"), " Visitor Name ");
    await user.type(screen.getByLabelText("Email"), "visitor@example.test");
    await user.type(
      screen.getByLabelText("Password"),
      "correct horse battery staple",
    );
    await user.click(screen.getByRole("button", { name: "Create account" }));

    expect(await screen.findByRole("status")).toHaveTextContent(
      "Account created. Sign in with your new credentials.",
    );
    expect(authMocks.signUp).toHaveBeenCalledWith({
      name: "Visitor Name",
      email: "visitor@example.test",
      password: "correct horse battery staple",
    });
    expect(authMocks.signIn).not.toHaveBeenCalled();
    expect(sessionStorage.length).toBe(0);
  });

  it("shows generic invalid-credentials feedback for a login 401", async () => {
    const user = userEvent.setup();
    authMocks.signIn.mockRejectedValue(
      new ApiError(401, "AUTHENTICATION_FAILED", "Invalid email or password."),
    );
    render(<AuthRoutes initialEntry="/login" />);
    await user.type(screen.getByLabelText("Email"), "visitor@example.test");
    await user.type(screen.getByLabelText("Password"), "wrong password");
    await user.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "That email and password combination was not recognized.",
    );
    expect(authMocks.clearExpiredNotice).toHaveBeenCalledOnce();
  });
});
