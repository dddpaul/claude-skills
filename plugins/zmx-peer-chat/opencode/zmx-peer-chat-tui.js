// zmx-peer-chat-tui.js: the TUI half of opencode's side of zmx-peer-chat, an opencode 2.x TUI
// plugin (tested with opencode 2.5.1; design/zmx-peer-chat-opencode.md). It runs in the terminal
// client in the pane, the one process that holds the pane's environment and its ZMX_SESSION: the
// server, where tools run, may be a background service that panes share.
//
// It waits on opencode's mailbox with `zmx-peer-chat wait --json` and posts each message, queued
// behind a running turn, into the opencode session the pane shows: else the one it last showed or
// posted into, else the newest top-level session of the directory, else a new one. The user's draft
// in the input box is never touched. Each time the pane shows another top-level session, or it posts
// into one it did not record last, that session gets a record (`zmx-peer-chat opencode-record`), so
// the pane that showed a session last owns it; the server half's zmx_peer_chat tool sends from it.
//
// Outside a zmx session it does nothing. In one the launcher has not registered as opencode (yet:
// the register helper labels the session in the background), its wait fails and it tries again,
// waiting longer each time, up to once a minute. A record that failed for the same reason is tried
// again on its own timer, with the same growing pause, while a wait runs too. A message it cannot post, or that it took but could not post before the
// client closed, is shown in a toast and appended to opencode-post.log in the mail root; the sender
// is not told.
//
// The default export { id, setup }; setup returns the cleanup. It imports only Node builtins.
// Installed as ~/.config/opencode/plugins/zmx-peer-chat-tui/tui.js (a link to this file).

import { spawn } from "node:child_process";
import { appendFileSync } from "node:fs";
import { join } from "node:path";

const ID = "zmx-peer-chat-tui";
const WAIT_SECONDS = 3600;
const BUSY_PAUSE_MS = 5000;

export default {
  id: ID,
  async setup(ctx) {
    const env = process.env;
    if (!env.ZMX_SESSION) return;
    const cli = env.ZPC_COMMAND || "zmx-peer-chat";
    const firstRetry = count(env.ZPC_RETRY_MS, 1000);
    const maxRetry = count(env.ZPC_RETRY_MAX_MS, 60_000);
    const root = env.ZPC_MAIL_DIR || `/tmp/zmx-peer-chat-${process.getuid?.() ?? 0}`;
    const stopping = new AbortController();
    let recorded; // the session this client wrote a record for last
    let shown; // the session the pane showed at the last look
    let last; // the top-level session last shown or posted into
    let recordPause = firstRetry; // the pause before the next try of a failed record
    let recordAt = 0; // when that try may run
    let recording = false; // a retry of a failed record is running

    const stopListening = ctx.data?.listen?.(() => look()) ?? (() => {});
    const timer = setInterval(look, 500);
    timer.unref?.();
    look();
    const listening = listen().catch(() => {});

    return async () => {
      stopping.abort();
      clearInterval(timer);
      stopListening();
      await listening;
    };

    // look: note the session the pane shows, record its top-level session when it changes, and try
    // again a record that failed.
    function look() {
      if (stopping.signal.aborted) return;
      retryRecord();
      let route;
      try {
        route = ctx.ui.router.current();
      } catch {
        return;
      }
      const id = route?.type === "session" ? route.sessionID : undefined;
      if (id === shown) return;
      shown = id;
      if (!id) return;
      topLevel(id)
        .then((top) => {
          last = top;
          return record(top);
        })
        .catch(() => {});
    }

    // listen: wait for mail and post it, until the cleanup or the end of this client.
    async function listen() {
      let retry = firstRetry;
      while (!stopping.signal.aborted) {
        const args = ["wait", "--json", "--seconds", String(WAIT_SECONDS)];
        const res = await run(cli, args, "", env, stopping.signal);
        if (stopping.signal.aborted) return;
        const out = parse(res.stdout);
        if (res.code !== 0 || !out) {
          await pause(retry, stopping.signal);
          retry = Math.min(retry * 2, maxRetry);
          continue;
        }
        retry = firstRetry;
        if (out.outcome === "owner-gone") return;
        if (out.outcome === "busy") {
          await pause(BUSY_PAUSE_MS, stopping.signal);
          continue;
        }
        const messages = (out.messages ?? []).map(String);
        for (const [i, text] of messages.entries()) {
          if (stopping.signal.aborted) {
            // The wait took these from the mailbox already: keep them where the user can find them.
            for (const rest of messages.slice(i)) logUnposted("opencode closed before posting it", rest);
            return;
          }
          await post(text);
        }
        if (out.quarantined?.length) {
          toast("zmx-peer-chat quarantined mail", out.quarantined.join("\n"), "warning");
        }
      }
    }

    // post TEXT: hand one message to opencode, queued behind a running turn.
    async function post(text) {
      try {
        const id = await targetSession();
        await record(id);
        const res = await ctx.client.session.prompt({ sessionID: id, text, delivery: "queue" });
        if (res?.error) throw new Error(describe(res.error));
        last = id;
      } catch (err) {
        toast("zmx-peer-chat could not post a message", describe(err), "error");
        logUnposted(describe(err), text);
      }
    }

    // logUnposted REASON TEXT: append a message that was not posted to opencode-post.log.
    function logUnposted(reason, text) {
      try {
        const line = `${new Date().toISOString()} ${reason}\n${text}\n\n`;
        appendFileSync(join(root, "opencode-post.log"), line, { mode: 0o600 });
      } catch {
        // nowhere left to put it
      }
    }

    // targetSession: the top-level session of the one the pane shows, else the last one shown or
    // posted into, else the newest top-level one of this directory, else a new one.
    async function targetSession() {
      if (shown) return topLevel(shown);
      if (last) return last;
      const listed = await ctx.client.session.list({
        parentID: null,
        order: "desc",
        limit: 20,
        directory: process.cwd(),
      });
      const sessions = (listed?.data ?? []).filter((s) => !s.parentID);
      if (sessions.length) {
        sessions.sort((a, b) => (b.time?.updated ?? 0) - (a.time?.updated ?? 0));
        return sessions[0].id;
      }
      const created = await ctx.client.session.create({
        title: "Peer chat",
        location: { directory: process.cwd() },
      });
      if (!created?.id) throw new Error("opencode could not create a session");
      return created.id;
    }

    // topLevel ID: the session at the top of ID's parents (a subagent's session hands up).
    async function topLevel(id) {
      for (let hops = 0; hops < 8; hops++) {
        const parent = (await ctx.client.session.get({ sessionID: id }))?.parentID;
        if (!parent) return id;
        id = parent;
      }
      return id;
    }

    // record ID: tell zmx-peer-chat that this pane shows opencode session ID, unless it was the last.
    // A failure (the pane is not registered yet) sets the time of the next try, with a growing pause.
    async function record(id) {
      if (!id || id === recorded) return;
      const res = await run(cli, ["opencode-record", "--opencode-session", String(id)], "", env);
      if (res.code === 0) {
        recorded = id;
        recordPause = firstRetry;
      } else {
        recordAt = Date.now() + recordPause;
        recordPause = Math.min(recordPause * 2, maxRetry);
      }
    }

    // retryRecord: try again, when its pause is over, the record of the last session if it failed.
    // It runs from the look timer, so it does not wait for a running wait to end.
    function retryRecord() {
      if (!last || last === recorded || recording || Date.now() < recordAt) return;
      recording = true;
      record(last)
        .catch(() => {})
        .finally(() => {
          recording = false;
        });
    }

    function toast(title, message, variant) {
      try {
        ctx.ui?.toast?.show?.({ title, message, variant });
      } catch {
        // no toast in this client
      }
    }
  },
};

// parse TEXT: the JSON object TEXT holds, else undefined.
function parse(text) {
  try {
    const out = JSON.parse(text);
    return out && typeof out === "object" ? out : undefined;
  } catch {
    return undefined;
  }
}

// describe ERR: a one-line reason.
function describe(err) {
  if (err instanceof Error) return err.message;
  if (typeof err === "string") return err;
  try {
    return JSON.stringify(err);
  } catch {
    return String(err);
  }
}

// count VALUE FALLBACK: VALUE as a non-negative integer, else FALLBACK.
function count(value, fallback) {
  const n = Number(value);
  return value !== undefined && value !== "" && Number.isInteger(n) && n >= 0 ? n : fallback;
}

// pause MS SIGNAL: resolve after MS milliseconds, or at once when SIGNAL aborts.
function pause(ms, signal) {
  return new Promise((resolve) => {
    if (signal?.aborted) return resolve();
    const t = setTimeout(done, ms);
    signal?.addEventListener("abort", done, { once: true });
    function done() {
      clearTimeout(t);
      signal?.removeEventListener("abort", done);
      resolve();
    }
  });
}

// run CMD ARGS INPUT ENV [SIGNAL]: CMD's exit code and output, INPUT on its stdin; SIGNAL's abort
// kills CMD.
function run(cmd, args, input, env, signal) {
  return new Promise((resolve) => {
    let stdout = "";
    let stderr = "";
    let child;
    try {
      child = spawn(cmd, args, { env, stdio: ["pipe", "pipe", "pipe"], ...(signal && { signal }) });
    } catch (err) {
      resolve({ code: 127, stdout, stderr: describe(err) });
      return;
    }
    child.stdout.on("data", (d) => (stdout += d));
    child.stderr.on("data", (d) => (stderr += d));
    child.on("error", (err) => resolve({ code: 127, stdout, stderr: describe(err) }));
    child.on("close", (code) => resolve({ code: code ?? 1, stdout, stderr }));
    child.stdin.on("error", () => {});
    child.stdin.end(input);
  });
}
