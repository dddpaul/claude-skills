# zmx-peer-chat with opencode as a third peer

Design note for TASK-87. It describes how an opencode TUI joins the Claude and Codex pair on the box. The note was agreed with the user before any code was written; what changed during the implementation, after that approval, is listed at the end under "Changed after approval". The contract it changes is in `design/zmx-peer-chat.md`, which is updated with the code.

## Goal and limits

On the box, opencode runs in an agterm-server companion pane (`agent --exec DIR opencode`) in the same project directory as the Claude and Codex sessions. Any of the three agents can then send to any other with `zmx-peer-chat send --to claude|codex|opencode`, or, from opencode, with the plugin's tool.

- One channel per host: zmx-peer-chat on the box, as agterm's peer chat is on the Mac.
- No broadcast and no message to "everyone". A message has exactly one recipient.
- Nothing changes for a Claude and Codex pair that has no opencode.
- The box moves to opencode 2.x (see "Which opencode version"). The upgrade itself is mycloud's job, as are the launcher and the deployment.
- Out of scope: the Mac's agterm peer chat.

## Group addressing

The pair becomes a group of up to three sessions that share a `zpc.pair` label (the hash of the directory's full path, or `--pair`). Each session carries one role: `claude`, `codex` or `opencode`.

- `send --to ROLE` picks the one session of that role in the sender's group. The refusals stay the same as now: no session of that role, more than one session of that role, or another protocol version. Nothing is sent then.
- A session cannot send to its own role.
- `status` lists every other session of the group with its role, as it does today.

## Compatibility with existing pairs and `zpc.proto`

The change only adds things, so `PROTO` stays `"1"`.

| What | Change |
|---|---|
| Labels | The same four labels (`zpc.pair`, `zpc.role`, `zpc.inc`, `zpc.proto`), plus `zpc.thread` for Codex. `zpc.role` gains the value `opencode`. |
| Claude's mailbox | Same path, same message format. Its `from` field may now say `opencode`. |
| opencode's mailbox | New, in the subdirectory `<root>/<pair>/opencode/`, with the same layout as Claude's (`inbox/`, `quarantine/`, `waiter`, the locks). |
| opencode's session records | New: `<root>/opencode-sessions/<opencode session id>`, one small JSON file per opencode session (see "How opencode sends"). |
| Codex | Still receives through `codex queue` and the footer check. A message may now be labelled `Chat from opencode: `. |
| An older plugin seeing an opencode session | Its `send` filters on the target role, so it ignores the session; its `status` lists it as `(opencode)`. |

Running pairs keep their labels across the upgrade. Bumping `PROTO` would make every live session refuse until its launcher registers it again, and nothing in the format needs that.

## How opencode registers

The launcher runs, inside the companion pane and before it starts opencode:

```sh
zmx-peer-chat register --adopt --role opencode --dir DIR
```

This works like `--role claude`: it sets the four labels and binds no thread. A session the launcher creates itself can use `register --role opencode --session NAME --dir DIR` instead. The per-directory registration lock and the exit codes are unchanged.

## The two halves of opencode 2.x

opencode 2.x splits into a terminal client in the pane and a server. A plain `opencode` connects to a shared background service (`opencode serve --service`). That service is started by whichever pane needed it first and keeps that pane's environment. So only the client knows its pane's `ZMX_SESSION`, while tools run in the service.

The plugin therefore has two halves. Both import only Node builtins.

| Half | File | Runs in | Does |
|---|---|---|---|
| TUI half | `opencode/zmx-peer-chat-tui.js` | the terminal client in the pane | receives mail and posts it into the session on screen; writes the session records |
| Server half | `opencode/zmx-peer-chat.js` | the server (the shared service, or a private one with `--standalone`) | gives opencode the `zmx_peer_chat` tool, which sends |

## How opencode receives

1. At start the TUI half runs `zmx-peer-chat wait --json` as a child process. The wait finds the session from the pane's `ZMX_SESSION`, checks that its role is `opencode`, and waits on opencode's mailbox. Its owner is the nearest `opencode` process above it, as a Claude wait's owner is the nearest `claude`. When the owner exits, the wait ends and the mail stays in the mailbox.
2. When mail arrives, the wait prints the messages and any quarantine notes as JSON and exits. The TUI half posts each message, oldest first, into the top-level session of the one `ctx.ui.router.current()` shows (a subagent's session hands up to its parent). On the home screen it picks, in order:
   - the session it last showed or posted into;
   - the newest top-level session of the directory;
   - a new session.

   It posts with `ctx.client.session.prompt({ sessionID, text, delivery: "queue" })`, so a running turn is not interrupted. The user's draft in the input box is never touched.
3. The TUI half starts the next wait at once. On `busy` (another wait already runs for this mailbox) it tries again after a pause. If the wait fails, as it does while the session is not registered yet (the register helper labels it in the background, so opencode may start first), it tries again after a second, doubling the pause up to a minute, and shows nothing. A session record that failed for the same reason is tried again on its own timer, with the same growing pause, also while a wait runs. Outside a zmx session it does nothing at all.

The sender learns `delivered` when opencode's wait runs, and `queued` when it does not: opencode is not running, or the TUI half is not loaded. Queued mail waits for the next wait in the same incarnation; mail for an earlier incarnation goes to the quarantine, as for Claude.

A message the TUI half cannot post, or that the wait took but the client closed before posting, is written to `opencode-post.log` in the mail root and, when it can be, shown in a toast. The sender is not told. This is a known limit of the first version.

The wait commands become role-aware. `wait`, `waiting` and `collect` serve the session's own mailbox for `claude` and `opencode`, and refuse for `codex`. The Claude hooks' `hook-wait` stays Claude-only.

## How opencode sends

The shell tool cannot send, because in the shared service it runs with the service's environment: its `ZMX_SESSION` would name whichever pane started the service. So the server half adds a tool:

```text
zmx_peer_chat({ to: "claude" | "codex", message: "..." })
```

1. Whenever the pane shows another session, or the TUI half posts into one it did not record last, it writes that session's record with `zmx-peer-chat opencode-record --opencode-session <id>`: `<root>/opencode-sessions/<opencode session id>`, mode 0600. The record holds:
   - the pane's zmx session name;
   - the environment the router needs to find it: `ZMX_DIR`, `ZPC_ZMX`, `ZPC_ZMX_EXTRA` and `PATH`, when set. `ZPC_MAIL_DIR` is not recorded: the records are found under the mail root, so the service and the panes must share it.
2. The tool runs `zmx-peer-chat send --to <to> --stdin --opencode-session <id> [--opencode-session <parent> …]`, naming the calling session and its parents, nearest first, with the message on stdin. The command reads the first of those records that exists (a subagent's session sends from its parent's pane), and sends from the record's zmx session with the record's environment.
3. The router checks, as now, that this session is registered, and adds the label `Chat from opencode: `. Its answer (`delivered`, `queued` or a refusal) becomes the tool's result. A refusal is thrown as the tool's error, so nothing is reported as sent.

A session with no record (an opencode outside a registered pane, or a client without the TUI half) gets a refusal from the tool, and nothing is sent. Records not refreshed for 30 days are removed.

## Who must reply

| From → to | Reply |
|---|---|
| Claude → Codex, Claude → opencode | Always owed, before the turn ends, even if it is only "Received, nothing to add." (TASK-86 for Codex; the same rule in opencode's skill). |
| Codex → Claude, opencode → Claude | Claude replies to questions and to results that need attention. It does not answer closing acknowledgements, so a short closing reply ends the exchange. |
| Codex ↔ opencode | Each replies to questions and to results that need attention; closing acknowledgements end the exchange. Neither owes the other every reply, or two agents that both must always answer would trade acknowledgements forever. |

Every reply goes back over zmx-peer-chat, to the role named in the label of the message it answers.

## The skills

- **opencode** gets a new skill, `opencode/skills/zmx-peer-chat/SKILL.md`, adapted from the Codex skill: sending with the `zmx_peer_chat` tool, receiving through the TUI half, the reply rules above, and the refusals.
- **Claude's skill** names opencode as a second possible peer. It replies with `--to codex` or `--to opencode`, following the label. The hook reminder opens with `zmx-peer-chat: peer mail.` and tells Claude to reply to the sender its label names.
- **Codex's skill** also takes `Chat from opencode: ` messages and replies with `--to opencode`. The Codex rules gain `prefix_rule(pattern=["zmx-peer-chat", "send", "--to", "opencode", "--message-file"], decision="allow")`.

## Which opencode version

The target is **opencode 2.5.1**, the version the Mac runs today. Its Linux builds come from the GitHub releases of `anomalyco/opencode` (`opencode-linux-x64.tar.gz`, or `opencode-linux-x64-baseline.tar.gz` for a CPU without AVX2; npm's installer chose the baseline build on the box). npm's `opencode-ai` has no 2.x release, so the box moves off npm.

- The plugin API this design uses is the same in 2.5.1 and in 2.6.7, the newest release on 2026-12-22. It consists of the module shape `{ id, setup(ctx) }`, the client's `session.prompt` with `delivery`, `ui.router.current`, and the server's `tool.transform`.
- opencode releases almost daily. The tested version is pinned like codex-cli's: it is written down in the README and in `design/zmx-peer-chat.md`, and a later version is retested before the pin moves.
- Unlike the codex-cli pin, nothing enforces it at run time. On a version whose plugin API changed, the halves fail to load. Every sender then sees `queued` instead of `delivered`, and opencode has no `zmx_peer_chat` tool. Both can be observed and point at the missing receiver.
- opencode 1.x is not supported: its TUI plugins have another module shape and are listed in `tui.json`.
- mycloud upgrades the box from 1.18.35. 2.x may migrate opencode's config and data on its first run, so that upgrade needs its own check on mycloud's side.

## What a host installs for opencode

| Item | Where |
|---|---|
| opencode | 2.5.1 from the GitHub release |
| Server half | `plugins/zmx-peer-chat/opencode/zmx-peer-chat.js`, linked as `~/.config/opencode/plugins/zmx-peer-chat.js` |
| TUI half | `plugins/zmx-peer-chat/opencode/zmx-peer-chat-tui.js`, linked as `~/.config/opencode/plugins/zmx-peer-chat-tui/tui.js` |
| Skill | `plugins/zmx-peer-chat/opencode/skills/zmx-peer-chat/`, linked as `~/.config/opencode/skills/zmx-peer-chat` |
| `zmx-peer-chat` on `PATH` | as for Codex: a link to the installed plugin's `bin/zmx-peer-chat`, on the `PATH` of both the pane and the service |
| Registration | `zmx-peer-chat register --adopt --role opencode --dir DIR` in the pane, before opencode starts |
| After installing or upgrading the server half | `opencode service restart`, so the shared service loads it |

The plugin's paths change with each release, so point the links at a stable copy or redo them after an upgrade.

## Files

| File | Change |
|---|---|
| `skills/zmx-peer-chat/scripts/zpc/common.py` | `ROLES` and `SENDER_NAMES` gain `opencode`; `TESTED_OPENCODE = "2.5.1"` |
| `zpc/mailbox.py` | a mailbox per receiving role: Claude's at `<root>/<pair>/` as now, opencode's at `<root>/<pair>/opencode/` |
| `zpc/router.py` | `send` to opencode delivers into opencode's mailbox |
| `zpc/procs.py` | the nearest `opencode` process as the owner of an opencode wait |
| `zpc/cli.py` | `--role` and `--to` take `opencode`; `wait --json`; `wait`, `waiting` and `collect` work for the opencode side; the hook reminder names the sender; `status` also says whether opencode's wait runs |
| `zpc/opencode.py` | new: the session records, and the environment a record-driven send uses |
| `zpc/register.py` | unchanged: it is role-generic, so `opencode` registers like `claude`, with no thread |
| `opencode/zmx-peer-chat-tui.js`, `opencode/zmx-peer-chat.js`, `opencode/skills/zmx-peer-chat/SKILL.md` | new |
| `skills/…/SKILL.md`, `codex-skills/…/SKILL.md`, `codex/rules/zmx-peer-chat.rules` | opencode as a peer; reply rules; the new send rule |
| `README.md`, `design/zmx-peer-chat.md` | the three-agent group, the install table above, the tested opencode version |
| both `plugin.json` | `0.3.0` |
| `plugins/agent-chat/README.md`, agent-chat's `plugin.json` files | the shared "agent-chat or zmx-peer-chat?" section, kept identical in both READMEs, describes the group; agent-chat `0.6.4` |

## Tests

- **Python, with the zmx fakes:**
  - `register --role opencode`, both adopted and new;
  - `status` in the opencode session, listing the Claude and the Codex;
  - `send --to opencode` from Claude and from Codex: `delivered` or `queued`, and the mail lands in opencode's mailbox;
  - `send --session <opencode session>` and `send --opencode-session <id>` (through a record) to Claude and to Codex, each labelled `Chat from opencode: `;
  - a refusal when two opencode sessions share a group;
  - `wait --json` and `collect` for the opencode side, and a refusal for the Codex side.

  The existing tests stay as they are; any change to one is justified in the task notes.
- **Node, both halves:** `node:test` files run from pytest, which skips them when `node` is missing. They use a fake `ctx` and a fake `zmx-peer-chat` script, and check that:
  - the TUI half posts mail into the shown session, falls back on the home screen, writes the records (again after a failure), starts the next wait, logs mail it took but could not post, and stays quiet outside a zmx session;
  - the tool sends with the record's session and environment, walks up to a parent's record, and refuses without a record.
- **Live on the box (AC #9):**
  - Uses a scratch opencode 2.5.1 binary, run with `--standalone` and scratch config and data directories. So the box's own opencode, its sessions and its data are untouched, whether or not mycloud has upgraded yet.
  - In throwaway zmx sessions, that opencode with this branch's halves and skill receives a message from Claude and answers it with `zmx_peer_chat`.
  - The check also confirms that a message sent during a running turn waits for the turn, rather than interrupting it.

## Changed after approval

These refinements were made during the implementation, after the user approved the note; TASK-87's notes record them too. The text above already describes the result.

| What the approved note said | What the code does | Why |
|---|---|---|
| The TUI half stops quietly when its session is not registered. | It retries a failed wait after a second, doubling the pause up to a minute, and tries again, on its own timer with the same pause, any session record that failed for the same reason. | The register helper labels a session in the background, so opencode can start, and show a session, before its pane is labelled; stopping would leave it deaf until restarted. |
| A record holds `ZMX_DIR`, `ZPC_ZMX`, `ZPC_ZMX_EXTRA` and `ZPC_MAIL_DIR`. | It holds `ZMX_DIR`, `ZPC_ZMX`, `ZPC_ZMX_EXTRA` and `PATH`. A send through a record drops the service's own `ZMX_DIR`, `ZPC_ZMX` or `ZPC_ZMX_EXTRA` when the record has none. | Records are found under the mail root, so recording it is circular: the service and the panes must share it. `PATH` lets the router find the pane's `zmx`. The service's own values came from another pane. |
| The tool reads the record and runs `send --session <zmx session>` with the record's environment. | The tool runs `send --opencode-session <id> …` with the calling session and its parents, and the command reads the record. | The record format stays in Python, next to the code that writes it, where it is tested. |
| A session is recorded when the pane shows it or posts into it. | The pane records a session each time it shows it again after another one. | So the pane that showed a session last owns it, when a session moves between panes. |
| A message the TUI half cannot post goes to the toast and the log. | Mail the wait took but the client closed before posting goes to the log too. | That mail has left the mailbox already. |
