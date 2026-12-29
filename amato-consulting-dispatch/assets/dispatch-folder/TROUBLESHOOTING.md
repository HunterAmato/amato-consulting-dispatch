# Troubleshooting: Amato Consulting Dispatch

*From Amato Consulting, free for noncommercial use | amatoconsulting.ai*

Months of running dispatch systems like this one, day and night, produced the fixes below. Start with `STATUS.md`: its Problems line names any thread that can't be woken, with the last error. `state\events.jsonl` has a line for everything else. Each entry gives the symptom, the cause, and the fix.

## Wakes that fail

**`OAuth access token has been revoked` (a Claude session)**
- **Cause:** the Claude Code login on this PC lapsed. It can happen without warning, and sometimes clears by itself on the next try.
- **Fix:** the dispatch retries after 5 minutes. If the retry fails too, open a terminal and run `claude`, then `/login`. The next retry picks the login up.

**`no rollout found for thread id` (a Codex thread)**
- **Cause:** `codex queue` reaches only threads created in the Codex app's Codex mode. A ChatGPT conversation, or a mistyped id, gives this error.
- **Fix:** check the id. Codex-mode ids are version-7 UUIDs (`check` warns about any other kind). The thread can read its own id from `CODEX_THREAD_ID`.

**`Codex executable not found`**
- **Cause:** the Codex app isn't installed, or its bundled command line moved after an update.
- **Fix:** find it in PowerShell with `Get-ChildItem "$env:LOCALAPPDATA\OpenAI\Codex\bin" -Recurse -Filter codex.exe`. Put the full path in that thread's `exe`, or set `exe` back to `"auto"`.

**`Claude Code command line not found`, or "Use the native claude.exe"**
- **Cause:** the dispatch needs Claude Code's native `claude.exe`. A script wrapper (for example an npm `claude.cmd`) doesn't return the confirmation the dispatch checks for.
- **Fix:** install the native command line and sign in, or set `exe` to its full path. It usually lives in `%USERPROFILE%\.local\bin\claude.exe`.

**`failed` with some other Codex or Claude error**
- **The Codex app is closed:** open it. The dispatch retries every 5 minutes.
- **The command line changed after an update:** run `codex queue --help`, or `claude --help`, and compare the options with `CodexQueue.wake` or `ClaudeCloud.wake` in `dispatch.py`.

**`uncertain` (a timeout)**
- **Cause:** the app took too long to accept the wake, so the dispatch can't tell whether it arrived. It doesn't resend it.
- **Fix:** check the thread. If it never got the wake, the dispatch repeats the wake after `reply_wait_hours`, or you can send a test ping.

## Wakes that arrive but get no reply

**"`<thread>` has not started" (a notification, or a line in STATUS.md's Problems)**
- **Cause:** the Codex app accepted the wake, but the thread hasn't picked it up. A Codex thread that hasn't been opened in the app for a while stops taking queued wakes until someone opens it. This happens most after the PC restarts, and to threads that sat idle for hours.
- **How the dispatch knows:** Codex adds to each thread's session file (`%USERPROFILE%\.codex\sessions\...\rollout-...-<thread id>.jsonl`) as soon as the thread starts work. If that file hasn't changed 10 minutes after a wake, the dispatch flags the thread once for that wake.
- **Fix:** open that thread in the Codex app; clicking on it is enough. It takes the waiting wake within a minute, and the flag clears. The dispatch will already have tried once, 2 minutes after the wake, unless `start_open_minutes` is `0`; look for `thread_opened` in the log.
- **Settings:** `start_check_minutes` in `config.json` sets the wait (0 turns the check off). If Codex keeps its sessions somewhere unusual, put that folder in `codex_sessions`. `check` shows a WARN line for a Codex thread whose session file it can't find; wakes still work, but the dispatch can't tell whether that thread started.

**After the PC restarts**
- Open the Codex app and click on each Codex thread once, then start the dispatch. Wakes queued before the restart are kept, and an opened thread runs them.

**A thread shows `(n unanswered)` in STATUS.md**
- **Codex: the thread isn't loaded.** `codex queue` stores a message even for a thread the app hasn't loaded, but the app runs queued messages only for loaded threads. A thread that hasn't been opened in the app for a while can sit on its wakes until someone opens it; the "has not started" notification above usually comes first. Open the thread in the Codex app.
- **The app is closed, or the PC slept.** Open the app; a held wake runs when it does.
- **The thread ran but didn't reply with `send.py`.** Look in its chat. It may need reminding to read `THREAD RULES.md`. A thread that wrote a message by hand finds it in `mail\rejected\` with a reason.
- **A Claude cloud session can't reach the folder.** It must be linked to this PC with the dispatch folder connected; otherwise it can't read its messages or run `send.py`. Link it, then send a test ping.

**`queued` but nothing happens**
- **What `queued` means:** the app accepted the wake. It doesn't prove the thread acted on it; the thread's reply does.

## Messages that wait before a wake goes out

**STATUS.md shows "(held: the thread is mid-run; one wake when it goes quiet)"**
- **Cause:** none; this is the dispatch working. Dispatch interprets a readable session file written in the last 3 minutes as busy, because wakes queued into running threads can be lost or pile up. If the file is missing, unreadable, or the gate is disabled, this heuristic cannot enforce the hold.
- **What happens next:** everything that arrived goes to the thread in one wake once the file has been quiet for `busy_seconds` (180).
- **Settings:** `busy_seconds` in `config.json`; 0 turns the gate off.

**STATUS.md shows "(held: wake #N is still waiting in Codex)"**
- **Cause:** the dispatch sent wake #N, and its first line hasn't appeared in the thread's session file, so the thread hasn't taken it yet. Codex holds at most one waiting wake per thread, so the next one waits behind it.
- **Fix:** usually the thread isn't loaded. Open it in the Codex app; it takes the waiting wake, and the hold clears on the next cycle (`wake_started` in the log).
- **If the thread did work but the wake never shows up:** the dispatch lets it go after `unconfirmed_release_minutes` (60) with the session file quiet, logs `wake_unconfirmed`, and sends the next wake.

**The Codex window comes to the front by itself**
- **Cause:** auto-open. Codex unloads a thread that has been idle, and a queued wake runs only once the thread is loaded. Two minutes after a wake with nothing written to the thread's session file, the dispatch opens the thread itself through the Codex app's own link, once for that wake, and logs `thread_opened`.
- **Fix:** nothing is wrong. To stop it, set `start_open_minutes` to `0` in `config.json`. You then open a stalled thread yourself when the "has not started" notification arrives.

**A Codex thread keeps needing to be opened by hand**
- **Cause:** auto-open is off (`start_open_minutes` is `0`), or the open didn't work. The log shows `thread_opened` with `ok` false and the reason.
- **Fix:** set `start_open_minutes` back to `2`. If the log shows a failed open, check that the Codex app is installed and that `codex://` links open it.

## The dispatch itself

**The dispatch isn't running (STATUS.md stops updating)**
- **The window was closed, or the PC restarted.** After a restart, open each Codex thread in the Codex app first (see "After the PC restarts" above). Then double-click `Start Amato Consulting Dispatch.cmd`. To survive restarts, run `Start at sign-in (optional).cmd`, and put the Codex app (and the Claude app, if you use it) in the Startup folder too (Win+R, `shell:startup`).
- **Windows Update restarted the PC overnight.** Updates restart a PC outside its active hours, and nothing resumes until someone signs in. During a long run:
  - pause updates (Settings, Windows Update, Pause updates);
  - turn on "Use my sign-in info to automatically finish setting up after an update" (Settings, Accounts, Sign-in options), so Windows signs back in and your Startup items start.

**"Another dispatch holds the lock"**
- **Cause:** only one dispatch runs per folder. After one stops, its lock lasts up to 3 minutes.
- **Fix:** the launcher retries every 60 seconds by itself. If two windows are open, close one.

**A change to the code hasn't taken effect**
- **Cause:** `config.json` is read every cycle, so a settings change applies within 30 seconds. The program's code is loaded once, when it starts, so a code change waits for a restart.
- **Fix:** restart the dispatch. Close the window and double-click `Start Amato Consulting Dispatch.cmd`, or have your coordinator hand the lock over (`COORDINATOR.md`, "Restarting it without touching the window").

**A lock hand-over was written, and nothing restarted**
- **How to tell:** more than 6 minutes later, `state\dispatch.lock` still holds the hand-over entry, not a process number.
- **Cause:** the hand-over stops the running dispatch, and the launcher window starts the new one. If that window was closed, or the dispatch was started some other way, nothing is left to start it.
- **Fix:** double-click `Start Amato Consulting Dispatch.cmd`. Leave the lock file alone; it goes stale by itself after 3 minutes.

**"the dispatch stopped unexpectedly" in the window**
- **Cause:** the launcher restarts the dispatch after 30 seconds. The error is in `state\events.jsonl` (`cycle_error`), and a single failed cycle never stops the loop.
- **Fix:** if it repeats, run `python dispatch\dispatch.py once` in a terminal to see the full error.

**`PermissionError`, or a file that won't swap**
- **Cause:** another program had a file open: antivirus, the search indexer, or a sync client. The dispatch retries every file swap for about 6 seconds, which covers almost every case.
- **Fix:** keep the dispatch folder out of OneDrive, Dropbox and other synced folders.

**Your antivirus flags it**
- **What it does:** the dispatch is plain Python, started by a visible `.cmd` window. It uses no hidden PowerShell and never bypasses the execution policy (an earlier PowerShell relay was quarantined repeatedly for exactly those). Its only use of PowerShell is a short notification command.
- **Fix:** if a scanner still blocks it, restore the file from quarantine yourself. Whether to add an exclusion is your call.

**`config.json` errors (the dispatch won't start, or `check` names config.json)**
- **Cause:** usually a missing or extra comma, or a single backslash in a path (write `\\`).
- **Fix:** `check` names the problem. In PowerShell, `Get-Content dispatch\config.json -Raw | ConvertFrom-Json` shows the exact place.

**Python not found**
- **Fix:** install Python 3.8 or later from python.org and tick "Add python.exe to PATH", or run `winget install -e --id Python.Python.3.12`. A stray `python` that opens the Microsoft Store is Windows' placeholder, not Python. To use a specific Python, put its full path on the first line of `dispatch\python.txt`.

## Messages

**A message was rejected**
- **Where to look:** it's in `mail\rejected\<sender>\`, with a `.reason.txt` beside it, and the sender is told at once.
- **Fix:** send it again with `send.py`; never hand-write the JSON.

**A message woke the wrong thread**
- **Fix:** create `PAUSE` at once, fix the id in `config.json`, run `check`, ping the threads, then resume.

**Threads keep waking each other for nothing**
- **Cause:** acknowledgement loops ("thanks", "got it").
- **Fix:** remind them of `THREAD RULES.md`. A message must carry work, a question, an answer or a decision; otherwise they end with `done`.

**A thread on an expensive model wakes too often**
- **Fix:** give it `batch_seconds` (for example 600), so its messages collect and arrive together. Test pings and rejections still go at once. Don't add automatic pauses based on usage: you decide when work stops.

## Slow or odd behaviour

**Everything runs slowly at times**
- **Cause:** two heavy jobs on one PC slow each other. For example, a test suite run by one thread while you, or another tool, do heavy work. One build saw its test suite run at half speed overnight for this kind of reason.
- **Fix:** schedule the heavy jobs apart.

**Times look off by hours**
- **Why:** the dispatch stores times in UTC and shows your PC's local time in `STATUS.md`. Compare like with like.

**Two projects, two dispatches**
- **Fix:** give each project its own folder and config, and never put one thread id in both.
