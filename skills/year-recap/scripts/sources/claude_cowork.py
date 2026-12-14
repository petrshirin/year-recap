"""Claude Desktop, вкладка Cowork: локальные сессии лежат отдельно от ~/.claude.

Вкладка Code сюда не входит: её транскрипты читает claude_code. С 6 октября 2026 новые задачи на Pro, Max и Ultra
выполняются в облаке, и локальных транскриптов у них может не быть — тогда нужна выгрузка.
"""
from __future__ import annotations
import glob, json, os
from .common import HOME, OTHER_HOME, clean, jsonl, ms, reply, text_of, user, walk
from .claude_code import transcripts

NAME, TITLE = "claude-cowork", "Claude Cowork"


def bases():
    env = os.environ.get
    found = [HOME + "/Library/Application Support/Claude", HOME + "/Library/Application Support/Claude-3p",
             HOME + "/.config/Claude", HOME + "/.config/Claude-3p"]
    if OTHER_HOME:
        return found
    if env("APPDATA"):
        found += [os.path.join(env("APPDATA"), d) for d in ("Claude", "Claude-3p")]
    if env("LOCALAPPDATA"):
        found += [os.path.join(env("LOCALAPPDATA"), "Claude-3p")]
        found += glob.glob(os.path.join(env("LOCALAPPDATA"), "Packages", "Claude_*", "LocalCache", "*", "Claude*"))
    return found


def logs(root):
    return [p for p in walk(root, ".jsonl") if f"{os.sep}.claude{os.sep}projects{os.sep}" in p or p.endswith("audit.jsonl")]


def detect():
    roots = [os.path.join(b, "local-agent-mode-sessions") for b in bases()]
    return [r for r in roots if os.path.isdir(r) and logs(r)]


def read(paths):
    for root in paths:
        files = logs(root)
        full = [p for p in files if not p.endswith("audit.jsonl")]
        yield from transcripts(sorted(full), NAME)
        covered = {p.split(f"{os.sep}.claude{os.sep}projects")[0] for p in full}
        for p in files:                                                # транскрипта нет — берём журнал аудита
            if p.endswith("audit.jsonl") and os.path.dirname(p) not in covered:
                yield from audit(p)
        for p in walk(root, ".json"):
            if os.path.basename(p).startswith("local_"):
                try:
                    d = json.load(open(p, encoding="utf-8"))
                except (ValueError, OSError):
                    continue
                if d.get("title") and d.get("cliSessionId"):
                    yield dict(k="title", ts=None, sid=d["cliSessionId"], source=NAME, text=d["title"])


def audit(path):
    sid = os.path.basename(os.path.dirname(path))
    for o in jsonl(path):
        ts = ms(o.get("_audit_timestamp") or o.get("timestamp"))
        t = clean(text_of((o.get("message") or {}).get("content")))
        if ts and t and o.get("type") == "user":
            yield user(ts, sid, NAME, t)
        elif ts and t and o.get("type") == "assistant":
            yield reply(ts, sid, NAME, t, (o.get("message") or {}).get("model"))
