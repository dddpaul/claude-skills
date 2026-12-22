// Tests for opencode's two plugin halves, against a fake ctx and a fake zmx-peer-chat script.
// Run with `node --test plugins/zmx-peer-chat/opencode/tests/`; pytest runs them too
// (test_zpc_opencode_js.py), and skips them where node is missing.

import assert from "node:assert/strict";
import { chmodSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { afterEach, test } from "node:test";

import server from "../zmx-peer-chat.js";
import tui from "../zmx-peer-chat-tui.js";

const SAVED = { ...process.env };
afterEach(() => {
  for (const k of Object.keys(process.env)) if (!(k in SAVED)) delete process.env[k];
  Object.assign(process.env, SAVED);
});

// fakeCli: a zmx-peer-chat stand-in. Each call appends "ARGS|STDIN" to calls.log. With the file
// unregistered present, `wait` and `opencode-record` fail (exit 2), as for a pane not registered yet;
// with record-unregistered, only `opencode-record` does (the label landed between the two lookups).
// Otherwise `wait` prints the next file waits/N.json (N counts the waits) and exits with waits/N.code
// (default 0); with no such file it sleeps until killed. `send` prints send.out, or fails with
// send.err. `opencode-record` appends its arguments to records.ok and exits 0.
function fakeCli() {
  const dir = mkdtempSync(join(tmpdir(), "zpc-js-"));
  const exe = join(dir, "zmx-peer-chat");
  writeFileSync(
    exe,
    `#!/bin/sh
d="${dir}"
input=$(cat)
printf '%s|%s\\n' "$*" "$input" >> "$d/calls.log"
[ -f "$d/unregistered" ] && case $1 in wait|opencode-record) exit 2 ;; esac
[ -f "$d/record-unregistered" ] && [ "$1" = opencode-record ] && exit 2
case $1 in
  wait)
    n=$(cat "$d/waits.n" 2>/dev/null || echo 0); n=$((n + 1)); echo $n > "$d/waits.n"
    if [ -f "$d/waits/$n.json" ]; then cat "$d/waits/$n.json"; exit $(cat "$d/waits/$n.code" 2>/dev/null || echo 0); fi
    exec sleep 60 ;;
  send)
    if [ -f "$d/send.err" ]; then cat "$d/send.err" >&2; exit 1; fi
    cat "$d/send.out" ;;
  opencode-record) echo "$*" >> "$d/records.ok" ;;
esac
`,
  );
  chmodSync(exe, 0o755);
  return {
    dir,
    exe,
    wait(n, body, code = 0) {
      const waits = join(dir, "waits");
      mkdirSync(waits, { recursive: true });
      writeFileSync(join(waits, `${n}.json`), JSON.stringify(body));
      if (code) writeFileSync(join(waits, `${n}.code`), String(code));
    },
    calls() {
      try {
        return readFileSync(join(dir, "calls.log"), "utf8").trim().split("\n").filter(Boolean);
      } catch {
        return [];
      }
    },
  };
}

// fakeTuiCtx: the parts of the 2.x TUI context the TUI half uses.
function fakeTuiCtx({ route = { type: "session", sessionID: "ses_shown" }, parents = {}, listed = [], fail } = {}) {
  const prompts = [];
  const toasts = [];
  const created = [];
  return {
    prompts,
    toasts,
    created,
    ui: {
      router: { current: () => route },
      toast: { show: (t) => toasts.push(t) },
    },
    data: { listen: () => () => {} },
    client: {
      session: {
        get: async ({ sessionID }) => ({ id: sessionID, parentID: parents[sessionID] }),
        list: async () => ({ data: listed }),
        create: async (input) => {
          created.push(input);
          return { id: "ses_new" };
        },
        prompt: async (input) => {
          if (fail) throw new Error(fail);
          prompts.push(input);
          return {};
        },
      },
    },
  };
}

async function until(check, ms = 3000) {
  const end = Date.now() + ms;
  while (Date.now() < end) {
    if (check()) return;
    await new Promise((r) => setTimeout(r, 20));
  }
  assert.fail("timed out waiting for the plugin");
}

function setupEnv(cli, extra = {}) {
  process.env.ZMX_SESSION = "w-oc";
  process.env.ZPC_COMMAND = cli.exe;
  process.env.ZPC_MAIL_DIR = cli.dir;
  process.env.ZPC_RETRY_MS = "10";
  process.env.ZPC_RETRY_MAX_MS = "20";
  Object.assign(process.env, extra);
}

// The TUI half.

test("posts mail into the shown session's top-level session, queued, and records it", async () => {
  const cli = fakeCli();
  cli.wait(1, { outcome: "mail", messages: ["Chat from Claude: hi"], quarantined: [] });
  setupEnv(cli);
  const ctx = fakeTuiCtx({ route: { type: "session", sessionID: "ses_child" }, parents: { ses_child: "ses_top" } });
  const cleanup = await tui.setup(ctx);
  await until(() => ctx.prompts.length === 1);
  await cleanup();
  assert.deepEqual(ctx.prompts[0], { sessionID: "ses_top", text: "Chat from Claude: hi", delivery: "queue" });
  assert.ok(cli.calls().some((c) => c.startsWith("opencode-record --opencode-session ses_top|")));
  assert.ok(cli.calls().some((c) => c.startsWith("wait --json --seconds 3600|")));
});

test("on the home screen it posts into the newest top-level session of the directory", async () => {
  const cli = fakeCli();
  cli.wait(1, { outcome: "mail", messages: ["Chat from Codex: done"], quarantined: [] });
  setupEnv(cli);
  const listed = [
    { id: "ses_old", time: { updated: 1 } },
    { id: "ses_sub", parentID: "ses_old", time: { updated: 9 } },
    { id: "ses_newest", time: { updated: 5 } },
  ];
  const ctx = fakeTuiCtx({ route: { type: "home" }, listed });
  const cleanup = await tui.setup(ctx);
  await until(() => ctx.prompts.length === 1);
  await cleanup();
  assert.equal(ctx.prompts[0].sessionID, "ses_newest");
});

test("with no session in the directory it starts one", async () => {
  const cli = fakeCli();
  cli.wait(1, { outcome: "mail", messages: ["Chat from Claude: hi"], quarantined: [] });
  setupEnv(cli);
  const ctx = fakeTuiCtx({ route: { type: "home" } });
  const cleanup = await tui.setup(ctx);
  await until(() => ctx.prompts.length === 1);
  await cleanup();
  assert.equal(ctx.prompts[0].sessionID, "ses_new");
  assert.equal(ctx.created.length, 1);
});

test("a failed wait (the session is not registered yet) is tried again", async () => {
  const cli = fakeCli();
  cli.wait(1, {}, 1);
  cli.wait(2, { outcome: "mail", messages: ["Chat from Claude: late"], quarantined: [] });
  setupEnv(cli);
  const ctx = fakeTuiCtx();
  const cleanup = await tui.setup(ctx);
  await until(() => ctx.prompts.length === 1);
  await cleanup();
  assert.equal(ctx.prompts[0].text, "Chat from Claude: late");
});

test("a message it cannot post goes to a toast and the post log", async () => {
  const cli = fakeCli();
  cli.wait(1, { outcome: "mail", messages: ["Chat from Claude: lost"], quarantined: ["x.msg: an earlier incarnation"] });
  setupEnv(cli);
  const ctx = fakeTuiCtx({ fail: "server gone" });
  const cleanup = await tui.setup(ctx);
  await until(() => ctx.toasts.length === 2);
  await cleanup();
  assert.equal(ctx.toasts[0].variant, "error");
  assert.match(ctx.toasts[0].message, /server gone/);
  assert.equal(ctx.toasts[1].variant, "warning");
  assert.match(readFileSync(join(cli.dir, "opencode-post.log"), "utf8"), /server gone\nChat from Claude: lost/);
});

test("the pane that shows a session again records it again", async () => {
  const cli = fakeCli();
  setupEnv(cli);
  const route = { type: "session", sessionID: "ses_a" };
  const ctx = fakeTuiCtx({ route });
  const records = () => cli.calls().filter((c) => c.startsWith("opencode-record "));
  const cleanup = await tui.setup(ctx);
  await until(() => records().length === 1);
  route.sessionID = "ses_b";
  await until(() => records().length === 2);
  route.sessionID = "ses_a";
  await until(() => records().length === 3);
  await cleanup();
  assert.deepEqual(
    records().map((c) => c.split("|")[0]),
    ["opencode-record --opencode-session ses_a", "opencode-record --opencode-session ses_b", "opencode-record --opencode-session ses_a"],
  );
});

test("a record that failed before the pane was registered is written once it is", async () => {
  const cli = fakeCli();
  writeFileSync(join(cli.dir, "unregistered"), "");
  setupEnv(cli);
  const ctx = fakeTuiCtx({ route: { type: "session", sessionID: "ses_a" } });
  const okRecords = () => {
    try {
      return readFileSync(join(cli.dir, "records.ok"), "utf8").trim().split("\n").filter(Boolean);
    } catch {
      return [];
    }
  };
  const cleanup = await tui.setup(ctx);
  await until(() => cli.calls().some((c) => c.startsWith("opencode-record ")));
  await until(() => cli.calls().filter((c) => c.startsWith("wait ")).length >= 2);
  assert.deepEqual(okRecords(), []);
  rmSync(join(cli.dir, "unregistered"));
  await until(() => okRecords().length === 1);
  await cleanup();
  assert.deepEqual(okRecords(), ["opencode-record --opencode-session ses_a"]);
});

test("a failed record is tried again while a wait runs", async () => {
  const cli = fakeCli();
  writeFileSync(join(cli.dir, "record-unregistered"), "");
  setupEnv(cli);
  const ctx = fakeTuiCtx({ route: { type: "session", sessionID: "ses_a" } });
  const okRecords = () => {
    try {
      return readFileSync(join(cli.dir, "records.ok"), "utf8").trim().split("\n").filter(Boolean);
    } catch {
      return [];
    }
  };
  const cleanup = await tui.setup(ctx);
  // The wait runs (no waits/N.json: it sleeps) while the record has failed.
  await until(() => cli.calls().some((c) => c.startsWith("wait ")));
  await until(() => cli.calls().some((c) => c.startsWith("opencode-record ")));
  assert.deepEqual(okRecords(), []);
  rmSync(join(cli.dir, "record-unregistered"));
  await until(() => okRecords().length === 1);
  const waits = cli.calls().filter((c) => c.startsWith("wait ")).length;
  await cleanup();
  assert.equal(waits, 1); // still the first wait: the record did not wait for it
  assert.deepEqual(okRecords(), ["opencode-record --opencode-session ses_a"]);
});

test("mail taken but not posted before the client closes goes to the post log", async () => {
  const cli = fakeCli();
  cli.wait(1, { outcome: "mail", messages: ["Chat from Claude: first", "Chat from Claude: second"], quarantined: [] });
  setupEnv(cli);
  const ctx = fakeTuiCtx();
  let closing;
  const posted = [];
  ctx.client.session.prompt = async (input) => {
    posted.push(input.text);
    closing = cleanup(); // the client closes while the first message is being posted
    return {};
  };
  const cleanup = await tui.setup(ctx);
  await until(() => closing !== undefined);
  await closing;
  assert.deepEqual(posted, ["Chat from Claude: first"]);
  const log = readFileSync(join(cli.dir, "opencode-post.log"), "utf8");
  assert.match(log, /opencode closed before posting it\nChat from Claude: second\n/);
  assert.doesNotMatch(log, /first/);
});

test("outside a zmx session it does nothing", async () => {
  const cli = fakeCli();
  setupEnv(cli);
  delete process.env.ZMX_SESSION;
  const ctx = fakeTuiCtx();
  assert.equal(await tui.setup(ctx), undefined);
  await new Promise((r) => setTimeout(r, 50));
  assert.deepEqual(cli.calls(), []);
});

test("the cleanup stops a running wait", async () => {
  const cli = fakeCli();
  setupEnv(cli);
  const ctx = fakeTuiCtx();
  const cleanup = await tui.setup(ctx);
  await until(() => cli.calls().some((c) => c.startsWith("wait ")));
  const started = Date.now();
  await cleanup();
  assert.ok(Date.now() - started < 2000);
});

// The server half.

async function serverTool(parents = {}) {
  let tool;
  const ctx = {
    tool: { transform: async (fn) => (fn({ add: (t) => (tool = t) }), { dispose: async () => {} }) },
    session: { get: async ({ sessionID }) => ({ id: sessionID, parentID: parents[sessionID] }) },
  };
  const cleanup = await server.setup(ctx);
  return { tool, cleanup };
}

test("the tool sends from the calling session and its parents, the message on stdin", async () => {
  const cli = fakeCli();
  writeFileSync(join(cli.dir, "send.out"), "delivered\n");
  setupEnv(cli);
  const { tool, cleanup } = await serverTool({ ses_sub: "ses_top" });
  assert.equal(tool.name, "zmx_peer_chat");
  assert.deepEqual(tool.input.properties.to.enum, ["claude", "codex"]);
  const out = await tool.execute({ to: "claude", message: "the answer" }, { sessionID: "ses_sub" });
  await cleanup();
  assert.deepEqual(out, { content: "delivered" });
  assert.deepEqual(cli.calls(), [
    "send --to claude --stdin --opencode-session ses_sub --opencode-session ses_top|the answer",
  ]);
});

test("a refusal is the tool's error", async () => {
  const cli = fakeCli();
  writeFileSync(join(cli.dir, "send.err"), "zmx-peer-chat: no codex session is paired; nothing was sent\n");
  setupEnv(cli);
  const { tool } = await serverTool();
  await assert.rejects(tool.execute({ to: "codex", message: "hi" }, { sessionID: "ses_1" }), /no codex session is paired/);
});

test("an unknown recipient is refused before anything runs", async () => {
  const cli = fakeCli();
  setupEnv(cli);
  const { tool } = await serverTool();
  await assert.rejects(tool.execute({ to: "opencode", message: "hi" }, { sessionID: "ses_1" }), /nothing was sent/);
  assert.deepEqual(cli.calls(), []);
});
