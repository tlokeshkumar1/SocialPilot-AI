import { Playground, type Lab } from "./Playground";
import { Selective, type Profile } from "./Selective";
import React, { useState } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, NavLink, useLocation } from "react-router-dom";
import {
  QueryClient,
  QueryClientProvider,
  useQuery,
} from "@tanstack/react-query";
import {
  Orbit,
  Inbox,
  Users,
  Shield,
  Activity,
  Settings,
  LayoutDashboard,
  OctagonPause,
  CheckCheck,
  Sun,
  Plug,
  LogOut,
} from "lucide-react";
import "./style.css";
const client = new QueryClient();
const pages = [
  "Overview",
  "Inbox",
  "Contacts",
  "Rules",
  "Approvals",
  "Connections",
  "Activity",
  "Settings",
];
const icons = [
  LayoutDashboard,
  Inbox,
  Users,
  Shield,
  CheckCheck,
  Plug,
  Activity,
  Settings,
];
let session = { access: "", refresh: "" };
async function request(
  path: string,
  body?: unknown,
  method = body ? "POST" : "GET",
  retry = true,
): Promise<any> {
  const r = await fetch("/api/v1/" + path, {
    method,
    headers: {
      "Content-Type": "application/json",
      Authorization: "Bearer " + session.access,
    },
    body: JSON.stringify(body),
  });
  if (r.status === 401 && session.refresh && retry) {
    session = await request(
      "auth/refresh",
      { refresh: session.refresh },
      "POST",
      false,
    );
    return request(path, body, method, false);
  }
  if (!r.ok)
    throw Error(
      "Request failed (" + r.status + "). Check your input or sign in again.",
    );
  return r.json();
}
const initial = {
  revision: 0,
  mode: "DRAFT_ONLY",
  excluded: false,
  takeover: false,
  personality: "Professional",
  topics: ["recruitment", "business", "unknown", "advertising"],
  summary: "",
  pause_until: 0,
};
type Policy = typeof initial;
type Entry = {
  id: string;
  contact: string;
  state: string;
  created: string;
  body: {
    text: string;
    intent: string;
    reply: string;
    language: string;
    risk_level: string;
    owner_request?: boolean;
    attempts?: number;
    next_attempt?: number;
    confidence: number;
  };
};
type Control = {
  phase: string;
  ticket: string;
  question: string;
  send: boolean;
  draft?: { intent: string; text: string };
  metrics: {
    latency_ms?: number;
    input?: number;
    output?: number;
    total?: number;
    reasoning?: number;
  };
};
function Review({
  data,
  refresh,
}: {
  data: Control;
  refresh: () => Promise<unknown>;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [edit, setEdit] = useState(data.draft?.text ?? "");
  const { phase, draft, metrics: m } = data;
  async function run(action: string, text = "") {
    setBusy(true);
    try {
      await request("controlled", { action, text, ticket: data.ticket });
    } catch {
      setError(
        "Action unconfirmed. Check the status before proceeding. Do not resend.",
      );
    } finally {
      await refresh();
      setBusy(false);
    }
  }
  return (
    <article aria-live="polite">
      <h2>Manual reply · {phase}</h2>
      {phase === "eligible" && (
        <>
          <p>
            One NVIDIA Lightning request, up to 256 output tokens. Only this
            question leaves the inbox for inference.
          </p>
          <blockquote>{data.question}</blockquote>
          <button
            disabled={busy}
            onClick={() => {
              if (
                window.confirm(
                  "Approve one NVIDIA request with this test question? This uses your quota. No Telegram reply will be sent.",
                )
              )
                void run("generate");
            }}
          >
            Generate AI Reply
          </button>
        </>
      )}
      {m.total && (
        <p>
          {m.latency_ms} ms · {m.input} input + {m.output} output = {m.total}{" "}
          tokens · reasoning {m.reasoning ?? "unreported"}
        </p>
      )}
      {draft && ["review", "confirm"].includes(phase) && (
        <>
          <p>Intent · {draft.intent}</p>
          {phase === "review" ? (
            <>
              <label>
                AI reply
                <textarea
                  rows={5}
                  style={{ width: "100%" }}
                  maxLength={800}
                  value={edit}
                  onChange={(e) => setEdit(e.target.value)}
                />
              </label>
              {data.send ? (
                <button
                  disabled={busy || !edit.trim()}
                  onClick={() => run("prepare", edit)}
                >
                  Review for sending
                </button>
              ) : (
                <p>Draft only · sending locked for this session</p>
              )}
            </>
          ) : (
            <>
              <p>
                One real Telegram reply to your selected test contact from your
                connected account
              </p>
              <pre style={{ whiteSpace: "pre-wrap" }}>{draft.text}</pre>
              <button disabled={busy} onClick={() => run("back")}>
                Back to edit
              </button>
              <button
                className="stop"
                disabled={busy}
                onClick={() => run("send", draft.text)}
              >
                Approve and send one real reply
              </button>
            </>
          )}
          <button disabled={busy} onClick={() => run("reject")}>
            Reject draft
          </button>
        </>
      )}
      {phase === "accepted" && (
        <p>Telegram accepted the reply. Confirm receipt with the tester.</p>
      )}
      {phase === "uncertain" && <p>Check Telegram manually. Do not retry.</p>}
      {error && <p role="alert">{error}</p>}
    </article>
  );
}

type Data = {
  playground?: Lab;
  selective?: Profile;
  demo?: boolean;
  controlled?: Control;
  receiver?: string;
  challenge?: string;
  business_status: string;
  instagram_mode?: string;
  ig_live?: {
    active: boolean;
    auto: boolean;
    chat?: boolean;
    takeover?: boolean;
    sender: string | null;
    fresh: string[];
  } | null;
  contacts: { id: string; policy: Policy }[];
  events: Entry[];
  audit: { id: string; created: string; action: string }[];
  rules: Record<string, any>;
  usage: { id: string; attempts: number; tokens: number }[];
  model: string;
  limit: number;
  provider: string;
  today: string;
};
export function ManualInstagram({ provider }: { provider: string }) {
  const [reply, setReply] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  return (
    <article>
      <h2>Instagram · Manual draft</h2>
      <p>
        Personal, Creator or Business. Paste one conversation. Review and send
        in Instagram yourself. No inbox connection or automatic sending.
      </p>
      <form
        onChange={() => {
          setReply("");
          setNotice("");
        }}
        onSubmit={async (e) => {
          e.preventDefault();
          const fields = new FormData(e.currentTarget);
          setBusy(true);
          setReply("");
          setNotice("");
          try {
            const result = await request("instagram/manual", {
              message: fields.get("message"),
              context: fields.get("context"),
              consent: true,
            });
            setReply(result.reply);
            setNotice(
              result.mode === "mock"
                ? "Offline sample only"
                : "Review before copying",
            );
          } catch {
            setNotice(
              "No draft available. Check emergency stop, message content and model limits.",
            );
          } finally {
            setBusy(false);
          }
        }}
      >
        <fieldset disabled={busy}>
          <label>
            Previous incoming messages (optional)
            <textarea name="context" maxLength={500} />
          </label>
          <label>
            Latest Instagram DM
            <textarea name="message" maxLength={1400} required />
          </label>
          <label>
            <input required type="checkbox" />I have permission to process this
            text {provider === "nim" ? "with NVIDIA" : "as a local sample"}.
          </label>
          <button>Generate draft</button>
          <button
            type="reset"
            onClick={() => {
              setReply("");
              setNotice("");
            }}
          >
            Clear
          </button>
        </fieldset>
      </form>
      <p role="status">{notice}</p>
      {reply && (
        <>
          <p>{reply}</p>
          <button
            onClick={async () => {
              try {
                await navigator.clipboard.writeText(reply);
                setNotice("Copied. Send manually in Instagram.");
              } catch {
                setNotice("Select the draft text and copy it manually.");
              }
            }}
          >
            Copy draft
          </button>
        </>
      )}
    </article>
  );
}

export function InstagramSetup() {
  const [link, setLink] = useState("");
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  async function run(action: string, body: object = {}) {
    setBusy(true);
    setStatus("");
    try {
      const result = await request("setup/instagram" + action, body);
      if (!action) {
        setLink(result.url);
        setStatus(
          "Open Instagram in a new tab and finish within five minutes.",
        );
      } else {
        setLink("");
        setStatus(
          action === "/callback"
            ? "Account verified. Subscribe to messages next."
            : "Message subscription accepted. Delivery remains disabled.",
        );
      }
    } catch {
      setStatus(
        "Setup failed. Check the professional account, grants and redirect. Restart if the login expired.",
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <article>
      <h2>Instagram · Receive only</h2>
      <p>
        Use a Creator or Business account. Approval records a local decision. No
        DM will be sent.
      </p>
      <button disabled={busy} onClick={() => run("")}>
        Start Instagram Login
      </button>
      {link && (
        <>
          <p>
            <a href={link} target="_blank" rel="noreferrer">
              Continue to Instagram
            </a>
          </p>
          <form
            onSubmit={(event) => {
              event.preventDefault();
              const form = event.currentTarget;
              const raw = String(new FormData(form).get("redirect"));
              form.reset();
              try {
                const url = new URL(raw);
                const auth = new URL(link).searchParams;
                const expected = new URL(auth.get("redirect_uri")!);
                const code = url.searchParams.get("code");
                const state = url.searchParams.get("state");
                if (
                  url.origin !== expected.origin ||
                  url.pathname !== expected.pathname ||
                  !code ||
                  !state ||
                  state !== auth.get("state")
                )
                  throw Error();
                void run("/callback", { code, state });
              } catch {
                setStatus("Use the complete returned URL from this login.");
              }
            }}
          >
            <label>
              Returned URL from your own HTTPS callback
              <input
                type="password"
                name="redirect"
                autoComplete="off"
                required
              />
            </label>
            <button disabled={busy}>Verify account</button>
          </form>
        </>
      )}
      <button disabled={busy} onClick={() => run("/subscribe")}>
        Subscribe to messages
      </button>
      <p role="status">{status}</p>
      <p>
        Enable Instagram in Rules. Save each consenting contact as
        instagram:&lt;scoped ID&gt; in DRAFT_ONLY mode.
      </p>
    </article>
  );
}

export function App() {
  const [testChat, chat] = useState("");
  const [logged, set] = useState(false),
    [notice, notify] = useState(""),
    [dark, toggle] = useState(false);
  const [key, K] = useState("demo:visitor"),
    [policy, P] = useState(initial),
    [filter, F] = useState(""),
    [category, C] = useState("");
  const syncPolicy = () => {
    if (dContact()) P(dContact()!.policy);
    else P(initial);
  };
  function dContact() {
    return q.data?.contacts.find((c) => c.id === key);
  }
  const page = useLocation().pathname.slice(1) || "Overview";
  const q = useQuery<Data>({
    queryKey: ["dashboard"],
    queryFn: () => request("dashboard"),
    enabled: logged,
    refetchInterval: (query) => (query.state.data?.receiver ? 2000 : 15000),
    retry: false,
  });
  const d = q.data;
  React.useEffect(syncPolicy, [key, dContact()?.policy.revision]);
  async function act(path: string, body: unknown = {}, method = "POST") {
    try {
      const result = await request(path, body, method);
      notify(
        result?.delivery
          ? result.delivery === "sent"
            ? "Instagram accepted the reply."
            : "Instagram delivery " +
              result.delivery +
              ". Check Instagram before taking further action."
          : typeof result === "string"
            ? "Simulation · " + result
            : "Saved · no messages sent",
      );
      await q.refetch();
    } catch (e) {
      notify(String(e));
    }
  }
  if (!logged)
    return (
      <main className="login">
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            try {
              session = await request("auth/login", {
                password: new FormData(e.currentTarget).get("password"),
              });
              set(true);
              notify("");
            } catch (e) {
              notify(String(e));
            }
          }}
        >
          <Orbit size={48} />
          <h1>SocialPilot AI</h1>
          <p>Your conversations, your rules.</p>
          <input
            name="password"
            type="password"
            required
            placeholder="Owner password"
            aria-label="Owner password"
          />
          <button>Sign in</button>
          <p>{notice}</p>
          <small>
            First visit? Create the owner from the backend terminal with python
            -m app.main.
          </small>
        </form>
      </main>
    );
  if (!d)
    return (
      <main>
        {q.isError ? (
          <button onClick={() => location.reload()}>Sign in again</button>
        ) : (
          "Loading…"
        )}
      </main>
    );
  if (d.playground)
    return (
      <Playground
        lab={d.playground}
        request={request}
        refresh={() => q.refetch()}
      />
    );
  if (d.selective)
    return (
      <Selective
        profile={d.selective}
        status={
          q.isError ? "Disconnected · stop in the terminal" : (d.receiver ?? "")
        }
        request={request}
        refresh={() => q.refetch()}
      />
    );
  if (d.receiver)
    return (
      <main>
        <header>
          <span>Telegram · {d.demo ? "Controlled test" : "Receive only"}</span>
          <button
            className="stop"
            onClick={() => act("automation/emergency-stop")}
          >
            Emergency stop
          </button>
          <button
            className="soft"
            onClick={async () => {
              await request("auth/logout", {});
              location.reload();
            }}
          >
            Sign out
          </button>
        </header>
        <h1>Test inbox</h1>
        <p>
          {d.demo
            ? "Each live action requires approval."
            : "No AI processing or outgoing messages."}{" "}
          Session ends after five minutes.
        </p>
        {q.isError ? (
          <article>
            Connection lost. Close the receiver terminal before restarting.
          </article>
        ) : (
          <>
            <article>
              <h2>{d.receiver}</h2>
              {d.challenge && (
                <>
                  <p>
                    Share this exact phrase privately with the selected tester.
                    Only the first matching text can appear here.
                  </p>
                  <strong>{d.challenge}</strong>
                </>
              )}
            </article>
            {d.events.map((e) => (
              <article key={e.id}>
                <h2>{e.contact}</h2>
                <p>{e.body.text}</p>
                <small>{new Date(e.created).toLocaleString()}</small>
              </article>
            ))}
            {d.controlled && (
              <Review
                key={d.controlled.ticket + d.controlled.phase}
                data={d.controlled}
                refresh={() => q.refetch()}
              />
            )}
          </>
        )}
      </main>
    );
  const drafts = d.events.filter((e) => e.state === "draft"),
    usage = d.usage.find((u) => u.id === d.today);
  const local = (s: string) =>
    new Date(s).toLocaleString("en-IN", { timeZone: d.rules.timezone });
  const armed =
    d.ig_live?.active &&
    d.ig_live.auto &&
    d.contacts.some(
      (c) =>
        c.id === d.ig_live?.sender &&
        c.policy.mode === "AUTO_REPLY" &&
        !c.policy.takeover &&
        !c.policy.excluded,
    ) &&
    d.rules.platforms?.includes("instagram");
  const canSend = (e: Entry) =>
    d.ig_live?.active &&
    !d.rules.stop &&
    d.ig_live.sender === e.contact &&
    d.ig_live.fresh.includes(e.id);
  const list = (items: Entry[]) =>
    items.length ? (
      items.map((e) => (
        <article key={e.id}>
          <div className="row">
            <b>{e.contact}</b>
            {e.state === "awaiting_review" && (
              <button onClick={() => act("draft/" + e.id)}>
                Generate mock draft
              </button>
            )}
            {e.state === "uncertain" && (
              <small>
                Check provider history first. Neither choice resends.
                <button
                  onClick={() =>
                    confirm("Confirm verified delivery?") &&
                    act("recovery/" + e.id + "/confirmed")
                  }
                >
                  Mark delivered
                </button>
                <button
                  className="soft"
                  onClick={() =>
                    confirm("Close without resending?") &&
                    act("recovery/" + e.id + "/abandon")
                  }
                >
                  Abandon
                </button>
              </small>
            )}
            {e.state === "queued" && (
              <small>
                Attempts {e.body.attempts ?? 0}{" "}
                {e.body.next_attempt
                  ? " · Retry after " +
                    local(new Date(e.body.next_attempt * 1000).toISOString())
                  : ""}
              </small>
            )}
            <span>{e.state}</span>
          </div>
          <small>
            {local(e.created)} · {e.body.intent} {e.body.language}{" "}
            {e.body.risk_level}{" "}
            {e.body.confidence != null
              ? " · heuristic " + e.body.confidence
              : ""}
          </small>
          {e.body.owner_request && (
            <strong>Personal secretary · Owner decision needed</strong>
          )}
          <p>{e.body.text}</p>
          {e.state === "draft" ? (
            <form
              onSubmit={(ev) => {
                ev.preventDefault();
                if (canSend(e)) {
                  const reply = String(
                    new FormData(ev.currentTarget).get("reply") ?? "",
                  ).trim();
                  if (
                    reply &&
                    window.confirm(
                      "Send this real Instagram reply to " +
                        e.contact +
                        "?\n\nAI assistant · " +
                        reply,
                    )
                  ) {
                    act("instagram/send/" + e.id, { reply });
                  }
                  return;
                }
                act("approvals/" + e.id, {
                  action: "approve",
                  reply: new FormData(ev.currentTarget).get("reply"),
                });
              }}
            >
              <textarea
                aria-label="Reply"
                name="reply"
                defaultValue={e.body.reply}
              />
              <button>
                {canSend(e) ? "Approve & Send" : "Approve dry run"}
              </button>{" "}
              <button
                type="button"
                className="soft"
                onClick={() => act("approvals/" + e.id, { action: "reject" })}
              >
                Reject
              </button>{" "}
              <button
                type="button"
                className="soft"
                onClick={() => act("approvals/" + e.id, { action: "ignore" })}
              >
                Ignore
              </button>
            </form>
          ) : (
            <p>{e.body.reply}</p>
          )}
        </article>
      ))
    ) : (
      <article>No conversations here yet.</article>
    );
  const search = (
    <input
      placeholder="Search contacts and messages"
      value={filter}
      onChange={(e) => F(e.target.value)}
    />
  );
  const matches = (s: string) => s.toLowerCase().includes(filter.toLowerCase());
  return (
    <div className={dark ? "shell dark" : "shell"}>
      <aside>
        <h2>
          <Orbit /> SocialPilot AI
        </h2>
        <nav>
          {pages.map((name, i) => {
            const Icon = icons[i];
            return (
              <NavLink
                key={name}
                to={i ? "/" + name : "/"}
                onClick={() => {
                  notify("");
                  F("");
                }}
              >
                <Icon size={18} />
                {name}
              </NavLink>
            );
          })}
        </nav>
      </aside>
      <main>
        <header>
          <span>
            ●{" "}
            {d.rules.stop
              ? "Stopped"
              : d.ig_live?.takeover
                ? "Instagram paused · sending disarmed"
                : d.ig_live?.active
                  ? armed
                    ? d.ig_live.chat
                      ? "LIVE · Instagram · selective AI chat"
                      : "LIVE · Instagram · auto greetings"
                    : "LIVE · Instagram · manual send"
                  : "Dry run"}{" "}
            · {d.provider}
          </span>
          <button
            className="soft"
            aria-label="Theme"
            onClick={() => toggle(!dark)}
          >
            <Sun />
          </button>
          <button
            className="soft"
            aria-label="Log out"
            onClick={async () => {
              try {
                await request("auth/logout", {});
              } finally {
                location.reload();
              }
            }}
          >
            <LogOut />
          </button>
          <button
            className="stop"
            onClick={() => act("automation/emergency-stop")}
          >
            <OctagonPause size={17} /> Emergency stop
          </button>
        </header>
        <h1>{page}</h1>
        {notice && <p role="status">{notice}</p>}
        {q.isError && <p>Refresh failed. Showing stale data.</p>}
        {page === "Overview" && (
          <>
            <p>Last 200 events · {d.rules.timezone}</p>
            <section>
              {[
                ["Pending review", drafts.length],
                ["Flagged", d.events.filter((x) => x.state === "flag").length],
                [
                  "Excluded",
                  d.contacts.filter((x) => x.policy.excluded).length,
                ],
                ["NIM today", (usage?.attempts || 0) + " / " + d.limit],
              ].map(([title, n]) => (
                <article key={title}>
                  {title}
                  <strong>{n}</strong>
                </article>
              ))}
            </section>
            <div className="grid2">
              <div>
                <h2>Recent conversations</h2>
                {list(d.events.slice(0, 4))}
              </div>
              <div>
                <h2>Test a conversation</h2>
                <article>
                  <p>
                    Synthetic input only. Allow a demo contact in Contacts
                    first.
                  </p>
                  <input
                    aria-label="Test contact"
                    value={key}
                    onChange={(e) => K(e.target.value)}
                  />
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      act("simulate", {
                        contact: key,
                        text: new FormData(e.currentTarget).get("text"),
                        event: crypto.randomUUID(),
                      });
                    }}
                  >
                    <textarea
                      name="text"
                      required
                      placeholder="Type a sample message"
                    />
                    <button>Simulate</button>
                  </form>
                </article>
              </div>
            </div>
          </>
        )}
        {page === "Approvals" &&
          (drafts.some((e) => e.body.owner_request) ? (
            <>
              <h2>Personal secretary · Owner requests</h2>
              {list(drafts.filter((e) => e.body.owner_request))}
              <h2>Other drafts</h2>
              {list(drafts.filter((e) => !e.body.owner_request))}
            </>
          ) : (
            list(drafts)
          ))}
        {page === "Inbox" && (
          <>
            {search}
            <select
              aria-label="Category"
              onChange={(e) => C(e.target.value)}
              value={category}
            >
              {[
                "",
                "recruitment",
                "advertising",
                "unknown",
                "spam",
                "business",
                "suspicious",
              ].map((x) => (
                <option key={x} value={x}>
                  {x || "All categories"}
                </option>
              ))}
            </select>
            {list(
              d.events.filter(
                (e) =>
                  matches(e.contact + " " + e.body.text) &&
                  (!category || category === e.body.intent),
              ),
            )}
          </>
        )}
        {page === "Contacts" && (
          <div className="grid2">
            <article>
              {search}
              {d.contacts
                .filter((c) => matches(c.id))
                .map((c) => (
                  <button
                    key={c.id}
                    className="soft"
                    onClick={() => {
                      K(c.id);
                      P(c.policy);
                    }}
                  >
                    {c.id} ·{" "}
                    {c.policy.excluded
                      ? "Excluded"
                      : c.policy.takeover
                        ? "Manual"
                        : c.policy.mode}
                  </button>
                ))}
            </article>
            <article>
              <h2>Contact policy</h2>
              <input
                aria-label="Contact ID"
                value={key}
                onChange={(e) => {
                  K(e.target.value);
                  P(
                    d.contacts.find((c) => c.id === e.target.value)?.policy ??
                      initial,
                  );
                }}
              />
              <select
                aria-label="Mode"
                value={policy.mode}
                onChange={(e) => P({ ...policy, mode: e.target.value })}
              >
                {[
                  "DISABLED",
                  "DRAFT_ONLY",
                  "CUSTOM_RULE",
                  "PAUSED",
                  "AUTO_REPLY",
                ].map((m) => (
                  <option key={m}>{m}</option>
                ))}
              </select>
              {(["excluded", "takeover"] as const).map((k) => (
                <label key={k}>
                  <input
                    type="checkbox"
                    checked={policy[k]}
                    onChange={() => P({ ...policy, [k]: !policy[k] })}
                  />
                  {k}
                </label>
              ))}
              <label>
                Personality
                <input
                  value={policy.personality}
                  onChange={(e) =>
                    P({ ...policy, personality: e.target.value })
                  }
                />
              </label>
              <label>
                Approved summary
                <textarea
                  value={policy.summary}
                  onChange={(e) => P({ ...policy, summary: e.target.value })}
                />
              </label>
              {initial.topics.map((t) => (
                <label key={t}>
                  <input
                    type="checkbox"
                    checked={policy.topics.includes(t)}
                    onChange={() =>
                      P({
                        ...policy,
                        topics: policy.topics.includes(t)
                          ? policy.topics.filter((x) => x !== t)
                          : [...policy.topics, t],
                      })
                    }
                  />
                  {t}
                </label>
              ))}
              <p>
                {d.ig_live?.auto && key === d.ig_live.sender
                  ? "AUTO_REPLY permits live replies without individual approval. Use DRAFT_ONLY for manual approval."
                  : d.ig_live?.active
                    ? "Only current paired drafts support manual delivery."
                    : "Live sending is disabled."}{" "}
                Saving cancels pending drafts for this ID. Exclusion clears
                stored message bodies.
              </p>
              <button
                onClick={() => {
                  if (
                    policy.mode === "AUTO_REPLY" &&
                    d.ig_live?.auto &&
                    key === d.ig_live.sender &&
                    !window.confirm(
                      "Allow automatic Instagram replies to " +
                        key +
                        " without individual approval? Confirm the tester has consented.",
                    )
                  )
                    return;
                  act("contacts/" + encodeURIComponent(key), policy);
                }}
              >
                Save contact
              </button>
            </article>
          </div>
        )}
        {page === "Rules" && (
          <article>
            <form
              key={JSON.stringify(d.rules)}
              onSubmit={(e) => {
                e.preventDefault();
                const form = new FormData(e.currentTarget);
                const obj = { ...d.rules };
                for (const [k, v] of Object.entries(obj))
                  if (k !== "platforms" && k !== "revision")
                    obj[k] =
                      typeof v === "boolean"
                        ? form.has(k)
                        : typeof v === "number"
                          ? Number(form.get(k))
                          : form.get(k);
                if (
                  d.instagram_mode === "receive_only" ||
                  d.instagram_mode === "render_bridge"
                ) {
                  const others = (obj.platforms as string[]).filter(
                    (x) => x !== "instagram",
                  );
                  obj.platforms = form.has("enableInstagram")
                    ? [...others, "instagram"]
                    : others;
                }
                act("rules", obj);
              }}
            >
              {(d.instagram_mode === "receive_only" ||
                d.instagram_mode === "render_bridge") && (
                <label>
                  <input
                    type="checkbox"
                    name="enableInstagram"
                    defaultChecked={d.rules.platforms.includes("instagram")}
                  />
                  Instagram drafts for selected contacts
                </label>
              )}
              {Object.entries(d.rules).map(([k, v]) =>
                k === "platforms" || k === "revision" ? null : (
                  <label key={k}>
                    {typeof v === "boolean" ? (
                      <>
                        <input type="checkbox" name={k} defaultChecked={v} />
                        {k.replace("_", " ")}
                      </>
                    ) : (
                      <>
                        {k}
                        <input name={k} defaultValue={v} />
                      </>
                    )}
                  </label>
                ),
              )}
              <p>
                Hours are local, start inclusive and end exclusive. Saving
                cancels all pending drafts.
              </p>
              <button>Save rules</button>
            </form>
          </article>
        )}
        {page === "Connections" && (
          <article>
            <h2>Single-contact rehearsal</h2>
            <p>
              Offline only. Use one business contact in DRAFT_ONLY mode, disable
              unknown senders and allow only the business channel. A fixture
              grant is required.
            </p>
            <input
              aria-label="Telegram test chat"
              placeholder="Test chat ID"
              inputMode="numeric"
              value={testChat}
              onChange={(e) => chat(e.target.value)}
            />
            <button
              disabled={!/^[1-9][0-9]{0,15}$/.test(testChat)}
              onClick={async () => {
                try {
                  await request("setup/telegram", { test_chat: testChat });
                  notify(
                    "One draft-only contact verified. No webhook registered.",
                  );
                } catch {
                  notify(
                    "Preflight blocked. Check the connection grant, schedule and contact permissions.",
                  );
                }
              }}
            >
              Check Telegram scope
            </button>{" "}
            <button
              className="soft"
              onClick={async () => {
                try {
                  const x = await request("setup/nvidia", {});
                  notify("Mock only · " + x.model + " · " + x.sample.reply);
                } catch {
                  notify("Mock check unavailable");
                }
              }}
            >
              Test mock reply
            </button>
            <p>
              Model · {d.model} · {d.provider}.{" "}
              {[
                "openai/gpt-oss-20b",
                "nvidia/nemotron-3-nano-30b-a3b",
              ].includes(d.model)
                ? "Hosted endpoint deprecated. "
                : d.model === "nvidia/nemotron-3.5-lightning-30b-a3b"
                  ? "Lightning · JSON schema · thinking off · account access unverified. "
                  : "Availability unverified. "}
              Live inference remains blocked.
            </p>
          </article>
        )}
        {page === "Connections" &&
          [
            "Telegram · private bot chats",
            "Telegram · connected business · " + d.business_status,
            ...(d.instagram_mode === "receive_only" ||
            d.instagram_mode === "render_bridge"
              ? []
              : ["Instagram · professional"]),
            "WhatsApp · eligibility blocked",
          ].map((x) => <article key={x}>{x} · Offline</article>)}
        {page === "Connections" && <ManualInstagram provider={d.provider} />}
        {page === "Connections" && d.instagram_mode === "render_bridge" && (
          <article>
            <h2>Instagram · Render listener</h2>
            <p>
              Pair in the terminal, enable Instagram drafts in Rules and save
              the paired contact in DRAFT_ONLY mode.{" "}
              {d.ig_live?.active
                ? "Only new paired drafts can be sent. Every reply includes the AI label."
                : "Approval is local. Copy approved replies into Instagram yourself."}{" "}
              {d.ig_live?.chat
                ? "With consent, AUTO_REPLY can send AI greetings, thanks and friendly check-ins. Other topics stay in review."
                : d.ig_live?.auto &&
                  "With consent, AUTO_REPLY can send the fixed greeting only."}
              {d.ig_live?.auto &&
                " Automatic replies are limited to one per minute and five per hour."}
            </p>
            <p>{d.ig_live?.sender ?? "Check pairing in the terminal."}</p>
            <p>
              Use Emergency stop before replying yourself. Owner activity can
              only pause the pilot when the signed event arrives.
            </p>
            <button
              className="soft"
              onClick={() => {
                if (
                  window.confirm(
                    "Forget the saved tester and disable Instagram locally? Your Meta subscription stays active.",
                  )
                )
                  act("setup/instagram/revoke");
              }}
            >
              Forget tester and disable Instagram
            </button>
          </article>
        )}
        {page === "Connections" && d.instagram_mode === "receive_only" && (
          <InstagramSetup />
        )}
        {page === "Activity" && (
          <>
            <h2>Needs attention</h2>
            {list(
              d.events.filter((e) =>
                ["flag", "error", "uncertain", "denied", "failed"].includes(
                  e.state,
                ),
              ),
            )}
            <h2>Audit trail</h2>
            {d.audit.map((x) => (
              <p key={x.id}>
                {local(x.created)} · {x.action}
              </p>
            ))}
          </>
        )}
        {page === "Settings" && (
          <article>
            <h2>{d.model}</h2>
            <p>
              Server-managed · {d.provider}. Live inference would share eligible
              inputs with NVIDIA. Messaging is disabled.
            </p>
            {d.usage.map((x) => (
              <p key={x.id}>
                {x.id} UTC · {x.attempts} attempts · {x.tokens} reported tokens
              </p>
            ))}
            <h2>Data management</h2>
            <p>
              Use the server backup script before deleting history. This clears
              drafts and deduplication records.
            </p>
            <button
              className="stop"
              onClick={() =>
                confirm("Permanently erase all conversation history?") &&
                act("privacy/history", undefined, "DELETE")
              }
            >
              Erase history
            </button>
          </article>
        )}
      </main>
    </div>
  );
}
if (document.getElementById("root"))
  createRoot(document.getElementById("root")!).render(
    <QueryClientProvider client={client}>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </QueryClientProvider>,
  );
