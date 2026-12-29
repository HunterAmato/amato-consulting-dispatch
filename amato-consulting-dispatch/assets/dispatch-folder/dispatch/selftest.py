"""Amato Consulting Dispatch: self-test.

From Amato Consulting (amatoconsulting.ai). Copyright 2026 Amato Consulting.
Source-available under the PolyForm Noncommercial License 1.0.0 (see LICENSE): free to use, study and change for noncommercial
purposes. Commercial use needs a separate license: amatoconsulting.ai.

Runs the dispatch against fake threads in a temporary folder. It wakes nothing real and changes nothing outside
that temporary folder. Run it after any change:  python selftest.py
Prints PASS or FAIL for each check and exits 0 only when every check passes.
"""
import io
import json
import os
import shutil
import sys
import tempfile
import time
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import dispatch as D  # noqa: E402
import messages as M  # noqa: E402
import send as S  # noqa: E402

RESULTS = []


def check(name, condition, detail=''):
    RESULTS.append((name, bool(condition)))
    print('%s  %s%s' % ('PASS' if condition else 'FAIL', name, ('  (' + detail + ')') if detail and not condition else ''))


class FakeThread:
    def __init__(self, results=None):
        self.texts, self.results = [], list(results or [])

    def wake(self, text):
        self.texts.append(text)
        return self.results.pop(0) if self.results else ('queued', '')

    def open(self):
        self.opened = getattr(self, 'opened', 0) + 1
        return True, ''


class Clock:
    def __init__(self):
        self.t = time.time() + 10

    def __call__(self):
        return self.t

    def advance(self, seconds):
        self.t += seconds


def make_root(threads, **extra):
    root = Path(tempfile.mkdtemp(prefix='acd-selftest-'))
    (root / 'dispatch').mkdir()
    cfg = {'schema': 1, 'threads': threads, 'toasts': True}
    cfg.update(extra)
    (root / 'dispatch' / 'config.json').write_text(json.dumps(cfg), encoding='utf-8')
    return root


def quiet(fn, *args, **kwargs):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = fn(*args, **kwargs)
    return code, out.getvalue(), err.getvalue()


THREADS = {
    'Builder': {'kind': 'codex', 'thread_id': '019b2c3d-4e5f-7a6b-8c7d-9e0f1a2b3c4d', 'role': 'Writes the code.'},
    'Reviewer': {'kind': 'claude_cloud', 'session': 'session_01ABCDEF'},
}


def dispatcher(root, clock, fakes, toasts):
    return D.Dispatcher(root=root, adapters=fakes, clock=clock, notifier=lambda t, b: toasts.append((t, b)))


def send(root, *args):
    code, out, err = quiet(S.main, list(args), root=root)
    return code, out.strip(), err


def main():
    roots = []
    try:
        # ---- the message format
        check('valid thread names', M.valid_name('Builder') and M.valid_name('qa-2') and not M.valid_name('You')
              and not M.valid_name('2nd') and not M.valid_name('has space') and not M.valid_name('all'))
        msg = M.build('Builder', 'Reviewer', 'handoff', 'Ready')
        check('a well-formed message passes', M.check(msg, 'Builder', ['Builder', 'Reviewer']) == [])
        bad = M.build('Builder', 'Builder', 'handoff', 'To myself')
        check('a thread cannot message itself', M.check(bad, 'Builder', ['Builder', 'Reviewer']) != [])
        forged = M.build('Reviewer', 'Builder', 'handoff', 'Forged')
        check('from must match the outbox', M.check(forged, 'Builder', ['Builder', 'Reviewer']) != [])
        check('a thread cannot send a directive', M.check(M.build('Builder', 'Reviewer', 'directive', 'x'),
                                                          'Builder', ['Builder', 'Reviewer']) != [])

        # ---- config
        root = make_root({'has space': {'kind': 'codex', 'thread_id': 'x'}})
        roots.append(root)
        try:
            D.Dispatcher(root=root, adapters={})
            check('an invalid thread name in config is refused', False)
        except ValueError:
            check('an invalid thread name in config is refused', True)

        # ---- send, deliver, settle, first wake
        root = make_root(THREADS)
        roots.append(root)
        clock, toasts = Clock(), []
        fakes = {'Builder': FakeThread(), 'Reviewer': FakeThread()}
        code, path, err = send(root, '--from', 'Builder', '--to', 'Reviewer', '--kind', 'handoff',
                               '--subject', 'Login page ready', '--body', 'See the file.', '--refs', 'C:\\x\\login.html')
        check('send.py writes a checked message', code == 0 and Path(path).is_file(), err)
        code, _, err = send(root, '--from', 'Builder', '--to', 'Nobody', '--kind', 'handoff', '--subject', 'x')
        check('send.py refuses an unknown recipient', code == 2 and 'Not sent' in err)
        code, _, err = send(root, '--from', 'Stranger', '--to', 'Builder', '--kind', 'handoff', '--subject', 'x')
        check('send.py refuses an unknown sender', code == 2)
        d = dispatcher(root, clock, fakes, toasts)
        d.cycle()
        check('the message is archived and copied to the inbox',
              (root / 'mail' / 'sent' / 'Builder' / Path(path).name).is_file()
              and (root / 'mail' / 'inbox' / 'Reviewer' / Path(path).name).is_file()
              and not Path(path).exists())
        check('no wake inside the settle window', fakes['Reviewer'].texts == [])
        clock.advance(31)
        d = dispatcher(root, clock, fakes, toasts)
        d.cycle()
        text = fakes['Reviewer'].texts[0] if fakes['Reviewer'].texts else ''
        check('the recipient is woken after the settle window', len(fakes['Reviewer'].texts) == 1)
        check('the wake names the brand and the credit', D.DEFAULT_BRAND in text and D.CREDIT in text)
        check('the first wake points to THREAD RULES.md', 'THREAD RULES.md' in text)
        check('the wake lists the message file and subject', 'Login page ready' in text and 'inbox' in text)
        check('the wake shows how to reply with send.py', 'send.py' in text and '--from Reviewer' in text)
        st = json.loads((root / 'state' / 'state.json').read_text(encoding='utf-8'))
        check('the wake is outstanding until the thread replies', st['threads']['Reviewer']['outstanding'] is not None)
        check('STATUS.md is written with the brand', D.DEFAULT_BRAND in (root / 'STATUS.md').read_text(encoding='utf-8'))

        # ---- reply, done, notes riding along
        send(root, '--from', 'Reviewer', '--to', 'Builder', '--kind', 'note', '--subject', 'FYI only')
        send(root, '--from', 'Reviewer', '--to', 'Dispatcher', '--kind', 'done', '--subject', 'Nothing else')
        clock.advance(60)
        d = dispatcher(root, clock, fakes, toasts)
        d.cycle()
        st = json.loads((root / 'state' / 'state.json').read_text(encoding='utf-8'))
        check('a reply answers the outstanding wake', st['threads']['Reviewer']['outstanding'] is None)
        check('a note alone wakes nobody', fakes['Builder'].texts == [])
        send(root, '--from', 'Reviewer', '--to', 'Builder', '--kind', 'request', '--subject', 'Fix the header')
        clock.advance(60)
        d = dispatcher(root, clock, fakes, toasts)
        d.cycle()
        clock.advance(31)
        d = dispatcher(root, clock, fakes, toasts)
        d.cycle()
        btext = fakes['Builder'].texts[0] if fakes['Builder'].texts else ''
        check('a waking message brings the waiting note with it', 'FYI only' in btext and 'Fix the header' in btext)
        check('the thread\'s role is in its wake', 'Writes the code.' in btext)

        # ---- questions for the person
        send(root, '--from', 'Builder', '--to', 'You', '--kind', 'question_for_you', '--subject', 'Which logo?')
        clock.advance(60)
        d = dispatcher(root, clock, fakes, toasts)
        d.cycle()
        for_you = (root / 'FOR YOU.md').read_text(encoding='utf-8') if (root / 'FOR YOU.md').exists() else ''
        check('a question for you lands in FOR YOU.md', 'Which logo?' in for_you)
        check('a question for you raises a notification', any('Which logo?' in b for _, b in toasts))

        # ---- the person's directive
        code, upath, err = send(root, '--from', 'You', '--to', 'Reviewer', '--kind', 'directive',
                                '--subject', 'Check the mobile layout too')
        check('a directive is written to the "from you" folder', code == 0 and 'from you' in upath, err)
        clock.advance(60)
        d = dispatcher(root, clock, fakes, toasts)
        d.cycle()
        clock.advance(31)
        d = dispatcher(root, clock, fakes, toasts)
        d.cycle()
        check('a directive wakes its thread', any('Check the mobile layout too' in t for t in fakes['Reviewer'].texts))

        # ---- rejection
        outbox = root / 'mail' / 'outbox' / 'Reviewer'
        outbox.mkdir(parents=True, exist_ok=True)
        broken = outbox / 'broken.json'
        broken.write_text('{"not": "a message"}', encoding='utf-8')
        os.utime(broken, (clock() - 10, clock() - 10))
        before = len(fakes['Reviewer'].texts)
        d = dispatcher(root, clock, fakes, toasts)
        d.cycle()
        check('a malformed message is moved to rejected with a reason',
              (root / 'mail' / 'rejected' / 'Reviewer' / 'broken.json.reason.txt').is_file()
              and (root / 'mail' / 'rejected' / 'Reviewer' / 'broken.json').is_file())
        check('the sender is told at once', len(fakes['Reviewer'].texts) == before + 1
              and 'rejected' in fakes['Reviewer'].texts[-1])

        # ---- duplicate ids
        dup = json.loads((root / 'mail' / 'sent' / 'Builder' / Path(path).name).read_text(encoding='utf-8'))
        target = root / 'mail' / 'outbox' / 'Builder' / 'dup.json'
        M.write_json_atomic(target, dup)
        os.utime(target, (clock() - 10, clock() - 10))
        d = dispatcher(root, clock, fakes, toasts)
        d.cycle()
        check('a reused message id is rejected', (root / 'mail' / 'rejected' / 'Builder' / 'dup.json').is_file())

        # ---- failures, hints and the retry wait
        root = make_root(THREADS)
        roots.append(root)
        clock, toasts = Clock(), []
        revoked = 'exit 1: Error: failed to send message to cloud session x: OAuth access token has been revoked. (HTTP 401)'
        fakes = {'Builder': FakeThread(), 'Reviewer': FakeThread([('failed', revoked), ('queued', '')])}
        send(root, '--from', 'Builder', '--to', 'Reviewer', '--kind', 'question', '--subject', 'Which API?')
        clock.advance(40)
        d = dispatcher(root, clock, fakes, toasts)
        d.cycle()
        clock.advance(31)
        d = dispatcher(root, clock, fakes, toasts)
        d.cycle()
        st = json.loads((root / 'state' / 'state.json').read_text(encoding='utf-8'))
        check('a failed wake is counted and kept for retry',
              st['threads']['Reviewer']['fail_count'] == 1 and len(st['threads']['Reviewer']['pending']) == 1)
        check('the failure notice carries the known fix', any('/login' in b for _, b in toasts))
        check('STATUS.md names the problem', 'cannot be woken' in (root / 'STATUS.md').read_text(encoding='utf-8'))
        clock.advance(60)
        d = dispatcher(root, clock, fakes, toasts)
        d.cycle()
        check('no retry before the wait after a failure', len(fakes['Reviewer'].texts) == 1)
        clock.advance(300)
        d = dispatcher(root, clock, fakes, toasts)
        d.cycle()
        st = json.loads((root / 'state' / 'state.json').read_text(encoding='utf-8'))
        check('the retry delivers and clears the failure',
              len(fakes['Reviewer'].texts) == 2 and st['threads']['Reviewer']['fail_count'] == 0)

        # ---- an overdue reply is re-woken
        clock.advance(6 * 3600 + 1)
        d = dispatcher(root, clock, fakes, toasts)
        d.cycle()
        d = dispatcher(root, clock, fakes, toasts)
        d.cycle()
        check('an unanswered wake is repeated after reply_wait_hours',
              len(fakes['Reviewer'].texts) == 3 and 'This repeats wake' in fakes['Reviewer'].texts[-1])

        # ---- pause and resume (moved aside, never deleted)
        root = make_root(THREADS)
        roots.append(root)
        clock, toasts = Clock(), []
        fakes = {'Builder': FakeThread(), 'Reviewer': FakeThread()}
        quiet(D.main, ['pause', 'Reviewer'], root=root)
        send(root, '--from', 'Builder', '--to', 'Reviewer', '--kind', 'request', '--subject', 'While paused')
        clock.advance(40)
        d = dispatcher(root, clock, fakes, toasts)
        d.cycle()
        clock.advance(40)
        d = dispatcher(root, clock, fakes, toasts)
        d.cycle()
        check('a paused thread is not woken', fakes['Reviewer'].texts == [] and (root / 'PAUSE_REVIEWER').exists())
        quiet(D.main, ['resume', 'Reviewer'], root=root)
        check('resume moves the flag aside', not (root / 'PAUSE_REVIEWER').exists()
              and any((root / 'state' / 'old flags').iterdir()))
        d = dispatcher(root, clock, fakes, toasts)
        d.cycle()
        check('work waiting during a pause is delivered after it', len(fakes['Reviewer'].texts) == 1)

        # ---- test pings
        code, out, _ = quiet(D.main, ['ping', 'all'], root=root)
        check('ping queues a request for the running loop', code == 0 and any((root / 'state' / 'requests').glob('*.json')))
        clock.advance(5)
        send(root, '--from', 'Reviewer', '--to', 'Dispatcher', '--kind', 'done', '--subject', 'done')
        clock.advance(5)
        d = dispatcher(root, clock, fakes, toasts)
        d.cycle()
        check('a ping wakes each thread at once', any('test ping' in t for t in fakes['Builder'].texts)
              and any('test ping' in t for t in fakes['Reviewer'].texts))
        check('the ping tells the thread exactly how to reply', 'pong' in fakes['Builder'].texts[-1])
        send(root, '--from', 'Builder', '--to', 'Dispatcher', '--kind', 'pong', '--subject', 'pong')
        clock.advance(5)
        d = dispatcher(root, clock, fakes, toasts)
        d.cycle()
        st = json.loads((root / 'state' / 'state.json').read_text(encoding='utf-8'))
        check('a pong is recorded', st['threads']['Builder']['last_pong'] > 0)

        # ---- batching for a thread whose usage you want to spare
        root = make_root({'Builder': THREADS['Builder'], 'Reviewer': dict(THREADS['Reviewer'], batch_seconds=600)})
        roots.append(root)
        clock, toasts = Clock(), []
        fakes = {'Builder': FakeThread(), 'Reviewer': FakeThread()}
        send(root, '--from', 'Builder', '--to', 'Reviewer', '--kind', 'question', '--subject', 'One')
        clock.advance(120)
        d = dispatcher(root, clock, fakes, toasts)
        d.cycle()
        check('a batched thread waits for its batch window', fakes['Reviewer'].texts == [])
        clock.advance(600)
        d = dispatcher(root, clock, fakes, toasts)
        d.cycle()
        check('the batch is delivered when the window closes', len(fakes['Reviewer'].texts) == 1)

        # ---- the credit can be switched off
        root = make_root(THREADS, show_credit=False)
        roots.append(root)
        clock, toasts = Clock(), []
        fakes = {'Builder': FakeThread(), 'Reviewer': FakeThread()}
        send(root, '--from', 'Builder', '--to', 'Reviewer', '--kind', 'handoff', '--subject', 'x')
        clock.advance(40)
        d = dispatcher(root, clock, fakes, toasts)
        d.cycle()
        clock.advance(31)
        d = dispatcher(root, clock, fakes, toasts)
        d.cycle()
        check('show_credit false removes the credit line', fakes['Reviewer'].texts
              and D.CREDIT not in fakes['Reviewer'].texts[0]
              and D.CREDIT not in (root / 'STATUS.md').read_text(encoding='utf-8'))

        # ---- the lock, the loop and the setup check
        root = make_root(THREADS)
        roots.append(root)
        (root / 'state').mkdir(parents=True, exist_ok=True)
        (root / 'state' / 'dispatch.lock').write_text(json.dumps({'pid': -1}), encoding='utf-8')
        check('a second dispatch is refused while the lock is fresh', D.take_lock(root) is False)
        calls = []

        def boom():
            calls.append(1)
            raise RuntimeError('simulated')
        code, _, _ = quiet(D.run_forever, root, cycles=2, sleep=lambda s: None, notifier=lambda *a: None,
                           lock=lambda: True, make=boom)
        check('one failed cycle never stops the loop', code == 0 and len(calls) == 2)
        code, out, _ = quiet(D.check_setup, make_root({}))
        check('check reports a folder with no threads as not ready', code == 1 and 'Threads' in out)
        root = make_root(THREADS)
        roots.append(root)
        check('a dispatch takes a free lock and keeps it', D.take_lock(root) and D.take_lock(root))
        lock = root / 'state' / 'dispatch.lock'
        lock.write_text(json.dumps({'pid': 'hand-over: restart to load new code'}), encoding='utf-8')
        code, out, _ = quiet(D.run_forever, root, cycles=3, sleep=lambda s: None, notifier=lambda *a: None)
        check('a lock hand-over stops the running dispatch between cycles, with exit code 3',
              code == D.ANOTHER_RUNNING and 'took over the lock' in out)
        os.utime(lock, (time.time() - 200, time.time() - 200))
        check('the next start takes the lock once the hand-over is 3 minutes old', D.take_lock(root)
              and json.loads(lock.read_text(encoding='utf-8'))['pid'] == os.getpid())

        # ---- a woken Codex thread that hasn't started (one not opened in the Codex app for a while)
        files = Path(tempfile.mkdtemp(prefix='acd-rollout-'))
        roots.append(files)

        def start_case(finder, **extra):
            root = make_root(THREADS, **extra)
            roots.append(root)
            clock, toasts = Clock(), []
            fakes = {'Builder': FakeThread(), 'Reviewer': FakeThread()}

            def make():
                return D.Dispatcher(root=root, adapters=fakes, clock=clock, rollout_finder=finder,
                                    notifier=lambda t, b: toasts.append((t, b)))
            send(root, '--from', 'Reviewer', '--to', 'Builder', '--kind', 'handoff', '--subject', 'Fix the header')
            send(root, '--from', 'Builder', '--to', 'Reviewer', '--kind', 'handoff', '--subject', 'Header fixed')
            make().cycle()
            clock.advance(31)
            make().cycle()
            return root, clock, toasts, make

        def flagged(toasts):
            return [t for t, b in toasts if 'has not started' in t]

        def events(root):
            path = root / 'state' / 'events.jsonl'
            return [json.loads(x)['event'] for x in path.read_text(encoding='utf-8').splitlines() if x.strip()]

        stale = files / 'stale.jsonl'
        stale.write_text('{}\n', encoding='utf-8')
        os.utime(stale, (time.time() - 3600, time.time() - 3600))
        root, clock, toasts, make = start_case(lambda sessions, tid: stale)
        clock.advance(5 * 60)
        make().cycle()
        check('no start alarm inside start_check_minutes', flagged(toasts) == [])
        clock.advance(6 * 60)
        make().cycle()
        make().cycle()
        status = (root / 'STATUS.md').read_text(encoding='utf-8')
        check('a Codex thread that never starts is flagged once, with a notification',
              len(flagged(toasts)) == 1 and 'Builder' in flagged(toasts)[0])
        check('STATUS.md says which thread to open in the Codex app',
              'Builder has not started' in status and 'Codex app' in status)
        check('a Claude cloud thread is never start-checked', not any('Reviewer' in t for t in flagged(toasts)))
        os.utime(stale, (clock() + 1, clock() + 1))
        make().cycle()
        check('the flag clears when the thread starts', 'has not started' not in
              (root / 'STATUS.md').read_text(encoding='utf-8') and 'started' in events(root))

        fresh = files / 'fresh.jsonl'
        fresh.write_text('{}\n', encoding='utf-8')
        os.utime(fresh, (time.time() - 3600, time.time() - 3600))
        root, clock, toasts, make = start_case(lambda sessions, tid: fresh)
        os.utime(fresh, (clock() + 60, clock() + 60))
        clock.advance(11 * 60)
        make().cycle()
        check('a Codex thread that started raises nothing', flagged(toasts) == [] and 'not_started' not in events(root))

        root, clock, toasts, make = start_case(lambda sessions, tid: None)
        clock.advance(11 * 60)
        make().cycle()
        make().cycle()
        check('no session file: logged once, never a notification', flagged(toasts) == []
              and events(root).count('start_check_unavailable') == 1)

        root, clock, toasts, make = start_case(lambda sessions, tid: stale, start_check_minutes=0)
        os.utime(stale, (time.time() - 3600, time.time() - 3600))
        clock.advance(60 * 60)
        make().cycle()
        check('start_check_minutes 0 turns the check off', flagged(toasts) == [])

        sessions = files / 'sessions'
        tid = THREADS['Builder']['thread_id']
        for day, stamp in (('08', 100), ('09', 200)):
            folder = sessions / '2026' / '12' / day
            folder.mkdir(parents=True)
            path = folder / ('rollout-2026-12-%sT10-00-00-%s.jsonl' % (day, tid))
            path.write_text('{}\n', encoding='utf-8')
            os.utime(path, (stamp, stamp))
        newest = D.thread_rollout(sessions, tid)
        check('the session-file finder picks the newest file for the thread', newest is not None
              and '2026-12-09' in newest.name and D.thread_rollout(sessions, '019b0000-0000-7000-8000-000000000000') is None
              and D.codex_sessions_dir(str(sessions)) == sessions)

        # ---- the dispatch opens a stalled Codex thread itself (start_open_minutes, 2 by default; 0 turns it off)
        class OpeningThread(FakeThread):
            def __init__(self):
                FakeThread.__init__(self)
                self.opened = 0

            def open(self):
                self.opened += 1
                return True, ''

        def open_case(**extra):
            root = make_root(THREADS, **extra)
            roots.append(root)
            clock, toasts = Clock(), []
            fakes = {'Builder': OpeningThread(), 'Reviewer': FakeThread()}
            os.utime(stale, (time.time() - 3600, time.time() - 3600))

            def make():
                return D.Dispatcher(root=root, adapters=fakes, clock=clock, rollout_finder=lambda s, tid: stale,
                                    notifier=lambda t, b: toasts.append((t, b)))
            send(root, '--from', 'Reviewer', '--to', 'Builder', '--kind', 'handoff', '--subject', 'Fix the header')
            make().cycle()
            clock.advance(31)
            make().cycle()
            return root, clock, fakes, make

        root, clock, fakes, make = open_case(start_open_minutes=2)
        clock.advance(60)
        make().cycle()
        check('a stalled thread is not opened before start_open_minutes', fakes['Builder'].opened == 0)
        clock.advance(90)
        make().cycle()
        make().cycle()
        check('a stalled Codex thread is opened once per wake', fakes['Builder'].opened == 1
              and events(root).count('thread_opened') == 1)
        root, clock, fakes, make = open_case()
        clock.advance(150)
        make().cycle()
        make().cycle()
        check('by default a stalled Codex thread is opened after 2 minutes, once', fakes['Builder'].opened == 1
              and events(root).count('thread_opened') == 1)
        root, clock, fakes, make = open_case(start_open_minutes=0)
        clock.advance(11 * 60)
        make().cycle()
        check('with start_open_minutes 0 the dispatch never opens a thread itself', fakes['Builder'].opened == 0
              and 'thread_opened' not in events(root))

        # ---- a Codex thread is never woken mid-run, and Codex holds at most one waiting wake
        def gate_case(name, **extra):
            session = files / (name + '.jsonl')
            session.write_bytes(b'{}\n')  # fixed byte offset on Windows and POSIX
            root = make_root(THREADS, **extra)
            roots.append(root)
            clock, toasts = Clock(), []
            fakes = {'Builder': FakeThread(), 'Reviewer': FakeThread()}

            def make():
                return D.Dispatcher(root=root, adapters=fakes, clock=clock, rollout_finder=lambda s, tid: session,
                                    notifier=lambda t, b: toasts.append((t, b)))

            def written(seconds_ago, text=''):
                if text:
                    with open(session, 'a', encoding='utf-8') as f:
                        f.write(text)
                os.utime(session, (clock() - seconds_ago, clock() - seconds_ago))
            return root, clock, fakes, make, written

        def state_of(root, name):
            return json.loads((root / 'state' / 'state.json').read_text(encoding='utf-8'))['threads'][name]

        root, clock, fakes, make, written = gate_case('busy')
        written(20)
        send(root, '--from', 'Reviewer', '--to', 'Builder', '--kind', 'handoff', '--subject', 'First job')
        make().cycle()
        clock.advance(31)
        written(20)
        make().cycle()
        make().cycle()
        check('no wake goes into a Codex thread that is mid-run', fakes['Builder'].texts == []
              and events(root).count('held') == 1)
        check('STATUS.md says why the messages are held',
              'held: the thread is mid-run' in (root / 'STATUS.md').read_text(encoding='utf-8'))
        send(root, '--from', 'Reviewer', '--to', 'Builder', '--kind', 'handoff', '--subject', 'Second job')
        make().cycle()
        clock.advance(200)
        make().cycle()
        text = fakes['Builder'].texts[0] if fakes['Builder'].texts else ''
        check('what arrived meanwhile goes in one wake once the thread is quiet', len(fakes['Builder'].texts) == 1
              and 'First job' in text and 'Second job' in text and state_of(root, 'Builder')['held'] == '')
        check('a wake opens with the words the session-file search looks for',
              text.splitlines()[0].count(D.wake_marker(1, 'Builder')) == 1
              and D.wake_marker(1, 'Builder') in json.dumps(text))
        first = state_of(root, 'Builder')['queued_wake']
        check('the wake is recorded as waiting in Codex, with where the session file ended',
              first and first['seq'] == 1 and first.get('offset') == 3)

        # the thread ran an earlier turn and replied, but the waiting wake has not shown up in its session file
        written(0, '{"text": "an earlier turn"}\n')
        send(root, '--from', 'Builder', '--to', 'Dispatcher', '--kind', 'done', '--subject', 'Done')
        send(root, '--from', 'Reviewer', '--to', 'Builder', '--kind', 'handoff', '--subject', 'Third job')
        clock.advance(10)
        make().cycle()
        clock.advance(400)
        make().cycle()
        check('a second wake waits while the first is still queued in Codex', len(fakes['Builder'].texts) == 1
              and 'still waiting in Codex' in state_of(root, 'Builder')['held'])
        written(300, '{"text": "' + D.wake_marker(1, 'Builder') + '2026-12-23 10:00 UTC)."}\n')
        make().cycle()
        check('the wake counts as started once its first line is in the session file',
              len(fakes['Builder'].texts) == 2 and 'wake_started' in events(root)
              and 'Third job' in fakes['Builder'].texts[1])

        root, clock, fakes, make, written = gate_case('unconfirmed')
        written(3600)
        send(root, '--from', 'Reviewer', '--to', 'Builder', '--kind', 'handoff', '--subject', 'First job')
        make().cycle()
        clock.advance(31)
        make().cycle()
        written(0, '{"text": "a turn that never shows the wake"}\n')
        send(root, '--from', 'Builder', '--to', 'Dispatcher', '--kind', 'done', '--subject', 'Done')
        send(root, '--from', 'Reviewer', '--to', 'Builder', '--kind', 'handoff', '--subject', 'Second job')
        clock.advance(10)
        make().cycle()
        clock.advance(30 * 60)
        make().cycle()
        check('an unconfirmed wake still holds the next one inside unconfirmed_release_minutes',
              len(fakes['Builder'].texts) == 1)
        clock.advance(31 * 60)
        make().cycle()
        check('a wake that never shows up is let go after unconfirmed_release_minutes',
              len(fakes['Builder'].texts) == 2 and 'wake_unconfirmed' in events(root))

        root, clock, fakes, make, written = gate_case('gate-off', busy_seconds=0)
        written(5)
        send(root, '--from', 'Reviewer', '--to', 'Builder', '--kind', 'handoff', '--subject', 'First job')
        make().cycle()
        clock.advance(31)
        written(5)
        make().cycle()
        check('busy_seconds 0 turns the gate off', len(fakes['Builder'].texts) == 1)

        root, clock, fakes, make, written = gate_case('claude')
        written(5)
        send(root, '--from', 'Builder', '--to', 'Reviewer', '--kind', 'handoff', '--subject', 'Please review')
        make().cycle()
        clock.advance(31)
        written(5)
        make().cycle()
        check('a Claude cloud thread is never held by the Codex gate', len(fakes['Reviewer'].texts) == 1
              and state_of(root, 'Reviewer')['queued_wake'] is None)

        big = files / 'big.jsonl'
        big.write_bytes(b'x' * 50 + b'wake #7 for Builder (' + b'y' * 50)
        found, upto = D.contains_from(big, 'wake #7 for Builder (', 0, chunk=16)
        check('the search finds a wake line that straddles two reads', found is True)
        found, upto = D.contains_from(big, 'wake #8 for Builder (', 0, chunk=16)
        again, upto2 = D.contains_from(big, 'wake #8 for Builder (', upto, chunk=16)
        check('a search that finds nothing resumes near where it stopped', found is False and again is False
              and upto == big.stat().st_size - 20 and upto2 == upto)
        with open(big, 'ab') as f:
            f.write(b'wake #8 for Builder (')
        check('the next look reads only what was added', D.contains_from(big, 'wake #8 for Builder (', upto)[0] is True
              and D.contains_from(big, 'wake #7 for Builder (', upto)[0] is False)
        check('a replaced, shorter session file is read from the beginning',
              D.contains_from(big, 'wake #7 for Builder (', 10 ** 9)[0] is True)
        check('a missing session file is not an error', D.contains_from(files / 'absent.jsonl', 'x', 0) == (False, 0))

        # ---- finding Codex thread ids
        home = Path(tempfile.mkdtemp(prefix='acd-codex-'))
        roots.append(home)
        day = home / 'sessions' / '2026' / '12' / '09'
        day.mkdir(parents=True)
        (day / 'rollout-2026-12-09T10-00-00-019b2c3d-4e5f-7a6b-8c7d-9e0f1a2b3c4d.jsonl').write_text(
            json.dumps({'payload': {'cwd': 'C:\\Projects\\site'}}) + '\n{"secret": "message text"}\n', encoding='utf-8')
        previous = os.environ.get('CODEX_HOME')
        os.environ['CODEX_HOME'] = str(home)
        lines = []
        D.codex_threads(out=lines.append)
        listed = '\n'.join(lines)
        check('codex-threads lists a thread id with its folder', '019b2c3d-4e5f-7a6b-8c7d-9e0f1a2b3c4d' in listed
              and 'Projects' in listed and 'message text' not in listed)
        if previous is None:
            del os.environ['CODEX_HOME']
        else:
            os.environ['CODEX_HOME'] = previous

        # ---- design rules
        saved = {k: os.environ.get(k) for k in D.KEY_VARS}
        try:
            for k in D.KEY_VARS:
                os.environ[k] = 'test-placeholder'
            env = D.child_env()
            check('all listed provider variables are filtered from launched programs',
                  all(k not in env for k in D.KEY_VARS))
        finally:
            for k, v in saved.items():
                if v is None:
                    del os.environ[k]
                else:
                    os.environ[k] = v
        sources = ''.join((HERE / f).read_text(encoding='utf-8') for f in ('dispatch.py', 'messages.py', 'send.py'))
        check('no regular expressions in the dispatch code', 'import re\n' not in sources and 'from re ' not in sources)
        check('no usage polling or automatic pause/resume', 'codex usage' not in sources.lower()
              and 'auto_pause' not in sources and 'auto_resume' not in sources)
        check('the code never deletes files', '.unlink(' not in sources and 'os.remove(' not in sources
              and 'rmtree(' not in sources)
        check('Codex thread ids are checked for the Codex-mode form',
              D.thread_id_note('019b2c3d-4e5f-7a6b-8c7d-9e0f1a2b3c4d') == ''
              and D.thread_id_note('8e3f1a2b-1c2d-8e4f-9a0b-1c2d3e4f5a6b') != '')
    finally:
        for r in roots:
            shutil.rmtree(r, ignore_errors=True)
    failed = [n for n, ok in RESULTS if not ok]
    print('\n%d checks: %d passed, %d failed.' % (len(RESULTS), len(RESULTS) - len(failed), len(failed)))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
