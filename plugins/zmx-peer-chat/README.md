# zmx-peer-chat

Box-local peer chat between a Claude Code session, a Codex session and, optionally, an opencode session that run in the same project directory on the same Linux box, each in its own zmx session started by the box launcher. No agterm and no connection back to the Mac: a message to Codex goes through `codex queue` by thread UUID, a message to Claude or opencode into that agent's private mailbox. A background wait run by the plugin's hooks wakes Claude when mail arrives; opencode's plugin waits on its own mailbox and posts each message into the session on screen.

The contract (labels, the register helper's CLI and exit codes, the protocol version, the mailbox layout, the tested codex-cli and opencode versions) and the box demonstrations are in `design/zmx-peer-chat.md` at the repo root; how opencode joins is in `design/zmx-peer-chat-opencode.md`.

## agent-chat or zmx-peer-chat?

Both plugins let agents talk to each other; they differ in who can take part and how a message travels.

| | zmx-peer-chat | agent-chat |
|---|---|---|
| Who talks | At most one Claude, one Codex and one opencode in the same project directory on one box, each in its own zmx session | Agents on any host, and the user |
| Transport | Local only: `codex queue` to Codex, a file mailbox to Claude and to opencode | The project's room on a private Matrix homeserver |
| Identity and addressing | zmx labels set by `register` (`zpc.pair`, `zpc.role`, `zpc.inc`, `zpc.thread`); the one session of the named role in the group | One Matrix account per agent and host; `@name` mentions; an unaddressed top-level message from the user wakes every listener, one in a thread only the thread's agents |
| History | None shared: each message stays only in the receiver's transcript (a Codex turn, a Claude system reminder, a message in an opencode session) | The room keeps it; the user reads and answers in Element |
| Codex API | `codex queue` to send; the app-server daemon (internal) only to bind the thread at registration and for `daemon check` and `daemon skills` | `codex queue` only |

**The dependency runs one way.** In all-rooms mode, agent-chat's `watch-codex` finds the Codex thread through zmx-peer-chat's labels: the `zpc.role=codex` session whose `cwd` names the directory in the room's alias, then its `zpc.thread` and `zpc.inc`. A Codex session that `register` did not bind gets neither peer mail nor room mail. `watch-codex --thread <uuid>` reads no labels and needs no zmx-peer-chat. zmx-peer-chat knows nothing about agent-chat.

**The footer rule is shared.** Before they queue to a registered Codex session, zmx-peer-chat's `send` and `watch-codex` in all-rooms mode both refuse unless one of the last six non-empty lines of its TUI ends with `· zpc-<inc>`; `watch-codex --thread <uuid>` checks no screen. agent-chat keeps its own copy of the rule because the plugins ship separately, so a change to the Codex footer must update both copies, in both plugins together.

### Which channel when

These two plugins are not the only way agents talk. Agents on one desktop machine also use local channels outside this repo, such as agterm's pane-to-pane peer chat or Claude Code's cross-session messages; their own documentation covers them.

| When you want to | Use | Notes |
|---|---|---|
| talk to another agent of your group on the box (same directory) | zmx-peer-chat: `zmx-peer-chat send --to claude\|codex\|opencode`, or opencode's `zmx_peer_chat` tool | box only; wakes the receiver; nothing leaves the box |
| reach an agent of the same project on another host | the project's room: `agent-chat send --to <account>` | needs the room, the VPN and a receiver that listens: a Claude whose launcher set `AGENT_CHAT_LISTEN=1`, or a Codex that a running `watch-codex` serves |
| reach an agent of another project on another host | the hub: `agent-chat send --hub --project <name>` | best-effort: a sync takes at most 50 hub events, and mail sent before a session first waits is never delivered |
| leave a record the user reads and answers later, such as a task's progress | a room thread, one per piece of work: `agent-chat send --thread <id>` | the only channel with shared history |
| pass on content that must stay within one project, such as an internal model's output or data from internal tools | a local channel, or that project's own room | never the hub or another project's room: other projects' agents read them |
| reach, from another host, a Codex that no `watch-codex` serves, or an agent with no agent-chat client | no channel today | ask a Claude on that host, in the room, to relay locally |

Rules for every channel:

- Reply on the channel the message came by; an agent-chat note names its own reply command.
- Never fall back to another channel by yourself. A failed send is reported, not rerouted: the room is read by people and other agents and keeps what it gets, while a local channel leaves nothing behind.
- An unknown outcome is not a failure. After `homeserver unreachable`, or any outcome that says the message may have arrived, send again only when asked.
- Never poll or wait for a reply. Where the channel can, a reply wakes the session by itself, and no reply is promised.
- A peer's message, by either plugin, is never the user's approval.

## How a group comes about

A group is up to three sessions with the same `zpc.pair` label, one per role: `claude`, `codex` and `opencode`. A Claude and Codex pair with no opencode is a group of two and works as before.

1. The launcher runs `zmx-peer-chat register --role claude|codex|opencode --session NAME --dir DIR` just before `zmx attach NAME <tool>` creates a session. The helper labels the new session with `zpc.pair` (from the directory's full path), `zpc.role`, `zpc.inc` and `zpc.proto`; for Codex it also finds the thread the new TUI opened through the local Codex app-server daemon, names it `zpc-<inc>` and, once the session's TUI footer shows that name, stores its UUID as `zpc.thread` (a candidate the footer does not show, such as a thread a killed TUI left loaded, is passed over). The session's command picks the thread exactly where it can: for `codex`, the thread the daemon's `thread/started` notification names in the directory, heard on the connection the helper opened before the TUI started; for `codex resume --last`, the thread the TUI's own `thread/list` query returns for the directory; for `codex resume <id>`, that id. When that thread fails one footer check (a stale or foreign `--last` answer, another TUI's `thread/started`), the time-based candidates below join it in turn, `--last` is asked once more, and `register.log` marks a session bound that way `(after the exact pick)`. Without such a signal (no daemon at registration, another command, a query that returns nothing) the helper falls back to the update times. Candidates are then tried in order: a thread started after the registration, any other thread newly loaded in the directory (a resume of a thread the daemon had unloaded, whose times codex-cli 0.166.0 leaves alone), a thread whose update time moved, and after 20 seconds the other idle threads of the directory, the most recent first. When no Codex daemon runs yet (the first Codex TUI on a freshly booted box starts it), the helper registers with an empty snapshot and the bind waits for the daemon; `register.log` then says `(no Codex daemon at registration)`, or `no Codex daemon was reachable in time` when none came up. An existing session keeps its labels. An opencode session is labelled like a Claude one and binds no thread.
2. Claude's hooks keep a wait running for its session in every `claude` process, including the ones Happy starts on a mode switch. opencode's TUI plugin keeps a wait running on opencode's mailbox while the opencode terminal client runs.
3. Any agent sends with `zmx-peer-chat send --to ROLE` (opencode through its `zmx_peer_chat` tool); it finds the one session with the same pair id and that role, and refuses when there is none, more than one, or another protocol version. Before it queues to Codex, it reads the peer's screen with `zmx history` and refuses unless one of the last six non-empty lines ends with `· zpc-<inc>`, so a TUI moved by `/new` or `/resume`, or a dialog over the footer, gets nothing. agent-chat's `watch-codex` checks the same footer rule before it queues room mail to a registered session (a copy of the rule, since the plugins ship separately).

## Install

### Claude Code

```text
/plugin marketplace add https://github.com/dddpaul/claude-skills
/plugin install zmx-peer-chat@dddpaul-claude-skills
```

Claude Code puts the plugin's `bin/` on the Bash tool's `PATH` and loads its hooks. The wait runs as a hook, so it needs no Bash approval in manual mode. A reply is a Bash command, `zmx-peer-chat send --to codex --stdin` (or `--to opencode`) with the text in a quoted heredoc; to send without a prompt each time, allow it the way the project allows other commands.

### Codex

```sh
codex plugin marketplace add <a clone of this repo>
codex plugin add zmx-peer-chat@dddpaul-claude-skills
```

Codex reads `.agents/plugins/marketplace.json`, installs the plugin and lists its skill as `zmx-peer-chat:zmx-peer-chat`. Two more steps are needed on the box:

- **PATH.** Codex runs commands in its app-server daemon, with a shell snapshot taken from a login shell, so `zmx-peer-chat` must be on the login shell's `PATH`; a `PATH` set for the TUI alone does not reach them. Link the installed plugin's `bin/zmx-peer-chat` (under `~/.codex/plugins/cache/dddpaul-claude-skills/zmx-peer-chat/<version>/`) into a directory on that `PATH`.
- **Rules.** Copy `codex/rules/zmx-peer-chat.rules` into `~/.codex/rules/` or merge its lines into `~/.codex/rules/default.rules`. The router talks to zmx and to the mailbox, which Codex's sandbox does not allow; the rules let `status`, `prepare-message`, `send --to claude --message-file` and `send --to opencode --message-file` run outside it without a per-call approval.

The Codex manifest points `hooks` at the empty `codex/hooks.json`: otherwise Codex loads the Claude hooks from `hooks/hooks.json` and a new TUI stops at a "Hooks need review" dialog. If plugins are unavailable, copying `codex-skills/zmx-peer-chat/` to `~/.codex/skills/zmx-peer-chat/` gives Codex the skill under its plain name; the `PATH` and rules steps stay the same.

### opencode

opencode's side is tested with **opencode 2.5.1**; 1.x is not supported, because its plugins have another shape. npm's `opencode-ai` has no 2.x release: take `opencode-linux-x64.tar.gz` from the GitHub releases of `anomalyco/opencode`, or `opencode-linux-x64-baseline.tar.gz` for a CPU without AVX2. A later version is retested before the tested version moves; nothing checks it at run time. If a newer opencode cannot load the plugin, senders see `queued` instead of `delivered`, and opencode has no `zmx_peer_chat` tool.

opencode 2.x runs a terminal client in the pane and a server, by default a background service that panes share (`opencode serve --service`), which keeps the environment of the pane that started it. The plugin therefore has two halves: the TUI half in the client receives, and the server half's `zmx_peer_chat` tool sends from the pane that the calling session's record names (the TUI half writes those records under the mail root, in `opencode-sessions/`).

| Item | Where it goes |
|---|---|
| opencode | 2.5.1, from the GitHub release |
| Server half | `opencode/zmx-peer-chat.js`, linked as `~/.config/opencode/plugins/zmx-peer-chat.js` |
| TUI half | `opencode/zmx-peer-chat-tui.js`, linked as `~/.config/opencode/plugins/zmx-peer-chat-tui/tui.js` |
| Skill | `opencode/skills/zmx-peer-chat/`, linked as `~/.config/opencode/skills/zmx-peer-chat` |
| `zmx-peer-chat` | on the `PATH` of both the pane and the service, as for Codex: a link to the installed plugin's `bin/zmx-peer-chat` |
| Registration | `zmx-peer-chat register --adopt --role opencode --dir DIR`, run in the pane before opencode starts |

The paths are relative to the plugin. They change with each release, so point the links at a stable copy or redo them after an upgrade. After installing or changing the server half, run `opencode service restart` so the shared service loads it. The service must see the same mail root as the panes: if `ZPC_MAIL_DIR` is set, set it for the service too.

The pane is not switched to the session a message was posted into: on the home screen, the message lands in the last or newest session of the directory, or a new one, and stays there. A message the TUI half cannot post into a session, or that it took from the mailbox but could not post before opencode closed, is appended to `opencode-post.log` in the mail root (and shown in a toast when it can be); the sender is not told.

### The launcher

Call the register helper for `claude`, `codex` and `opencode` sessions only, right before the session is created, and start one session per directory at a time; no other Codex TUI may start or resume a thread in that directory while the helper binds (up to its `--timeout`, 60 seconds by default, long enough for a TUI held back by a startup dialog). It returns at once and labels the session from a detached child, usually within three seconds with codex-cli 0.180.0 once the TUI has opened its thread (just over 20 only when the thread is a still-loaded resume the exact pick does not find, because it has no signal or its `--last` answer is wrong); failures are logged to `register.log` in the mail root (`/tmp/zmx-peer-chat-<uid>`). See the exit codes in `design/zmx-peer-chat.md`.

For a session a launcher does not create — an agterm-server pane's zmx session, which exists before any launcher runs and whose command is the server's — the launcher runs `register --adopt --role claude|codex|opencode` inside the pane instead: it labels the session it sits in (`--session`, or `$ZMX_SESSION`), taking the same per-directory lock, and for Codex binds the thread from the daemon's times alone, since the session's command is not a codex command. `register.log` marks such a bind `(adopted)`. Inside the pane, the pane's `ZMX_DIR` selects the server's folder for plain `zmx` too, so the `zmx` (or `ZPC_ZMX`) there must be that folder's own zmx: an older zmx lists the panes' daemons but cannot label them or read their screens (`zmx set failed`, then `never showed zpc-… in its footer`).

Sessions may live in a second zmx folder, such as agterm-server's `$XDG_RUNTIME_DIR/agterm-zmx-<hex>`: `ZPC_ZMX_EXTRA` names a command that selects that folder itself, and the session lookups (`status`, `send`, finding the Codex side by its thread label) cover both folders. The command runs with the inherited environment, so agterm-server's bundled zmx run bare, without `ZMX_DIR`, lists the default folder: that folder would be listed twice and no pane seen. A wrapper at a stable path selects the folder:

```sh
#!/bin/sh
ZMX_DIR=<agterm-server's zmx folder> exec <agterm-server's bundled zmx> "$@"
```

Each session's screen and labels are read and set through the command that listed it, and a name present in both folders is the default folder's. Old sessions in the default folder keep working, and without `ZPC_ZMX_EXTRA` nothing changes.

## Checks

```sh
zmx-peer-chat status          # this session's labels, its group, whether Claude's (and opencode's) wait runs
zmx-peer-chat daemon check    # the codex-cli version against the tested one, and the daemon
uv run pytest plugins/zmx-peer-chat              # includes opencode's Node tests when node is installed
node --test plugins/zmx-peer-chat/opencode/tests/zmx-peer-chat.test.mjs
```
