#!/usr/bin/env python3
"""Делает поддельную папку ~/.codex в форматах, которые пишет openai/codex. Нужна для тестов без настоящих данных.

  make_codex_fixture.py ПАПКА      например ПАПКА/home/.codex, затем collect.py --home ПАПКА/home

Повторный запуск в ту же папку безопасен: файлы перезаписываются теми же. Сжимает в .jsonl.zst модулем compression.zstd
(Python 3.14+) или программой zstd; без них оставляет файлы несжатыми и предупреждает — числа от этого не меняются.
"""
import datetime as dt, json, os, random, shutil, subprocess, sys
if len(sys.argv) != 2:
    sys.exit(__doc__)
root, R = sys.argv[1], random.Random(5)
real = {os.path.realpath(os.path.expanduser(p)) for p in ("~", "~/.codex", os.environ.get("CODEX_HOME") or "~/.codex")}
if os.path.realpath(root) in real:
    sys.exit(f"не пишу поддельную историю в настоящую папку: {root}")


def compress(p):
    """p -> p.zst с перезаписью, исходник удаляется. Нечем сжать — p остаётся как есть."""
    try:
        from compression import zstd                                   # Python 3.14+, если собран с libzstd
    except ImportError:
        zstd = None
    if zstd:
        with open(p, "rb") as f, zstd.open(p + ".zst", "wb") as z:
            z.write(f.read())
        os.remove(p)
    elif shutil.which("zstd"):
        subprocess.run(["zstd", "-q", "-f", "--rm", p], check=True)
    else:
        if os.path.exists(p + ".zst"):                                 # от прошлого запуска со сжатием
            os.remove(p + ".zst")
        if not compress.warned:
            print("! zstd нет: файлы оставлены несжатыми (brew/apt install zstd или Python 3.14+)", file=sys.stderr)
        compress.warned = True


compress.warned = False
ASK = ["Fix the flaky login test", "why is the build red again??", "add dark mode toggle to settings", "refactor the invoice parser please", "ok ship it",
       "write a migration for the orders table", "thanks, works!", "the recipe site is down, can you check nginx", "explain this regex", "no, revert that"]
DIRS = ["/Users/sam/code/invoice-api", "/Users/sam/code/recipe-site", "/Users/sam/code/dotfiles"]
def write(day, i, paged=False, archived=False, source="cli", fork=None, asks=None, zst=False, thread="user", minute=0):
    sid = f"0199{day:%m%d}-{i:04x}-7000-8000-{R.randrange(16**12):012x}"
    t = dt.datetime(day.year, day.month, day.day, R.choice([9, 10, 14, 21, 22]), minute, 5, tzinfo=dt.timezone.utc)
    # Модель: март — старый формат без модели, апрель — только в session_meta, дальше — turn_context на каждый ход;
    # в сессиях с i == 1 с июля модель меняют после первого хода (/model). Записи turn_context время остальных не сдвигают.
    L, ctx = [], []
    tick = lambda: (t + dt.timedelta(seconds=40 * (len(L) - len(ctx)))).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    add = lambda typ, p: L.append(json.dumps(dict(timestamp=tick(), type=typ, payload=p)))
    model = "gpt-5-codex" if day.month < 7 else "gpt-5.1-codex"
    add("session_meta", dict(id=sid, session_id=sid, timestamp=tick(), cwd=R.choice(DIRS), originator="codex_cli_rs", cli_version="0.150.0", source=source,
                             thread_source=thread, forked_from_id=fork, model_provider="openai", history_mode="paginated" if paged else "legacy",
                             **(dict(model=model) if day.month == 4 else {})))
    add("response_item", dict(type="message", role="user", content=[dict(type="input_text", text="<environment_context>\n<cwd>/x</cwd>\n</environment_context>")]))
    asks = asks or R.sample(ASK, R.randint(2, 6))
    for j, a in enumerate(asks):
        add("response_item", dict(type="message", role="user", content=[dict(type="input_text", text=a)]))
        if paged:
            add("event_msg", dict(type="item_completed", thread_id=sid, turn_id="t", completed_at_ms=0, item=dict(type="UserMessage", id="u", content=[dict(type="text", text=a, text_elements=[])])))
        else:
            add("event_msg", dict(type="user_message", message="# Context from my IDE setup:\n\n## Open tabs:\n- a.py\n\n## My request for Codex:\n" + a if source == "vscode" else a))
        if day.month not in (3, 4):
            add("turn_context", dict(cwd="/x", approval_policy="on-request", model="gpt-5.1-codex-mini" if i == 1 and j and day.month >= 7 else model, effort="medium"))
            ctx.append(1)
        add("response_item", dict(type="function_call", name="exec_command", arguments=json.dumps(dict(cmd="cd app && git status")), call_id=f"call_{len(L)}"))
        if paged and i == 0 and j == 0:                                # тот же вызов записан дважды — считать один раз
            L.append(L[-1]); ctx.append(1)
        add("response_item", dict(type="custom_tool_call", name="apply_patch", input="*** Begin Patch", call_id=f"call_{len(L)}"))
        add("response_item", dict(type="message", role="assistant", content=[dict(type="output_text", text="Done. Tests pass.")]))
    d = os.path.join(root, "archived_sessions") if archived else os.path.join(root, "sessions", f"{day:%Y/%m/%d}")
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, f"rollout-{t:%Y-%m-%dT%H-%M-%S}-{sid}.jsonl")
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(L) + "\n")
    if zst:
        compress(p)
    return sid, asks
total, sessions = 0, 0
day = dt.date(2026, 2, 3)
while day < dt.date(2026, 12, 12):
    for i in range(R.choice([0, 0, 1, 1, 2, 3])):
        sid, asks = write(day, i, paged=day.month > 8, archived=day.month == 4, source=R.choice(["cli", "vscode"]), zst=day.month in (3, 4))
        total, sessions = total + len(asks), sessions + 1
    day += dt.timedelta(R.choice([1, 1, 2, 5]))
sid, asks = write(dt.date(2026, 12, 12), 1, paged=True)
write(dt.date(2026, 12, 12), 2, paged=True, fork=sid, asks=asks + ["try another way"], minute=30)
write(dt.date(2026, 12, 12), 3, source="exec")
write(dt.date(2026, 12, 12), 4, source=dict(subagent="review"), thread="subagent")
total, sessions = total + len(asks) + 1, sessions + 2
with open(os.path.join(root, "history.jsonl"), "w", encoding="utf-8", newline="\n") as f:
    f.write(json.dumps(dict(session_id="gone", ts=1768900000, text="first ever prompt, its transcript is gone")) + "\n")
    f.write(json.dumps(dict(session_id=sid, ts=1797100000, text=asks[0])) + "\n")
print(json.dumps(dict(messages=total + 1, sessions=sessions + 1)))
