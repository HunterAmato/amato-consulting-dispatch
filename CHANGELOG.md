# Changelog

## 1.2

Carried over from the dispatcher Amato Consulting runs in-house.

**License:** PolyForm Noncommercial License 1.0.0. Free for noncommercial use; commercial use needs a separate license from Amato Consulting. `LICENSE` now ships in the repository and in the dispatch folder itself.

- **Busy-thread gate.** When a readable Codex session file shows recent activity, or an earlier wake is unconfirmed, Dispatch holds and batches new messages until the configured quiet period (`busy_seconds`, 180 by default). `STATUS.md` shows "(held: ...)" with the reason. If session metadata is unavailable or the gate is disabled, that protection is not enforced.
- **A waiting wake is confirmed by its first line.** The dispatch searches the thread's session file, from where the file ended when the wake was sent, for that wake's first line. It picks up where the last look stopped, so a long turn can't hide the line. A wake that never shows up is let go after `unconfirmed_release_minutes` (60).
- **A stalled Codex thread is opened for you.** Two minutes after a wake that hasn't started (`start_open_minutes`), the dispatch opens the thread through the Codex app's own link, once per wake, so an unloaded thread doesn't sit on its work. On by default. The Codex window may come to the front; set `start_open_minutes` to `0` to turn it off.
- **A batched wake can't be put off forever** by a steady trickle of new messages.
- **Restart without touching the window.** The lock hand-over is now documented step by step in `COORDINATOR.md` and the skill, and covered by the self-test. The mechanism was already in 1.1.
- **Operations manual.** `COORDINATOR.md` gains "Why is a thread idle?", "Changing the code" and the restart procedure; `TROUBLESHOOTING.md` gains the held-message, code-change and hand-over entries.
- **Self-test:** 86 checks, up from 63. The Windows fixture uses explicit bytes so the recorded wake offset is independent of platform newline translation. The public package includes a clear trust model, accurate CLI credential-filtering language, and Git safeguards for runtime artifacts and exact asset bytes.

New settings: `busy_seconds`, `unconfirmed_release_minutes`, `start_open_minutes`. A 1.1 `config.json` works unchanged; the new settings take their defaults, which turns auto-open on. Add `"start_open_minutes": 0` to keep it off.

## 1.1

Initial public-package version.
