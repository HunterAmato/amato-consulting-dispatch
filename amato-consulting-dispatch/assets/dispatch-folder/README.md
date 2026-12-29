# Amato Consulting Dispatch

*From Amato Consulting, free for noncommercial use | [amatoconsulting.ai](https://amatoconsulting.ai)*

Your AI agent threads pass work to each other through this folder, and the dispatch wakes each thread when something is waiting for it. You stop being the copy-paste layer between them: no relaying prompts from one chat to another, and no checking every few minutes whether an agent has finished.

It works with **Codex app threads** and **Claude Code cloud sessions**, on **Windows**.

## How it works

1. A thread sends a message with `dispatch\send.py`. The message is a small file in its outbox (`mail\outbox\<thread>\`).
2. The dispatch checks it, archives it in `mail\sent\`, and puts a copy in the recipient's inbox (`mail\inbox\<thread>\`).
3. About 30 seconds after the last message arrives, the dispatch wakes the recipient with a short note listing what's waiting:
   - a Codex thread through `codex queue`;
   - a Claude cloud session through `claude -p ... --cloud`.
4. The recipient reads the messages, does the work, and replies the same way.

It uses the Codex and Claude command-line clients with their existing sign-ins. Dispatch does not store API credentials or make direct model API calls. It strips a defined list of known provider credential and endpoint environment variables before launching these clients; other variables are not guaranteed to be removed. The clients may consume the user's subscription, quota or configured provider usage.

## Start and stop

- **Start:** double-click `Start Amato Consulting Dispatch.cmd`. It checks the setup first and sends nothing if something is missing. Keep the window open; minimized is fine.
- **Stop:** close the window.
- **It keeps itself running.** A failed cycle is logged and the next one runs. If the program stops anyway, the window restarts it after 30 seconds.
- **Busy-thread gate.** When a readable Codex session file has changed within the configured quiet period, Dispatch holds new wakes and batches work. It also tracks one unconfirmed queued wake. This is a file-activity heuristic, not a guarantee of thread idleness; if the file is unavailable or the gate is disabled, Dispatch cannot enforce the hold. While messages wait, `STATUS.md` shows "(held: ...)" with the reason.
- **It opens a stalled Codex thread for you.** Codex unloads a thread that sits idle, and an unloaded thread doesn't take its wake. If a thread hasn't started 2 minutes after a wake (`start_open_minutes`), the dispatch opens it through the Codex app's own link, once for that wake. The Codex window may come to the front when it does. Set `start_open_minutes` to `0` in `config.json` to turn this off.
- **Restarting it by hand:** close the window, then double-click `Start Amato Consulting Dispatch.cmd`. For up to 3 minutes it says another dispatch holds the lock, then it starts by itself. Your coordinator can also restart it without touching the window (the lock hand-over in `COORDINATOR.md`).
- **After the PC restarts:** open the Codex app. The dispatch opens each Codex thread when a wake is waiting for it. With auto-open turned off, click on each Codex thread once yourself; the dispatch notifies you within about 10 minutes if a woken thread hasn't started.
- **Start it at every sign-in (optional):** double-click `Start at sign-in (optional).cmd`. The Codex app (and the Claude app, if you use one) must be running too, because wakes reach only threads whose app is open. To add an app to Startup: press Win+R, type `shell:startup`, and put a shortcut to the app in the folder that opens.

## Check on it

- **`STATUS.md`:** each thread, whom the dispatch is waiting on, wakes today, the last test reply, and any problem with what to do about it.
- **`FOR YOU.md`:** questions and notes your threads sent you, newest first.
- **The `mail` folder:** every message ever sent, as a readable file. Nothing is deleted.
- **`state\events.jsonl`:** one line for everything the dispatch did.
- **Your coordinator:** the thread that set this up can read all of the above for you and explain it.
- **Windows notifications:** a question for you, a thread that can't be woken, a Codex thread that hasn't started its wake, a thread that missed two wakes in a row.

## Send your own instructions

Tell your coordinator what you want a thread to do. Once you approve the wording, the coordinator runs:

`send.py --from You --to <thread> --kind directive --subject "..." --body "..."`

The directive lands in the `from you` folder and is delivered with the thread's next wake. You can run that command yourself too.

## Test it

Double-click `Send a test ping.cmd` while the dispatch is running. Each thread is woken and asked to reply with a "pong". The replies show in `STATUS.md` under "Last ping reply".

## Pause

- **Everything:** create a file named `PAUSE` in this folder, or run `dispatch.py pause`.
- **One thread:** create `PAUSE_<NAME>` (for example `PAUSE_BUILDER`), or run `dispatch.py pause Builder`.
- **Undo:** `dispatch.py resume` (or `resume Builder`), or rename the file.

Messages keep arriving while a thread is paused, and they're delivered when you resume. Nothing pauses on its own: you decide when work stops.

## Settings: `dispatch\config.json`

| Setting | What it does | Default |
| --- | --- | --- |
| `threads` | Each thread: its name, `kind` (`codex` or `claude_cloud`), its id (`thread_id` or `session`), and an optional `role` line included in every wake | none |
| `settle_seconds` | Wait after the newest message, so messages sent together arrive together | 30 |
| `batch_seconds` | Wake a thread at most this often (to spare an expensive model). Also settable per thread | 0 (off) |
| `reply_wait_hours` | Wake a thread again if it hasn't replied after this long. Also settable per thread | 6 |
| `retry_after_failure_seconds` | Wait before retrying a wake that failed | 300 |
| `directive_hold_seconds` | Let your directives ride along with a thread's next wake for up to this long before waking it themselves | 0 |
| `start_check_minutes` | Minutes after a wake before the dispatch checks that a Codex thread started (0 turns the check off) | 10 |
| `start_open_minutes` | Minutes after a wake with no sign of a start before the dispatch opens the Codex thread itself, once per wake. The Codex window may come to the front (0 turns it off) | 2 |
| `busy_seconds` | A Codex thread's session file must be quiet this long before the thread is woken (0 turns the gate off) | 180 |
| `unconfirmed_release_minutes` | How long a wake that never shows up in the thread's session file holds back the next one | 60 |
| `codex_sessions` | Codex's sessions folder, used by the three settings above. Blank means `%CODEX_HOME%\sessions`, or else `%USERPROFILE%\.codex\sessions` | blank |
| `toasts` | Windows notifications | true |
| `brand`, `show_credit` | The name shown in wakes and reports, and the Amato Consulting credit line | "Amato Consulting Dispatch", true |

Changes take effect on the next cycle (within 30 seconds). You're welcome to rename this folder and to set `show_credit` to `false`.

## Privacy and limitations

- It never deletes anything. Messages are archived in `mail\sent` and `mail\rejected`, and pause flags you lift are moved to `state\old flags`.
- It does not store API credentials or make direct model API calls. It filters a defined list of provider environment variables before launching the existing CLI clients; those clients may consume subscription, quota or configured provider usage.
- It wakes only the threads listed in `config.json`, and only when one has a message waiting, a reply is overdue, or you send a test ping.
- It doesn't poll your usage or pause work by itself.
- For configured Codex threads, it reads session file metadata and scans bytes for its own wake marker. The optional thread-list command reads the first line for the working folder. It does not extract or retain conversation content from those reads.
- It refuses to run inside a Codex thread.

**Trust model.** Use a dedicated folder shared only with trusted local users and agents. Mail, state, and references are ordinary files, not encrypted by Dispatch; sender labels and directive validation are not an authentication or isolation boundary. Do not put credentials or private client information in messages, and do not connect untrusted agents.

Run only in a separate configured runtime folder, outside the public checkout. Do not commit runtime contents or configured thread IDs.

## Requirements

- Windows 10 or 11, with Python 3.8 or later.
- For Codex threads: the Codex app, open and signed in. The threads must be Codex-mode threads; ChatGPT conversations can't be woken.
- For Claude cloud sessions: Claude Code's native command line (`claude.exe`), signed in. Each session must also be linked to this PC with this folder connected, so it can read its messages and reply.

## Who made it

Hunter Amato at Amato Consulting. It is source-available under the PolyForm Noncommercial License 1.0.0 (the `LICENSE` file in this folder): free to use, study and change for noncommercial purposes. Using it in a business needs a commercial license; ask at amatoconsulting.ai. If you want a dispatch shaped to your team, or help with other agent workflows, see [amatoconsulting.ai](https://amatoconsulting.ai).
