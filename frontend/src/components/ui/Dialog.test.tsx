import { useState } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Dialog } from "./Dialog";

function DialogFixture() {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button type="button" onClick={() => setOpen(true)}>
        Open dialog
      </button>
      <Dialog title="Confirm action" open={open} onClose={() => setOpen(false)}>
        <p>Dialog content</p>
      </Dialog>
    </>
  );
}

describe("native dialog focus", () => {
  it("returns focus to the opener when the dialog closes", () => {
    render(<DialogFixture />);
    const opener = screen.getByRole("button", { name: "Open dialog" });

    opener.focus();
    fireEvent.click(opener);
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Close dialog" }));

    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(opener).toHaveFocus();
  });
});
