import type { ReactNode } from "react";
import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "./App";

const authState = vi.hoisted(() => ({ status: "loading" as string }));

vi.mock("./auth-context", () => ({
  useAuth: () => ({
    status: authState.status,
    user: null,
    expired: false,
    error: null,
    signIn: vi.fn(),
    signUp: vi.fn(),
    signOut: vi.fn(),
    clearExpiredNotice: vi.fn(),
  }),
}));

vi.mock("./providers", () => ({
  AppProviders: ({ children }: { children: ReactNode }) => children,
}));

describe("authentication route guards", () => {
  beforeEach(() => {
    authState.status = "loading";
    window.history.replaceState({}, "", "/login");
  });

  it("waits for session restoration before rendering the login form", () => {
    render(<App />);

    expect(screen.getByText("Checking your session…")).toBeInTheDocument();
    expect(screen.queryByLabelText("Email")).not.toBeInTheDocument();
  });
});
