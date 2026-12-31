// @vitest-environment jsdom
import { test, expect, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { InstagramSetup, ManualInstagram } from "./main";

test("Instagram handoff requires the registered redirect and login state", async () => {
  const fetcher = vi
    .fn()
    .mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        url: "https://www.instagram.com/oauth/authorize?state=s&redirect_uri=https%3A%2F%2Fexample.org%2Fcallback",
      }),
    })
    .mockResolvedValueOnce({
      ok: true,
      json: async () => ({ validated: true }),
    });
  vi.stubGlobal("fetch", fetcher);
  try {
    render(<InstagramSetup />);
    fireEvent.click(screen.getByText("Start Instagram Login"));
    const field = await screen.findByLabelText(/Returned URL/);
    for (const url of [
      "https://other.org/callback?state=s&code=bad",
      "https://example.org/callback?state=wrong&code=bad",
      "https://example.org/callback?state=s&code=valid",
    ]) {
      fireEvent.change(field, { target: { value: url } });
      fireEvent.click(screen.getByText("Verify account"));
      expect((field as HTMLInputElement).value).toBe("");
    }
    await screen.findByText(/Account verified/);
    expect(fetcher).toHaveBeenCalledTimes(2);
    expect(fetcher.mock.calls[1][0]).toBe("/api/v1/setup/instagram/callback");
    expect(JSON.parse(fetcher.mock.calls[1][1].body)).toEqual({
      code: "valid",
      state: "s",
    });
  } finally {
    vi.unstubAllGlobals();
  }
});

test("Personal mode drafts only after consent and clears stale results", async () => {
  const fetcher = vi.fn().mockResolvedValue({
    ok: true,
    json: async () => ({ mode: "mock", reply: "AI assistant · Example" }),
  });
  vi.stubGlobal("fetch", fetcher);
  try {
    const view = render(<ManualInstagram provider="mock" />);
    const input = screen.getByLabelText("Latest Instagram DM");
    fireEvent.change(input, { target: { value: "Hi" } });
    fireEvent.click(screen.getByText("Generate draft"));
    expect(fetcher).not.toHaveBeenCalled();
    fireEvent.click(screen.getByLabelText(/I have permission/));
    fireEvent.click(screen.getByText("Generate draft"));
    await screen.findByText("AI assistant · Example");
    expect(fetcher.mock.calls[0][0]).toBe("/api/v1/instagram/manual");
    fireEvent.change(input, { target: { value: "Bye" } });
    expect(screen.queryByText("Copy draft")).toBeNull();
    view.unmount();
  } finally {
    vi.unstubAllGlobals();
  }
});
