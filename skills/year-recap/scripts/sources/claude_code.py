"""Claude Code: терминал, IDE и вкладка Code в Claude Desktop — все пишут в ~/.claude.

history.jsonl хранит набранные сообщения за всё время, но без ответов и без сообщений с телефона и из десктопа.
Транскрипты projects/**/*.jsonl полные, но по умолчанию удаляются через 30 дней. Берём оба и убираем повторы.
"""
from __future__ import annotations
import collections, os, re
from .common import AUTO_DIR, HOME, OTHER_HOME, clean, command_word, event, jsonl, ms, reply, text_of, tool, user, walk

NAME, TITLE = "claude-code", "Claude Code"
ROOT = not OTHER_HOME and os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(HOME, ".claude")


def detect():
    return [p for p in (os.path.join(ROOT, "history.jsonl"), os.path.join(ROOT, "projects")) if os.path.exists(p)]


def norm(t):
    return re.sub(r"\s+", " ", t).strip()[:80]


def read(paths):
    seen = collections.defaultdict(list)
    hist = [p for p in paths if p.endswith("history.jsonl")]
    for p in hist:
        for o in jsonl(p):
            t, ts, sid = o.get("display") or "", o.get("timestamp"), o.get("sessionId")
            if not ts or not t.strip() or AUTO_DIR.search(o.get("project") or ""):
                continue
            # В старых версиях у записи нет sessionId: считаем сессией день работы в проекте.
            sid = sid or f"{o.get('project')}@{ts // 86400000}"
            seen[sid].append((norm(t), ts))
            yield user(ts, sid, NAME, t, o.get("project"), images=t.count("[Image #"))
    for root in (p for p in paths if p not in hist):
        yield from transcripts(sorted(walk(root, ".jsonl")), NAME, seen, root)


def human(o):
    """Сообщение набрал человек, а не хук, подагент, планировщик или сама программа."""
    if o.get("type") != "user" or o.get("isMeta") or o.get("isSidechain") or o.get("isCompactSummary") or "toolUseResult" in o:
        return False
    kind = (o.get("origin") or {}).get("kind")
    return kind == "human" if kind else True


def transcripts(files, source, seen=None, root=HOME):
    seen = collections.defaultdict(list) if seen is None else seen
    ids = set()
    for path in files:
        if AUTO_DIR.search(path.replace(root, "", 1)):                 # смотрим путь внутри папки: копия через --add бывает и в /tmp
            continue
        sub, sid = f"{os.sep}subagents{os.sep}" in path, os.path.basename(path)[:-6]
        title, rows = "", []
        for o in jsonl(path):
            typ, ts = o.get("type"), ms(o.get("timestamp"))
            if str(o.get("entrypoint") or "").startswith("sdk"):      # claude -p и Agent SDK — автоматика
                rows = []
                break
            if typ in ("ai-title", "custom-title", "summary"):
                title = o.get("customTitle") or o.get("aiTitle") or o.get("summary") or title
            uid = o.get("uuid")
            if uid and uid in ids:                                     # возобновлённая сессия копирует историю
                continue
            if uid:
                ids.add(uid)
            if typ == "assistant":
                msg = o.get("message") or {}
                for c in msg.get("content") or []:
                    if not isinstance(c, dict):
                        continue
                    if c.get("type") == "text" and not sub and c.get("text", "").strip():
                        rows.append(reply(ts, sid, source, c["text"], msg.get("model")))
                    elif c.get("type") == "tool_use" and c.get("id") not in ids:
                        ids.add(c.get("id"))
                        rows.append(tool(ts, sid, source, *describe(c.get("name") or "", c.get("input") or {}), sub))
            elif typ == "user" and not sub:
                raw = text_of((o.get("message") or {}).get("content"))
                if raw.strip().startswith("[Request interrupted"):
                    rows.append(event(ts, sid, source, "interrupt"))
                    continue
                if not human(o) or o.get("sessionId") not in (None, sid):
                    continue
                cmd = re.search(r"<command-name>(.*?)</command-name>", raw)
                t = cmd.group(1) if cmd else clean(raw)
                typed = (o.get("origin") or {}).get("kind") == "human" or t.startswith("<pasted_content")
                if not t or (not cmd and not typed and t.startswith(("<", "Caveat:"))):   # уведомления программы
                    continue
                k = norm(t)
                if any(abs(b - ts) < 3000 or (a and abs(b - ts) < 6 * 3600e3 and (a.startswith(k[:40]) or k.startswith(a[:40])))
                       for a, b in seen[sid]):
                    continue
                seen[sid].append((k, ts))
                imgs = sum(isinstance(c, dict) and c.get("type") == "image" for c in o["message"].get("content") or [])
                rows.append(user(ts, sid, source, t, o.get("cwd"), images=imgs))
            elif typ == "system" and o.get("subtype") == "compact_boundary" and not sub:
                rows.append(event(ts, sid, source, "compaction"))
            elif typ == "system" and o.get("subtype") == "turn_duration" and not sub:
                rows.append(event(ts, sid, source, "turn_ms", o.get("durationMs") or 0))
            elif typ == "pr-link":
                rows.append(event(ts, sid, source, "pr", o.get("prUrl") or o.get("url")))
        if title and rows:
            yield dict(k="title", ts=None, sid=sid, source=source, text=title)
        yield from (r for r in rows if r["ts"])


def describe(name, args):
    if name in ("Bash", "PowerShell"):
        return "shell", command_word(args.get("command"))
    if name in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        return "edit", os.path.splitext(args.get("file_path") or args.get("notebook_path") or "")[1].lower()
    if name == "Read":
        return "read", os.path.splitext(args.get("file_path") or "")[1].lower()
    if name.startswith("mcp__"):
        return "mcp", name.split("__")[1]
    if name in ("WebSearch", "WebFetch"):
        return "web", name
    if name in ("Agent", "Task"):
        return "agent", args.get("subagent_type") or ""
    if name == "Skill":
        return "skill", args.get("skill") or ""
    return "other", name
