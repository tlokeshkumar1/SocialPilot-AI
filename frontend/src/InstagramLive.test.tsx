// @vitest-environment jsdom
import { test, expect, vi } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { App } from "./main";

test("live send confirms edited text and leaves older drafts dry", async () => {
  const contact = "instagram:3";
  const dashboard = {
    rules: { timezone: "Asia/Kolkata" },
    events: ["old", "new"].map((id) => ({
      contact,
      id,
      state: "draft",
      created: new Date().toISOString(),
      body: { text: "question", reply: id },
    })),
    usage: [],
    contacts: [],
    ig_live: { active: true, sender: contact, fresh: ["new"] },
  };
  const fetcher = vi.fn(async (path: string, opts: any) => ({
    ok: true,
    json: async () =>
      path.endsWith("dashboard")
        ? dashboard
        : path.endsWith("new")
          ? { delivery: "sent" }
          : { access: "test" },
  }));
  vi.stubGlobal("fetch", fetcher);
  const confirm = vi
    .spyOn(window, "confirm")
    .mockReturnValueOnce(false)
    .mockReturnValueOnce(true);
  const view = render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter initialEntries={["/Approvals"]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  try {
    fireEvent.change(screen.getByLabelText("Owner password"), {
      target: { value: "mock-password" },
    });
    fireEvent.click(screen.getByText("Sign in"));
    const button = await screen.findByText("Approve & Send");
    expect(screen.getByText("Approve dry run")).toBeTruthy();
    fireEvent.change(screen.getByDisplayValue("new"), {
      target: { value: "Edited text" },
    });
    fireEvent.click(button);
    const sends = () =>
      fetcher.mock.calls.filter(([path]) => path.endsWith("send/new"));
    expect(sends()).toHaveLength(0);
    fireEvent.click(button);
    await waitFor(() => expect(sends()).toHaveLength(1));
    expect(JSON.parse(sends()[0][1].body)).toEqual({ reply: "Edited text" });
    expect(confirm.mock.calls[0][0]).toContain("Edited text");
  } finally {
    view.unmount();
    confirm.mockRestore();
    vi.unstubAllGlobals();
  }
});
