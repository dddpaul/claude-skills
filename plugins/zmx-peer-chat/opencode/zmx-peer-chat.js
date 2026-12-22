// zmx-peer-chat.js: the server half of opencode's side of zmx-peer-chat, an opencode 2.x server
// plugin (tested with opencode 2.5.1; design/zmx-peer-chat-opencode.md). It gives opencode the
// zmx_peer_chat tool, which sends a message to the Claude or the Codex of this pane's group.
//
// The server may be the background service that panes share (`opencode serve --service`), whose
// environment is that of whichever pane started it, so the tool never reads its own ZMX_SESSION.
// It sends with `zmx-peer-chat send --opencode-session <id> ...`, naming the calling session and
// its parents, nearest first: zmx-peer-chat sends from the zmx session that the first of them with
// a record names (the TUI half writes the records from the pane), with that record's environment.
// A session with no record gets an error and nothing is sent. The router's answer, `delivered` or
// `queued`, is the tool's result; a refusal is thrown, so opencode reports it as the tool's error.
//
// The default export { id, setup }; setup returns the cleanup. It imports only Node builtins.
// Installed as ~/.config/opencode/plugins/zmx-peer-chat.js (a link to this file); after
// installing or changing it, `opencode service restart` makes the shared service load it.

import { spawn } from "node:child_process";

const ID = "zmx-peer-chat";
const TOOL = "zmx_peer_chat";
const PEERS = ["claude", "codex"];
const DESCRIPTION =
  "Send a message to Claude Code or Codex, the other agents in this project's zmx-peer-chat " +
  'group on this box. Use it to answer a message that opened with "Chat from Claude:" or "Chat ' +
  'from Codex:" (send it to that agent), or to start a conversation the user asked for. Text ' +
  'written only in your own reply never reaches them. Do not add a "Chat from opencode:" label; ' +
  "the message gets it on the way. The result is delivered or queued; an error means nothing was " +
  "sent.";
const INPUT = {
  type: "object",
  properties: {
    to: { type: "string", enum: PEERS, description: "the recipient: claude or codex" },
    message: { type: "string", description: "the message, plain text" },
  },
  required: ["to", "message"],
  additionalProperties: false,
};

export default {
  id: ID,
  async setup(ctx) {
    const env = process.env;
    const cli = env.ZPC_COMMAND || "zmx-peer-chat";
    const registration = await ctx.tool.transform((tools) =>
      tools.add({ name: TOOL, description: DESCRIPTION, input: INPUT, execute }),
    );

    return async () => {
      try {
        await registration?.dispose?.();
      } catch {
        // already gone with the server
      }
    };

    // execute INPUT TOOLCTX: send INPUT.message to INPUT.to from the calling session's pane.
    async function execute(input, tctx) {
      const to = input?.to;
      if (!PEERS.includes(to)) {
        throw new Error(`zmx-peer-chat: to must be claude or codex, not ${JSON.stringify(to)}; nothing was sent`);
      }
      const ids = await lineage(tctx?.sessionID);
      if (!ids.length) throw new Error("zmx-peer-chat: no calling session; nothing was sent");
      const args = ["send", "--to", to, "--stdin", ...ids.flatMap((id) => ["--opencode-session", id])];
      const res = await run(cli, args, String(input?.message ?? ""), env);
      if (res.code !== 0) {
        throw new Error(res.stderr.trim() || `zmx-peer-chat exited with status ${res.code}; nothing was sent`);
      }
      return { content: res.stdout.trim() };
    }

    // lineage ID: ID and its parents, nearest first, at most eight.
    async function lineage(id) {
      const ids = [];
      while (id && ids.length < 8) {
        ids.push(String(id));
        try {
          id = (await ctx.session.get({ sessionID: id }))?.parentID;
        } catch {
          break;
        }
      }
      return ids;
    }
  },
};

// run CMD ARGS INPUT ENV: CMD's exit code and output, INPUT on its stdin.
function run(cmd, args, input, env) {
  return new Promise((resolve) => {
    let stdout = "";
    let stderr = "";
    let child;
    try {
      child = spawn(cmd, args, { env, stdio: ["pipe", "pipe", "pipe"] });
    } catch (err) {
      resolve({ code: 127, stdout, stderr: err instanceof Error ? err.message : String(err) });
      return;
    }
    child.stdout.on("data", (d) => (stdout += d));
    child.stderr.on("data", (d) => (stderr += d));
    child.on("error", (err) => resolve({ code: 127, stdout, stderr: err.message }));
    child.on("close", (code) => resolve({ code: code ?? 1, stdout, stderr }));
    child.stdin.on("error", () => {});
    child.stdin.end(input);
  });
}
