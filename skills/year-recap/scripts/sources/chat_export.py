"""Выгрузки чатов: Claude (claude.ai, мобильное приложение) и ChatGPT. Архив не распаковывается, читается на месте."""
from __future__ import annotations
import glob, json, os, re, zipfile
from .common import HOME, clean, ms, reply, text_of, user, warn

NAME, TITLE = "chat-export", "Выгрузки чатов"
LIKELY = re.compile(r"conversations|chatgpt|openai|claude|data-\d{4}|export|[0-9a-f]{40,}", re.I)


def members(path):
    """Имена файлов с разговорами внутри архива, папки или самого файла."""
    ok = re.compile(r"(^|/)conversations[^/]*\.json$")
    if path.endswith(".zip"):
        try:
            with zipfile.ZipFile(path) as z:
                return [n for n in z.namelist() if ok.search(n)]
        except (zipfile.BadZipFile, OSError):
            return []
    if os.path.isdir(path):
        return sorted(os.path.join(path, f) for f in os.listdir(path) if ok.search("/" + f))
    return [path] if path.endswith(".json") else []


def detect():
    near = [p for p in glob.glob(os.path.join(HOME, "Downloads", "*")) if LIKELY.search(os.path.basename(p))]
    named = lambda p: p.endswith(".zip") or os.path.isdir(p) or os.path.basename(p).startswith("conversations")
    return sorted(p for p in near if named(p) and members(p))


def load(path, name):
    if path.endswith(".zip"):
        with zipfile.ZipFile(path) as z:
            return json.loads(z.read(name).decode("utf-8", "replace"))
    with open(name, encoding="utf-8", errors="replace") as f:
        return json.load(f)


def read(paths):
    seen = set()
    for path in paths:
        for name in members(path):
            data = load(path, name)
            data = data.get("conversations", []) if isinstance(data, dict) else data
            for c in data:
                cid = c.get("uuid") or c.get("conversation_id") or c.get("id")
                if cid in seen:
                    continue
                seen.add(cid)
                if "chat_messages" in c:
                    yield from claude_chat(c, cid)
                elif "mapping" in c:
                    yield from chatgpt_chat(c, cid)
                else:
                    warn(f"незнакомый формат разговора в {os.path.basename(path)}")
                    break


def claude_chat(c, cid):
    title = c.get("name") or ""
    for m in c.get("chat_messages") or []:
        t, ts = clean(m.get("text") or text_of(m.get("content"))), ms(m.get("created_at"))
        files = len(m.get("files") or []) + len(m.get("attachments") or [])
        if ts and m.get("sender") == "human" and (t or files):
            yield user(ts, cid, "claude-chat", t, images=files, title=title)
        elif ts and t and m.get("sender") == "assistant":
            yield reply(ts, cid, "claude-chat", t, m.get("model") or c.get("model"))   # в выгрузке модели обычно нет


def chatgpt_chat(c, cid):
    title, mapping, node, path = c.get("title") or "", c.get("mapping") or {}, c.get("current_node"), []
    while node in mapping:                                             # только видимая ветка, без отредактированных
        path.append(mapping[node])
        node = mapping[node].get("parent")
    for n in reversed(path) if path else mapping.values():
        m = n.get("message") or {}
        role, ts = (m.get("author") or {}).get("role"), ms(m.get("create_time"))
        parts = (m.get("content") or {}).get("parts") or []
        t = clean("\n".join(x for x in parts if isinstance(x, str)))
        imgs = sum(isinstance(x, dict) for x in parts)
        meta = m.get("metadata") or {}
        if not ts or meta.get("is_visually_hidden_from_conversation"):
            continue
        if role == "user" and (t or imgs):
            yield user(ts, cid, "chatgpt", t, images=imgs, title=title)
        elif role == "assistant" and t:
            yield reply(ts, cid, "chatgpt", t, meta.get("model_slug"))
