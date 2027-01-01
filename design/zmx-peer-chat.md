# zmx peer chat: contract and box demonstrations

The `zmx-peer-chat` plugin lets a Claude Code session, a Codex session and, since 0.3.0, an opencode session in the same directory on the same Linux box, each in its own zmx session started by the box launcher, send each other messages without agterm and without any connection to the Mac. This document is the contract the box's provisioning implements against (labels, the register helper's CLI and exit codes, the protocol version, the mailbox layout, the PATH and rules the Codex side needs, what opencode's side installs) and the record of the TASK-51 demonstrations on the box. How opencode joins, and why, is in [[zmx-peer-chat-opencode]]. The transport choices come from the spike in [[zmx-peer-chat-spike]].

Placeholders: `<box>` is the ssh alias, `<home>` the box user's home, `<uid>` its uid, `<pair-id>` a pair id (a hash of a directory path), `<thread-1>`, `<thread-2>`, … Codex thread UUIDs.

## Architecture

Everything runs on the box under one login uid. The launcher starts each agent in its own zmx session and, just before that, calls the plugin's register helper, which labels the session; two sessions with the same pair id and different roles are a pair. Claude sends with `codex queue`, which the shared Codex app-server daemon runs as the next turn of the bound thread. Codex sends into Claude's private mailbox, where a wait that Claude's plugin hooks keep running in every `claude` process picks the mail up and wakes Claude.

Since 0.3.0 an opencode session may join: the sessions with the same pair id, at most one per role, are a group. opencode receives through a mailbox of its own (`P/opencode/`, the same layout as Claude's), which the TUI half of its plugin waits on, and sends with its plugin's `zmx_peer_chat` tool; Claude and Codex send to it with `send --to opencode`. The diagrams below show the Claude and Codex pair; the opencode side is in "opencode side" under "Contract", and its design in [[zmx-peer-chat-opencode]].

The first diagram shows the pieces, the second the flows. `NAME` is a session's zmx name (the launcher's `-n NAME`, by default `<basename of dir>-<tool>`), `<dir>` the session directory, `P` the pair id, `I1` and `I2` the incarnations, `T` the Codex thread UUID, and `.` in a footer stands for the TUI's middle dot `·`. `[prov]` marks what the provisioning repo sets up, and `(!n)` points at known risk n below.

```text
+----------------------------------- Linux box, one login uid -------------------------------------+
| +-- zmx session NAME, role claude ---------+        +-- zmx session NAME, role codex ----------+ |
| | labels  zpc.pair=P   zpc.role=claude     |        | labels  zpc.pair=P   zpc.role=codex      | |
| |         zpc.inc=I1   zpc.proto=1         |        |         zpc.inc=I2   zpc.proto=1         | |
| |                                          |        |         zpc.thread=T                     | |
| | happy claude                             |        |                                          | |
| |   local mode : claude.exe (claude-code)  |        | codex TUI (a client of the daemon)       | |
| |   remote mode: claude (Agent SDK)        |        |   footer: model . <dir> . zpc-I2  (!1)   | |
| | plugin hooks, asyncRewake:               |        |                                          | |
| |   SessionStart  UserPromptSubmit         |        |                                          | |
| |   Stop  StopFailure                      |        |                                          | |
| |     `-> zmx-peer-chat hook-wait          |        |                                          | |
| |         (background; exit 2 = wake)      |        |                                          | |
| +------------------------------------------+        +------------------------------------------+ |
|   hook-wait waits on                                  shows thread T                             |
|   |                                                   |                                          |
|   v                                                   v                                          |
| +-- mailbox, mode 0700 --------------------+        +-- Codex app-server daemon (shared) ------+ |
| | /tmp/zmx-peer-chat-<uid>/                |        | threads (thread T), turn queue           | |
| |   P/inbox/<ns>-<pid>-<rand>.msg          |        | JSON-RPC via app-server proxy  (!2)      | |
| |   P/quarantine/   P/waiter (heartbeat)   |        | runs Codex's shell commands with         | |
| |   P/waiter.lock   P/collect.lock         |        |   login-shell PATH + link [prov] (!3)    | |
| |   outbox/<name>   register.log           |        |   CODEX_THREAD_ID=T, in the sandbox;     | |
| |                                          |        |   rules [prov] free 4 commands (!3)      | |
| +------------------------------------------+        +------------------------------------------+ |
|                                                                                                  |
| zmx-peer-chat = the plugin's bin/, stdlib Python: register, send, prepare-message,               |
|   status, hook-wait, wait, waiting, collect, daemon check|skills                                 |
| box launcher [prov]: agent <dir> claude|codex|opencode -n NAME -> register, then zmx attach (!3) |
|                                                                                                  |
| [prov] set up by the provisioning repo, not by the plugin     (!n) known risk n, see below       |
+--------------------------------------------------------------------------------------------------+
```

```text
Registration                       (the launcher [prov], just before the session exists)
  launcher   zmx-peer-chat register --role codex --session NAME --dir <dir>
               zmx ls: NAME already exists? -> leave its labels alone, exit 0
               lock <dir>; note the time S; snapshot the loaded threads           (!2)
                 (thread/loaded/list, thread/read); keep that connection open
               fork a detached bind, return at once
  launcher   zmx attach NAME codex            -> the TUI starts or resumes thread T
  bind         wait for NAME to appear in zmx ls; read its cmd=
               exact pick by cmd: codex -> the thread/started notification   (!2)
                 for <dir> on the kept connection; codex resume --last -> the
                 TUI's own thread/list query; codex resume <id> -> that id;
                 after its first failed footer check the time-based ones join
               without one, poll the daemon for a thread in <dir>, in order: a
                 new id created after S, any other id loaded since S, one whose
                 updatedAt moved past S, and after FALLBACK_SECONDS the idle
                 ids loaded at S; never one seen running a turn
               thread/name/set T "zpc-I2"; bind T only once zmx history NAME
                 shows "· zpc-I2" in the footer, else rename T away and try the next
               zmx set NAME zpc.pair=P zpc.role=codex zpc.inc=I2 zpc.proto=1 zpc.thread=T

Claude -> Codex
  claude     zmx-peer-chat send --to codex --stdin <<'EOF' ... EOF
               me = $ZMX_SESSION; peer = the one live session with pair P and role codex
               refuse unless proto matches, zpc.thread is a UUID and the footer       (!1)
                 (zmx history NAME) ends with ". zpc-I2"
               codex queue --thread T --message "Chat from Claude: ..."  -> prints "queued"
  daemon     runs it as the next turn of T, which the TUI shows

Codex -> Claude
  codex      zmx-peer-chat prepare-message F       (login PATH, outside the sandbox  (!3))
             apply_patch F                         (outbox/F, mode 0600)
             zmx-peer-chat send --to claude --message-file F
               me = the session whose zpc.thread is $CODEX_THREAD_ID
               write P/inbox/.<msg>.part, rename it to P/inbox/<msg>
                 {proto, pair, inc=I1, text "Chat from Codex: ..."}
               prints "delivered" if Claude's wait runs, else "queued"
  hook-wait  collect under collect.lock -> mail on stderr, exit 2 -> Claude wakes with it
             (mail for another incarnation, protocol or pair -> quarantine, reported)

Claude's wait across a Happy mode switch
  claude (local, claude.exe)    SessionStart        -> hook-wait runs
                                mail arrives        -> exit 2, wake; UserPromptSubmit and Stop
                                                       start the next wait
  switch in the Happy app       old claude exits    -> its wait ends (its owner is gone)
  claude (remote, SDK claude)   SessionStart:resume -> hook-wait runs again; nobody asks
```

### Known risks

1. **Sends to Codex read the Codex TUI's screen.** TASK-51's probes found no daemon call that tells which thread a TUI shows, so before every `codex queue` the router reads the Codex session's screen with `zmx history` and requires the footer to end with `· zpc-<inc>`. A Codex release that changes the footer, or a dialog over it, makes every send to Codex refuse with exit 1 and `nothing was queued`; it never starts a turn on a thread the TUI does not show. After a Codex upgrade, try one send on a live pair.
2. **Registration uses an undocumented Codex API.** The register helper reaches the daemon through `codex app-server proxy` and calls `thread/loaded/list`, `thread/read`, `thread/name/set` and `thread/list` and reads the `thread/started` notification, internal JSON-RPC methods of codex-cli; its exact pick copies the TUI's `codex resume --last` query of codex-cli 0.172.0 (`latest_session_lookup_params` in `codex-rs/tui/src/lib.rs`, which changed in 0.172.0 and is the same for the local daemon in 0.179.0 and 0.180.0, see "Retest with codex-cli 0.172.0", "Retest with codex-cli 0.179.0" and "Retest with codex-cli 0.180.0"), and its fallback pick relies on how codex-cli sets `createdAt` and `updatedAt`, which changed in 0.166.0: a resume no longer moves `updatedAt`, whether the daemon had the thread loaded or not, so since TASK-63 a newly loaded thread is a candidate whatever its times and the idle threads of the snapshot are a fallback (see "Retest with codex-cli 0.166.0"). The client fails closed: an unexpected frame or answer from a daemon that opened is code 3 (`codex daemon: …`) and sets no label (a daemon that cannot be opened at all, including one that refuses the handshake, counts as absent: the bind retries it and ends as code 5, see "Register"), and a thread it cannot single out is code 4 or 5. Only a failure during the snapshot of a daemon that did open, before the helper returns, reaches the launcher as an exit code; once the detached bind runs, failures go to `register.log` in the mail root. Run `zmx-peer-chat daemon check` after every Codex upgrade: it exits 1 when the installed codex-cli is not the tested one and 3 when the daemon does not answer as expected. A new version needs a box run of the register demonstrations before the launcher relies on it.
3. **The pair works only after provisioning, and the Codex side needs most of it.** Installing the plugin gives Claude Code the hooks, the skill and `zmx-peer-chat` on its Bash `PATH`, so apart from the register call, which both sides need, the Claude side is self-contained. Four things marked `[prov]` are outside the plugin's reach:
   - All sides: the launcher must call `zmx-peer-chat register` before it creates each `claude`, `codex` and `opencode` session, one session per directory at a time (or `register --adopt` in a pane that already runs). Without it the session has no labels, and sends refuse: an unregistered Claude gets `zmx session NAME is not registered with zmx-peer-chat`, a Claude whose Codex is unregistered gets `no codex session is paired with NAME; nothing was sent`, and an unregistered Codex gets `no zmx session is bound to this Codex thread (…)`. An unregistered opencode gets no mail (its plugin's wait keeps failing and retrying), and its `zmx_peer_chat` tool refuses with `no zmx session shows this opencode session`.
   - Codex: `zmx-peer-chat` must be on the login shell's `PATH`, which the daemon snapshots for Codex's commands. Without it Codex got `zmx-peer-chat: command not found` (exit 127) on the box.
   - opencode: both halves of the plugin must be installed, and the shared service restarted (`opencode service restart`) after the server half is installed or changed. Without the TUI half senders see `queued` and the mail waits in opencode's mailbox; without the server half, or with a service started before it, opencode has no `zmx_peer_chat` tool.
   - Codex: the lines of `codex/rules/zmx-peer-chat.rules` must be in `~/.codex/rules/`. They let exactly four commands run outside Codex's sandbox: `zmx-peer-chat status`, `prepare-message`, `send --to claude --message-file` and `send --to opencode --message-file`. Without them those commands run inside it, where `status` failed on the box with `zmx ls failed: error: ReadOnlyFileSystem`; any other form, such as `send --to claude --stdin`, stays inside it even with the rules.

## Versions

Every demonstration below "Box demonstrations" ran on 2026-10-20 with these versions, read from `--version` output or package files (never `happy --version`, which starts a session). The daemon client's `TESTED_CODEX_CLI` is now `0.180.0`: on 2027-01-01 every daemon call, a fresh start's bind, sends to an idle and a busy TUI and resumes worked with it (see "Retest with codex-cli 0.180.0"). It was `0.179.0` from 2026-12-20 (see "Retest with codex-cli 0.179.0"), `0.172.0` from 2026-11-24 (see "Retest with codex-cli 0.172.0"), and `0.166.0` from 2026-11-03, when a resume did not bind until TASK-63 changed the thread pick (see "Retest with codex-cli 0.166.0").

| Tool | Version |
|------|---------|
| codex-cli (TUI and app-server daemon) | `codex-cli 0.163.0` |
| zmx | `0.8.1` |
| claude-code, local mode | `2.1.280` (transcripts: `entrypoint` `cli`) |
| happy-coder | `1.1.9` |
| Claude in Happy's remote mode | the bundled `@anthropic-ai/claude-agent-sdk-linux-x64` package `0.2.141`, which runs Claude Code `2.1.141` (transcripts: `entrypoint` `remote_mobile`) |
| Python | `3.12.3` (the plugin is stdlib only) |

`zmx-peer-chat daemon check` prints the installed codex-cli version next to the tested one and exits 1 when they differ, so the provisioning repo can smoke-test the daemon client after a Codex upgrade.

opencode's side is tested with opencode `2.5.1` (`TESTED_OPENCODE` in `zpc/common.py`). Nothing checks that version at run time: on an opencode whose plugin API changed, the plugin's halves fail to load, senders see `queued` instead of `delivered`, and opencode has no `zmx_peer_chat` tool. opencode 1.x is not supported.

## Contract

### What the plugin ships

| Path in `plugins/zmx-peer-chat/` | For | What it is |
|-----------------------------------|-----|------------|
| `bin/zmx-peer-chat` | both | The one command: register helper, router, mailbox, wait, daemon client. Python 3, stdlib only; the code is in `skills/zmx-peer-chat/scripts/zpc/`. |
| `.claude-plugin/plugin.json` | Claude | Manifest, version `0.3.1`. Claude Code puts `bin/` on the Bash tool's `PATH`. |
| `skills/zmx-peer-chat/SKILL.md` | Claude | How Claude receives, replies and refuses. |
| `hooks/hooks.json` | Claude | `SessionStart`, `UserPromptSubmit`, `Stop` and `StopFailure` hooks that run `zmx-peer-chat hook-wait` with `asyncRewake`. |
| `.codex-plugin/plugin.json` | Codex | Manifest: `"skills": "./codex-skills/"` and `"hooks": "./codex/hooks.json"`. |
| `codex-skills/zmx-peer-chat/SKILL.md` | Codex | How Codex sends through file-backed messages and receives queued turns. |
| `codex/hooks.json` | Codex | An empty hooks file, so Codex does not load the Claude hooks (see "Codex side"). |
| `codex/rules/zmx-peer-chat.rules` | Codex | Example `prefix_rule` lines for `~/.codex/rules/`. |
| `opencode/zmx-peer-chat-tui.js` | opencode | The TUI half, an opencode 2.x TUI plugin: waits on opencode's mailbox and posts each message into the session on screen; writes the session records. |
| `opencode/zmx-peer-chat.js` | opencode | The server half, an opencode 2.x server plugin: the `zmx_peer_chat` tool, which sends. |
| `opencode/skills/zmx-peer-chat/SKILL.md` | opencode | How opencode receives, replies and refuses. |
| `opencode/tests/zmx-peer-chat.test.mjs` | tests | Node tests of both halves, with a fake opencode context; pytest runs them when `node` is installed. |

The repo root carries the Claude catalog (`.claude-plugin/marketplace.json`) and a Codex catalog (`.agents/plugins/marketplace.json`) that lists only this plugin.

### Labels

The register helper sets these zmx labels on a new session in one `zmx set`, after the session exists. Nothing in the plugin runs `zmx attach`: on a live session `zmx attach --labels` overwrites its labels.

| Key | Value | Set for |
|-----|-------|---------|
| `zpc.pair` | `d` + the first 16 hex digits of the SHA-256 of the session directory's canonical full path, or the `--pair` value | all |
| `zpc.role` | `claude`, `codex` or `opencode` | all |
| `zpc.inc` | 8 random hex digits, new for every session (the incarnation) | all |
| `zpc.proto` | the protocol version, `1` | all |
| `zpc.thread` | the Codex thread UUID the new TUI opened | Codex |

A group is the sessions with the same `zpc.pair`: at most one per role. `send --to ROLE` takes the one other session of the group with that `zpc.role`; zero or several such sessions refuse, and nothing picks the first. A session cannot send to its own role.

### Protocol version

`PROTO = "1"` in `zpc/common.py`. It is bumped on any incompatible change to the labels or to the message format. opencode's role, mailbox and records only add to the format, so 0.3.0 keeps `1`: a running Claude and Codex pair keeps working across the upgrade, and an older plugin's `send` ignores an opencode session, because it looks for its peer's role. A session whose own `zpc.proto` differs refuses to send; a peer whose `zpc.proto` differs is refused; a message whose `proto` differs is quarantined.

### Register helper

```text
zmx-peer-chat register --role claude|codex|opencode --session NAME [--dir DIR] [--pair ID] [--timeout SECONDS] [--foreground]
```

`--role opencode` labels the session like `--role claude`: the four labels, no thread, and no daemon.

The launcher runs it just before it creates the session with `zmx attach NAME <tool>`, in the same directory. It returns at once and binds in a detached child that logs one line to `register.log` in the mail root; the child lets go of the caller's stdin, stdout and stderr, so a launcher may capture the helper's output. `--foreground` binds in the foreground and prints the labels. `--timeout` (default `BIND_SECONDS`, 60 seconds) bounds the wait for the session and its thread; the bind runs in the background, so the long window costs the launcher nothing, and it covers a TUI that opens its thread only after a startup dialog (an update notice, "Trust this folder?") is answered.

1. If session `NAME` already exists, it changes nothing and exits 0 (`register: session NAME exists; its labels are left as they are`): the launcher attaches to the live session as before.
2. It takes a per-directory lock (`register-<hash>.lock` in the mail root), held until the bind ends.
3. For Codex it notes the time and snapshots the daemon's loaded thread ids, with the update time of each one whose `cwd` is the directory, and keeps that daemon connection open for the bind, so that it hears the `thread/started` notification of a TUI that starts after it. On a freshly booted box no daemon runs until the first Codex TUI starts one (`daemon_auto_start`), after the launcher has registered the session; when the daemon cannot be opened, no thread is loaded, so the helper keeps an empty snapshot instead of failing. An unexpected answer from a daemon that did open still fails closed (code 3).
4. The bind waits for the session, then (Codex only) uses the kept connection, or without one opens the daemon, retrying every 0.4 seconds while none is reachable, then waits for the thread the new TUI opened in the directory: it names a candidate `zpc-<inc>` with `thread/name/set` and binds it once the session's footer shows that name, then sets all labels in one `zmx set`.

The Codex thread pick, in `zpc/register.py`, starts from the session's command, `cmd=` in `zmx ls` as the launcher starts it. Read from the codex-cli 0.166.0 source (tag `rust-v0.166.0`), with the `--last` query as of 0.172.0 (tag `rust-v0.172.0`), the same for the local daemon at 0.179.0 and 0.180.0 (tags `rust-v0.179.0` and `rust-v0.180.0`), each command has an exact signal:

| Command | The thread the TUI shows | Missing when |
|---------|--------------------------|--------------|
| `codex` | the first `thread/started` notification whose thread's `cwd` is the directory: `thread/start` makes the daemon broadcast it to every initialized connection, so the connection the snapshot kept hears it | no daemon ran at registration: the TUI started it, and its notification went out before register could connect |
| `codex resume --last` | the thread the TUI's own lookup returns (`Daemon.latest_thread`): `thread/list` with `limit` 1, `sortKey` `updated_at`, the directory as `cwd`, `sourceKinds` `cli` and `vscode`, `archived` false, every model provider (`modelProviders` empty) and `currentAccountOnly` true, first with `useStateDbOnly` true, then false, taking the thread only when its rollout file exists; tried once it is loaded | the query returns no thread |
| `codex resume <id>` | that id, once loaded | never |

At first only that thread is named, and only once the footer shows it is it bound. The exact answer can still be wrong: the `--last` query runs once at the bind's start, so it can be stale; it can name a thread another TUI shows; and another TUI starting a thread in the same directory at the same moment can send the only `thread/started` for a while. So once an exact candidate has failed one footer check, the bind adds the pick from the times below (with its `FALLBACK_SECONDS` timer, counted from the bind's start) to the rotation after the exact candidates, and for `codex resume --last` it runs the query once more and adds its answer when it names another thread. The rotation stays least recently tried first, so the exact candidate is tried again in turn, and a right one whose footer a startup dialog hid is still bound once the dialog closes. A session bound to a thread that was not an exact candidate logs `labelled … (after the exact pick)`. Any other command, or a missing signal, falls back to the pick from the times at once, unchanged since TASK-63:

| Tried | Thread of the directory | For |
|-------|-------------------------|-----|
| 1 | started: not loaded at the snapshot, `createdAt` at or after the snapshot time | a fresh start (`codex`) |
| 2 | newly loaded: not loaded at the snapshot, whatever its times | a resume (`codex resume --last`, which the launcher runs in a directory with an interactive rollout) of a thread the daemon had unloaded: with codex-cli 0.166.0 its `createdAt` and `updatedAt` stay before the snapshot (see "Retest with codex-cli 0.166.0") |
| 3 | resumed: loaded at the snapshot, `updatedAt` at or after the snapshot time and later than in the snapshot | a resume of a thread that is still loaded, where the resume moves `updatedAt` (as with 0.163.0) |
| 4 | the other idle threads loaded at the snapshot, most recently updated first, only after `FALLBACK_SECONDS` (20 seconds) in the bind | a resume of a still-loaded thread, which with codex-cli 0.166.0 moves no time either; the most recent one is the one `--last` picks |

A thread seen running a turn, at the snapshot or at any of the bind's polls 0.3 seconds apart, is never tried: a turn that ends moves `updatedAt` too. Being newly loaded does not prove much: during a resume the starting TUI loaded an older thread of the same directory that it does not show, with its old times (see "Register" under the demonstrations); such a thread is tried and named back. The fallback waits `FALLBACK_SECONDS` so that a starting TUI's own thread, which loads a few seconds after the session appears, is tried before any older thread is renamed. An exiting TUI moves neither time. The spike saw `createdAt` read the time of the first `thread/read` for a thread without a rollout; the rule uses `createdAt` only for ids that were not loaded at the snapshot, and the sender's footer check (below) refuses any send to a thread the TUI does not show, so a wrong pick cannot start a turn.

The times are a filter, not the proof. A Codex TUI killed before its first turn leaves its thread loaded in the daemon, unpersisted, and until it is persisted `thread/read` gives its `createdAt` and `updatedAt` as the time of the read, so it reads as resumed on every poll; on the box, with codex-cli 0.163.0, such a leftover was bound while the TUI showed another thread. So the bind names one candidate at a time, in the order of the table, and binds it only when the footer rule the sender uses (`tui_shows` in `zpc/common.py`: one of the last six non-empty lines of `zmx history NAME` ends with `· zpc-<inc>`) holds within `CONFIRM_SECONDS` (5 seconds). A candidate the footer does not show gets its previous name back, or `zpc-<inc>-unbound` when it had none, before the next one is named, so no two threads carry `zpc-<inc>` and the footer can only confirm the thread being tried; naming persists a leftover with its real times, so it stops reading as now. Candidates that are still candidates take turns until the deadline, so a thread whose footer a dialog hid for longer than one turn is tried again. When no candidate is shown by the deadline, the bind sets no label and logs `the Codex TUI in NAME never showed zpc-<inc> in its footer; named but not bound: <ids>; no label set` (code 5).

A thread that goes from not loaded to loaded also makes the daemon broadcast `thread/status/changed`; the bind does not use it. Codex's `SessionStart` hook cannot bind an idle TUI: it runs only at the start of the first turn.

Without a snapshot every thread in the directory counts as newly loaded, and a leftover reads as created after the snapshot time; the footer check alone keeps it from being bound. A session bound this way logs `labelled … (no Codex daemon at registration)`. Any failure to open the daemon counts as no daemon, a refused handshake or `initialize` included. When no open succeeds by the deadline, the bind logs `no Codex daemon was reachable in time (last error: …); no label set` (code 5); the last error tells an absent daemon from one that refuses the client.

A session a launcher does not create — an agterm-server pane's, which exists before any launcher runs and whose `cmd=` is the server's — is adopted instead: `register --adopt --role <role>` (`--session`, or `$ZMX_SESSION`) labels the session the command sits in, taking the same per-directory lock, and for Codex binds from the times alone: the command gives the exact pick no signal, so the fresh thread is a started candidate. `register.log` marks such a bind `(adopted)`. Inside the pane, the pane's `ZMX_DIR` selects the server's folder for plain `zmx` too, so the `zmx` (or `ZPC_ZMX`) there must be that folder's own zmx: an older zmx lists the panes' daemons but cannot label them or read their screens (`zmx set failed`, then `never showed zpc-… in its footer`).

Sessions may live in a second zmx folder, such as agterm-server's `$XDG_RUNTIME_DIR/agterm-zmx-<hex>`: `ZPC_ZMX_EXTRA` names a command that selects that folder itself, and `status`, `send` and the thread-label lookup cover both folders. The command runs with the inherited environment; agterm-server's bundled zmx run bare, without `ZMX_DIR`, lists the default folder, so that folder would be listed twice and no pane seen. A wrapper at a stable path selects the folder:

```sh
#!/bin/sh
ZMX_DIR=<agterm-server's zmx folder> exec <agterm-server's bundled zmx> "$@"
```

A name present in both folders is the default folder's, each session's screen and labels are read and set through the command that listed it, and without `ZPC_ZMX_EXTRA` nothing changes.

### Exit codes

Every command uses the same codes; a refusal prints `zmx-peer-chat: <reason>` on stderr.

| Code | Meaning |
|------|---------|
| 0 | Done (`queued`, `delivered`, labels set, or nothing to do) |
| 1 | Refused, nothing sent: no peer, several peers, protocol mismatch, unbound or not-shown Codex thread, `codex queue` failed, session not registered; `waiting` also exits 1 for "no" and `daemon check` for an untested codex-cli |
| 2 | Usage: a bad argument, name or message file, or no zmx session to act for |
| 3 | The Codex daemon could not be reached or answered something unexpected (`codex daemon: …`) |
| 4 | Ambiguous: another registration runs for the directory; no label set |
| 5 | Not in time: the session, or a Codex thread the TUI footer shows, did not appear within `--timeout`; no label set |

### Commands

| Command | Who runs it | What it does |
|---------|-------------|--------------|
| `register …` | the launcher | above |
| `send --to codex --stdin` | Claude, opencode's tool | finds the peer, checks it, queues `Chat from <sender>: <text>` with `codex queue --thread <zpc.thread>`; prints `queued` |
| `send --to opencode --stdin` | Claude | delivers `Chat from Claude: <text>` to opencode's mailbox; prints `delivered` while opencode's wait runs, `queued` otherwise |
| `prepare-message NAME` | Codex | creates `<mail root>/outbox/NAME`, empty, mode 0600, and prints its path |
| `send --to claude\|opencode --message-file NAME` | Codex | consumes that file and delivers `Chat from Codex: <text>` to that peer's mailbox; prints `delivered` while its wait runs, `queued` otherwise |
| `send --to claude\|codex --stdin --opencode-session ID [--opencode-session ID …]` | opencode's tool | sends from the zmx session that the record of the first of these opencode sessions names, with that record's environment, labelled `Chat from opencode: `; refuses when none has a record or the record's session is not the opencode side |
| `opencode-record --opencode-session ID` | opencode's TUI half | records that this pane's zmx session (`$ZMX_SESSION`, which must be the opencode side) shows opencode session `ID` |
| `status` | any | this session's labels, the other sessions of its group with their roles, whether Claude's wait runs and, when the group has an opencode session, whether opencode's runs |
| `hook-wait` | the Claude hooks | the wait below; exit 2 hands the mail to Claude |
| `wait [--json]` | opencode's TUI half, diagnostics | a foreground wait on this session's own mailbox (Claude's or opencode's; the Codex side refuses with code 2); `--json` prints `{"outcome", "messages", "quarantined"}`, where `outcome` is `mail`, `timeout`, `busy` or `owner-gone` |
| `waiting`, `collect` | diagnostics | exit 0 while this side's wait runs; take this side's mail now |
| `daemon check`, `daemon skills --cwd DIR` | provisioning, tests | version and reachability check; the skill names Codex lists for `DIR` |

Every command finds its own session this way: `--session NAME` if given; else, when `CODEX_THREAD_ID` is set (Codex sets it for every command it runs), the one `codex` session whose `zpc.thread` is that id; else `$ZMX_SESSION`. Codex runs commands in its app-server daemon, whose `ZMX_SESSION` is the one it was started under, not the TUI's: on the box that named a session that no longer existed. With `CODEX_THREAD_ID` set, `ZMX_SESSION` is never consulted, and a thread no session is bound to (after `/new`) refuses.

### Sending to Codex

`send --to codex` queues only when all of these hold, and otherwise exits 1 with `nothing was sent` or `nothing was queued`:

- exactly one peer session of role `codex` in the pair is live in `zmx ls` (the daemon keeps a thread loaded after its TUI exits and would run a queued message headless);
- its `zpc.thread` label is a UUID;
- the Codex TUI shows that thread: one of the last six non-empty lines of `zmx history <peer>` ends with `· zpc-<inc>`, the footer's thread name. After `/new` the footer has no name, after `/resume` to another thread it has that thread's name, and a dialog over the footer hides it; each of these refuses.

### Mailbox

The mail root is `$ZPC_MAIL_DIR` or `/tmp/zmx-peer-chat-<uid>`, created mode 0700; every directory under it must be a directory owned by the uid with no group or other bits, or the command refuses. Claude's mailbox is `<root>/<pair-id>/`, opencode's `<root>/<pair-id>/opencode/`, with the same layout; Codex has none.

```text
<root>/<pair-id>/inbox/<ns>-<pid>-<rand>.msg   one JSON message: proto, pair, from, inc (the receiver's incarnation), sent, text
<root>/<pair-id>/quarantine/                   mail that was not delivered, kept and reported
<root>/<pair-id>/waiter                        heartbeat of the running wait: "<owner pid> <wait pid>", refreshed every second
<root>/<pair-id>/waiter.lock                   held by the one running wait (a second one returns at once)
<root>/<pair-id>/collect.lock                  held while a collect takes the inbox
<root>/<pair-id>/opencode/…                    opencode's mailbox: inbox/, quarantine/, waiter, waiter.lock, collect.lock
<root>/opencode-sessions/<opencode session id> a session record: {"session": <zmx session>, "env": {...}, "written": <time>}, mode 0600
<root>/opencode-post.log                       mail opencode's TUI half could not post, with the reason
<root>/outbox/<name>                           a message file Codex fills before a send
<root>/register.log                            one line per background registration
<root>/register-<hash>.lock                    the per-directory registration lock
```

A message is written to `.<name>.part`, opened with `O_EXCL`, and renamed to `<name>` in the inbox. A collect takes the `*.msg` files whose names do not start with a dot, oldest first, under `collect.lock`, so it never sees a message that is still being written. Mail for another incarnation of the receiving session, in another protocol version, for another pair, or unreadable moves to `quarantine/` and is reported as `zmx-peer-chat: quarantined <file>: <why>`. `waiting` is true only while the heartbeat is under 5 seconds old and both pids in it are alive, so a killed wait reads as no wait at once.

### Claude side: the wait

The plugin's hooks run `zmx-peer-chat hook-wait` with `"asyncRewake": true` and a 24-hour timeout on `SessionStart`, `UserPromptSubmit`, `Stop` and `StopFailure`. The hook returns at once when its session is not a registered Claude side or a wait already runs; otherwise it waits in the background (up to 86100 seconds) while its `claude` process lives. When mail arrives it prints a note and the messages on stderr and exits 2, which wakes Claude even when it is idle; Claude Code shows it as hook feedback. Every new `claude` process runs `SessionStart`, including the one Happy starts on each mode switch, so no person has to start a wait, and the hook runs no Bash command, so local manual mode asks nothing. The owner is the nearest ancestor whose `argv[0]` basename is `claude` (the SDK binary in remote mode) or `claude.exe` (the npm package in local mode).

### Codex side

| Need | Why | What provisioning does |
|------|-----|------------------------|
| `zmx-peer-chat` on the login shell's `PATH` | Codex runs commands in its app-server daemon with a shell snapshot taken from a login shell, not with the TUI's environment, so a `PATH` set for the TUI does not reach them | links `bin/zmx-peer-chat` of the installed plugin into a directory on the login `PATH` (the demonstration used `~/.local/bin`, which the box's `~/.profile` adds when it exists) |
| the four rules of `codex/rules/zmx-peer-chat.rules` in `~/.codex/rules/` | Codex rules decide which commands run outside the sandbox without approval; inside it, `zmx ls` fails with `ReadOnlyFileSystem` | merges the lines |
| the plugin installed with `codex plugin marketplace add` and `codex plugin add zmx-peer-chat@dddpaul-claude-skills` | Codex finds the skill as `zmx-peer-chat:zmx-peer-chat` | installs it |

Codex loads a plugin's `hooks/hooks.json` unless the manifest's `hooks` names another file. Without the empty `codex/hooks.json`, Codex counted the three Claude hooks it supports and a fresh TUI stopped at a "Hooks need review" dialog before it created its thread, so the register helper timed out. `"hooks": []` falls back to `hooks/hooks.json`. The long-running daemon kept the hooks it first loaded for plugin version `0.1.0` across `codex plugin remove` and `codex plugin add`; a fresh `codex app-server` and a reinstall through the daemon's own `plugin/install` saw the change.

### opencode side

opencode 2.x runs a terminal client in the pane and a server, by default a background service that panes share (`opencode serve --service`), which keeps the environment of the pane that started it. Tools run in the server, so a tool cannot read its pane's `ZMX_SESSION`.

- **Receiving.** The TUI half runs `zmx-peer-chat wait --json` from the terminal client. The wait's owner is the nearest ancestor whose `argv[0]` basename is `opencode`, and it ends, leaving the mail queued, when that process exits. The half posts each message, oldest first, into the top-level session the pane shows, else the one it last showed or posted into, else the newest top-level session of the directory, else a new one, with `session.prompt({sessionID, text, delivery: "queue"})`, so a running turn is not interrupted and the user's draft is untouched. It then waits again; after a failed wait (the session is not registered yet: the helper labels it in the background) it tries again after 1 second, doubling up to a minute; a session record that failed for the same reason is tried again on its own timer, with the same growing pause, also while a wait runs; on `busy` it tries again after 5 seconds. A message it cannot post, or that the wait took but the client closed before posting, is shown in a toast (when it can be) and appended to `opencode-post.log`; the sender is not told.
- **Session records.** Each time the pane shows another top-level session, or the TUI half posts into one it did not record last, that session gets a record, through `opencode-record`, so the pane that showed a session last owns it: the pane's zmx session name, and of the pane's environment only `ZMX_DIR`, `ZPC_ZMX`, `ZPC_ZMX_EXTRA` and `PATH`, which the router needs to find that session. The mail root itself is not recorded: the records are found under it, so the service and the panes must share it (the same `ZPC_MAIL_DIR`, or none). Records not written for 30 days are removed at the next write.
- **Sending.** The server half's `zmx_peer_chat({to: "claude" | "codex", message})` tool runs `zmx-peer-chat send --to <to> --stdin` with the calling session and its parents, nearest first, as `--opencode-session` arguments, so a subagent's session sends from its parent's pane. The answer (`delivered` or `queued`) is the tool's result; a refusal is thrown as the tool's error.

| Need | What provisioning does |
|------|------------------------|
| opencode 2.5.1 | installs it from the GitHub releases of `anomalyco/opencode` (`opencode-linux-x64.tar.gz`, or `-baseline` for a CPU without AVX2); npm's `opencode-ai` has no 2.x |
| the server half | links `opencode/zmx-peer-chat.js` as `~/.config/opencode/plugins/zmx-peer-chat.js`, then runs `opencode service restart` |
| the TUI half | links `opencode/zmx-peer-chat-tui.js` as `~/.config/opencode/plugins/zmx-peer-chat-tui/tui.js` |
| the skill | links `opencode/skills/zmx-peer-chat/` as `~/.config/opencode/skills/zmx-peer-chat` |
| `zmx-peer-chat` on the `PATH` of the pane and of the service | as for Codex |
| registration | `zmx-peer-chat register --adopt --role opencode --dir DIR` in the pane, before opencode starts |

### For the launcher

1. Before `zmx attach NAME <tool>` creates a session, run `zmx-peer-chat register --role <tool> --session NAME --dir <dir>` (only for `claude`, `codex` and `opencode`), from any directory.
2. A non-zero exit means no label will be set; the launcher may start the session anyway, and its sends then refuse.
3. A registration that fails in the background (codes 3, 4 and 5) is logged to `register.log` in the mail root and leaves the session unlabelled. For a session that already runs — an agterm-server pane — run `register --adopt --role <role>` inside the pane instead of step 1, and export `ZPC_ZMX_EXTRA` (a command that selects the second folder, such as the `ZMX_DIR` wrapper above) wherever zmx-peer-chat commands must see that folder's sessions.
4. Start one session per directory at a time; a second registration in the same directory while one binds exits 4. No other Codex TUI may start or resume a thread in that directory during the bind, which lasts up to `--timeout` (under two seconds with codex-cli 0.163.0; with 0.166.0 and the exact pick about 1.6 seconds for `codex` and for `codex resume --last`, the thread loaded or not, with 0.179.0 about 2.6 seconds, and with 0.180.0 about 3 seconds for a resume, while the first fresh start of the new binary took 13, because that TUI opened its thread only 12 seconds in; just over `FALLBACK_SECONDS`, 20, only when the thread is a still-loaded resume that the exact pick does not find: it has no signal, for another command or a `--last` query that returns no thread, or its answer is wrong both times it is asked; a fallback for a fresh start or an unloaded resume binds as soon as the thread loads); one that only runs a turn there is ignored, and a thread another TUI shows is never bound because the new session's footer does not show it. Such a thread can still be tried: a wrong exact pick names it at once, and once `FALLBACK_SECONDS` have passed any idle one may be named; it carries `zpc-<inc>` for up to `CONFIRM_SECONDS` before it gets its name back, and sends to that TUI refuse meanwhile.

## Box demonstrations

Every command ran from the Mac as `ssh <box> 'bash -l'` with a script on stdin. Three changes made after the review were tested on the Mac only, not on the box: the delivery's partial file is named `.<name>.part`, the detached register child lets go of the caller's output, and a thread seen running a turn is never bound. Throwaway sessions were named `zpc-*`; the scratch directory was `~/zpc-scratch`, and the session directories were `~/zpc-scratch/pair`, `~/zpc-scratch/fresh` and `~/zpc-scratch/fresh2`. Sessions were started through the box's own launcher with `script` supplying the terminal, as in the spike: `timeout 12 script -qfc "agent zpc-scratch/pair codex -n zpc-codex" /dev/null`. `Z` below is the scratch copy's `bin/zmx-peer-chat`.

### Temporary installs

The working tree was copied to the box with `tar` over ssh, never pushed for this.

```sh
# Claude: a scratch marketplace holding the plugin, enabled for the pair directory only
claude plugin marketplace add ~/zpc-scratch/mkt
cd ~/zpc-scratch/pair && claude plugin install zmx-peer-chat@zpc-scratch --scope project
# Codex: the repo's own catalog layout (.agents/plugins/marketplace.json + plugins/zmx-peer-chat)
codex plugin marketplace add ~/zpc-scratch/codex-mkt
codex plugin add zmx-peer-chat@dddpaul-claude-skills
mkdir ~/.codex/rules && cp <scratch copy>/codex/rules/zmx-peer-chat.rules ~/.codex/rules/
mkdir ~/.local/bin && ln -s ~/.codex/plugins/cache/dddpaul-claude-skills/zmx-peer-chat/0.1.0/bin/zmx-peer-chat ~/.local/bin/
```

```text
Added marketplace `dddpaul-claude-skills` from <home>/zpc-scratch/codex-mkt.
Added plugin `zmx-peer-chat` from marketplace `dddpaul-claude-skills`.
Installed plugin root: <home>/.codex/plugins/cache/dddpaul-claude-skills/zmx-peer-chat/0.1.0
```

`codex plugin marketplace add` and `codex plugin add` wrote `[marketplaces.dddpaul-claude-skills]` (`source_type = "local"`) and `[plugins."zmx-peer-chat@dddpaul-claude-skills"] enabled = true` to `~/.codex/config.toml`; a copy of the file taken before the install was compared after the removal (see "Cleanup").

### Codex install and skill discovery (AC #7)

```text
$ codex plugin list   # the dddpaul-claude-skills block
Marketplace `dddpaul-claude-skills`
<home>/zpc-scratch/codex-mkt/.agents/plugins/marketplace.json

PLUGIN                               STATUS              VERSION  SOURCE
zmx-peer-chat@dddpaul-claude-skills  installed, enabled  0.1.0    <home>/zpc-scratch/codex-mkt/plugins/zmx-peer-chat

$ Z daemon skills --cwd ~/zpc-scratch/pair | grep zmx-peer-chat
zmx-peer-chat:zmx-peer-chat
exit 0
$ Z daemon check
codex-cli 0.163.0 (tested with codex-cli 0.163.0); daemon ok, 4 loaded thread(s); protocol 1
exit 0
```

`daemon skills` sends `skills/list` (`{"cwds": [...], "forceReload": true}`) through the plugin's own daemon client. The full list also held the box's other skills; only the plugin's is shown. In the TUI, Codex read the skill on the first peer message (`Read SKILL.md (zmx-peer-chat:zmx-peer-chat skill)`).

### Register (AC #1)

A fresh start in a directory without Codex history, with the code as it stood before the review fixes (the thread pick by creation and update times was in place):

```text
$ Z register --role codex --session zpc-codex3 --dir zpc-scratch/fresh2
register: labelling zpc-codex3 in the background (log: register.log)
exit 0
$ agent zpc-scratch/fresh2 codex -n zpc-codex3
label after 1.6 s
$ zmx get zpc-codex3
zpc.inc=9dacd89b zpc.pair=<pair-id> zpc.proto=1 zpc.role=codex zpc.thread=<thread-3>
$ zmx get zpc-codex3 zpc.thread
<thread-3>
```

`zmx ls` showed `cmd=codex`, and the TUI footer read `GPT-6.1-Sol medium · ~/zpc-scratch/fresh2 · zpc-9dacd89b`. "label after" is the time from the register command to the first `zmx get … zpc.thread` that succeeded, polled every half second.

A resume, in the directory where earlier turns had left an interactive rollout, so the launcher ran `codex resume --last` and the daemon still had the thread loaded:

```text
$ Z register --role codex --session zpc-codex --dir zpc-scratch/pair
register: labelling zpc-codex in the background (log: register.log)
exit 0
$ agent zpc-scratch/pair codex -n zpc-codex
label after 1.6 s
$ zmx get zpc-codex
zpc.inc=9ef063ae zpc.pair=<pair-id> zpc.proto=1 zpc.role=codex zpc.thread=<thread-1>
```

`zmx ls` showed `cmd=codex resume --last`, and the footer read `… · ~/zpc-scratch/pair · zpc-9ef063ae`: the resumed thread was renamed from its previous incarnation's name.

Three failures on the way shaped the helper:

- The first launch after the plugin install stopped at Codex's "Hooks need review" dialog (`3 hooks are new or changed`): no thread, and the background bind logged `zpc-codex: no new Codex thread in <home>/zpc-scratch/pair in time; no label set` (code 5). Fixed by the empty `codex/hooks.json`.
- The first resume saw no new loaded id and timed out (code 5); `thread/read` showed that the resume had moved the thread's `updatedAt` to the resume time, while killing the TUI had not moved it. The helper took that as the resume signal.
- A later resume bound the wrong thread: while `codex resume --last` resumed `<thread-1>`, the starting TUI loaded `<thread-2>` (a turnless thread from an earlier `/new` in the same directory, not loaded at the snapshot), and the helper took it as new within 1.1 seconds. The footer showed `<thread-1>`'s name, so every send would have refused. `<thread-2>` had kept its creation and update times from the `/new`, so the helper then required a started thread to be created after the snapshot. Since TASK-63 such a thread is a candidate again (codex-cli 0.166.0 leaves a resumed thread's times alone, so being loaded again is what marks it); it is tried, the footer does not show it, and it gets its name back (`test_an_older_thread_loaded_again_is_tried_and_gets_its_name_back`).

### Send to Codex, and the dead session (AC #2)

```text
$ Z send --to codex --stdin --session zpc-claude <<'MSG'
Box test C1 of the zmx-peer-chat plugin. Please answer me through the zmx-peer-chat skill with exactly this text: PONG-C1, no reply needed.
MSG
queued
exit 0
```

The idle Codex TUI showed `› Chat from Claude: Box test C1 …` as a new turn and answered through the skill (next section). After `zmx kill zpc-codex`, with the thread still loaded in the daemon:

```text
thread …e27e name=zpc-23e41a92 status=idle turns=5
$ zmx kill zpc-codex
killed session zpc-codex
$ Z send --to codex --stdin --session zpc-claude <<'MSG' ...
zmx-peer-chat: no codex session is paired with zpc-claude; nothing was sent
exit 1
thread …e27e name=zpc-23e41a92 status=idle turns=5
```

The `thread …` lines come from `thread/read` with `includeTurns` before the kill and five seconds after the refused send: no turn was added.

### Codex replies to Claude

With the rules and the `PATH` link in place, the Codex TUI ran, without any approval:

```text
• Ran zmx-peer-chat prepare-message zpc-codex-c1-7b29.txt
  └ /tmp/zmx-peer-chat-<uid>/outbox/zpc-codex-c1-7b29.txt
• Edited /tmp/zmx-peer-chat-<uid>/outbox/zpc-codex-c1-7b29.txt (+1 -0)
    1 +PONG-C1, no reply needed.
• Ran zmx-peer-chat send --to claude --message-file zpc-codex-c1-7b29.txt
  └ delivered
```

before which its `zmx-peer-chat status` had found its own session through `CODEX_THREAD_ID` (`peer: zpc-claude (claude)`, `waiting: yes`). Claude woke with the message as hook feedback and ended the exchange (`No action needed — Codex's message requires no reply.`); a new wait was running right after. Before the fixes this run failed three ways: `zmx-peer-chat: command not found` (the daemon's `PATH`), `zmx ls failed: error: ReadOnlyFileSystem` (`status` had no rule and ran in the sandbox), and `zmx session <the daemon's ZMX_SESSION> is not running`.

### `/new` and `/resume` (AC #3)

```text
thread …e27e name=zpc-23e41a92 status=idle turns=4
$ (in the Codex pane) /new
  GPT-6.1-Sol medium · ~/zpc-scratch/pair
$ Z send --to codex --stdin --session zpc-claude <<'MSG' ...
zmx-peer-chat: the Codex TUI in zpc-codex does not show thread zpc-23e41a92 (moved by /new or /resume, or a dialog covers the footer); nothing was queued
exit 1
thread …e27e name=zpc-23e41a92 status=idle turns=4
```

Then `/resume` in the pane listed one entry, `zpc-23e41a92`; resuming it brought the name back to the footer, and the next send queued on the shown thread:

```text
  GPT-6.1-Sol medium · ~/zpc-scratch/pair · zpc-23e41a92
$ Z send --to codex --stdin --session zpc-claude <<'MSG' ...
queued
exit 0
thread …e27e name=zpc-23e41a92 status=idle turns=5
```

`/new` and `/resume` were typed into the throwaway Codex pane with `zmx send` to drive the test; no message went that way. Resuming another directory's thread was not tried: the picker's "All" view also lists the user's own threads.

### Send to Claude: delivered and queued (AC #4)

From a throwaway shell session labelled as the Codex side (`zpc-fakecodex`, `zmx set zpc-fakecodex zpc.pair=<pair-id> zpc.role=codex zpc.inc=feedface zpc.proto=1`):

```text
$ echo "Local-mode test L2 …" | Z send --to claude --stdin --session zpc-fakecodex
delivered
```

With the wait killed first (`kill <hook-wait pid>`):

```text
waiting: no
$ echo "Box test Q2, sent right after the wait was killed. …" | Z send --to claude --stdin --session zpc-fakecodex
queued
exit 0
<one .msg file in the inbox>
```

A test prompt typed into the throwaway Claude pane then ran the hooks, whose new wait took the queued message at once: Claude answered the prompt (`OK`), then the mail (`PONG-Q2`), and the next send printed `delivered` and woke it (`PONG-D1`). Before the heartbeat carried the wait's own pid, the same kill left `waiting: yes` for up to ten seconds and a send in that window printed `delivered` for mail no wait would take.

### Local manual mode (AC #5)

The throwaway Claude ran under Happy in local mode with `⏸ manual mode on` in its status line. Nobody asked for a wait and no approval prompt appeared; the wait ran as a hook, not as a Bash command:

```text
$ Z waiting --session zpc-claude
waiting: yes
pid … /bin/sh -c "${CLAUDE_PLUGIN_ROOT}/bin/zmx-peer-chat" hook-wait
  ^ … /usr/lib/node_modules/@anthropic-ai/claude-code/bin/claude.exe --resume <session-id> …
```

### Happy mode switches (AC #6)

The user switched the throwaway session to remote mode from the Happy app. The wait was running again under the new process, the SDK claude, with nobody asking:

```text
$ Z waiting --session zpc-claude
waiting: yes
pid …
  ^ … /bin/sh -c "${CLAUDE_PLUGIN_ROOT}/bin/zmx-peer-chat" hook-wait
  ^ … /usr/lib/node_modules/happy-coder/node_modules/@anthropic-ai/claude-agent-sdk-linux-x64/claude --output-format stream-json --verbose --input…
  ^ … node … happy-coder/dist/index.mjs claude …
```

A message sent then (`R1`) woke it about a second and a half later; the transcript recorded `version= 2.1.141 entrypoint= remote_mobile` and the reminder `Stop hook blocking error from command "SessionStart:resume": zmx-peer-chat: peer mail from Codex. …`, and Claude ran the reply command from the note. The switch back to local was Ctrl-T typed into the throwaway pane (`Press space (or Ctrl-T) to switch to local mode`). Fifteen seconds later:

```text
waiting: yes
pid … started … claude=… /usr/lib/node_modules/@anthropic-ai/claude-code/bin/claude.exe --resume <session-id> …
```

and a message sent then (`L2`) woke the local process (`PONG-L2`), after which a wait was running again (`UserPromptSubmit` starts one as the wake arrives, `Stop` at the end of the turn).

### Cleanup (AC #11)

```text
$ zmx kill zpc-claude
killed session zpc-claude
$ zmx kill zpc-fakecodex
killed session zpc-fakecodex
$ zmx kill zpc-codex
killed session zpc-codex
$ zmx kill zpc-codex2
killed session zpc-codex2
$ zmx kill zpc-codex3
killed session zpc-codex3
$ cd ~/zpc-scratch/pair && claude plugin uninstall zmx-peer-chat@zpc-scratch --scope project
✔ Successfully uninstalled plugin: zmx-peer-chat (scope: project)
$ claude plugin marketplace remove zpc-scratch
✔ Successfully removed marketplace: zpc-scratch
$ codex plugin remove zmx-peer-chat@dddpaul-claude-skills
Removed plugin `zmx-peer-chat` from marketplace `dddpaul-claude-skills`.
$ codex plugin marketplace remove dddpaul-claude-skills
Removed marketplace `dddpaul-claude-skills`.
$ rm ~/.codex/rules/zmx-peer-chat.rules && rmdir ~/.codex/rules
$ rm ~/.local/bin/zmx-peer-chat && rmdir ~/.local/bin
$ rm -r ~/.claude/plugins/cache/zpc-scratch   # the uninstall left it, marked .orphaned_at
$ rmdir ~/.codex/plugins/cache/dddpaul-claude-skills   # empty after codex plugin remove
$ rm -r ~/zpc-scratch /tmp/zmx-peer-chat-<uid>   # scratch copies and the mailbox
```

The listings after it:

```text
$ zmx ls | grep -c zpc-
0
$ claude plugin marketplace list | grep -c zpc-scratch
0
$ claude plugin list | grep -c "zmx-peer-chat@zpc-scratch"
0
$ ls ~/.claude/plugins/cache | grep -c zpc-scratch
0
$ codex plugin list | grep -c -e dddpaul-claude-skills -e zmx-peer-chat
0
$ ls ~/.codex/plugins/cache | grep -c dddpaul-claude-skills
0
$ diff <copy taken before the install> ~/.codex/config.toml
no difference
$ ls -d ~/.codex/rules ~/.local/bin
ls: cannot access '<home>/.codex/rules': No such file or directory
ls: cannot access '<home>/.local/bin': No such file or directory
$ bash -lc "command -v zmx-peer-chat"
exit 1
```

`zmx ls` listed only the user's own session. The transcripts of the throwaway Claude and Codex sessions were left in place.

## Retest with codex-cli 0.166.0

TASK-61 retested the daemon client on 2026-11-03, after the box moved to codex-cli 0.166.0 (the TUI's CLI, and the daemon's release `0.166.0-x86_64-unknown-linux-musl`). The working tree, with `TESTED_CODEX_CLI = "0.166.0"`, was copied to `~/zpc-retest/copy` on the box with `tar` over ssh; `Z` below is its `bin/zmx-peer-chat`, so the register and send code is this repo's, not the box's installed plugin (0.1.0). `probe.py` is a throwaway script that calls `thread/loaded/list` and `thread/read` through the plugin's own `Daemon` client and prints only threads under `~/zpc-retest`, so no other thread's data was read out. `<thread-r>` is the test thread's UUID. Every command ran from the Mac as `ssh <box> 'bash -l'` with a script on stdin.

With the user's OK, these throwaway sessions were used: `zpc-rt-codex`, a Codex TUI started with `codex` in `~/zpc-retest/fresh`, a directory without Codex history; `zpc-rt-claude`, a plain shell (`zmx run zpc-rt-claude -d true`) labelled as the Claude side so that `send --to codex` had a sender; 50 minutes later `zpc-rt-codex2`, a Codex TUI that resumed `zpc-rt-codex`'s thread (see "Resume"); for TASK-63, `zpc-rt-codex3` and `zpc-rt-codex4`, which resumed it again (see "Resume after TASK-63"); and, for TASK-65, `zpc-rt-codex6` and `zpc-rt-codex7`, which resumed it with `--last`, and `zpc-rt-codex5`, a fresh start (see "The exact pick (TASK-64)"). No Claude was started. Nothing was typed into any pane.

### Version and daemon

```text
$ codex --version
codex-cli 0.166.0
$ Z daemon check
codex-cli 0.166.0 (tested with codex-cli 0.166.0); daemon ok, 1 loaded thread(s); protocol 1
exit 0
$ python3 -u probe.py
thread/loaded/list: 1 id(s), nextCursor=None
threads outside the scratch directory: 1
```

`thread/loaded/list` still answers `data` and `nextCursor`; the one loaded thread was the user's own.

### Register, `thread/name/set` and the footer

The session was started the way the launcher starts one, without the launcher, so that the scratch copy's register was the only one: the launcher's own proxy variables, then `zmx attach` under `script`.

```text
$ Z register --role codex --session zpc-rt-codex --dir ~/zpc-retest/fresh
register: labelling zpc-rt-codex in the background (log: register.log)
exit 0
$ (cd ~/zpc-retest/fresh && timeout 15 script -qfc "zmx attach zpc-rt-codex codex" /dev/null &)
label after 9.13 s
$ zmx get zpc-rt-codex
zpc.inc=0de3b0a1 zpc.pair=<pair-id> zpc.proto=1 zpc.role=codex zpc.thread=<thread-r>
$ tail -1 register.log
2026-11-03T17:48:33 zpc-rt-codex: labelled zpc.inc=0de3b0a1 zpc.pair=<pair-id> zpc.proto=1 zpc.role=codex zpc.thread=<thread-r>
$ python3 -u probe.py
thread/loaded/list: 2 id(s), nextCursor=None
thread/read: {"id": "<thread-r>", "name": "zpc-0de3b0a1", "cwd": "<home>/zpc-retest/fresh", "status": {"type": "idle"}, "createdAt": 1793717313, "updatedAt": 1793717313}
threads outside the scratch directory: 1
```

The end of `zmx history zpc-rt-codex`:

```text
› Ask Codex to do anything
  GPT-6.1-Sol medium · ~/zpc-retest/fresh · zpc-0de3b0a1
  ← for agents · ? for shortcuts                                                               ⚠ 1 warning · f2 to view
```

`thread/read` has the same fields as with 0.163.0, and the bind's `thread/name/set` showed in the footer. The footer is no longer the last line: 0.166.0 prints a hint line under it. The footer rule looks at the last six non-empty lines, so it still holds. The thread showed up about 9 seconds after the register call, well inside `BIND_SECONDS` (60) but close to the old 10-second window. `createdAt` read 17:48:33, the time of the bind's first `thread/read`, and kept that value after the turns below, while `updatedAt` moved to the last turn (`1793717384`).

### `codex queue` to an idle and a busy TUI

```text
$ zmx set zpc-rt-claude zpc.pair=<pair-id> zpc.role=claude zpc.inc=feedface zpc.proto=1
$ Z status --session zpc-rt-claude
session: zpc-rt-claude
  zpc.inc=feedface
  zpc.pair=<pair-id>
  zpc.proto=1
  zpc.role=claude
peer: zpc-rt-codex (codex)
waiting: no
exit 0
$ Z send --to codex --stdin --session zpc-rt-claude <<'MSG'
zmx-peer-chat retest R1 (idle TUI). Reply with the single word PONG-IDLE and nothing else. Run no command and send no reply through any skill.
MSG
queued
exit 0
```

The idle TUI showed the message as a new turn and answered `• PONG-IDLE` (`Worked for 4s`). Then R2a, and six seconds later, while it ran, R2b:

```text
$ Z send --to codex --stdin --session zpc-rt-claude <<'MSG'
zmx-peer-chat retest R2a: run the shell command sleep 20, then reply with the single word DONE-A. Send no reply through any skill.
MSG
queued
exit 0
$ zmx history zpc-rt-codex | grep -v '^\s*$' | tail -4   # six seconds later
• Working (5s • esc to interrupt) · 1 background terminal running · /ps to view · /stop to close
› Ask Codex to do anything
  GPT-6.1-Sol medium · ~/zpc-retest/fresh · zpc-0de3b0a1
  ← for agents · ? for shortcuts                                                               ⚠ 1 warning · f2 to view
$ Z send --to codex --stdin --session zpc-rt-claude <<'MSG'
zmx-peer-chat retest R2b (sent while busy). Reply with the single word PONG-BUSY and nothing else. Run no command.
MSG
queued
exit 0
```

The footer keeps the thread name during a turn, so the router's check passes while Codex is busy. The running turn was not interrupted, and R2b ran as the next turn:

```text
• Ran sleep 20
  └ (no output)
• DONE-A
  Worked for 25s • 5:49 PM
› Chat from Claude: zmx-peer-chat retest R2b (sent while busy). Reply with the single word PONG-BUSY and nothing else.
  Run no command.
• PONG-BUSY
```

### The plugin listing the provisioning reads

```text
$ codex plugin list   # the dddpaul-claude-skills block
Marketplace `dddpaul-claude-skills`
<home>/.codex/.tmp/marketplaces/dddpaul-claude-skills/.agents/plugins/marketplace.json

PLUGIN                               STATUS              VERSION  SOURCE
zmx-peer-chat@dddpaul-claude-skills  installed, enabled  0.1.0    <home>/.codex/.tmp/marketplaces/dddpaul-claude-skills/plugins/zmx-peer-chat
agent-chat@dddpaul-claude-skills     installed, enabled  0.2.0    <home>/.codex/.tmp/marketplaces/dddpaul-claude-skills/plugins/agent-chat
```

The columns are the ones of 0.163.0's listing. The skill listing through the daemon client works too:

```text
$ Z daemon skills --cwd ~/zpc-retest/fresh > skills.txt
exit 0
$ wc -l < skills.txt
33
$ grep -e zmx-peer-chat -e agent-chat skills.txt
agent-chat:agent-chat
zmx-peer-chat:zmx-peer-chat
```

### Resume

The launcher runs `codex resume --last` in a directory with an interactive rollout. 50 minutes after the first session was killed, the scratch copy was put back, `~/zpc-retest/fresh` recreated, and `zpc-rt-codex2` resumed the test thread there. It named the thread's id rather than `--last`, so that no other thread could be picked; `--last` in that directory picks the same rollout. No turn ran.

```text
18:41:48 $ zmx ls | cut -f1
  name=<the user's claude session>
  name=<the user's codex session>
$ python3 -u probe.py
thread/loaded/list: 1 id(s), nextCursor=None
threads outside the scratch directory: 1
$ Z register --role codex --session zpc-rt-codex2 --dir ~/zpc-retest/fresh
register: labelling zpc-rt-codex2 in the background (log: register.log)
exit 0
$ (cd ~/zpc-retest/fresh && timeout 15 script -qfc "zmx attach zpc-rt-codex2 codex resume <thread-r>" /dev/null &)   # at epoch 1793720508
$ zmx ls | grep zpc-rt-codex2 | cut -f1,6
  name=zpc-rt-codex2	cmd=codex resume <thread-r>
$ python3 -u probe.py
thread/loaded/list: 2 id(s), nextCursor=None
thread/read: {"id": "<thread-r>", "name": "zpc-0de3b0a1", "cwd": "<home>/zpc-retest/fresh", "status": {"type": "idle"}, "createdAt": 1793717313, "updatedAt": 1793717384}
threads outside the scratch directory: 1
$ zmx history zpc-rt-codex2 | grep -v '^\s*$' | tail -3
› Ask Codex to do anything
  GPT-6.1-Sol medium · ~/zpc-retest/fresh · zpc-0de3b0a1
  ← for agents · ? for shortcuts                                                               ⚠ 1 warning · f2 to view
$ tail -1 register.log   # 18:43:06
2026-11-03T18:42:48 zpc-rt-codex2: no Codex thread opened in <home>/zpc-retest/fresh in time; no label set
$ zmx get zpc-rt-codex2
(no labels)
```

This is a change from 0.163.0, and the register helper does not handle it. The daemon had unloaded the idle thread of the killed TUI by then, so it was not in the snapshot. The resume loaded it again and the TUI showed it, but its `updatedAt` stayed at its last turn (17:49:44) instead of moving to the resume time, and its `createdAt` is older than the snapshot. So the thread was neither started nor resumed by the pick's rule, no candidate was named, and the bind ended as code 5 after `BIND_SECONDS`. The footer still showed the name from the first session, `zpc-0de3b0a1`. A launcher resume of a thread the daemon no longer has loaded (after a reboot, or once the daemon has unloaded it) therefore starts unpaired with 0.166.0; sends to it refuse, nothing is queued to a wrong thread. TASK-63 changed the pick; the next subsection shows both resumes binding.

### Resume after TASK-63

The scratch copy was replaced with zmx-peer-chat 0.1.5 (TASK-63: newly loaded threads are candidates whatever their times; after `FALLBACK_SECONDS`, 20, the idle threads of the snapshot too) and `~/zpc-retest/fresh` recreated. At 19:17 the daemon had unloaded the test thread again. `zpc-rt-codex3` resumed it; then, a second after `zpc-rt-codex3` was killed and with the thread still loaded, `zpc-rt-codex4` resumed it again. No turn ran.

```text
19:17:12 $ zmx ls | cut -f1
  name=<the user's claude session>
  name=<the user's codex session>
$ python3 -u probe.py
thread/loaded/list: 1 id(s), nextCursor=None
threads outside the scratch directory: 1
$ Z register --role codex --session zpc-rt-codex3 --dir ~/zpc-retest/fresh
register: labelling zpc-rt-codex3 in the background (log: register.log)
exit 0
$ (cd ~/zpc-retest/fresh && timeout 15 script -qfc "zmx attach zpc-rt-codex3 codex resume <thread-r>" /dev/null &)   # at epoch 1793722632
label after 7.63 s
$ zmx get zpc-rt-codex3
zpc.inc=d6e1ee27 zpc.pair=<pair-id> zpc.proto=1 zpc.role=codex zpc.thread=<thread-r>
$ tail -1 register.log
2026-11-03T19:17:20 zpc-rt-codex3: labelled zpc.inc=d6e1ee27 zpc.pair=<pair-id> zpc.proto=1 zpc.role=codex zpc.thread=<thread-r>
$ python3 -u probe.py
thread/loaded/list: 2 id(s), nextCursor=None
thread/read: {"id": "<thread-r>", "name": "zpc-d6e1ee27", "cwd": "<home>/zpc-retest/fresh", "status": {"type": "idle"}, "createdAt": 1793717313, "updatedAt": 1793717384}
threads outside the scratch directory: 1
$ zmx history zpc-rt-codex3 | grep -v '^\s*$' | tail -2
› Ask Codex to do anything
  GPT-6.1-Sol medium · ~/zpc-retest/fresh · zpc-d6e1ee27
$ zmx kill zpc-rt-codex3
killed session zpc-rt-codex3
$ python3 -u probe.py   # a second later: the thread is still loaded
thread/loaded/list: 2 id(s), nextCursor=None
thread/read: {"id": "<thread-r>", "name": "zpc-d6e1ee27", "cwd": "<home>/zpc-retest/fresh", "status": {"type": "idle"}, "createdAt": 1793717313, "updatedAt": 1793717384}
threads outside the scratch directory: 1
$ Z register --role codex --session zpc-rt-codex4 --dir ~/zpc-retest/fresh
register: labelling zpc-rt-codex4 in the background (log: register.log)
exit 0
$ (cd ~/zpc-retest/fresh && timeout 15 script -qfc "zmx attach zpc-rt-codex4 codex resume <thread-r>" /dev/null &)   # at epoch 1793722652
$ python3 -u probe.py   # six seconds after the resume
thread/loaded/list: 2 id(s), nextCursor=None
thread/read: {"id": "<thread-r>", "name": "zpc-d6e1ee27", "cwd": "<home>/zpc-retest/fresh", "status": {"type": "idle"}, "createdAt": 1793717313, "updatedAt": 1793717384}
threads outside the scratch directory: 1
label after 20.7 s
$ zmx get zpc-rt-codex4
zpc.inc=77909437 zpc.pair=<pair-id> zpc.proto=1 zpc.role=codex zpc.thread=<thread-r>
$ tail -1 register.log
2026-11-03T19:17:53 zpc-rt-codex4: labelled zpc.inc=77909437 zpc.pair=<pair-id> zpc.proto=1 zpc.role=codex zpc.thread=<thread-r>
$ zmx history zpc-rt-codex4 | grep -v '^\s*$' | tail -2
› Ask Codex to do anything
  GPT-6.1-Sol medium · ~/zpc-retest/fresh · zpc-77909437
```

Both resumes bound the resumed thread. The unloaded one was a newly loaded candidate and bound after 7.6 seconds. For the still-loaded one, 0.166.0 moved neither time either (`updatedAt` stayed at the last turn, 17:49:44, six seconds after the resume), so nothing was started, newly loaded or resumed; it bound as a fallback once `FALLBACK_SECONDS` had passed, 20.7 seconds after the register call. In both cases the footer showed the new name.

### The exact pick (TASK-64)

The retests above ran with the pick from the times. Since TASK-64 the bind picks the thread from the session's command first (see "Register helper"): a fresh start binds the thread of its `thread/started` notification, so a leftover that reads as now is never named, and a resume of a still-loaded thread binds without waiting `FALLBACK_SECONDS`. TASK-65 retested it on the box at 21:19, with the scratch copy replaced by zmx-peer-chat 0.1.6 (0.1.7 changes only the README's bind times). The sessions were started as the launcher starts them: `codex resume --last` in `~/zpc-retest/fresh`, whose one interactive rollout is the test thread `<thread-r>` (unloaded again by then), once with the thread unloaded and once a second after that session was killed, with it still loaded; then `codex` in a new `~/zpc-retest/fresh2`. `<thread-f>` is the fresh start's thread and `<pair-id-2>` that directory's pair id. `run` below is a small shell function that runs the register call, starts the session under `script` and polls `zmx get` every half second, as in the earlier subsections. No turn ran.

```text
21:18:50 $ python3 -u probe.py   # the test thread is not loaded
thread/loaded/list: 1 id(s), nextCursor=None
threads outside the scratch directory: 1
21:19:03 $ zmx ls | cut -f1
  name=<the user's claude session>
  name=<the user's codex session>
$ run zpc-rt-codex6 ~/zpc-retest/fresh codex resume --last
register: labelling zpc-rt-codex6 in the background (log: register.log)
exit 0
label after 1.62 s
$ zmx ls | grep zpc-rt-codex6 | cut -f1,6
  name=zpc-rt-codex6	cmd=codex resume --last
$ zmx get zpc-rt-codex6
zpc.inc=b0f7e868 zpc.pair=<pair-id> zpc.proto=1 zpc.role=codex zpc.thread=<thread-r>
$ tail -1 register.log
2026-11-03T21:19:04 zpc-rt-codex6: labelled zpc.inc=b0f7e868 zpc.pair=<pair-id> zpc.proto=1 zpc.role=codex zpc.thread=<thread-r>
$ python3 -u probe.py
thread/loaded/list: 2 id(s), nextCursor=None
thread/read: {"id": "<thread-r>", "name": "zpc-b0f7e868", "cwd": "<home>/zpc-retest/fresh", "status": {"type": "idle"}, "createdAt": 1793717313, "updatedAt": 1793717384}
threads outside the scratch directory: 1
$ zmx history zpc-rt-codex6 | grep -v '^\s*$' | tail -2 | head -1
  GPT-6.1-Sol medium · ~/zpc-retest/fresh · zpc-b0f7e868
$ zmx kill zpc-rt-codex6
killed session zpc-rt-codex6
$ run zpc-rt-codex7 ~/zpc-retest/fresh codex resume --last   # a second after the kill; not probed in between, the thread was loaded seconds before
register: labelling zpc-rt-codex7 in the background (log: register.log)
exit 0
label after 1.61 s
$ zmx ls | grep zpc-rt-codex7 | cut -f1,6
  name=zpc-rt-codex7	cmd=codex resume --last
$ zmx get zpc-rt-codex7
zpc.inc=afc5401f zpc.pair=<pair-id> zpc.proto=1 zpc.role=codex zpc.thread=<thread-r>
$ tail -1 register.log
2026-11-03T21:19:07 zpc-rt-codex7: labelled zpc.inc=afc5401f zpc.pair=<pair-id> zpc.proto=1 zpc.role=codex zpc.thread=<thread-r>
$ python3 -u probe.py
thread/loaded/list: 2 id(s), nextCursor=None
thread/read: {"id": "<thread-r>", "name": "zpc-afc5401f", "cwd": "<home>/zpc-retest/fresh", "status": {"type": "idle"}, "createdAt": 1793717313, "updatedAt": 1793717384}
threads outside the scratch directory: 1
$ zmx history zpc-rt-codex7 | grep -v '^\s*$' | tail -2 | head -1
  GPT-6.1-Sol medium · ~/zpc-retest/fresh · zpc-afc5401f
$ run zpc-rt-codex5 ~/zpc-retest/fresh2 codex
register: labelling zpc-rt-codex5 in the background (log: register.log)
exit 0
label after 1.61 s
$ zmx ls | grep zpc-rt-codex5 | cut -f1,6
  name=zpc-rt-codex5	cmd=codex
$ zmx get zpc-rt-codex5
zpc.inc=7bf2e88e zpc.pair=<pair-id-2> zpc.proto=1 zpc.role=codex zpc.thread=<thread-f>
$ tail -1 register.log
2026-11-03T21:19:22 zpc-rt-codex5: labelled zpc.inc=7bf2e88e zpc.pair=<pair-id-2> zpc.proto=1 zpc.role=codex zpc.thread=<thread-f>
$ python3 -u probe.py
thread/loaded/list: 3 id(s), nextCursor=None
thread/read: {"id": "<thread-r>", "name": "zpc-afc5401f", "cwd": "<home>/zpc-retest/fresh", "status": {"type": "idle"}, "createdAt": 1793717313, "updatedAt": 1793717384}
thread/read: {"id": "<thread-f>", "name": "zpc-7bf2e88e", "cwd": "<home>/zpc-retest/fresh2", "status": {"type": "idle"}, "createdAt": 1793729962, "updatedAt": 1793729962}
threads outside the scratch directory: 1
$ zmx history zpc-rt-codex5 | grep -v '^\s*$' | tail -3
› Ask Codex to do anything
  GPT-6.1-Sol medium · ~/zpc-retest/fresh2 · zpc-7bf2e88e
  ← for agents · ? for shortcuts                                                               ⚠ 1 warning · f2 to view
```

Each session was labelled with the thread its TUI shows 1.61 to 1.62 seconds after the register call. Only the still-loaded resume owes the gain to the exact pick: through the fallback it took 20.7 seconds. The pick from the times also takes a started or newly loaded thread as soon as it is loaded, so the earlier 9.1 seconds (fresh start) and 7.6 seconds (unloaded resume, run as `codex resume <id>`) come from run conditions this record cannot single out, not from the pick. The resumed thread's times stayed where its last turn left them both times, so for the still-loaded resume the `--last` lookup, not the times, found it.

### Sessions before and after

```text
17:48:24 $ zmx ls | cut -f1      # before
  name=<the user's claude session>
  name=<the user's codex session>
$ zmx kill zpc-rt-codex
killed session zpc-rt-codex
$ zmx kill zpc-rt-claude
killed session zpc-rt-claude
$ rm -r ~/zpc-retest /tmp/zmx-peer-chat-<uid>/<pair-id> /tmp/zmx-peer-chat-<uid>/register-<hash>.lock
17:50:28 $ zmx ls | cut -f1      # after
  name=<the user's claude session>
  name=<the user's codex session>
$ zmx ls | grep -c zpc-rt-
0
$ zmx kill zpc-rt-codex2   # after the resume
killed session zpc-rt-codex2
$ rm -r ~/zpc-retest; rm -f /tmp/zmx-peer-chat-<uid>/register-<hash>.lock
18:43:18 $ zmx ls | cut -f1
  name=<the user's claude session>
  name=<the user's codex session>
$ zmx ls | grep -c zpc-rt-
0
$ zmx kill zpc-rt-codex4   # after the resumes of "Resume after TASK-63"
killed session zpc-rt-codex4
$ rm -r ~/zpc-retest; rm -f /tmp/zmx-peer-chat-<uid>/register-<hash>.lock
19:18:03 $ zmx ls | cut -f1
  name=<the user's claude session>
  name=<the user's codex session>
$ zmx ls | grep -c zpc-rt-
0
$ zmx kill zpc-rt-codex7   # after "The exact pick (TASK-64)"
killed session zpc-rt-codex7
$ zmx kill zpc-rt-codex5
killed session zpc-rt-codex5
$ rm -r ~/zpc-retest; rm -f /tmp/zmx-peer-chat-<uid>/register-<hash>.lock /tmp/zmx-peer-chat-<uid>/register-<hash-2>.lock
$ for p in <pair-id> <pair-id-2>; do [ -d /tmp/zmx-peer-chat-<uid>/$p ] && rm -r /tmp/zmx-peer-chat-<uid>/$p; done   # neither existed
21:19:35 $ zmx ls | cut -f1
  name=<the user's claude session>
  name=<the user's codex session>
$ zmx ls | grep -c zpc-rt-
0
```

The user's sessions were not touched, nor were the mail root's entries for other directories. The test threads' transcripts and the `register.log` lines were left in place. The daemon unloaded the idle thread of a killed TUI within 50 minutes, again within 35, and again within about two hours (see "Resume", "Resume after TASK-63" and "The exact pick (TASK-64)").

## Retest with codex-cli 0.172.0

TASK-79 retested the daemon client on 2026-11-24, before the box's codex-cli moves from 0.166.0 to 0.172.0. The box's app-server daemon had updated itself already: `~/.codex/packages/app-server-daemon/releases/` held 0.171.0 and 0.172.0, and the running daemon was the 0.172.0 one, while the CLI on PATH was still 0.166.0. The box's global codex install belongs to the provisioning repo, so codex-cli 0.172.0 went into a scratch npm prefix, `~/zpc-retest/codex`, put first on PATH for the probes only; the login shell's `codex` function, which adds the box's proxy, ends in `exec codex "$@"`, so it ran the scratch CLI too, and a zmx session started from that shell keeps its PATH. The working tree, with `TESTED_CODEX_CLI = "0.172.0"`, was copied to `~/zpc-retest/copy` with `tar` over ssh; `Z` below is its `bin/zmx-peer-chat`, not the box's installed plugin (0.1.9). `probe.py` is the same throwaway as in the 0.166.0 retest: `thread/loaded/list` and `thread/read` through the plugin's own `Daemon` client, printing only threads under `~/zpc-retest`. `<thread-r>` is the test thread's UUID and `<pair-id>` the pair id of `~/zpc-retest/fresh`. Every command ran from the Mac as `ssh <box> 'bash -l'` with a script on stdin; the TUIs were started with the proxy variables the `codex` function sets, as the launcher starts them.

With the user's OK, these throwaway sessions were used: `zpc-retest-claude`, a plain shell (`zmx run zpc-retest-claude -d …`) labelled as the Claude side so that `send --to codex` had a sender; `zpc-retest-codex`, a Codex TUI started with `codex` in `~/zpc-retest/fresh`, a directory without Codex history; `zpc-retest-codex2` and `zpc-retest-codex3`, which resumed its thread with `codex resume --last` and `codex resume <thread-r>` while the daemon still had it loaded (see "Resume of a loaded thread"); and `zpc-retest-codex4`, which resumed it with `--last` once the daemon had unloaded it, after the `--last` query was brought up to 0.172.0 (see "The `--last` query of 0.172.0"). No Claude was started. Nothing was typed into any of the user's panes; the Codex TUIs got only the `codex queue` turns below.

### Version and daemon

```text
$ ls ~/.codex/packages/app-server-daemon/releases/
0.171.0-x86_64-unknown-linux-musl
0.172.0-x86_64-unknown-linux-musl
$ ps -eo args | grep app-server
<home>/.codex/packages/app-server-daemon/releases/0.172.0-x86_64-unknown-linux-musl/bin/codex app-server daemon pid-update-loop
<home>/.codex/packages/app-server-daemon/releases/0.172.0-x86_64-unknown-linux-musl/bin/codex app-server --listen unix:// --analytics-default-enabled --managed-daemon
$ codex --version   # the installed CLI
codex-cli 0.166.0
$ Z daemon check
codex-cli 0.166.0 (tested with codex-cli 0.172.0); daemon ok, 4 loaded thread(s); protocol 1
exit 1
$ npm view @openai/codex@0.172.0 version
0.172.0
$ npm install --prefix ~/zpc-retest/codex @openai/codex@0.172.0 --no-audit --no-fund
added 2 packages in 20s
$ export PATH=~/zpc-retest/codex/node_modules/.bin:$PATH
$ codex --version
codex-cli 0.172.0
$ Z daemon check
codex-cli 0.172.0 (tested with codex-cli 0.172.0); daemon ok, 4 loaded thread(s); protocol 1
exit 0
$ python3 -u probe.py
thread/loaded/list: 4 id(s), nextCursor=None
threads outside the scratch directory: 4
```

`thread/loaded/list` still answers `data` and `nextCursor`. The installed 0.166.0 CLI fails the check against the new pin, as it should; the provisioning repo's daemon check passes once its codex pin is 0.172.0 too.

### Register, `thread/name/set` and the footer

`run` is the small shell function of "The exact pick (TASK-64)": it runs the register call, starts the session under `script` (`zmx attach <name> <command>`) and polls `zmx get` every half second.

```text
20:30:01 $ run zpc-retest-codex ~/zpc-retest/fresh codex
register: labelling zpc-retest-codex in the background (log: register.log)
exit 0
label after 1.62 s
$ zmx ls | grep zpc-retest-codex | cut -f1,6
  name=zpc-retest-codex	cmd=codex
$ zmx get zpc-retest-codex
zpc.inc=dabf90b4 zpc.pair=<pair-id> zpc.proto=1 zpc.role=codex zpc.thread=<thread-r>
$ tail -1 register.log
2026-11-24T20:30:02 zpc-retest-codex: labelled zpc.inc=dabf90b4 zpc.pair=<pair-id> zpc.proto=1 zpc.role=codex zpc.thread=<thread-r>
$ python3 -u probe.py
thread/loaded/list: 5 id(s), nextCursor=None
thread/read: {"id": "<thread-r>", "name": "zpc-dabf90b4", "cwd": "<home>/zpc-retest/fresh", "status": {"type": "idle"}, "createdAt": 1795541402, "updatedAt": 1795541402}
threads outside the scratch directory: 4
$ ps -eo args | grep zpc-retest/codex/node_modules
<home>/zpc-retest/codex/node_modules/@openai/codex-linux-x64/vendor/x86_64-unknown-linux-musl/bin/codex
$ zmx history zpc-retest-codex | grep -v '^\s*$' | tail -3
› Ask Codex to do anything
  GPT-6.1-Sol medium · ~/zpc-retest/fresh · zpc-dabf90b4
  ← for agents · ? for shortcuts                                                               ⚠ 1 warning · f2 to view
```

The TUI ran the scratch 0.172.0 binary. The bind took the thread of its `thread/started` notification 1.62 seconds after the register call, as with 0.166.0, and the footer shows the name `thread/name/set` gave it, with the same hint line under it; the footer rule's last six non-empty lines still hold it. `thread/read` has the same fields. `createdAt` read 20:30:02, the bind's time, and stayed there after the turns below, while `updatedAt` moved to the last turn (`1795541492`).

### `codex queue` to an idle and a busy TUI

```text
$ zmx set zpc-retest-claude zpc.pair=<pair-id> zpc.role=claude zpc.inc=feedface zpc.proto=1
$ Z status --session zpc-retest-claude
session: zpc-retest-claude
  zpc.inc=feedface
  zpc.pair=<pair-id>
  zpc.proto=1
  zpc.role=claude
peer: zpc-retest-codex (codex)
waiting: no
exit 0
20:30:31 $ Z send --to codex --stdin --session zpc-retest-claude <<'MSG'
zmx-peer-chat retest R1 (idle TUI). Reply with the single word PONG-IDLE and nothing else. Run no command and send no reply through any skill.
MSG
queued
exit 0
```

The idle TUI showed the message as a new turn and answered `• PONG-IDLE` (`Worked for 2s`). Then R2a, and six seconds later, while it ran, R2b:

```text
20:30:58 $ Z send --to codex --stdin --session zpc-retest-claude <<'MSG'
zmx-peer-chat retest R2a: run the shell command sleep 20, then reply with the single word DONE-A. Send no reply through any skill.
MSG
queued
exit 0
$ zmx history zpc-retest-codex | grep -v '^\s*$' | tail -4   # six seconds later
◦ Working (5s • esc to interrupt) · 1 background terminal running · /ps to view · /stop to close
› Ask Codex to do anything
  GPT-6.1-Sol medium · ~/zpc-retest/fresh · zpc-dabf90b4
  ← for agents · ? for shortcuts                                                               ⚠ 1 warning · f2 to view
$ Z send --to codex --stdin --session zpc-retest-claude <<'MSG'
zmx-peer-chat retest R2b (sent while busy). Reply with the single word PONG-BUSY and nothing else. Run no command.
MSG
queued
exit 0
```

The footer kept the thread name during the turn, the running turn was not interrupted, and R2b ran as the next turn:

```text
• Ran sleep 20
  └ (no output)
• DONE-A
  Worked for 31s • 8:31 PM
› Chat from Claude: zmx-peer-chat retest R2b (sent while busy). Reply with the single word PONG-BUSY and nothing else.
  Run no command.
• PONG-BUSY
```

### The plugin listing the provisioning reads

The provisioning repo runs the codex binary itself, without the login shell's proxy wrapper, and parses the `Marketplace` headers and the `installed` rows of its standard output.

```text
$ timeout 200 codex plugin list > plugins.txt   # the 0.172.0 binary, no proxy
Warning: failed to list remote marketplace plugins: remote plugin catalog request to https://chatgpt.com/backend-api/ps/plugins/installed?scope=GLOBAL&limit=200 failed with status 403 Forbidden: <an HTML error page>
exit 0 in 1 s
$ cat plugins.txt
Marketplace `dddpaul-claude-skills`
<home>/.codex/.tmp/marketplaces/dddpaul-claude-skills/.agents/plugins/marketplace.json

PLUGIN                               STATUS              VERSION  SOURCE
zmx-peer-chat@dddpaul-claude-skills  installed, enabled  0.1.9    <home>/.codex/.tmp/marketplaces/dddpaul-claude-skills/plugins/zmx-peer-chat
agent-chat@dddpaul-claude-skills     installed, enabled  0.5.4    <home>/.codex/.tmp/marketplaces/dddpaul-claude-skills/plugins/agent-chat
```

The installed 0.166.0 binary, run the same way, printed the same six lines and the same warning on standard error (exit 0 in under a second), so nothing the provisioning parses changed; the columns are the ones of 0.163.0's listing. Through the login shell's `codex` function, with the proxy, the remote catalog does load: the listing took over two minutes, ran to 15041 lines and had a second `Marketplace` block after the `dddpaul-claude-skills` one, which is unchanged. The skill listing through the daemon client works too:

```text
$ Z daemon skills --cwd ~/zpc-retest/fresh > skills.txt
exit 0
$ wc -l < skills.txt
39
$ grep -e zmx-peer-chat -e agent-chat skills.txt
agent-chat:agent-chat
zmx-peer-chat:zmx-peer-chat
```

### Resume of a loaded thread

The launcher runs `codex resume --last` in a directory with an interactive rollout. `zpc-retest-codex` was killed with its thread idle, and the thread was resumed at once, while the daemon still had it loaded: with `--last` in `~/zpc-retest/fresh`, whose one interactive rollout is `<thread-r>`, then by its id. No turn ran.

```text
20:35:17 $ zmx kill zpc-retest-codex
killed session zpc-retest-codex
$ python3 -u probe.py
thread/loaded/list: 5 id(s), nextCursor=None
thread/read: {"id": "<thread-r>", "name": "zpc-dabf90b4", "cwd": "<home>/zpc-retest/fresh", "status": {"type": "idle"}, "createdAt": 1795541402, "updatedAt": 1795541492}
threads outside the scratch directory: 4
$ run zpc-retest-codex2 ~/zpc-retest/fresh codex resume --last
register: labelling zpc-retest-codex2 in the background (log: register.log)
exit 0
label after 1.61 s
$ zmx ls | grep zpc-retest-codex2 | cut -f1,6
  name=zpc-retest-codex2	cmd=codex resume --last
$ zmx get zpc-retest-codex2
zpc.inc=499aec11 zpc.pair=<pair-id> zpc.proto=1 zpc.role=codex zpc.thread=<thread-r>
$ tail -1 register.log
2026-11-24T20:35:19 zpc-retest-codex2: labelled zpc.inc=499aec11 zpc.pair=<pair-id> zpc.proto=1 zpc.role=codex zpc.thread=<thread-r>
$ python3 -u probe.py
thread/loaded/list: 5 id(s), nextCursor=None
thread/read: {"id": "<thread-r>", "name": "zpc-499aec11", "cwd": "<home>/zpc-retest/fresh", "status": {"type": "idle"}, "createdAt": 1795541402, "updatedAt": 1795541492}
threads outside the scratch directory: 4
$ zmx history zpc-retest-codex2 | grep -v '^\s*$' | tail -2 | head -1
  GPT-6.1-Sol medium · ~/zpc-retest/fresh · zpc-499aec11
$ zmx kill zpc-retest-codex2
killed session zpc-retest-codex2
$ run zpc-retest-codex3 ~/zpc-retest/fresh codex resume <thread-r>
register: labelling zpc-retest-codex3 in the background (log: register.log)
exit 0
label after 1.61 s
$ zmx ls | grep zpc-retest-codex3 | cut -f1,6
  name=zpc-retest-codex3	cmd=codex resume <thread-r>
$ zmx get zpc-retest-codex3
zpc.inc=3b84336e zpc.pair=<pair-id> zpc.proto=1 zpc.role=codex zpc.thread=<thread-r>
$ tail -1 register.log
2026-11-24T20:35:22 zpc-retest-codex3: labelled zpc.inc=3b84336e zpc.pair=<pair-id> zpc.proto=1 zpc.role=codex zpc.thread=<thread-r>
$ python3 -u probe.py
thread/loaded/list: 5 id(s), nextCursor=None
thread/read: {"id": "<thread-r>", "name": "zpc-3b84336e", "cwd": "<home>/zpc-retest/fresh", "status": {"type": "idle"}, "createdAt": 1795541402, "updatedAt": 1795541492}
threads outside the scratch directory: 4
$ zmx history zpc-retest-codex3 | grep -v '^\s*$' | tail -2 | head -1
  GPT-6.1-Sol medium · ~/zpc-retest/fresh · zpc-3b84336e
```

Both resumes bound the resumed thread through the exact pick, 1.61 seconds after the register call, and the footer showed the new name. As with 0.166.0, a resume moved neither of the thread's times: `updatedAt` stayed at the last turn.

### The `--last` query of 0.172.0

The `--last` resume above ran with the query copied from 0.166.0 and bound because the test directory has one thread; the resume by id does not use the query. The 0.172.0 source then showed that `latest_session_lookup_params` in `codex-rs/tui/src/lib.rs` changed; `resume_source_kinds` and `session_target_from_app_server_thread`, which the lookup also uses, did not. For a resume (`SessionPickerAction::Resume`) the TUI now passes every model provider, `Some(Vec::new())`, where 0.166.0 passed the history model provider, and sets `current_account_only: true`, `include_attached_threads: false` and `included_thread_ids: None`. In `ThreadListParams` (`codex-rs/app-server-protocol/src/protocol/v2/thread.rs` at `rust-v0.172.0`) an empty `modelProviders` "includes all providers", `currentAccountOnly` "defaults to false" and `includeAttachedThreads` is false and left out when false. So the copied query, which sent the history provider and no account filter, could pick a different thread than the TUI in a directory with threads of another provider or of another ChatGPT account. TASK-79 changed `latest_params` to send what the 0.172.0 TUI sends, `currentAccountOnly` true and `modelProviders` empty, and dropped the `config/read` lookup of the history provider that only the old filter needed. That working tree then replaced `~/zpc-retest/copy` on the box, with `tar` over ssh as before, so `latest.py` and `zpc-retest-codex4` below ran the new query. `latest.py` is a throwaway that prints `Daemon.latest_thread` for a directory; `loaded.py` exits 0 when a thread id is in `thread/loaded/list`, and polled every two minutes from the kill of `zpc-retest-codex3` found the test thread unloaded at 20:38:01.

```text
20:43:00 $ python3 loaded.py <thread-r>; echo "exit $?"
exit 1
$ python3 -u latest.py ~/zpc-retest/fresh
<thread-r>
$ python3 -u probe.py
thread/loaded/list: 4 id(s), nextCursor=None
threads outside the scratch directory: 4
$ run zpc-retest-codex4 ~/zpc-retest/fresh codex resume --last
register: labelling zpc-retest-codex4 in the background (log: register.log)
exit 0
label after 1.61 s
$ zmx ls | grep zpc-retest-codex4 | cut -f1,6
  name=zpc-retest-codex4	cmd=codex resume --last
$ zmx get zpc-retest-codex4
zpc.inc=4ca59610 zpc.pair=<pair-id> zpc.proto=1 zpc.role=codex zpc.thread=<thread-r>
$ tail -1 register.log
2026-11-24T20:43:02 zpc-retest-codex4: labelled zpc.inc=4ca59610 zpc.pair=<pair-id> zpc.proto=1 zpc.role=codex zpc.thread=<thread-r>
$ python3 -u probe.py
thread/loaded/list: 5 id(s), nextCursor=None
thread/read: {"id": "<thread-r>", "name": "zpc-4ca59610", "cwd": "<home>/zpc-retest/fresh", "status": {"type": "idle"}, "createdAt": 1795541402, "updatedAt": 1795541492}
threads outside the scratch directory: 4
$ zmx history zpc-retest-codex4 | grep -v '^\s*$' | tail -2 | head -1
  GPT-6.1-Sol medium · ~/zpc-retest/fresh · zpc-4ca59610
```

The daemon accepted the new query and answered the resumed thread, and the resume of the unloaded thread bound through the exact pick 1.61 seconds after the register call, with the new name in the footer. The daemon unloaded the idle thread of a killed TUI within about two minutes this time; the 0.166.0 retest looked only after 35 minutes or more.

### Sessions before and after the 0.172.0 retest

```text
20:28:45 $ zmx ls | cut -f1 | wc -l      # before: the user's sessions only
11
$ zmx ls | cut -f1 | grep -c zpc-retest
0
20:43:46 $ zmx ls | cut -f1 | grep zpc-retest
  name=zpc-retest-claude
  name=zpc-retest-codex4
$ zmx kill zpc-retest-codex4
killed session zpc-retest-codex4
$ zmx kill zpc-retest-claude
killed session zpc-retest-claude
$ rm -r ~/zpc-retest   # the scratch codex prefix, the copy and the probes
$ rm -r /tmp/zmx-peer-chat-<uid>/<pair-id>; rm -f /tmp/zmx-peer-chat-<uid>/register-<hash>.lock
20:43:46 $ zmx ls | cut -f1 | wc -l      # after
11
$ zmx ls | grep -c zpc-retest
0
$ codex --version
codex-cli 0.166.0
```

The user's sessions were the same 11 before and after, compared by name, and were not touched, nor were the mail root's entries for other directories or the global codex install. `zpc-retest-codex`, `zpc-retest-codex2` and `zpc-retest-codex3` were killed during the run (see "Resume of a loaded thread" and "The `--last` query of 0.172.0"). The test thread's transcript and the `register.log` lines were left in place.

## Retest with codex-cli 0.179.0

TASK-85 retested the daemon client on 2026-12-20, before the box's codex-cli moves from 0.172.0 to 0.179.0. The box's app-server daemon had updated itself again: `~/.codex/packages/app-server-daemon/releases/` held 0.178.0 and 0.179.0, and the running daemon processes were the 0.179.0 ones, now with a `codex-code-mode-host` process beside the two of 0.172.0, while the CLI on PATH was still 0.172.0. The setup was the one of the 0.172.0 retest: codex-cli 0.179.0 in the scratch npm prefix `~/zpc-retest/codex`, first on PATH for the probes only, so the login shell's `codex` function ran it too; the working tree, with `TESTED_CODEX_CLI = "0.179.0"`, copied to `~/zpc-retest/copy` with `tar` over ssh, `Z` below being its `bin/zmx-peer-chat`, not the box's installed plugin (0.2.0); and the same throwaways `probe.py`, `run`, `loaded.py` and `latest.py`. `<thread-r>` is the test thread's UUID and `<pair-id>` the pair id of `~/zpc-retest/fresh`. Every command ran from the Mac as `ssh <box> 'bash -l'` with a script on stdin; the TUIs were started with the proxy variables the `codex` function sets, as the launcher starts them. `<a usage-limit notice>` stands for a status line the 0.179.0 TUI shows above the composer with the account's remaining usage.

With the user's OK, these throwaway sessions were used: `zpc-retest-claude`, a plain shell labelled as the Claude side so that `send --to codex` had a sender; `zpc-retest-codex`, a Codex TUI started with `codex` in `~/zpc-retest/fresh`, a new directory without Codex history; `zpc-retest-codex2` and `zpc-retest-codex3`, which resumed its thread with `codex resume --last` and `codex resume <thread-r>` while the daemon still had it loaded; and `zpc-retest-codex4`, which resumed it with `--last` once the daemon had unloaded it. No Claude was started. Nothing was typed into any of the user's panes; the Codex TUIs got only the `codex queue` turns below.

### Version and daemon

```text
$ ls ~/.codex/packages/app-server-daemon/releases/
0.178.0-x86_64-unknown-linux-musl
0.179.0-x86_64-unknown-linux-musl
$ ps -eo args | grep -E 'app-server|code-mode-host'
<home>/.codex/packages/app-server-daemon/releases/0.179.0-x86_64-unknown-linux-musl/bin/codex-code-mode-host --listen grpc+stdio://
<home>/.codex/packages/app-server-daemon/releases/0.179.0-x86_64-unknown-linux-musl/bin/codex app-server --listen unix:// --analytics-default-enabled --managed-daemon
<home>/.codex/packages/app-server-daemon/releases/0.179.0-x86_64-unknown-linux-musl/bin/codex app-server daemon pid-update-loop
$ codex --version   # the installed CLI
codex-cli 0.172.0
$ Z daemon check
codex-cli 0.172.0 (tested with codex-cli 0.179.0); daemon ok, 9 loaded thread(s); protocol 1
exit 1
$ npm view @openai/codex@0.179.0 version
0.179.0
$ npm install --prefix ~/zpc-retest/codex @openai/codex@0.179.0 --no-audit --no-fund
added 2 packages in 18s
$ export PATH=~/zpc-retest/codex/node_modules/.bin:$PATH
$ codex --version
codex-cli 0.179.0
$ Z daemon check
codex-cli 0.179.0 (tested with codex-cli 0.179.0); daemon ok, 9 loaded thread(s); protocol 1
exit 0
$ python3 -u probe.py
thread/loaded/list: 9 id(s), nextCursor=None
threads outside the scratch directory: 9
```

`thread/loaded/list` still answers `data` and `nextCursor`. The installed 0.172.0 CLI fails the check against the new pin, as it should; the provisioning repo's daemon check passes once its codex pin is 0.179.0 too. Before the pin moved, the installed plugin's own check already passed against the 0.179.0 daemon from the 0.172.0 CLI (`daemon ok, 9 loaded thread(s); protocol 1`, exit 0).

### Register, `thread/name/set` and the footer

```text
14:55:15 $ run zpc-retest-codex ~/zpc-retest/fresh codex
register: labelling zpc-retest-codex in the background (log: register.log)
exit 0
label after 2.64 s
$ zmx ls | grep zpc-retest-codex | cut -f1,6
  name=zpc-retest-codex	cmd=codex
$ zmx get zpc-retest-codex
zpc.inc=853c06ae zpc.pair=<pair-id> zpc.proto=1 zpc.role=codex zpc.thread=<thread-r>
$ tail -1 register.log
2026-12-20T14:55:17 zpc-retest-codex: labelled zpc.inc=853c06ae zpc.pair=<pair-id> zpc.proto=1 zpc.role=codex zpc.thread=<thread-r>
$ python3 -u probe.py
thread/loaded/list: 10 id(s), nextCursor=None
thread/read: {"id": "<thread-r>", "name": "zpc-853c06ae", "cwd": "<home>/zpc-retest/fresh", "status": {"type": "idle"}, "createdAt": 1797767717, "updatedAt": 1797767717}
threads outside the scratch directory: 9
$ ps -eo args | grep zpc-retest/codex/node_modules
<home>/zpc-retest/codex/node_modules/@openai/codex-linux-x64/vendor/x86_64-unknown-linux-musl/bin/codex
$ zmx history zpc-retest-codex | grep -v '^\s*$' | tail -5
────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
› Ask Codex to do anything
────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
  GPT-6.2-Sol high · ~/zpc-retest/fresh · zpc-853c06ae
  ← for agents · ? for shortcuts                                                              ⚠ 2 warnings · f2 to view
```

The TUI ran the scratch 0.179.0 binary. The bind took the thread of its `thread/started` notification 2.64 seconds after the register call, a second later than with 0.172.0, and the footer shows the name `thread/name/set` gave it. The 0.179.0 composer is framed by two rule lines, which count as non-empty lines, so the name line sits second from the bottom and the footer rule's last six non-empty lines still hold it; every send below passed that check. `thread/read` has the same fields. `createdAt` read 14:55:17, the bind's time, and stayed there after the turns below, while `updatedAt` moved to the last turn (`1797767796`, 14:56:36).

### `codex queue` to an idle and a busy TUI

```text
$ zmx set zpc-retest-claude zpc.pair=<pair-id> zpc.role=claude zpc.inc=feedface zpc.proto=1
$ Z status --session zpc-retest-claude
session: zpc-retest-claude
  zpc.inc=feedface
  zpc.pair=<pair-id>
  zpc.proto=1
  zpc.role=claude
peer: zpc-retest-codex (codex)
waiting: no
exit 0
14:55:42 $ Z send --to codex --stdin --session zpc-retest-claude <<'MSG'
zmx-peer-chat retest R1 (idle TUI). Reply with the single word PONG-IDLE and nothing else. Run no command and send no reply through any skill.
MSG
queued
exit 0
```

The idle TUI showed the message as a new turn and answered `• PONG-IDLE` (`Worked for 1s`). Then R2a, and six seconds later, while it ran, R2b:

```text
14:56:10 $ Z send --to codex --stdin --session zpc-retest-claude <<'MSG'
zmx-peer-chat retest R2a: run the shell command sleep 20, then reply with the single word DONE-A. Send no reply through any skill.
MSG
queued
exit 0
$ zmx history zpc-retest-codex | grep -v '^\s*$' | grep -v '^─*$' | tail -4   # six seconds later
                                                                     <a usage-limit notice>
› Ask Codex to do anything
  GPT-6.2-Sol high · ~/zpc-retest/fresh · zpc-853c06ae
  ← for agents · ? for shortcuts                                                              ⚠ 2 warnings · f2 to view
$ Z send --to codex --stdin --session zpc-retest-claude <<'MSG'
zmx-peer-chat retest R2b (sent while busy). Reply with the single word PONG-BUSY and nothing else. Run no command.
MSG
queued
exit 0
```

The capture six seconds in, filtered as above, shows the usage-limit notice where the 0.172.0 one showed the `Working` line, so it shows only that the footer kept the thread name during the turn. That R2b arrived while the TUI was busy rests on the timing: R2a was sent at 14:56:10 and its turn ran 23 seconds, and R2b was sent six seconds in. The running turn was not interrupted, and R2b ran as the next turn; 0.179.0 folds the turn's command into one `▸ Worked for 23s` line:

```text
› Chat from Claude: zmx-peer-chat retest R2a: run the shell command sleep 20, then reply with the single word DONE-A.
  Send no reply through any skill.
▸ Worked for 23s • 2:56 PM
• DONE-A
› Chat from Claude: zmx-peer-chat retest R2b (sent while busy). Reply with the single word PONG-BUSY and nothing else.
  Run no command.
• PONG-BUSY
  Worked for 2s • 2:56 PM
```

### The plugin listing the provisioning reads

The provisioning repo runs the codex binary itself, without the login shell's proxy wrapper, and parses the `Marketplace` headers and the `installed` rows of its standard output.

```text
$ timeout 200 codex plugin list > plugins179.txt 2> plugins179.err   # the 0.179.0 binary, no proxy
exit 0 in 0 s; stderr lines: 54
$ head -1 plugins179.err
Warning: failed to list remote marketplace plugins: remote plugin catalog request to https://chatgpt.com/backend-api/ps/plugins/installed?scope=GLOBAL&limit=200 failed with status 403 Forbidden: <an HTML error page>
$ cat plugins179.txt
Marketplace `dddpaul-claude-skills`
<home>/.codex/.tmp/marketplaces/dddpaul-claude-skills/.agents/plugins/marketplace.json

PLUGIN                               STATUS              VERSION  SOURCE
zmx-peer-chat@dddpaul-claude-skills  installed, enabled  0.2.0    <home>/.codex/.tmp/marketplaces/dddpaul-claude-skills/plugins/zmx-peer-chat
agent-chat@dddpaul-claude-skills     installed, enabled  0.6.0    <home>/.codex/.tmp/marketplaces/dddpaul-claude-skills/plugins/agent-chat
$ timeout 200 <the installed 0.172.0 binary> plugin list > plugins172.txt 2> plugins172.err
exit 0 in 0 s; stderr lines: 54
$ cmp plugins172.txt plugins179.txt && echo identical
identical
$ Z daemon skills --cwd ~/zpc-retest/fresh > skills.txt
exit 0
$ wc -l < skills.txt
41
$ grep -e zmx-peer-chat -e agent-chat skills.txt
agent-chat:agent-chat
zmx-peer-chat:zmx-peer-chat
```

Both binaries print the same six lines, in the columns of 0.163.0's listing, and the same 403 warning from the remote catalog on standard error, so nothing the provisioning parses changed.

### Resume of a loaded thread

`zpc-retest-codex` was killed with its thread idle, and the thread was resumed at once, while the daemon still had it loaded: with `--last` in `~/zpc-retest/fresh`, whose one interactive rollout is `<thread-r>`, then by its id. No turn ran.

```text
14:57:24 $ zmx kill zpc-retest-codex
killed session zpc-retest-codex
$ python3 -u probe.py
thread/loaded/list: 10 id(s), nextCursor=None
thread/read: {"id": "<thread-r>", "name": "zpc-853c06ae", "cwd": "<home>/zpc-retest/fresh", "status": {"type": "idle"}, "createdAt": 1797767717, "updatedAt": 1797767796}
threads outside the scratch directory: 9
$ run zpc-retest-codex2 ~/zpc-retest/fresh codex resume --last
register: labelling zpc-retest-codex2 in the background (log: register.log)
exit 0
label after 2.64 s
$ zmx ls | grep zpc-retest-codex2 | cut -f1,6
  name=zpc-retest-codex2	cmd=codex resume --last
$ zmx get zpc-retest-codex2
zpc.inc=2baf6b90 zpc.pair=<pair-id> zpc.proto=1 zpc.role=codex zpc.thread=<thread-r>
$ tail -1 register.log
2026-12-20T14:57:26 zpc-retest-codex2: labelled zpc.inc=2baf6b90 zpc.pair=<pair-id> zpc.proto=1 zpc.role=codex zpc.thread=<thread-r>
$ python3 -u probe.py
thread/loaded/list: 10 id(s), nextCursor=None
thread/read: {"id": "<thread-r>", "name": "zpc-2baf6b90", "cwd": "<home>/zpc-retest/fresh", "status": {"type": "idle"}, "createdAt": 1797767717, "updatedAt": 1797767796}
threads outside the scratch directory: 9
$ zmx history zpc-retest-codex2 | grep -v '^\s*$' | tail -2 | head -1
  GPT-6.2-Sol high · ~/zpc-retest/fresh · zpc-2baf6b90
$ zmx kill zpc-retest-codex2
killed session zpc-retest-codex2
$ run zpc-retest-codex3 ~/zpc-retest/fresh codex resume <thread-r>
register: labelling zpc-retest-codex3 in the background (log: register.log)
exit 0
label after 2.64 s
$ zmx ls | grep zpc-retest-codex3 | cut -f1,6
  name=zpc-retest-codex3	cmd=codex resume <thread-r>
$ zmx get zpc-retest-codex3
zpc.inc=2bb535c7 zpc.pair=<pair-id> zpc.proto=1 zpc.role=codex zpc.thread=<thread-r>
$ tail -1 register.log
2026-12-20T14:57:31 zpc-retest-codex3: labelled zpc.inc=2bb535c7 zpc.pair=<pair-id> zpc.proto=1 zpc.role=codex zpc.thread=<thread-r>
$ python3 -u probe.py
thread/loaded/list: 10 id(s), nextCursor=None
thread/read: {"id": "<thread-r>", "name": "zpc-2bb535c7", "cwd": "<home>/zpc-retest/fresh", "status": {"type": "idle"}, "createdAt": 1797767717, "updatedAt": 1797767796}
threads outside the scratch directory: 9
$ zmx history zpc-retest-codex3 | grep -v '^\s*$' | tail -2 | head -1
  GPT-6.2-Sol high · ~/zpc-retest/fresh · zpc-2bb535c7
```

Both resumes bound the resumed thread through the exact pick, 2.64 seconds after the register call, and the footer showed the new name. As with 0.172.0, a resume moved neither of the thread's times: `updatedAt` stayed at the last turn.

### The `--last` query of 0.179.0

The source at `rust-v0.179.0` was compared with `rust-v0.172.0`. In `codex-rs/tui/src/lib.rs`, `latest_session_lookup_params`, `resume_source_kinds` and `session_target_from_app_server_thread` are unchanged, and so are, in `codex-rs/app-server-protocol/src/protocol/v2/thread.rs`, `ThreadListParams`, `ThreadSourceKind`, `ThreadSortKey` and `ThreadListCwdFilter`. The caller of the lookup changed: it sends the params through a new `discover_threads` (`codex-rs/tui/src/app_server_session/thread_list.rs`) instead of `thread_list`, and `discover_threads` sets `originators` to `["codex_cloud", "codex_work_cca"]` only when the TUI talks to a hosted cloud backend (`AppServerRequestHandle::Cloud`), and to None otherwise, before it calls the same `thread_list`. `ThreadListParams` documents that "the local app-server rejects a nonempty list". The box's TUIs talk to the local daemon, so their `--last` query is the one of 0.172.0, and `latest_params` stays as it is; `test_latest_params_are_the_tuis_resume_last_query` still pins it. The daemon unloaded the test thread within about two minutes of the kill of `zpc-retest-codex3` (14:57:56): `loaded.py`, polled every two minutes, found it unloaded at 14:59:59.

```text
15:00:09 $ python3 loaded.py <thread-r>; echo "exit $?"
exit 1
$ python3 -u latest.py ~/zpc-retest/fresh
<thread-r>
$ python3 -u probe.py
thread/loaded/list: 9 id(s), nextCursor=None
threads outside the scratch directory: 9
$ run zpc-retest-codex4 ~/zpc-retest/fresh codex resume --last
register: labelling zpc-retest-codex4 in the background (log: register.log)
exit 0
label after 2.64 s
$ zmx ls | grep zpc-retest-codex4 | cut -f1,6
  name=zpc-retest-codex4	cmd=codex resume --last
$ zmx get zpc-retest-codex4
zpc.inc=234ed6a6 zpc.pair=<pair-id> zpc.proto=1 zpc.role=codex zpc.thread=<thread-r>
$ tail -1 register.log
2026-12-20T15:00:11 zpc-retest-codex4: labelled zpc.inc=234ed6a6 zpc.pair=<pair-id> zpc.proto=1 zpc.role=codex zpc.thread=<thread-r>
$ python3 -u probe.py
thread/loaded/list: 10 id(s), nextCursor=None
thread/read: {"id": "<thread-r>", "name": "zpc-234ed6a6", "cwd": "<home>/zpc-retest/fresh", "status": {"type": "idle"}, "createdAt": 1797767717, "updatedAt": 1797767796}
threads outside the scratch directory: 9
$ zmx history zpc-retest-codex4 | grep -v '^\s*$' | tail -2 | head -1
  GPT-6.2-Sol high · ~/zpc-retest/fresh · zpc-234ed6a6
```

The daemon accepted the query and answered the test thread, and the resume of the unloaded thread bound through the exact pick 2.64 seconds after the register call, with the new name in the footer.

### Sessions before and after the 0.179.0 retest

```text
14:54:33 $ zmx ls | cut -f1 | sort > sessions-before.txt; wc -l < sessions-before.txt   # the user's sessions only
6
$ zmx ls | cut -f1 | grep -c zpc-retest
0
15:00:42 $ zmx ls | cut -f1 | grep zpc-retest
  name=zpc-retest-claude
  name=zpc-retest-codex4
$ zmx kill zpc-retest-codex4
killed session zpc-retest-codex4
$ zmx kill zpc-retest-claude
killed session zpc-retest-claude
$ rm -r ~/zpc-retest   # the scratch codex prefix, the copy and the probes
$ rm -r /tmp/zmx-peer-chat-<uid>/<pair-id>; rm -f /tmp/zmx-peer-chat-<uid>/register-<hash>.lock
15:00:42 $ zmx ls | cut -f1 | sort > sessions-after.txt; wc -l < sessions-after.txt
6
$ cmp sessions-before.txt sessions-after.txt && echo unchanged
unchanged
$ zmx ls | grep -c zpc-retest
0
$ codex --version
codex-cli 0.172.0
```

The user's sessions were the same 6 before and after, compared by name, and were not touched, nor were the mail root's entries for other directories or the global codex install. `zpc-retest-codex`, `zpc-retest-codex2` and `zpc-retest-codex3` were killed during the run (see "Resume of a loaded thread" and "The `--last` query of 0.179.0"). The test thread's transcript and the `register.log` lines were left in place.

## Retest with codex-cli 0.180.0

TASK-99 retested the daemon client on 2027-01-01, before the box's codex-cli moves from 0.179.0 to 0.180.0. The box's app-server daemon had updated itself again: `~/.codex/packages/app-server-daemon/releases/` held 0.179.0 and 0.180.0, and the running daemon processes were the two 0.180.0 ones, without the `codex-code-mode-host` process of the 0.179.0 retest, while the CLI on PATH was still 0.179.0. The setup was the one of the 0.179.0 retest: codex-cli 0.180.0 in the scratch npm prefix `~/zpc-retest/codex`, first on PATH for the probes only, so the login shell's `codex` function ran it too; the working tree, with `TESTED_CODEX_CLI = "0.180.0"`, copied to `~/zpc-retest/copy` with `tar` over ssh, `Z` below being its `bin/zmx-peer-chat`, not the box's installed plugin (0.3.0); and the same throwaways `probe.py`, `run`, `loaded.py` and `latest.py`. `<thread-r>` is the test thread's UUID and `<pair-id>` the pair id of `~/zpc-retest/fresh`. Every command ran from the Mac as `ssh <box> 'bash -l'` with a script on stdin; the TUIs were started with the proxy variables the `codex` function sets, as the launcher starts them.

With the user's OK, these throwaway sessions were used: `zpc-retest-claude`, a plain shell labelled as the Claude side so that `send --to codex` had a sender; `zpc-retest-codex`, a Codex TUI started with `codex` in `~/zpc-retest/fresh`, a new directory without Codex history; `zpc-retest-codex2` and `zpc-retest-codex3`, which resumed its thread with `codex resume --last` and `codex resume <thread-r>` while the daemon still had it loaded; and `zpc-retest-codex4`, which resumed it with `--last` once the daemon had unloaded it. No Claude was started. Nothing was typed into any of the user's panes; the Codex TUIs got only the `codex queue` turns below.

### Version and daemon

```text
$ ls ~/.codex/packages/app-server-daemon/releases/
0.179.0-x86_64-unknown-linux-musl
0.180.0-x86_64-unknown-linux-musl
$ ps -eo args | grep -E 'app-server|code-mode-host'
<home>/.codex/packages/app-server-daemon/releases/0.180.0-x86_64-unknown-linux-musl/bin/codex app-server --listen unix:// --analytics-default-enabled --managed-daemon
<home>/.codex/packages/app-server-daemon/releases/0.180.0-x86_64-unknown-linux-musl/bin/codex app-server daemon pid-update-loop
$ codex --version   # the installed CLI
codex-cli 0.179.0
$ zmx-peer-chat daemon check   # the installed plugin, 0.3.0
codex-cli 0.179.0 (tested with codex-cli 0.179.0); daemon ok, 1 loaded thread(s); protocol 1
exit 0
$ Z daemon check
codex-cli 0.179.0 (tested with codex-cli 0.180.0); daemon ok, 1 loaded thread(s); protocol 1
exit 1
$ npm view @openai/codex@0.180.0 version
0.180.0
$ npm install --prefix ~/zpc-retest/codex @openai/codex@0.180.0 --no-audit --no-fund
added 2 packages in 19s
$ export PATH=~/zpc-retest/codex/node_modules/.bin:$PATH
$ codex --version
codex-cli 0.180.0
$ Z daemon check
codex-cli 0.180.0 (tested with codex-cli 0.180.0); daemon ok, 1 loaded thread(s); protocol 1
exit 0
$ python3 -u probe.py
thread/loaded/list: 1 id(s), nextCursor=None
threads outside the scratch directory: 1
```

`thread/loaded/list` still answers `data` and `nextCursor`. The installed 0.179.0 CLI fails the check against the new pin, as it should; the provisioning repo's daemon check passes once its codex pin is 0.180.0 too. Before the pin moved, the installed plugin's own check already passed against the 0.180.0 daemon from the 0.179.0 CLI.

### Register, `thread/name/set` and the footer

```text
12:46:35 $ run zpc-retest-codex ~/zpc-retest/fresh codex
register: labelling zpc-retest-codex in the background (log: register.log)
exit 0
label after 13.22 s
$ zmx ls | grep zpc-retest-codex | cut -f1,6
  name=zpc-retest-codex	cmd=codex
$ zmx get zpc-retest-codex
zpc.inc=a673314b zpc.pair=<pair-id> zpc.proto=1 zpc.role=codex zpc.thread=<thread-r>
$ tail -1 register.log
2027-01-01T12:46:48 zpc-retest-codex: labelled zpc.inc=a673314b zpc.pair=<pair-id> zpc.proto=1 zpc.role=codex zpc.thread=<thread-r>
$ stat -c %w <the test thread's rollout file> | cut -d' ' -f1,2
2027-01-01 12:46:47.866306384
$ python3 -u probe.py
thread/loaded/list: 2 id(s), nextCursor=None
thread/read: {"id": "<thread-r>", "name": "zpc-a673314b", "cwd": "<home>/zpc-retest/fresh", "status": {"type": "idle"}, "createdAt": 1798796807, "updatedAt": 1798796807}
threads outside the scratch directory: 1
$ ps -eo args | grep zpc-retest/codex/node_modules
<home>/zpc-retest/codex/node_modules/@openai/codex-linux-x64/vendor/x86_64-unknown-linux-musl/bin/codex
$ zmx history zpc-retest-codex | grep -v '^\s*$' | tail -5
────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
› Ask Codex to do anything
────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
  GPT-6.2 Sol medium · ~/zpc-retest/fresh · zpc-a673314b
  ← for agents · ? for shortcuts                                                               ⚠ 1 warning · f2 to view
```

The TUI ran the scratch 0.180.0 binary, and the footer shows the name `thread/name/set` gave the thread, second from the bottom as with 0.179.0. The label came 13.22 seconds after the register call, ten seconds later than with 0.179.0, but the bind was not the slow part: the TUI created the thread's rollout file only at 12:46:47.87, 12 seconds in, and the label followed within a second. This was the first start of the 0.180.0 binary on the box; both resumes below bound in about three seconds. `thread/read` has the same fields. `createdAt` read 12:46:47, and stayed there after the turns below, while `updatedAt` moved to the last turn (`1798796885`, 12:48:05).

### `codex queue` to an idle and a busy TUI

```text
$ zmx set zpc-retest-claude zpc.pair=<pair-id> zpc.role=claude zpc.inc=feedface zpc.proto=1
$ Z status --session zpc-retest-claude
session: zpc-retest-claude
  zpc.inc=feedface
  zpc.pair=<pair-id>
  zpc.proto=1
  zpc.role=claude
peer: zpc-retest-codex (codex)
waiting: no
exit 0
12:47:11 $ Z send --to codex --stdin --session zpc-retest-claude <<'MSG'
zmx-peer-chat retest R1 (idle TUI). Reply with the single word PONG-IDLE and nothing else. Run no command and send no reply through any skill.
MSG
queued
exit 0
```

The idle TUI showed the message as a new turn and answered `• PONG-IDLE` (`Worked for 3s`). Then R2a, and six seconds later, while it ran, R2b:

```text
12:47:36 $ Z send --to codex --stdin --session zpc-retest-claude <<'MSG'
zmx-peer-chat retest R2a: run the shell command sleep 20, then reply with the single word DONE-A. Send no reply through any skill.
MSG
queued
exit 0
$ zmx history zpc-retest-codex | grep -v '^\s*$' | grep -v '^─*$' | tail -4   # six seconds later
◦ Working (5s • esc to interrupt) · 1 background terminal running · /ps to view · /stop to close
› Ask Codex to do anything
  GPT-6.2 Sol medium · ~/zpc-retest/fresh · zpc-a673314b
  ← for agents · ? for shortcuts                                                               ⚠ 1 warning · f2 to view
$ Z send --to codex --stdin --session zpc-retest-claude <<'MSG'
zmx-peer-chat retest R2b (sent while busy). Reply with the single word PONG-BUSY and nothing else. Run no command.
MSG
queued
exit 0
```

The capture shows the TUI busy, with the `Working` line back where the 0.179.0 one showed a usage-limit notice, and the footer keeping the thread name during the turn. The running turn was not interrupted, and R2b ran as the next turn:

```text
› Chat from Claude: zmx-peer-chat retest R2a: run the shell command sleep 20, then reply with the single word DONE-A.
  Send no reply through any skill.
▸ Worked for 26s • 12:48 PM
• DONE-A
› Chat from Claude: zmx-peer-chat retest R2b (sent while busy). Reply with the single word PONG-BUSY and nothing else.
  Run no command.
• PONG-BUSY
  └ Tip: Use /copy to copy a recent turn, blockquote, or code block to your clipboard.
  Worked for 2s • 12:48 PM
```

### The plugin listing the provisioning reads

```text
$ timeout 200 codex plugin list > plugins180.txt 2> plugins180.err   # the 0.180.0 binary, no proxy
exit 0 in 0 s; stderr lines: 54
$ head -1 plugins180.err
Warning: failed to list remote marketplace plugins: remote plugin catalog request to https://chatgpt.com/backend-api/ps/plugins/installed?scope=GLOBAL&limit=200 failed with status 403 Forbidden: <an HTML error page>
$ cat plugins180.txt
Marketplace `dddpaul-claude-skills`
<home>/.codex/.tmp/marketplaces/dddpaul-claude-skills/.agents/plugins/marketplace.json

PLUGIN                               STATUS              VERSION  SOURCE
zmx-peer-chat@dddpaul-claude-skills  installed, enabled  0.3.0    <home>/.codex/.tmp/marketplaces/dddpaul-claude-skills/plugins/zmx-peer-chat
agent-chat@dddpaul-claude-skills     installed, enabled  0.6.4    <home>/.codex/.tmp/marketplaces/dddpaul-claude-skills/plugins/agent-chat
$ timeout 200 <the installed 0.179.0 binary> plugin list > plugins179.txt 2> plugins179.err
exit 0 in 0 s; stderr lines: 54
$ cmp plugins179.txt plugins180.txt && echo identical
identical
$ Z daemon skills --cwd ~/zpc-retest/fresh > skills.txt
exit 0
$ wc -l < skills.txt
42
$ grep -e zmx-peer-chat -e agent-chat skills.txt
agent-chat:agent-chat
zmx-peer-chat:zmx-peer-chat
```

Both binaries print the same six lines and the same 403 warning from the remote catalog on standard error, so nothing the provisioning parses changed.

### Resume of a loaded thread

`zpc-retest-codex` was killed with its thread idle, and the thread was resumed at once, while the daemon still had it loaded: with `--last` in `~/zpc-retest/fresh`, whose one interactive rollout is `<thread-r>`, then by its id. No turn ran.

```text
12:48:46 $ zmx kill zpc-retest-codex
killed session zpc-retest-codex
$ python3 -u probe.py
thread/loaded/list: 2 id(s), nextCursor=None
thread/read: {"id": "<thread-r>", "name": "zpc-a673314b", "cwd": "<home>/zpc-retest/fresh", "status": {"type": "idle"}, "createdAt": 1798796807, "updatedAt": 1798796885}
threads outside the scratch directory: 1
$ run zpc-retest-codex2 ~/zpc-retest/fresh codex resume --last
register: labelling zpc-retest-codex2 in the background (log: register.log)
exit 0
label after 3.15 s
$ zmx ls | grep zpc-retest-codex2 | cut -f1,6
  name=zpc-retest-codex2	cmd=codex resume --last
$ zmx get zpc-retest-codex2
zpc.inc=580793ea zpc.pair=<pair-id> zpc.proto=1 zpc.role=codex zpc.thread=<thread-r>
$ tail -1 register.log
2027-01-01T12:48:49 zpc-retest-codex2: labelled zpc.inc=580793ea zpc.pair=<pair-id> zpc.proto=1 zpc.role=codex zpc.thread=<thread-r>
$ python3 -u probe.py
thread/loaded/list: 2 id(s), nextCursor=None
thread/read: {"id": "<thread-r>", "name": "zpc-580793ea", "cwd": "<home>/zpc-retest/fresh", "status": {"type": "idle"}, "createdAt": 1798796807, "updatedAt": 1798796885}
threads outside the scratch directory: 1
$ zmx history zpc-retest-codex2 | grep -v '^\s*$' | tail -2 | head -1
  GPT-6.2 Sol medium · ~/zpc-retest/fresh · zpc-580793ea
$ zmx kill zpc-retest-codex2
killed session zpc-retest-codex2
$ run zpc-retest-codex3 ~/zpc-retest/fresh codex resume <thread-r>
register: labelling zpc-retest-codex3 in the background (log: register.log)
exit 0
label after 2.66 s
$ zmx ls | grep zpc-retest-codex3 | cut -f1,6
  name=zpc-retest-codex3	cmd=codex resume <thread-r>
$ zmx get zpc-retest-codex3
zpc.inc=996a01a4 zpc.pair=<pair-id> zpc.proto=1 zpc.role=codex zpc.thread=<thread-r>
$ tail -1 register.log
2027-01-01T12:48:54 zpc-retest-codex3: labelled zpc.inc=996a01a4 zpc.pair=<pair-id> zpc.proto=1 zpc.role=codex zpc.thread=<thread-r>
$ python3 -u probe.py
thread/loaded/list: 2 id(s), nextCursor=None
thread/read: {"id": "<thread-r>", "name": "zpc-996a01a4", "cwd": "<home>/zpc-retest/fresh", "status": {"type": "idle"}, "createdAt": 1798796807, "updatedAt": 1798796885}
threads outside the scratch directory: 1
$ zmx history zpc-retest-codex3 | grep -v '^\s*$' | tail -2 | head -1
  GPT-6.2 Sol medium · ~/zpc-retest/fresh · zpc-996a01a4
```

Both resumes bound the resumed thread through the exact pick, 3.15 and 2.66 seconds after the register call, and the footer showed the new name. As with 0.179.0, a resume moved neither of the thread's times: `updatedAt` stayed at the last turn.

### The `--last` query of 0.180.0

The source at `rust-v0.180.0` was compared with `rust-v0.179.0`. In `codex-rs/tui/src/lib.rs`, `latest_session_lookup_params`, `resume_source_kinds`, `session_target_from_app_server_thread` and the lookup's caller, which passes the params to `discover_threads`, are unchanged; `codex-rs/tui/src/app_server_session/thread_list.rs`, where `discover_threads` sets `originators` only for a hosted cloud backend, is identical; and in `codex-rs/app-server-protocol/src/protocol/v2/thread.rs`, `ThreadListParams`, `ThreadSourceKind`, `ThreadSortKey` and `ThreadListCwdFilter` are unchanged. That file's only changes are a doc comment of `ThreadStartParams` and two `String` fields that became `Arc<str>`, none of them in a call the daemon client makes. The box's TUIs talk to the local daemon, so their `--last` query is the one of 0.179.0, and `latest_params` stays as it is; `test_latest_params_are_the_tuis_resume_last_query` still pins it. The daemon unloaded the test thread within about a minute of the kill of `zpc-retest-codex3` (12:49:11): `loaded.py`, polled every 20 seconds, found it unloaded at 12:50:18.

```text
12:50:31 $ python3 loaded.py <thread-r>; echo "exit $?"
exit 1
$ python3 -u latest.py ~/zpc-retest/fresh
<thread-r>
$ python3 -u probe.py
thread/loaded/list: 1 id(s), nextCursor=None
threads outside the scratch directory: 1
$ run zpc-retest-codex4 ~/zpc-retest/fresh codex resume --last
register: labelling zpc-retest-codex4 in the background (log: register.log)
exit 0
label after 2.65 s
$ zmx ls | grep zpc-retest-codex4 | cut -f1,6
  name=zpc-retest-codex4	cmd=codex resume --last
$ zmx get zpc-retest-codex4
zpc.inc=5e9b4fb0 zpc.pair=<pair-id> zpc.proto=1 zpc.role=codex zpc.thread=<thread-r>
$ tail -1 register.log
2027-01-01T12:50:34 zpc-retest-codex4: labelled zpc.inc=5e9b4fb0 zpc.pair=<pair-id> zpc.proto=1 zpc.role=codex zpc.thread=<thread-r>
$ python3 -u probe.py
thread/loaded/list: 2 id(s), nextCursor=None
thread/read: {"id": "<thread-r>", "name": "zpc-5e9b4fb0", "cwd": "<home>/zpc-retest/fresh", "status": {"type": "idle"}, "createdAt": 1798796807, "updatedAt": 1798796885}
threads outside the scratch directory: 1
$ zmx history zpc-retest-codex4 | grep -v '^\s*$' | tail -2 | head -1
  GPT-6.2 Sol medium · ~/zpc-retest/fresh · zpc-5e9b4fb0
```

The daemon accepted the query and answered the test thread, and the resume of the unloaded thread bound through the exact pick 2.65 seconds after the register call, with the new name in the footer.

### Sessions before and after the 0.180.0 retest

```text
12:45:46 $ zmx ls | cut -f1 | sort > sessions-before.txt; wc -l < sessions-before.txt   # the user's sessions only
0
12:51:07 $ zmx ls | cut -f1 | grep zpc-retest
  name=zpc-retest-claude
  name=zpc-retest-codex4
$ zmx kill zpc-retest-codex4
killed session zpc-retest-codex4
$ zmx kill zpc-retest-claude
killed session zpc-retest-claude
$ rm -r ~/zpc-retest   # the scratch codex prefix, the copy and the probes
$ rm -r /tmp/zmx-peer-chat-<uid>/<pair-id>; rm -f /tmp/zmx-peer-chat-<uid>/register-<hash>.lock
12:51:07 $ zmx ls | cut -f1 | sort > sessions-after.txt; wc -l < sessions-after.txt
0
$ cmp sessions-before.txt sessions-after.txt && echo unchanged
unchanged
$ zmx ls | grep -c zpc-retest
0
$ codex --version
codex-cli 0.179.0
```

The box's default zmx folder held none of the user's sessions before or after, so none could be touched; nor were the mail root's entries for other directories or the global codex install. `zpc-retest-codex`, `zpc-retest-codex2` and `zpc-retest-codex3` were killed during the run (see "Resume of a loaded thread" and "The `--last` query of 0.180.0"). The test thread's transcript and the `register.log` lines were left in place.

## opencode on the box (TASK-87)

TASK-87 ran opencode's side on the box on 2026-12-22, with this branch's plugin copied to `~/zpc-oc-test/copy` and opencode `2.5.1` from the GitHub release (`opencode-linux-x64.tar.gz`; the box's CPU has AVX2). The box's own opencode (1.18.35), its configuration and its data were not touched: the run used scratch `XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `XDG_STATE_HOME` and `XDG_CACHE_HOME`, a scratch mail root (`ZPC_MAIL_DIR`), and `opencode --standalone --auto` (a private server; tool permissions approved, so no prompt could stall the session). The scratch configuration held only the model and provider entries of the box's own; the default model was a local one. Two throwaway sessions in `~/zpc-oc-test/work`: `zpc-oc-test-claude`, a shell labelled as Claude's side (no Claude process: the sends and collects ran from ssh with `--session`), and `zpc-oc-test-oc`, opencode.

### Registration

```text
$ zmx-peer-chat register --role claude --session zpc-oc-test-claude --dir ~/zpc-oc-test/work
register: labelling zpc-oc-test-claude in the background (log: register.log)
$ zmx-peer-chat register --role opencode --session zpc-oc-test-oc --dir ~/zpc-oc-test/work
zmx-peer-chat: another registration runs for <home>/zpc-oc-test/work; no label set (start one session at a time)
$ zmx-peer-chat register --adopt --role opencode --session zpc-oc-test-oc --dir ~/zpc-oc-test/work --foreground
zpc.inc=<inc> zpc.pair=<pair-id> zpc.proto=1 zpc.role=opencode
```

The second registration ran while the first still held the directory's lock and exited 4, as "For the launcher" says: a launcher registers one session per directory at a time, or labels a running one with `--adopt`. The TUI half's wait, which had failed while the session was unregistered, ran about 25 seconds after the adopt (its retry pause had grown), as a child of the opencode client:

```text
$ zmx-peer-chat status --session zpc-oc-test-oc
session: zpc-oc-test-oc
  zpc.role=opencode
peer: zpc-oc-test-claude (claude)
waiting: no
opencode waiting: yes
<pid> <client pid> python3 ~/zpc-oc-test/path/zmx-peer-chat wait --json --seconds 3600
```

### Claude to opencode and back

The pane was on the home screen and the directory had no session, so the TUI half created one, posted the message into it and recorded it in `opencode-sessions/`; the pane stayed on the home screen. The model answered with the `zmx_peer_chat` tool:

```text
$ zmx-peer-chat send --session zpc-oc-test-claude --to opencode --stdin   # "… message exactly PONG-OC-1 …"
delivered
$ zmx-peer-chat collect --session zpc-oc-test-claude                      # about 75 seconds later
Chat from opencode: PONG-OC-1
```

### A message during a running turn

```text
17:41:14  send A ("run sleep 20, then reply DONE-A")      delivered
17:41:20  sleep 20 runs; send B ("reply PONG-OC-2")       delivered
17:41:46  Chat from opencode: DONE-A
17:41:51  Chat from opencode: PONG-OC-2
```

B was queued behind the running turn instead of interrupting it: A's turn finished its `sleep 20` and replied, then B's turn ran. Nothing reached `opencode-post.log`. Both sessions were killed afterwards (`zmx kill`), and the scratch configuration and the download were removed; the transcripts stay in the scratch data directory.
