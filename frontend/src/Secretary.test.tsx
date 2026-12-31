// @vitest-environment jsdom
import { test, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { Selective, defaults, type Profile } from "./Selective";

test("owner must confirm the edited decision before sending", () => {
  const request = vi.fn(async () => undefined);
  const confirm = vi
    .spyOn(window, "confirm")
    .mockReturnValueOnce(false)
    .mockReturnValueOnce(true);
  const profile: Profile = {
    tester: "22",
    continuous: true,
    live: true,
    stopped: false,
    attempted: false,
    usage: { attempts: 0, tokens: 0 },
    limit: 200,
    revision: 1,
    uncertain: [],
    cards: {},
    rules: {
      "22": {
        ...defaults,
        secretary: true,
        owner_name: "Mira",
        mode: "Auto reply",
        memory: 3,
      },
    },
    inbox: [
      {
        kind: "Invitation",
        date: 123,
        ticket: "ticket",
        ready: true,
        lines: ["Movie tomorrow?"],
        wait: 0,
        due: true,
      },
    ],
  };
  render(
    <Selective
      profile={profile}
      status="Polling"
      request={request}
      refresh={async () => undefined}
    />,
  );
  expect(screen.getByRole("alert").textContent).toContain("Reminder due");
  fireEvent.click(screen.getByText("Accept"));
  expect(request).not.toHaveBeenCalled();
  const field = screen.getByLabelText(
    "Write or edit your reply",
  ) as HTMLTextAreaElement;
  expect(field.value).toContain("Mira");
  fireEvent.click(screen.getByText("Review and send"));
  expect(request).not.toHaveBeenCalled();
  fireEvent.change(field, { target: { value: "Can we do 7 PM?" } });
  fireEvent.click(screen.getByText("Review and send"));
  expect(request).toHaveBeenCalledWith("selective/inbox", {
    ticket: "ticket",
    action: "send",
    text: "Can we do 7 PM?",
  });
  confirm.mockRestore();
});
