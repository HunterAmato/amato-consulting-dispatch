# Amato Consulting Dispatch

*From Amato Consulting | source-available, free for noncommercial use | [amatoconsulting.ai](https://amatoconsulting.ai)*

Your AI agent threads pass work to each other through a folder, and the dispatch wakes each thread when something is waiting for it. You stop being the copy-paste layer between them: no relaying prompts from one chat to another, and no checking every few minutes whether an agent has finished.

It works with **Codex app threads** and **Claude Code cloud sessions**, on **Windows**. It is one Python program, standard library only, with a self-test of 86 checks.

## How it works

```
 Builder (Codex thread)                         Reviewer (Claude cloud session)
        |                                                  ^
        | send.py: a small JSON file                       | woken with a note
        v                                                  | listing what is waiting
   mail\outbox\Builder\  -->  dispatch.py  -->  mail\inbox\Reviewer\
                               checks, archives,
                               settles 30 s, wakes
```

1. A thread sends a message with `send.py`. The message is a small file in its outbox.
2. The dispatch checks it, archives it, and puts a copy in the recipient's inbox.
3. About 30 seconds after the last message arrives, it wakes the recipient: a Codex thread through `codex queue`, a Claude cloud session through `claude -p ... --cloud`.
4. The recipient reads the messages, does the work, and replies the same way.

It uses the Codex and Claude command-line clients with their existing sign-ins. Dispatch does not store API credentials or make direct model API calls. It strips a defined list of known provider credential and endpoint environment variables before launching these clients; other variables are not guaranteed to be removed. The clients may consume the user's subscription, quota or configured provider usage.

## What is in this repository

| Path | What it is |
| --- | --- |
| `amato-consulting-dispatch/SKILL.md` | An agent skill: nine steps an AI agent follows to set the dispatch up on your PC with your consent at each one, and the manual for running it afterward |
| `amato-consulting-dispatch/assets/dispatch-folder/` | The dispatch itself: the program, its launchers, and its guides |
| `amato-consulting-dispatch/assets/MANIFEST.txt` | SHA-256 of every shipped file |
| `CHANGELOG.md` | What changed in each version |

## Install

**With an agent (recommended).** Give the `amato-consulting-dispatch` folder to an agent that supports skills and can write files on your PC, and ask it to set up the dispatch. It explains what it will do, asks before it does it, creates the threads with you, and sends a test ping to each.

**By hand.**

1. Copy `amato-consulting-dispatch/assets/dispatch-folder/` to a folder of your own, outside OneDrive or any other synced folder.
2. Double-click `Check the setup.cmd`. The self-test should end with "0 failed".
3. Add your threads to `dispatch\config.json` (the folder's `README.md` shows the format).
4. Double-click `Start Amato Consulting Dispatch.cmd`, then `Send a test ping.cmd`.

Requirements: Windows 10 or 11, Python 3.8 or later, the Codex app for Codex threads, and Claude Code's native `claude.exe` for Claude cloud sessions.

## Design rules

- **Wakes are request-driven.** A thread is woken only when a message waits for it, a reply is overdue, or you send a test ping. No idle or status-only nudges.
- **Busy-thread gate.** When a readable Codex session file has changed within the configured quiet period, Dispatch holds new wakes and batches work. It also tracks one unconfirmed queued wake. This is a file-activity heuristic, not a guarantee of thread idleness; if the file is unavailable or the gate is disabled, Dispatch cannot enforce the hold.
- **A stalled thread is opened, not left.** Codex unloads idle threads. If a woken thread hasn't started after 2 minutes, the dispatch opens it in the Codex app, once per wake. The Codex window may come to the front; one setting turns this off.
- **You decide when work pauses.** There is no usage polling and no automatic pause or resume.
- **Nothing is deleted.** Messages are archived, and retired flags are moved aside.
- **Known provider variables are filtered** from launched CLI environments; no direct model API calls.
- **Standard-library Python,** no regular expressions, and one file you can read in a sitting.

## What it reads

The messages your threads send through its own folder. For a configured Codex thread it checks session file metadata (name, size and time), and scans bytes written since a wake was sent for that wake's marker. The optional thread-list command reads the first line to recover the working folder. It does not extract or retain conversation content from those reads.

**Trust model.** Use a dedicated folder shared only with trusted local users and agents. Mail, state, and references are ordinary files, not encrypted by Dispatch; sender labels and directive validation are not an authentication or isolation boundary. Do not put credentials or private client information in messages, and do not connect untrusted agents.

**Keep your runtime separate from this repository.** Copy the dispatch folder before configuring it. Never commit a configured thread list, runtime messages, logs or state. The provided config is an empty template.

## Test it

```
python amato-consulting-dispatch/assets/dispatch-folder/dispatch/selftest.py
```

The self-test runs the dispatch against fake threads in a temporary folder. It wakes nothing real and changes nothing outside that folder.

## Who made it

Hunter Amato at Amato Consulting. If you want a dispatch shaped to your team, or help with other agent workflows, see [amatoconsulting.ai](https://amatoconsulting.ai).

## License

Amato Consulting Dispatch is source-available under the [PolyForm Noncommercial License 1.0.0](https://polyformproject.org/licenses/noncommercial/1.0.0). The full text is in [`LICENSE`](LICENSE).

- **Noncommercial use is free.** You may download, study, change and use it for any noncommercial purpose, including personal projects, research, and use by charities, schools and public bodies.
- **Commercial use needs a separate license.** To use Dispatch in or for a business, contact Amato Consulting at [amatoconsulting.ai](https://amatoconsulting.ai).
- **It is not open source.** This source-available license permits its defined noncommercial uses and does not grant a general commercial-use license.
- **Keep the notice.** Copies must carry the license terms, or their URL, and the line `Required Notice: Copyright 2026 Amato Consulting (https://amatoconsulting.ai)`.

Dispatch uses the Python standard library only. It bundles no third-party code.
