import { useState } from "react";
export const defaults = {
  mode: "Disabled",
  excluded: false,
  simple_greetings: false,
  casual_replies: false,
  assistant_name: "J.A.R.V.I.S",
  owner_name: "",
  public_facts: "",
  github: "",
  secretary: false,
  relationship: "Other",
  instructions: "",
  language: "match",
  memory: 0,
  hourly: 3,
  cooldown: 60,
  start: 0,
  end: 24,
  weekends: true,
};
type Rule = typeof defaults;
export type Profile = {
  inbox?: {
    ticket: string;
    lines: string[];
    owner_reply?: string;
    kind: string;
    date: number;
    due: boolean;
    remind?: number;
    ready: boolean;
    wait: number;
  }[];
  safety?: boolean;
  checks?: number;
  stopped: boolean;
  continuous?: boolean;
  attempted: boolean;
  tester: string;
  revision: number;
  live: boolean;
  rules: Record<string, Rule>;
  usage: { attempts: number; tokens: number };
  limit: number;
  uncertain: string[];
  cards: Record<
    string,
    {
      state: string;
      owner_action?: boolean;
      text: string;
      wait?: number;
      ticket: string;
      intent?: string;
      reason?: string;
      reply: string;
      language?: string;
    }
  >;
};
export function Selective({
  profile: p,
  status,
  request,
  refresh,
}: {
  profile: Profile;
  status: string;
  request: (path: string, body: unknown) => Promise<unknown>;
  refresh: () => Promise<unknown>;
}) {
  const [id, set] = useState(p.tester),
    [notice, show] = useState("");
  const r = p.rules[id] ?? defaults;
  const [saving, setSaving] = useState(false);
  const [editedRevision, markEdited] = useState<number>();
  const [version, resetForm] = useState(0);
  const dirty = p.live && p.stopped && editedRevision === p.revision;
  const locked = p.live && !p.stopped;
  async function run(path: string, body: unknown = {}) {
    if (path === "selective/rule") setSaving(true);
    show("");
    try {
      await request(path, body);
      await refresh();
      if (path === "selective/rule")
        show("Rule saved. Previous memory cleared.");
    } catch {
      show(
        path === "selective/rule"
          ? "Save unconfirmed. Check the saved profile above. Check names, remove links from public facts and use only the GitHub username. Refresh if the rule changed elsewhere."
          : "Action unconfirmed. Refresh the status before continuing. Never retry an uncertain send.",
      );
    } finally {
      if (path === "selective/rule") setSaving(false);
    }
  }
  if (p.safety)
    return (
      <main className="selective">
        <header>
          <b>Telegram · read-only check</b>
          <button
            className="stop"
            disabled={p.stopped}
            onClick={() => run("automation/emergency-stop")}
          >
            Emergency stop
          </button>
        </header>
        <article>
          <h2 role="status">{status}</h2>
          <p>Successful checks · {p.checks}</p>
          <p>
            No message polling, NVIDIA requests or sending.{" "}
            {p.stopped
              ? "Close the terminal with Ctrl+C."
              : "Checks run every five seconds for up to five minutes."}
          </p>
          {notice && <p>{notice}</p>}
        </article>
      </main>
    );
  return (
    <main className="selective">
      <header>
        <b>
          {p.continuous
            ? "Live Telegram · continuous"
            : p.live
              ? "Live Telegram · one attempt"
              : "Offline simulation"}
        </b>
        <button
          className="stop"
          onClick={() => run("automation/emergency-stop")}
        >
          Emergency stop
        </button>
        <button
          className="soft"
          onClick={async () => {
            await run("auth/logout");
            location.reload();
          }}
        >
          Sign out
        </button>
      </header>
      <h1>Selective replies</h1>
      <article>
        <h2>{status}</h2>
        <p>
          {p.live ? "NVIDIA" : "Simulated"} today · {p.usage.attempts} /{" "}
          {p.limit} attempts · {p.usage.tokens} tokens · UTC
        </p>
        <p>
          {p.live && (
            <strong>
              {p.continuous
                ? "Pinned tester only. Repeated replies until stopped. Cooldown, hourly and review rules apply. "
                : p.attempted
                  ? "One NVIDIA attempt used. Further messages cannot generate replies in this session. "
                  : "One NVIDIA attempt per pilot, including held drafts. "}
            </strong>
          )}
          Unknown contacts are blocked. Owner replies pause the contact. All
          replies include an AI label.
        </p>
        {p.continuous && (
          <p>
            <b>Saved casual replies · {r.casual_replies ? "On" : "Off"}</b>
            <br />
            Saved assistant · {r.assistant_name || defaults.assistant_name} ·
            Owner · {r.owner_name?.trim() || "No display name saved"}
            <br />
            Personal secretary ·{" "}
            {r.secretary ? "On" : "Off — invitations won’t be saved."}
            <br />
            Conversation memory ·{" "}
            {r.memory
              ? r.memory + " recent turns"
              : "Off — set Remembered turns before starting"}
            <br />
            Saved GitHub profile ·{" "}
            {r.github
              ? `https://github.com/${r.github}`
              : "Sharing off — no username saved"}
            <br />
            {r.mode !== "Auto reply" && "Requires Auto reply mode."}
          </p>
        )}
        {p.continuous && (!r.secretary || !r.owner_name?.trim()) && (
          <div>
            <strong>Personal secretary setup</strong>
            <p>
              {locked ? "Stop polling first. " : ""}Enter the owner display
              name, select Personal secretary and save the rule. Review the
              saved name and status above before starting.
            </p>
            {!locked && (
              <button
                type="button"
                className="soft"
                onClick={() => {
                  const field = document.querySelector<HTMLInputElement>(
                    '#contact-rule input[name="owner_name"]',
                  );
                  field?.scrollIntoView({ block: "center" });
                  field?.focus();
                }}
              >
                Go to assistant identity
              </button>
            )}
          </div>
        )}
        {dirty && (
          <div role="alert">
            <p>
              Unsaved changes. Save before starting. Saving clears pending
              replies and memory for this contact.
            </p>
            <button type="submit" form="contact-rule" disabled={saving}>
              {saving ? "Saving…" : "Save changes"}
            </button>
            <button
              type="button"
              className="soft"
              disabled={saving}
              onClick={() => {
                if (confirm("Discard unsaved contact changes?")) {
                  markEdited(undefined);
                  show("");
                  resetForm((n) => n + 1);
                }
              }}
            >
              Discard changes
            </button>
          </div>
        )}
        {p.stopped && (
          <button
            disabled={saving || dirty || !!p.uncertain.length}
            onClick={() => {
              if (
                !p.live ||
                confirm(
                  p.continuous
                    ? "Start ongoing polling for the pinned tester? Profile, text and enabled history may go to NVIDIA. Auto reply can send multiple real messages until stopped."
                    : "Start five minutes of real polling for the pinned tester? The saved mode may share profile, text and memory with NVIDIA and automatically send one real reply.",
                )
              )
                void run("selective/start", { revision: p.revision });
            }}
          >
            {p.continuous
              ? "Start continuous replies"
              : p.live
                ? "Start live pilot"
                : "Start simulation"}
          </button>
        )}
        {p.uncertain.map((k) => (
          <p key={k}>
            Delivery uncertain · …{k.slice(-4)}. Check Telegram manually. Do not
            resend.
            <button
              disabled={!p.stopped}
              onClick={() => {
                if (
                  confirm(
                    "Already checked Telegram? Clear the lock without resending?",
                  )
                )
                  void run("selective/resolve/" + k);
              }}
            >
              Resolve without retry
            </button>
          </p>
        ))}
      </article>
      <p role="status">{notice}</p>
      {p.continuous && r.secretary && (
        <article>
          <h2>Owner inbox · {p.inbox?.length ?? 0} pending</h2>
          {!p.inbox?.length && (
            <p>New invitations and messages will appear here.</p>
          )}
          {p.inbox
            ?.slice()
            .reverse()
            .map((item) => (
              <section key={item.ticket}>
                <h3>
                  {item.kind} · Pinned tester ·{" "}
                  {new Date(item.date * 1000).toLocaleString()}
                </h3>
                {item.due ? (
                  <strong role="alert">Reminder due</strong>
                ) : item.remind ? (
                  <p>
                    Reminder at{" "}
                    {new Date(item.remind * 1000).toLocaleTimeString()}
                  </p>
                ) : null}
                <ul>
                  {item.lines.map((line, i) => (
                    <li key={i}>{line}</li>
                  ))}
                </ul>
                {item.owner_reply && (
                  <p>
                    <b>Previous owner reply</b> · {item.owner_reply}
                  </p>
                )}
                {item.ready ? (
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      const text = String(
                        new FormData(e.currentTarget).get("answer") ?? "",
                      ).trim();
                      if (
                        text &&
                        confirm(
                          "Send this real Telegram reply to the pinned tester?\nAI assistant · " +
                            text,
                        )
                      )
                        void run("selective/inbox", {
                          ticket: item.ticket,
                          action: "send",
                          text,
                        });
                    }}
                  >
                    {item.kind === "Invitation" &&
                      !item.owner_reply &&
                      (
                        ["Accept", "Decline", "Suggest another time"] as const
                      ).map((choice) => (
                        <button
                          type="button"
                          className="soft"
                          key={choice}
                          onClick={(e) => {
                            const field =
                              e.currentTarget.form!.elements.namedItem(
                                "answer",
                              ) as HTMLTextAreaElement;
                            field.value =
                              choice === "Accept"
                                ? r.owner_name + " confirms the plan."
                                : choice === "Decline"
                                  ? r.owner_name + " can't make it."
                                  : "Would another time work for you?";
                            field.focus();
                          }}
                        >
                          {choice}
                        </button>
                      ))}
                    <label>
                      Write or edit your reply
                      <textarea required maxLength={600} name="answer" />
                    </label>
                    <button>Review and send</button>
                  </form>
                ) : (
                  <p>
                    {item.wait > 0
                      ? "Cooldown · " + item.wait + "s"
                      : "Replies require the latest eligible message. You can also reply in Telegram."}
                  </p>
                )}
                <button
                  type="button"
                  className="soft"
                  onClick={() =>
                    void run("selective/inbox", {
                      ticket: item.ticket,
                      action: "remind",
                    })
                  }
                >
                  Remind in 10 min
                </button>
                <button
                  type="button"
                  className="soft"
                  onClick={() => {
                    if (confirm("Dismiss this request without sending?"))
                      void run("selective/inbox", {
                        ticket: item.ticket,
                        action: "dismiss",
                      });
                  }}
                >
                  Dismiss
                </button>
              </section>
            ))}
        </article>
      )}
      <div className="panes">
        <article>
          <h2>Contact rules</h2>
          {p.live && !p.stopped && (
            <p>
              Saved mode · {r.mode}. During polling you can only pause, disable
              or exclude. Stop before changing modes. Held drafts cannot be
              approved retroactively.
            </p>
          )}
          {!p.live && (
            <label>
              Simulated user ID
              <input
                value={id}
                onChange={(e) => set(e.target.value)}
                inputMode="numeric"
              />
            </label>
          )}
          {Object.entries(p.rules).map(([k, v]) => (
            <button className="soft" key={k} onClick={() => set(k)}>
              {p.live ? "Pinned tester" : k} ·{" "}
              {v.excluded ? "Excluded" : v.mode}
            </button>
          ))}
          <form
            id="contact-rule"
            key={id + "-" + p.revision + "-" + locked + "-" + version}
            onChange={() => {
              if (p.live && p.stopped) {
                markEdited(p.revision);
                show("");
              }
            }}
            onSubmit={(e) => {
              e.preventDefault();
              const form = new FormData(e.currentTarget);
              if (
                p.live &&
                !p.stopped &&
                !form.has("excluded") &&
                !["Paused", "Disabled"].includes(String(form.get("mode")))
              ) {
                show("Stop polling before editing this rule.");
                return;
              }
              const github = e.currentTarget.elements.namedItem(
                "github",
              ) as HTMLInputElement | null;
              if (github && !locked) {
                const value = github.value.trim();
                const match =
                  /^(?:https:\/\/(?:www\.)?github\.com\/|@)?([a-z0-9][a-z0-9-]{0,38})\/?$/i.exec(
                    value,
                  );
                if (
                  value &&
                  (!match || match[1].endsWith("-") || match[1].includes("--"))
                ) {
                  github.setCustomValidity(
                    "Use a GitHub username or a profile URL without a repository path.",
                  );
                  github.reportValidity();
                  return;
                }
                form.set("github", match?.[1] ?? "");
              }
              const rule = Object.fromEntries(
                Object.entries(defaults).map(([key, val]) => [
                  key,
                  typeof val === "number"
                    ? Number(form.get(key))
                    : typeof val === "boolean"
                      ? (key === "casual_replies" &&
                          (locked || !p.continuous)) ||
                        (key === "simple_greetings" && locked) ||
                        (key === "secretary" && (locked || !p.continuous))
                        ? !!r[key]
                        : form.has(key)
                      : (form.get(key) ?? r[key as keyof Rule]),
                ]),
              );
              if (
                !locked &&
                rule.secretary &&
                !rule.excluded &&
                !["Disabled", "Paused"].includes(String(rule.mode)) &&
                (!Number(rule.memory) || !String(rule.owner_name ?? "").trim())
              ) {
                show(
                  "Personal secretary needs an owner display name and at least one remembered turn.",
                );
                return;
              }
              void run("selective/rule", {
                contact: id,
                rule,
                revision: p.revision,
              });
            }}
          >
            <label>
              Mode
              <select name="mode" defaultValue={r.mode}>
                {[
                  "Disabled",
                  "Draft only",
                  "Auto reply",
                  "Manual approval",
                  "Paused",
                ].map((m) => (
                  <option
                    key={m}
                    disabled={
                      p.live &&
                      !p.stopped &&
                      !["Disabled", "Paused"].includes(m)
                    }
                  >
                    {m}
                  </option>
                ))}
              </select>
            </label>
            <label>
              <input
                name="excluded"
                type="checkbox"
                defaultChecked={r.excluded}
              />{" "}
              Exclude this contact
            </label>
            <label>
              <input
                name="simple_greetings"
                disabled={locked}
                type="checkbox"
                defaultChecked={r.simple_greetings}
              />{" "}
              Allow simple greetings in Auto reply
            </label>
            {p.continuous && (
              <label>
                <input
                  type="checkbox"
                  name="casual_replies"
                  disabled={locked}
                  defaultChecked={r.casual_replies}
                />{" "}
                Allow low-risk casual replies
                <small>
                  {" "}
                  Sends eligible AI drafts to the pinned tester without
                  approval. The model can misunderstand or invent details.
                </small>
              </label>
            )}
            <label>
              Reply language
              <select name="language" defaultValue={r.language}>
                {[
                  "match",
                  "english",
                  "telugu",
                  "hindi",
                  "hinglish",
                  "romanized_telugu",
                ].map((m) => (
                  <option key={m}>{m}</option>
                ))}
              </select>
            </label>
            {p.live && (
              <fieldset disabled={locked}>
                <legend>Assistant identity for this contact</legend>
                {p.continuous && (
                  <>
                    <label>
                      <input
                        type="checkbox"
                        name="secretary"
                        defaultChecked={!!r.secretary}
                      />{" "}
                      Personal secretary
                    </label>
                    <small>
                      Requires an owner name and 1–3 remembered turns. Saves up
                      to 15 requests locally. Turning this off clears the inbox.
                      Reminders appear on this dashboard only.
                    </small>
                    <label>
                      Relationship
                      <select
                        name="relationship"
                        defaultValue={r.relationship ?? "Other"}
                      >
                        {["Friend", "Colleague", "Recruiter", "Other"].map(
                          (x) => (
                            <option key={x}>{x}</option>
                          ),
                        )}
                      </select>
                    </label>
                  </>
                )}
                <p>
                  These fields go to NVIDIA and may be shared with this tester.
                  Leave private information out.
                </p>
                <label>
                  Assistant name
                  <input
                    name="assistant_name"
                    required
                    maxLength={36}
                    defaultValue={r.assistant_name ?? defaults.assistant_name}
                  />
                </label>
                <label>
                  Owner display name
                  <input
                    name="owner_name"
                    maxLength={50}
                    placeholder="Lokesh"
                    defaultValue={r.owner_name ?? ""}
                  />
                </label>
                <label>
                  Approved public facts and projects
                  <textarea
                    name="public_facts"
                    maxLength={360}
                    defaultValue={r.public_facts ?? ""}
                  />
                </label>
                <label>
                  Shareable GitHub username
                  <input
                    name="github"
                    maxLength={80}
                    onInput={(e) => e.currentTarget.setCustomValidity("")}
                    placeholder="Username or GitHub profile URL"
                    defaultValue={r.github ?? ""}
                  />
                </label>
              </fieldset>
            )}
            <label>
              AI instructions
              <textarea
                name="instructions"
                maxLength={180}
                defaultValue={r.instructions}
              />
            </label>
            {!p.live && (
              <small>
                Local templates preview language and rules. Custom wording
                requires NVIDIA.
              </small>
            )}
            {(
              [
                ["memory", "Remembered turns", 0, 3],
                ["hourly", "Replies per hour", 1, 20],
                ["cooldown", "Minimum seconds between replies", 10, 3600],
                ["start", "Start hour · IST", 0, 23],
                ["end", "End hour · IST", 1, 24],
              ] as const
            ).map(([key, name, min, max]) => (
              <label key={key}>
                {name}
                <input
                  required
                  type="number"
                  min={min}
                  max={max}
                  name={key}
                  defaultValue={r[key]}
                />
              </label>
            ))}
            <label>
              <input
                name="weekends"
                type="checkbox"
                defaultChecked={r.weekends}
              />{" "}
              Include weekends
            </label>
            <button disabled={saving}>Save rule</button>
            {notice && <p role="status">{notice}</p>}
            {dirty && <small>Save your changes before starting polling.</small>}
            <small>
              Saving clears pending replies and memory for this contact.
            </small>
          </form>
        </article>
        <section>
          {!p.live && (
            <article>
              <h2>Try an ordinary message</h2>
              <small>
                Local templates only. Cooldown previews use no quota.
              </small>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  const f = new FormData(e.currentTarget);
                  void run("selective/example", {
                    contact: id,
                    text: f.get("text"),
                    outgoing: f.has("outgoing"),
                  });
                }}
              >
                <label>
                  Test message
                  <textarea name="text" required maxLength={600} />
                </label>
                <label>
                  <input type="checkbox" name="outgoing" /> Owner takeover
                </label>
                <button disabled={p.stopped}>Simulate message</button>
              </form>
            </article>
          )}
          {Object.entries(p.cards).map(([k, c]) => (
            <article key={c.ticket}>
              <h2>
                {p.live ? "Pinned tester" : k} · {c.state}
                {c.state === "accepted" &&
                  c.owner_action &&
                  " · Owner inbox decision"}
              </h2>
              <p>{c.text}</p>
              <small>
                {c.intent && c.intent + " · "}
                {c.language?.replace("_", " ")}
              </small>
              {c.state === "waiting for cooldown" && (
                <p>
                  Waiting {c.wait ?? 0}s. Only the latest message will be
                  considered after cooldown. A newer message replaces it.
                </p>
              )}
              {c.state !== "waiting for cooldown" && c.wait !== undefined && (
                <p>
                  {p.live
                    ? "Message skipped. No reply queued. "
                    : "Local preview only. No reply queued. "}
                  {c.wait > 0
                    ? "Try again in " + c.wait + " seconds."
                    : p.live
                      ? "Ready for a new message."
                      : "You can simulate again."}
                </p>
              )}
              {c.state === "review required" && (
                <p>
                  {c.reason
                    ? c.reason + ". Reply withheld."
                    : c.intent === "unknown"
                      ? "Intent unclear. Auto reply was held."
                      : "This message needs human review."}
                </p>
              )}
              {c.state === "Manual approval" ? (
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    const text = new FormData(e.currentTarget).get("reply");
                    if (
                      !p.live ||
                      confirm("Send this real reply with AI disclosure?")
                    )
                      void run("selective/decision", {
                        ticket: c.ticket,
                        approve: true,
                        text,
                      });
                  }}
                >
                  <label>
                    AI assistant ·{" "}
                    <textarea
                      name="reply"
                      maxLength={700}
                      required
                      defaultValue={c.reply.replace(/^AI assistant · /, "")}
                    />
                  </label>
                  <button>
                    {p.live ? "Approve real reply" : "Approve simulation"}
                  </button>
                </form>
              ) : (
                <p>{c.reply}</p>
              )}
              {["Manual approval", "Draft only", "review required"].includes(
                c.state,
              ) && (
                <button
                  className="soft"
                  onClick={() =>
                    run("selective/decision", {
                      ticket: c.ticket,
                      approve: false,
                    })
                  }
                >
                  Discard
                </button>
              )}
            </article>
          ))}
        </section>
      </div>
    </main>
  );
}
