"""Amato Consulting Dispatch: write one message into your outbox, checked first.

From Amato Consulting (amatoconsulting.ai). Copyright 2026 Amato Consulting.
Source-available under the PolyForm Noncommercial License 1.0.0 (see LICENSE): free to use, study and change for noncommercial
purposes. Commercial use needs a separate license: amatoconsulting.ai.

Use this instead of writing JSON by hand. Examples:

  python send.py --from Builder --to Reviewer --kind handoff --subject "Login page ready for review" \
      --body-file notes.md --refs "C:\\Projects\\site\\login.html"

  python send.py --from Reviewer --to Dispatcher --kind done --subject "Nothing further this wake"

  python send.py --from You --to Builder --kind directive --subject "Use the blue palette" --body "..."

The body comes from --body, --body-file or standard input (--body-stdin). The message is checked, then written
atomically into the sender's outbox, and the command prints where. Nothing is sent to anyone directly: the
running dispatch picks the file up, checks it again and delivers it.
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import messages as M  # noqa: E402

ROOT = HERE.parent


def load_config(root):
    path = Path(root) / 'dispatch' / 'config.json'
    return json.loads(path.read_text(encoding='utf-8-sig')) if path.exists() else {}


def main(argv=None, root=ROOT):
    p = argparse.ArgumentParser(description='Write one Amato Consulting Dispatch message into your outbox.')
    p.add_argument('--from', dest='sender', required=True)
    p.add_argument('--to', required=True)
    p.add_argument('--kind', required=True)
    p.add_argument('--subject', required=True)
    p.add_argument('--refs', nargs='*', default=[])
    p.add_argument('--in-reply-to')
    body = p.add_mutually_exclusive_group()
    body.add_argument('--body', default=None)
    body.add_argument('--body-file')
    body.add_argument('--body-stdin', action='store_true')
    a = p.parse_args(argv)
    cfg = load_config(root)
    names = list((cfg.get('threads') or {}).keys())
    if a.sender != M.USER and a.sender not in names:
        print('Not sent: "%s" is not a thread in config.json (threads: %s).' % (a.sender, ', '.join(names) or 'none'),
              file=sys.stderr)
        return 2
    if a.body_file:
        text = Path(a.body_file).read_text(encoding='utf-8')
    elif a.body_stdin:
        text = sys.stdin.read()
    else:
        text = a.body or ''
    msg = M.build(a.sender, a.to, a.kind, a.subject, text, refs=a.refs, in_reply_to=a.in_reply_to)
    problems = M.check(msg, a.sender, names)
    if problems:
        print('Not sent. Fix these and run again:', file=sys.stderr)
        for problem in problems:
            print(' - ' + problem, file=sys.stderr)
        return 2
    if a.sender == M.USER:
        outbox = Path(cfg.get('user_outbox') or (Path(root) / 'from you'))
    else:
        outbox = Path(root) / 'mail' / 'outbox' / a.sender
    target = outbox / M.file_name(msg)
    M.write_json_atomic(target, msg)
    print(str(target))
    return 0


if __name__ == '__main__':
    sys.exit(main())
