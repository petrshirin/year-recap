"""OpenAI Codex: терминал, расширение для IDE и десктоп пишут в $CODEX_HOME (по умолчанию ~/.codex).

Тонкости, проверенные по исходникам openai/codex (декабрь 2026):
- sessions/ГГГГ/ММ/ДД/rollout-*.jsonl, архив — archived_sessions/; файлы старше недели сжимаются в .jsonl.zst;
- набранный текст — в event_msg: `user_message` (старый формат) или `item_completed` с UserMessage (постраничный);
  в response_item с ролью user лежат ещё и служебные вставки, поэтому он только запасной вариант;
- форк копирует начало родительской сессии; подагенты и `codex exec` пишут такие же файлы;
- модель — в turn_context каждого хода (её меняют посреди сессии), повтор вызова инструмента узнаётся по call_id.
"""
from __future__ import annotations
import json, os, subprocess
from .common import HOME, OTHER_HOME, clean, command_word, event, jsonl, ms, reply, text_of, tool, user, walk, warn
try:
    from compression.zstd import ZstdError                             # Python 3.14+
except ImportError:
    ZstdError = EOFError
# Оборванный .zst: EOFError (3.14+) или код ошибки zstd (раньше); испорченный — ZstdError
BROKEN = (EOFError, ZstdError, subprocess.CalledProcessError)

NAME, TITLE = "codex", "Codex"
ROOT = not OTHER_HOME and os.environ.get("CODEX_HOME") or os.path.join(HOME, ".codex")
IDE_MARK = "## My request for Codex:"
INJECTED = ("<", "# AGENTS.md instructions", "# Context from my IDE")


def detect():
    return [p for p in (os.path.join(ROOT, d) for d in ("sessions", "archived_sessions", "history.jsonl")) if os.path.exists(p)]


def typed(text):
    """Расширение для IDE приклеивает к просьбе список открытых файлов — оставляем только просьбу."""
    return clean(text.split(IDE_MARK, 1)[1] if IDE_MARK in text else text)


def read(paths):
    files = {}
    for root in (p for p in paths if os.path.isdir(p)):
        for p in walk(root, (".jsonl", ".jsonl.zst")):
            key = p[:-4] if p.endswith(".zst") else p
            if os.path.basename(p).startswith("rollout-") and files.get(key, ".zst").endswith(".zst"):
                files[key] = p                                         # есть и .jsonl, и .zst — берём несжатый: .zst мог не дописаться
    sessions, skipped, broken = {}, 0, []
    for p in sorted(files.values()):
        try:
            s = session(p, broken)
        except RuntimeError:
            skipped += 1
            continue
        if s:
            sessions.setdefault(s["id"], s)
    if skipped:
        warn(f"Codex: {skipped} сжатых файлов не прочитаны — нужна программа zstd (brew install zstd) или Python 3.14+")
    if broken:
        warn(f"Codex: {len(broken)} сжатых файлов оборваны или испорчены — взято только то, что читалось до ошибки: "
             + ", ".join(os.path.basename(p) for p in broken[:3]) + (" …" if len(broken) > 3 else ""))
    for s in sessions.values():
        parent = sessions.get(s["fork"])
        if parent:                                                     # форк повторяет начало родителя
            old, n = [m["text"] for m in parent["users"]], 0
            while n < min(len(old), len(s["users"])) and s["users"][n]["text"] == old[n]:
                n += 1
            start = s["users"][n]["ts"] if n < len(s["users"]) else float("inf")
            s["users"], s["rest"] = s["users"][n:], [r for r in s["rest"] if r["ts"] >= start]
        yield from s["users"]
        yield from s["rest"]
    for p in (p for p in paths if p.endswith("history.jsonl")):        # транскрипт удалён, а сообщения остались
        for o in jsonl(p):
            if o.get("session_id") not in sessions and o.get("text"):
                yield user(ms(o.get("ts")), o["session_id"], NAME, typed(o["text"]))


def lines(path, broken):
    """jsonl(), только оборванный или испорченный .zst не роняет сбор: прочитанное до ошибки остаётся, путь — в broken.
    zstd отдаёт только целые блоки, а недописанную последнюю строку jsonl() пропустит как битую."""
    try:
        yield from jsonl(path)
    except BROKEN:
        broken.append(path)


def session(path, broken):
    meta, legacy, paged, raw, rest, calls, model = {}, [], [], [], [], set(), ""
    for o in lines(path, broken):
        typ, ts, p = o.get("type"), ms(o.get("timestamp")), o.get("payload") or {}
        if typ == "session_meta":
            meta = meta or p                                           # в форке вторая запись — от родителя
        elif typ == "turn_context":
            model = p.get("model") or model                            # модель меняют посреди сессии (/model)
        elif not ts:
            continue
        elif typ == "event_msg":
            e = p.get("type")
            if e == "user_message":
                legacy.append((ts, p.get("message") or "", len(p.get("images") or []) + len(p.get("local_images") or [])))
            elif e == "item_completed" and (p.get("item") or {}).get("type") == "UserMessage":
                c = p["item"].get("content") or []
                paged.append((ts, text_of(c), sum("image" in str(x.get("type")) for x in c if isinstance(x, dict))))
            elif e == "turn_aborted" and p.get("reason", "interrupted") == "interrupted":
                rest.append(("event", ts, "interrupt", 1))
            elif e == "thread_name_updated":
                meta["title"] = p.get("thread_name") or meta.get("title")
        elif typ == "compacted":
            rest.append(("event", ts, "compaction", 1))
        elif typ == "response_item":
            e = p.get("type")
            if e == "message" and p.get("role") == "assistant":
                rest.append(("reply", ts, text_of(p.get("content")), model))
            elif e == "message" and p.get("role") == "user":
                raw.append((ts, text_of(p.get("content")), 0))
            elif e in ("function_call", "custom_tool_call", "local_shell_call", "web_search_call") and \
                    not (p.get("call_id") and p["call_id"] in calls):  # повтор того же вызова считаем один раз
                calls.add(p.get("call_id"))
                rest.append(("tool", ts) + describe(e, p))
    source, thread = meta.get("source"), str(meta.get("thread_source") or "user")
    sid = str(meta.get("id") or meta.get("session_id") or os.path.basename(path).split(".")[0][-36:])
    if source == "exec":                                               # codex exec — автоматика
        return None
    sub = isinstance(source, dict) or thread not in ("user", "None") or bool(meta.get("parent_thread_id"))
    best = max((legacy, paged), key=len) or [m for m in raw if not m[1].lstrip().startswith(INJECTED)]
    cwd = meta.get("cwd") or ""
    users = [] if sub else [user(ts, sid, NAME, typed(t), cwd, n, meta.get("title") or "") for ts, t, n in best if typed(t)]
    out = []
    for kind, ts, a, b in rest:
        if kind == "tool":
            out.append(tool(ts, sid, NAME, a, b, sub))
        elif not sub and a:                                            # модели нет в turn_context — берём из session_meta
            out.append(reply(ts, sid, NAME, a, b or meta.get("model")) if kind == "reply" else event(ts, sid, NAME, a, b))
    if not users and not out and broken[-1:] == [path]:                # от испорченного файла ничего не осталось: сообщения возьмём из history.jsonl
        return None
    return dict(id=sid, fork=str(meta.get("forked_from_id") or ""), users=users, rest=out)


def describe(kind, p):
    if kind == "web_search_call":
        return "web", "web_search"
    if kind == "local_shell_call":
        return "shell", command_word((p.get("action") or {}).get("command"))
    name, args = p.get("name") or "", p.get("arguments") if kind == "function_call" else p.get("input")
    try:
        args = json.loads(args) if isinstance(args, str) else args
    except ValueError:
        args = {}
    args = args if isinstance(args, dict) else {}
    if name in ("shell", "shell_command", "exec_command", "container.exec", "local_shell"):
        return "shell", command_word(args.get("command") or args.get("cmd"))
    if name == "apply_patch":
        return "edit", ""
    if "__" in name or p.get("namespace"):
        return "mcp", (p.get("namespace") or name).replace("mcp__", "").split("__")[0]
    if name in ("spawn_agent", "spawn_agents"):
        return "agent", ""
    return "other", name
