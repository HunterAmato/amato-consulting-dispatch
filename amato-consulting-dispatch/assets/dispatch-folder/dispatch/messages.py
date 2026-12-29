"""Amato Consulting Dispatch: the message format, shared by dispatch.py and send.py.

From Amato Consulting (amatoconsulting.ai). Copyright 2026 Amato Consulting.
Source-available under the PolyForm Noncommercial License 1.0.0 (see LICENSE): free to use, study and change for noncommercial
purposes. Commercial use needs a separate license: amatoconsulting.ai.
Standard library only. Plain string checks only (no regular expressions).
"""
import json
import os
import time
import uuid
from pathlib import Path

SCHEMA = 1
USER = 'You'                 # the person who runs the dispatch
DISPATCHER = 'Dispatcher'    # the dispatch program itself
RESERVED = ('you', 'dispatcher', 'all')

MAX_NAME = 32
MAX_SUBJECT = 200
MAX_BODY = 20000
MAX_REFS = 40
MAX_REF = 400
MAX_FILE_BYTES = 200_000
ENVELOPE_KEYS = ('schema', 'id', 'from', 'to', 'kind', 'subject', 'body', 'refs', 'in_reply_to', 'sent')

# What a thread may send. "wakes": the recipient is woken for it. Messages that don't wake ride along with the
# recipient's next wake.
THREAD_KINDS = {
    'request':          {'to': 'thread', 'wakes': True},    # please do this
    'handoff':          {'to': 'thread', 'wakes': True},    # this is ready for you
    'question':         {'to': 'thread', 'wakes': True},
    'answer':           {'to': 'thread', 'wakes': True},
    'note':             {'to': 'thread_or_user', 'wakes': False},
    'question_for_you': {'to': 'user', 'wakes': False},     # for the person; appears in FOR YOU.md
    'done':             {'to': 'dispatcher', 'wakes': False},  # ends a wake when nothing else is needed
    'pong':             {'to': 'dispatcher', 'wakes': False},  # the reply to a test ping
}

# What the person may send, from their own outbox (the "from you" folder).
USER_KINDS = {
    'directive':        {'to': 'thread', 'wakes': True},
    'note':             {'to': 'thread', 'wakes': False},
}

# Sent by the dispatch program itself.
SYSTEM_KINDS = ('rejected', 'ping', 'notice')


def valid_name(name):
    """A thread name: 1 to 32 letters, digits, '-' or '_', starting with a letter, and not a reserved word."""
    if not isinstance(name, str) or not (1 <= len(name) <= MAX_NAME):
        return False
    if not (name[0].isascii() and name[0].isalpha()):
        return False
    for ch in name:
        if not (ch.isascii() and (ch.isalnum() or ch in '-_')):
            return False
    return name.lower() not in RESERVED


def valid_uuid(value):
    if not isinstance(value, str):
        return False
    try:
        return str(uuid.UUID(value)) == value
    except ValueError:
        return False


def check(message, sender, names):
    """Return a list of problems; empty when the message is valid. `sender` is the outbox it was found in
    (a thread name, or USER for the person's own outbox). `names` are the configured thread names."""
    problems = []
    if not isinstance(message, dict):
        return ['The file is not a JSON object.']
    extra = [k for k in message if k not in ENVELOPE_KEYS]
    missing = [k for k in ENVELOPE_KEYS if k not in message]
    if extra:
        problems.append('Unknown keys: %s.' % ', '.join(sorted(extra)))
    if missing:
        problems.append('Missing keys: %s.' % ', '.join(missing))
        return problems
    if message['schema'] != SCHEMA:
        problems.append('schema must be %d.' % SCHEMA)
    if not valid_uuid(message['id']):
        problems.append('id must be a lowercase uuid string.')
    if message['from'] != sender:
        problems.append('from must be "%s" (the outbox it was written to).' % sender)
        return problems
    kinds = USER_KINDS if sender == USER else THREAD_KINDS
    spec = kinds.get(message['kind'])
    if spec is None:
        problems.append('kind "%s" is not allowed here. Allowed: %s.' % (message['kind'], ', '.join(sorted(kinds))))
        return problems
    to = message['to']
    allowed = {
        'thread': [n for n in names if n != sender],
        'user': [USER],
        'thread_or_user': [n for n in names if n != sender] + [USER],
        'dispatcher': [DISPATCHER],
    }[spec['to']]
    if to not in allowed:
        problems.append('A %s goes to %s, not "%s".' % (
            message['kind'], ' or '.join(allowed) if allowed else '(no other thread is configured)', to))
    subject = message['subject']
    if not isinstance(subject, str) or not subject.strip() or len(subject) > MAX_SUBJECT or '\n' in subject:
        problems.append('subject must be one line of 1 to %d characters.' % MAX_SUBJECT)
    body = message['body']
    if not isinstance(body, str) or len(body) > MAX_BODY:
        problems.append('body must be text of at most %d characters; put longer material in a file and list '
                        'its path in refs.' % MAX_BODY)
    refs = message['refs']
    if not isinstance(refs, list) or len(refs) > MAX_REFS:
        problems.append('refs must be a list of at most %d paths.' % MAX_REFS)
    else:
        for ref in refs:
            if not isinstance(ref, str) or not ref.strip() or len(ref) > MAX_REF or '\n' in ref:
                problems.append('each ref must be one line of 1 to %d characters (a file path).' % MAX_REF)
                break
    reply = message['in_reply_to']
    if reply is not None and not valid_uuid(reply):
        problems.append('in_reply_to must be null or a message id.')
    if not isinstance(message['sent'], str) or not message['sent']:
        problems.append('sent must be a timestamp string.')
    return problems


def utc_stamp(t=None):
    return time.strftime('%Y-%m-%dT%H%M%SZ', time.gmtime(time.time() if t is None else t))


def iso(t=None):
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(time.time() if t is None else t))


# Windows refuses a file swap while another program holds the file open (antivirus, the search indexer, a sync
# client). One refusal once stopped a dispatcher for hours, so every swap is retried for about 6.5 seconds.
REPLACE_WAITS = (0.05, 0.1, 0.2, 0.4, 0.8, 1.0, 1.0, 1.0, 1.0, 1.0)


def replace_with_retry(src, dest, sleep=time.sleep):
    for wait in REPLACE_WAITS:
        try:
            os.replace(src, dest)
            return
        except PermissionError:
            sleep(wait)
    os.replace(src, dest)


def write_json_atomic(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.part')
    with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write('\n')
        f.flush()
        os.fsync(f.fileno())
    replace_with_retry(tmp, path)


def write_text_atomic(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.part')
    with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    replace_with_retry(tmp, path)


def file_name(message, t=None):
    return '%s-%s-%s.json' % (utc_stamp(t), message['kind'], message['id'][:8])


def build(sender, to, kind, subject, body='', refs=None, in_reply_to=None, t=None):
    return {
        'schema': SCHEMA, 'id': str(uuid.uuid4()), 'from': sender, 'to': to, 'kind': kind,
        'subject': subject, 'body': body, 'refs': list(refs or []), 'in_reply_to': in_reply_to, 'sent': iso(t),
    }
