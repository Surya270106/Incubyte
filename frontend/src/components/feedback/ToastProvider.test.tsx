import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ToastProvider, useToast } from "./ToastProvider";

function ToastControls() {
  const { showToast } = useToast();
  return (
    <button type="button" onClick={() => showToast("Saved.", "success")}>
      Show toast
    </button>
  );
}

describe("toast timer cleanup", () => {
  afterEach(() => vi.useRealTimers());

  it("clears the expiration timer when a toast is dismissed", async () => {
    vi.useFakeTimers();
    render(
      <ToastProvider>
        <ToastControls />
      </ToastProvider>,
    );

    fireEvent.click(screen.getByRole("button", { name: "Show toast" }));
    expect(vi.getTimerCount()).toBe(1);

    fireEvent.click(
      screen.getByRole("button", { name: "Dismiss notification" }),
    );
    expect(screen.queryByText("Saved.")).not.toBeInTheDocument();
    expect(vi.getTimerCount()).toBe(0);
  });

  it("clears remaining expiration timers when the provider unmounts", async () => {
    vi.useFakeTimers();
    const view = render(
      <ToastProvider>
        <ToastControls />
      </ToastProvider>,
    );

    fireEvent.click(screen.getByRole("button", { name: "Show toast" }));
    expect(vi.getTimerCount()).toBe(1);

    act(() => view.unmount());
    expect(vi.getTimerCount()).toBe(0);
  });

  it("clears the timer for a toast evicted from the visible stack", () => {
    vi.useFakeTimers();
    render(
      <ToastProvider>
        <ToastControls />
      </ToastProvider>,
    );
    const showToast = screen.getByRole("button", { name: "Show toast" });

    fireEvent.click(showToast);
    fireEvent.click(showToast);
    fireEvent.click(showToast);
    fireEvent.click(showToast);

    expect(screen.getAllByText("Saved.")).toHaveLength(3);
    expect(vi.getTimerCount()).toBe(3);
  });
});
