import { useState } from "react";
export type Lab = {
  live: boolean;
  model: string;
  stopped: boolean;
  attempts: number;
  tokens: number;
  limit: number;
};
type Review = {
  model: string;
  target: string;
  ticket: string;
  payload: Record<string, string>;
};
type Result = {
  normalized?: string;
  meaning?: string;
  model: string;
  reason?: string;
  reply: string;
  language: string;
  intent: string;
  metrics: {
    latency_ms?: number;
    input?: number;
    output?: number;
    total?: number;
    reasoning?: number;
  };
};
export function Playground({
  lab,
  request,
  refresh,
}: {
  lab: Lab;
  request: (path: string, body: unknown) => Promise<any>;
  refresh: () => Promise<unknown>;
}) {
  const [source, choose] = useState("auto");
  const [message, setMessage] = useState(""),
    [facts, setFacts] = useState(""),
    [previous, context] = useState(""),
    [instructions, style] = useState(""),
    [language, lang] = useState("match");
  const [preview, review] = useState<Review>(),
    [result, show] = useState<Result>(),
    [busy, wait] = useState(false),
    [error, notice] = useState("");
  async function submit(approve?: boolean) {
    if (busy) return;
    wait(true);
    notice("");
    try {
      if (!preview) {
        const proposal = await request("playground/prepare", {
          source,
          message,
          previous,
          owner_facts: facts,
          instructions,
          language,
        });
        show(undefined);
        review(proposal);
      } else {
        const r = await request("playground/confirm", {
          ticket: preview.ticket,
          approve,
        });
        if (approve) setFacts("");
        if (r.blocked) {
          const label = [
            r.code,
            r.http && "HTTP " + r.http,
            r.field && "Field " + r.field,
          ]
            .filter(Boolean)
            .join(" · ");
          notice(
            label +
              " — " +
              r.reason +
              (r.retry_after
                ? " Wait at least " + r.retry_after + " seconds."
                : "") +
              " No automatic retry.",
          );
        } else if (r.reply) {
          show(r);
        }
        review(undefined);
      }
    } catch {
      review(undefined);
      notice(
        preview
          ? "Confirmation expired or result unavailable. Check usage before another attempt."
          : "Check your text length and remove any credentials.",
      );
    } finally {
      await refresh();
      wait(false);
    }
  }
  if (lab.stopped)
    return (
      <main>
        <h1>Playground closed</h1>
        <p>Close the terminal with Ctrl+C.</p>
      </main>
    );
  return (
    <main className="lab">
      <header>
        <b>
          {lab.live ? "NVIDIA · live requests" : "Offline · local templates"}
        </b>
        <button
          className="stop"
          onClick={async () => {
            await request("auth/logout", {});
            location.reload();
          }}
        >
          End session
        </button>
      </header>
      <h1>Conversation playground</h1>
      <p>
        {lab.live
          ? lab.model
          : "No network inference. Style and context are previewed only."}{" "}
        · Telegram disconnected
      </p>
      <article>
        <b>
          {lab.attempts} / {lab.limit}{" "}
          {lab.live ? "attempts today · UTC" : "simulations this session"}
        </b>
        {lab.live && <span> · {lab.tokens} validated tokens today</span>}
        <progress max={lab.limit} value={lab.attempts} />
      </article>
      {preview ? (
        <article>
          <h2>
            {lab.live ? "Review one NVIDIA request" : "Review local simulation"}
          </h2>
          {lab.live && <p>Model · {preview.model}</p>}
          <p>Language guide · {preview.target}</p>
          {Object.entries(preview.payload).map(
            ([k, v]) =>
              v && (
                <div key={k}>
                  <b>{k}</b>
                  <p>{v}</p>
                </div>
              ),
          )}
          <p>
            {lab.live
              ? "These fields and the app’s system instructions and output schema go to NVIDIA. One quota attempt, up to 256 output tokens."
              : "No text leaves this computer."}{" "}
            Approval expires after 90 seconds.
          </p>
          <div className="buttons">
            <button disabled={busy} onClick={() => submit(true)}>
              {busy
                ? "Working…"
                : lab.live
                  ? "Approve one NVIDIA request"
                  : "Run simulation"}
            </button>
            <button
              className="soft"
              disabled={busy}
              onClick={() => submit(false)}
            >
              Cancel
            </button>
          </div>
        </article>
      ) : (
        <article>
          <h2>Incoming message</h2>
          {lab.live && (
            <label>
              Incoming language
              <select
                disabled={busy}
                value={source}
                onChange={(e) => {
                  choose(e.target.value);
                  show(undefined);
                }}
              >
                <option value="auto">Auto</option>
                <option value="romanized_telugu">Romanized Telugu</option>
                <option value="hinglish">Hinglish</option>
              </select>
            </label>
          )}
          <p>
            Use synthetic text. Keep credentials and private chats out of the
            playground.
          </p>
          <label>
            Message
            <textarea
              value={message}
              onChange={(e) => {
                show(undefined);
                setMessage(e.target.value);
              }}
              maxLength={700}
              placeholder="Type a message in Telugu, English, Hindi or a mix…"
            />
          </label>
          <label>
            Reply language
            <select
              value={language}
              onChange={(e) => {
                show(undefined);
                lang(e.target.value);
              }}
            >
              {[
                "match",
                "english",
                "telugu",
                "romanized_telugu",
                "hindi",
                "hinglish",
              ].map((x) => (
                <option value={x} key={x}>
                  {x.replace("_", " ")}
                </option>
              ))}
            </select>
          </label>
          <label>
            Style instructions
            <textarea
              value={instructions}
              maxLength={360}
              placeholder="Friendly and concise"
              onChange={(e) => {
                show(undefined);
                style(e.target.value);
              }}
            />
          </label>
          {lab.live && (
            <label>
              Optional facts for this reply
              <textarea
                maxLength={180}
                value={facts}
                onChange={(e) => {
                  show(undefined);
                  setFacts(e.target.value);
                }}
                placeholder="Leave blank for a fictional sample, or add details for this turn."
              />
            </label>
          )}
          <label>
            Optional context
            <textarea
              maxLength={360}
              value={previous}
              onChange={(e) => {
                show(undefined);
                context(e.target.value);
              }}
              placeholder="Empty by default. No automatic history."
            />
          </label>
          <div className="buttons">
            <button
              disabled={busy || !message.trim() || lab.attempts >= lab.limit}
              onClick={() => submit()}
            >
              Review request
            </button>
            <button
              className="soft"
              disabled={busy}
              onClick={() => {
                setMessage("");
                setFacts("");
                style("");
                context("");
                show(undefined);
                notice("");
              }}
            >
              Clear
            </button>
          </div>
        </article>
      )}
      {error && <article role="alert">{error}</article>}
      {result && (
        <article aria-live="polite">
          {result.normalized && (
            <section>
              <h3>Model interpretation</h3>
              <p>{result.normalized}</p>
              <p>{result.meaning}</p>
            </section>
          )}
          <h2>{lab.live ? result.model + " draft" : "Offline template"}</h2>
          {lab.live && (
            <p>
              Fictional sample · Personal details may be invented. Telegram is
              disconnected.
            </p>
          )}
          {result.reason && (
            <p role="status">
              Review only · {result.reason}. This is the original model output.
              Nothing was sent to Telegram.
            </p>
          )}
          <p>{result.reply}</p>
          <small>
            {result.intent} · {result.language.replace("_", " ")}
          </small>
          {result.metrics.total && (
            <p>
              {result.metrics.latency_ms} ms · {result.metrics.input} input +{" "}
              {result.metrics.output} output = {result.metrics.total} tokens ·
              reasoning {result.metrics.reasoning ?? "unreported"}
            </p>
          )}
          <button
            className="soft"
            disabled={!!result.reason}
            onClick={() => {
              context(
                (
                  "Incoming: " +
                  message.slice(0, 150) +
                  "\nReply: " +
                  result.reply.slice(0, 180)
                ).slice(0, 360),
              );
              setMessage("");
              show(undefined);
            }}
          >
            Use last exchange as context
          </button>
        </article>
      )}
    </main>
  );
}
