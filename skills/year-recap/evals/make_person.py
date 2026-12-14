#!/usr/bin/env python3
"""Выдуманный человек для проверки скилла: Сэм, год в Codex и ChatGPT.

  make_person.py ПАПКА      ПАПКА — его домашний каталог (.codex, Downloads), рядом с ним truth.json

Повторный запуск в ту же папку безопасен: файлы перезаписываются теми же. Сжимает в .jsonl.zst модулем compression.zstd
(Python 3.14+) или программой zstd; без них оставляет файлы несжатыми и предупреждает — числа от этого не меняются.
"""
import datetime as dt, json, os, random, shutil, subprocess, sys, uuid, zipfile
if len(sys.argv) != 2:
    sys.exit(__doc__)
home, R = sys.argv[1], random.Random(11)
if os.path.realpath(home) == os.path.realpath(os.path.expanduser("~")):
    sys.exit(f"не пишу выдуманного человека в настоящую домашнюю папку: {home}")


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
Z = dt.timezone.utc
YEAR = {
 1: [("invoice-api", "set up the repo", ["hey, can you set up a fastapi project for invoices?", "nice. add postgres", "what is alembic and why is it yelling at me"])],
 2: [("invoice-api", "pdf parser", ["parse this pdf invoice, the total is always wrong", "no, the total INCLUDES tax", "still wrong. 2 cents off", "ok 2 cents is fine, ship it"]), ("invoice-api", "two cents", ["i lied, 2 cents is not fine", "find the rounding bug please"])],
 3: [("invoice-api", "flaky ci", ["why is the build red again??", "rerun it", "why is the build red AGAIN", "ok lets actually fix the flaky test"]), ("dotfiles", "terminal", ["make my terminal prettier", "more purple"])],
 4: [("invoice-api", "first customer", ["we have a FIRST CUSTOMER!!!", "they sent a 400 page pdf", "it crashed. of course it crashed", "stream it page by page"])],
 5: [("invoice-api", "scaling", ["add a queue for big pdfs", "redis or rabbit? just pick one", "ok redis"]), ("recipe-site", "recipes", ["new side project! recipes from my grandma", "she writes 'bake until done' how do i model that", "add a field called vibes"])],
 6: [("recipe-site", "search", ["search should find borscht even if i type borsh", "now it finds borscht for everything", "honestly not a bug"]), ("invoice-api", "currencies", ["support euros", "support yen. why does yen have no cents", "i love yen"])],
 7: [("invoice-api", "outage", ["prod is down", "PROD IS DOWN", "what did i do", "oh. i dropped the wrong index", "ok its back. never again", "write a runbook so i never do this again"])],
 8: [("invoice-api", "before vacation", ["turn off the nightly cron, im flying to lisbon tomorrow", "if it breaks it breaks"])],
 9: [("invoice-api", "back", ["im back. what broke", "nothing?? suspicious", "ok turn the cron on"]), ("invoice-api", "rewrite", ["should i rewrite the parser in rust", "talk me out of it", "ok you convinced me. no rust"])],
 10: [("pup-tracker", "puppy app", ["i got a puppy! make an app that tracks walks", "his name is Bolt", "add a button that says GOOD BOY", "make the button bigger"]), ("invoice-api", "rust again", ["what about rust now", "fine, no"])],
 11: [("invoice-api", "100 customers", ["we hit 100 customers today", "can you make the dashboard show confetti", "more confetti"]), ("pup-tracker", "walks", ["bolt walked 5km today, the chart is broken", "ok the chart is fine, bolt is just fast"])],
 12: [("invoice-api", "year end", ["freeze the deploys until january", "ok one small deploy", "ok NOW freeze", "thanks for this year btw"])]}
FILL = ["run the tests", "ok ship it", "explain this error", "commit this", "no, revert that", "why", "looks good", "add a test for it", "thanks!", "try again", "simplify it", "ok ship it"]
CHAT = [(2, "Gift for mom", ["gift ideas for my mom, she has everything"]), (3, "Sourdough", ["why is my sourdough flat", "it is alive but barely"]), (5, "Half marathon plan", ["training plan for a half marathon, i run 5k and hate it"]),
        (6, "Knee hurts", ["my knee hurts after running, should i worry"]), (8, "Lisbon", ["3 days in lisbon, no museums", "where do locals eat", "how to say 'one more pastel de nata' in portuguese"]),
        (9, "Half marathon day", ["what to eat before a half marathon", "i finished!!! 2:14"]), (10, "Puppy", ["puppy ate a sock. is this bad", "he is fine. the sock is not", "how to teach a puppy to sit", "what breed has one ear up"]), (12, "Grandma", ["how to bind a book of grandma's recipes as a gift"])]
truth = dict(codex=0, chatgpt=0, codex_sessions=0, chats=len(CHAT))
MODEL = lambda day: "gpt-5-codex" if day.month < 7 else "gpt-5.1-codex-max"          # летом Сэм сменил модель
SLUG = {5: "gpt-4o", 6: "gpt-4o", 8: "gpt-5", 9: "gpt-5", 10: "gpt-5-thinking", 12: "gpt-5"}  # в остальных чатах модели в выгрузке нет
def rollout(day, hour, cwd, title, asks, i):
    sid, L, ctx = str(uuid.UUID(int=R.getrandbits(128))), [], []    # ctx — записи turn_context, время остальных не сдвигают
    t0 = dt.datetime(day.year, day.month, day.day, hour, R.randrange(50), tzinfo=Z)
    add = lambda typ, p: L.append(json.dumps(dict(timestamp=(t0 + dt.timedelta(seconds=45 * (len(L) - len(ctx)))).strftime("%Y-%m-%dT%H:%M:%S.000Z"), type=typ, payload=p)))
    add("session_meta", dict(id=sid, session_id=sid, timestamp="", cwd=f"/Users/sam/code/{cwd}", originator="codex_cli_rs", cli_version="0.150.0", source="cli", thread_source="user", model_provider="openai"))
    add("response_item", dict(type="message", role="user", content=[dict(type="input_text", text="<environment_context><cwd>x</cwd></environment_context>")]))
    for a in asks:
        paged = day.month > 8
        add("event_msg", dict(type="item_completed", thread_id=sid, turn_id="t", completed_at_ms=0, item=dict(type="UserMessage", id="u", content=[dict(type="text", text=a)])) if paged else dict(type="user_message", message=a))
        add("turn_context", dict(cwd=f"/Users/sam/code/{cwd}", approval_policy="on-request", model=MODEL(day), effort="medium")); ctx.append(1)
        for _ in range(R.randint(1, 6)):
            add("response_item", dict(type="function_call", name="exec_command", arguments=json.dumps(dict(cmd=R.choice(["pytest -q", "git diff", "git status", "rg total", "sed -n 1,80p app.py", "docker ps"]))), call_id=f"call_{len(L)}"))
        if R.random() < .6:
            add("response_item", dict(type="custom_tool_call", name="apply_patch", input="*** Begin Patch", call_id=f"call_{len(L)}"))
        add("response_item", dict(type="message", role="assistant", content=[dict(type="output_text", text=R.choice(["Done. Tests pass.", "You're right, I misread the total. Fixed.", "Fixed and verified.", "I made a mistake in the migration, reverting.", "Looks green now."]))]))
    d = os.path.join(home, ".codex/sessions", f"{day:%Y/%m/%d}"); os.makedirs(d, exist_ok=True)
    p = os.path.join(d, f"rollout-{t0:%Y-%m-%dT%H-%M-%S}-{sid}.jsonl")
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(L) + "\n")
    if day < dt.date(2026, 12, 1):
        compress(p)
    truth["codex"] += len(asks); truth["codex_sessions"] += 1
for m, stories in YEAR.items():
    days = [d for d in (dt.date(2026, m, k) for k in range(5 if m == 1 else 1, 13 if m in (8, 12) else 29)) if d.weekday() < 5 or R.random() < .2]
    if m == 9: days = [d for d in days if d.day > 3]
    for n, (cwd, title, asks) in enumerate(stories):
        rollout(days[(n + 1) * len(days) // (len(stories) + 1)], 23 if m == 7 else R.choice([8, 9, 14, 20, 21]), cwd, title, asks + R.sample(FILL, 2), 0)
    for d in R.sample(days, min(len(days), {3: 14, 7: 16, 8: 4, 11: 15}.get(m, 9))):
        for i in range(R.choice([1, 1, 2, 3])):
            rollout(d, R.choice([8, 9, 9, 10, 14, 20, 21, 22]), R.choice([s[0] for s in stories] + ["invoice-api"]), "", R.sample(FILL, R.randint(2, 7)), i)
conv = []
for m, title, asks in CHAT:
    t, mp, prev = dt.datetime(2026, m, 17 if m == 8 else R.randint(5, 12), 19, 20, tzinfo=Z).timestamp(), {"root": dict(id="root", message=None, parent=None, children=[])}, "root"
    for a in asks:
        for role, txt in (("user", a), ("assistant", "Sure! Here is an idea.")):
            i = str(uuid.UUID(int=R.getrandbits(128))); t += 60
            meta = dict(model_slug=SLUG[m]) if role == "assistant" and m in SLUG else {}
            mp[i] = dict(id=i, parent=prev, children=[], message=dict(id=i, author=dict(role=role), create_time=t, content=dict(content_type="text", parts=[txt]), metadata=meta)); mp[prev]["children"].append(i); prev = i
        truth["chatgpt"] += 1
    conv.append(dict(title=title, create_time=t, update_time=t, mapping=mp, current_node=prev, conversation_id=str(uuid.UUID(int=R.getrandbits(128)))))
os.makedirs(os.path.join(home, "Downloads"), exist_ok=True)
with zipfile.ZipFile(os.path.join(home, "Downloads", "chatgpt-export-2026-12-13.zip"), "w") as z:
    z.writestr("conversations.json", json.dumps(conv)); z.writestr("user.json", "{}")
with open(os.path.join(home, "..", "truth.json"), "w", encoding="utf-8") as f:
    json.dump(truth, f)
print(truth)
