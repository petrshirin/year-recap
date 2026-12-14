#!/usr/bin/env python3
"""Автопроверка скилла year-recap на выдуманных данных: заменяет ручную «Проверку после правок».

  python3 evals/check.py [--keep] [--only a,e,f] [--strict]

Запускается из любой папки, работает во временной папке и убирает её за собой. --keep оставляет её и печатает путь:
там рекап Сэма sam/work/recap-2026.html и all.png — образец для снимков. Печатает строку на проверку:
ok — прошла, skip — пропущена (нет zstd, браузера или базы поясов) с причиной, FAIL — сломано. Код выхода 1, если есть FAIL,
а с --strict — и если что-то пропущено (для CI, где zstd, браузер и пояса поставлены заранее).

Настоящую историю не читает: collect.py всегда получает --home с выдуманной папкой. HOME не меняет: Chrome с чужой
HOME засыпает macOS окнами связки ключей. Только стандартная библиотека, Python 3.9+, macOS, Linux и Windows.
"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile, time

sys.dont_write_bytecode = True                                         # browser() импортирует build.py: без __pycache__ в скилле
EVALS = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(EVALS)
YEAR = "2026"                      # выдуманные данные — 2026 год; без --year collect.py возьмёт текущий и ничего не найдёт
CODEX = dict(messages=642, sessions=164)                               # эталон Codex, evals/make_codex_fixture.py
CODEX_MODELS = {"GPT-5-codex", "GPT-5.1-codex", "GPT-5.1-codex-mini"}
SAM = dict(messages=1017, sessions=220)                                # выдуманный Сэм, evals/make_person.py
# Что модель сделала бы на шагах 2–3 для Сэма: темы и свои счётчики. На них ссылается evals/sam_recap.json
SAM_THEMES = {"Shipping": "ship|commit|deploy|freeze|cron|runbook",
              "Fixing": "fix|bug|wrong|red|flaky|crash|down|broke|error|revert|try again",
              "Building": "add|set up|make|support|queue|parser|search|app|dashboard|button|chart",
              "Understanding": "why|explain|what is|should i|talk me"}
SAM_COUNTS = [("ship", "ok ship it", "user"), ("rust", r"\brust\b", "user"), ("why", r"^why\W*$", "user"),
              ("tryagain", "try again", "user"), ("simplify", "simplify it", "user"), ("revert", "no, revert that", "user"),
              ("oops", "I made a mistake", "reply"), ("right", "You're right", "reply")]
CHILD = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")   # кириллица в выводе через трубу и на Windows


class Skip(Exception):
    pass


class Fail(Exception):
    pass


def tail(p, n=12):
    lines = ((p.stdout or "") + (p.stderr or "")).strip().splitlines()
    return "\n".join(lines[-n:])


def run(cmd, env=None, timeout=600):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL,
                              env=env or CHILD, timeout=timeout)
    except subprocess.TimeoutExpired:
        name = next((os.path.basename(x) for x in cmd if x.endswith(".py")), cmd[0])
        raise Fail(f"{name}: не уложился в {timeout} с")


def py(script, *args, ok=True, env=None):
    """Скрипт скилла (путь от папки скилла) текущим интерпретатором."""
    p = run([sys.executable, os.path.join(SKILL, script)] + list(args), env=env)
    if ok and p.returncode:
        raise Fail(f"{script} упал с кодом {p.returncode}:\n{tail(p)}")
    return p


def collect(home, out, *extra, equals=False):
    """collect.py только с --home: без него он читает настоящую историю человека."""
    if not os.path.realpath(home).startswith(os.path.realpath(TMP) + os.sep):
        raise Fail(f"--home вне временной папки: {home}")
    return py("scripts/collect.py", *([f"--home={home}"] if equals else ["--home", home]), "--out", out, "--year", YEAR, *extra)


def facts(work, *args):
    py("scripts/facts.py", work, *args)
    with open(os.path.join(work, "facts.json"), encoding="utf-8") as f:
        return json.load(f)


def expect(what, got, want):
    if got == want:
        return
    if isinstance(got, dict) and isinstance(want, dict):              # только то, что разошлось
        keys = sorted(k for k in set(got) | set(want) if got.get(k) != want.get(k))
        raise Fail(f"{what}: " + "; ".join(f"{k} — ждали {want.get(k)}, получили {got.get(k)}" for k in keys))
    raise Fail(f"{what}: ждали {want}, получили {got}")


def zstd_way():
    """Чем читать и писать .jsonl.zst — так же выбирают scripts/sources/common.py и генераторы."""
    try:
        from compression import zstd  # noqa: F401                 Python 3.14+, если собран с libzstd
        return "модуль compression.zstd"
    except ImportError:
        return "программа zstd" if shutil.which("zstd") else None


def need_tz(*names):
    try:
        from zoneinfo import ZoneInfo
        for n in names:
            ZoneInfo(n)
    except Exception:
        raise Skip("нет базы часовых поясов (Windows без пакета tzdata: pip install tzdata) — facts.py --tz не работает")


def browser():
    sys.path.insert(0, os.path.join(SKILL, "scripts"))
    try:
        from build import browser as find                              # тот же поиск, что у сборщика
        return find()
    except Exception:
        return None
    finally:
        sys.path.pop(0)


def zst_files(root):
    return sum(f.endswith(".zst") for _, _, fs in os.walk(root) for f in fs)


# ---------- данные: делаются один раз, по первому требованию ----------
_made = {}


def made(key, build):
    if key not in _made:
        try:
            _made[key] = (build(), None)
        except (Fail, Skip) as e:
            _made[key] = (None, e)
    value, error = _made[key]
    if isinstance(error, Skip):
        raise Skip(str(error))
    if error:
        raise Fail(f"нет данных: {error}")
    return value


def fixture():
    def build():
        home = os.path.join(TMP, "codex-home")
        p = py("evals/make_codex_fixture.py", os.path.join(home, ".codex"))
        truth = json.loads(p.stdout.strip().splitlines()[-1])
        expect("make_codex_fixture.py сам насчитал", truth, CODEX)
        return home
    return made("fixture", build)


def codex_work():
    def build():
        work = os.path.join(TMP, "codex-work")
        collect(fixture(), work)
        return work
    return made("codex_work", build)


def sam():
    def build():
        home = os.path.join(TMP, "sam", "home")
        py("evals/make_person.py", home)
        with open(os.path.join(TMP, "sam", "truth.json"), encoding="utf-8") as f:
            t = json.load(f)
        expect("make_person.py сам насчитал", dict(messages=t["codex"] + t["chatgpt"], sessions=t["codex_sessions"] + t["chats"]), SAM)
        work = os.path.join(TMP, "sam", "work")
        collect(home, work)
        return work
    return made("sam", build)


def sam_facts():
    def build():
        need_tz("UTC")
        work = sam()
        F = facts(work, "--tz", "UTC")
        with open(os.path.join(work, "themes.json"), "w", encoding="utf-8") as f:
            json.dump(SAM_THEMES, f, ensure_ascii=False)
        py("scripts/facts.py", work, "--themes")
        for name, rx, who in SAM_COUNTS:
            py("scripts/facts.py", work, "--count", name, rx, "--who", who)
        return F
    return made("sam_facts", build)


def recap(work, data, *flags):
    with open(os.path.join(work, "recap.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    return py("scripts/build.py", work, *flags, ok=False)


def sam_recap():
    with open(os.path.join(EVALS, "sam_recap.json"), encoding="utf-8") as f:
        return json.load(f)


# ---------- проверки ----------
def check_a():
    """эталон Codex: collect --home, facts --tz UTC"""
    need_tz("UTC")
    F = facts(codex_work(), "--tz", "UTC")
    expect("сообщений и сессий", dict(messages=F["total"]["messages"], sessions=F["total"]["sessions"]), CODEX)
    expect("источники", sorted(F["sources"]), ["codex"])           # чужого (настоящей истории) быть не должно
    names = {m["name"] for m in F.get("models") or []}
    expect("модели", names, CODEX_MODELS)
    by_month = F.get("models_by_month") or {}
    if "2026-04" not in by_month:                                      # в апреле модель только в session_meta
        raise Fail("models_by_month: нет апреля — модель из session_meta не подхватилась")
    if "2026-03" in by_month:                                          # в марте старый формат без модели
        raise Fail("models_by_month: есть март, хотя модели там не записаны")
    n = zst_files(fixture())
    return f"сообщений {CODEX['messages']}, сессий {CODEX['sessions']}, модели: {', '.join(sorted(names))}; сжатых файлов: {n}"


def check_b():
    """выдуманный Сэм: Codex и выгрузка ChatGPT"""
    F = sam_facts()
    expect("сообщений и сессий", dict(messages=F["total"]["messages"], sessions=F["total"]["sessions"]), SAM)
    expect("источники", sorted(F["sources"]), ["chatgpt", "codex"])
    if not F.get("models"):
        raise Fail("в facts.json нет моделей")
    return f"сообщений {SAM['messages']}, сессий {SAM['sessions']}, источники: codex, chatgpt"


def check_c():
    """--home=ПАПКА и --home ПАПКА дают один и тот же events.jsonl"""
    other = os.path.join(TMP, "codex-work-equals")
    collect(fixture(), other, equals=True)
    for name in ("events.jsonl", "sources.json"):
        with open(os.path.join(codex_work(), name), "rb") as f1, open(os.path.join(other, name), "rb") as f2:
            if f1.read() != f2.read():
                raise Fail(f"{name} различается")
    return "events.jsonl и sources.json совпадают байт в байт"


def check_d():
    """--add папки .codex под чужим именем при пустой --home"""
    need_tz("UTC")
    backup = os.path.join(TMP, "backup-laptop")
    shutil.copytree(os.path.join(fixture(), ".codex"), backup)
    empty, work = os.path.join(TMP, "empty-home"), os.path.join(TMP, "add-work")
    os.makedirs(empty)
    collect(empty, work, "--add", backup)
    F = facts(work, "--tz", "UTC")
    expect("сообщений и сессий", dict(messages=F["total"]["messages"], sessions=F["total"]["sessions"]), CODEX)
    return f"сообщений {CODEX['messages']}, сессий {CODEX['sessions']}, как у эталона"


def check_e():
    """границы года в трёх поясах и активное время, ответ посчитан вручную"""
    zones = ("UTC", "Asia/Tokyo", "America/New_York")
    need_tz(*zones)
    done = []
    for tz in zones:
        work = os.path.join(TMP, "edges-" + tz.replace("/", "-"))
        py("evals/make_year_edges.py", work)
        with open(os.path.join(work, "expected.json"), encoding="utf-8") as f:
            want = json.load(f)[tz]
        F = facts(work, "--tz", tz)
        got = dict(messages=F["total"]["messages"], sessions=F["total"]["sessions"], active_days=F["total"]["active_days"],
                   active_hours=F["work"]["active_hours"], first=F["period"]["first"], last=F["period"]["last"])
        if "longest" in want:                                          # в минутах: ловит то, что скрывает округление часов
            got["longest"] = {k: v for k, v in (F["records"].get("longest_active") or {}).items() if k in ("minutes", "hours", "date")}
        if "models" in want:
            got["models"] = {m["name"]: m["replies"] for m in F.get("models") or []}
        expect(tz, got, want)
        done.append(f"{tz} {got['messages']}/{got['sessions']}/{got['active_days']}/{got['active_hours']}")
    return "сообщений/сессий/дней/активных часов: " + "; ".join(done)


def check_f():
    """сборка готового рекапа Сэма (evals/sam_recap.json) без замечаний"""
    sam_facts()
    work = sam()
    data = sam_recap()
    p = recap(work, data, "--shots")
    if p.returncode:
        raise Fail(f"build.py упал с кодом {p.returncode}:\n{tail(p)}")
    out = (p.stdout or "") + (p.stderr or "")
    bad = [line for line in out.splitlines() if line.startswith(("? ", "! "))]
    if bad:
        raise Fail("замечания сборщика:\n" + "\n".join(bad))
    page = os.path.join(work, f"recap-{YEAR}.html")
    with open(page, encoding="utf-8") as f:
        html = f.read()
    ext = re.findall(r"""(?:src|href)\s*=\s*["']?(?:https?:)?//[^"'\s>]+|url\(\s*["']?(?:https?:)?//[^)]+|@import""", html, re.I)
    if ext:
        raise Fail("в HTML внешние ссылки: " + ", ".join(sorted(set(ext))[:5]))
    LAYOUT["out"] = out
    return f"карточек {len(data['cards'])}, {len(html.encode('utf-8')) // 1024} КБ, без замечаний и внешних ссылок"


def check_f_layout():
    """вёрстка рекапа Сэма в браузере и all.png"""
    if "out" not in LAYOUT:
        raise Skip("рекап не собран — см. строку выше")
    out = LAYOUT["out"]
    if "Вёрстка не проверена" in out:
        raise Skip("нет Chrome, Edge или Chromium — build.py вёрстку не проверял")
    if "Вёрстка: замечаний нет" not in out:
        raise Fail("нет отчёта о вёрстке:\n" + out.strip()[-600:])
    png = os.path.join(sam(), "all.png")
    with open(png, "rb") as f:
        if f.read(8) != b"\x89PNG\r\n\x1a\n":
            raise Fail("all.png — не картинка PNG")
    return f"замечаний нет, all.png {os.path.getsize(png) // 1024} КБ"


def check_f_quiz():
    """викторина рекапа Сэма в браузере: сценарии evals/quiz_test.py"""
    if "out" not in LAYOUT:
        raise Skip("рекап не собран — см. строку выше")
    sys.path.insert(0, EVALS)
    try:
        from quiz_test import run as scenarios
    finally:
        sys.path.pop(0)
    res, err = scenarios(os.path.join(sam(), f"recap-{YEAR}.html"))
    if res is None and err and err.startswith("нет Chrome"):
        raise Skip(err)
    bad = [f"{n}: {w}" + (f" [{s}]" if s else "") for n, rows in (res or {}).items() for w, ok, s in rows if not ok] + ([err] if err else [])
    if bad:
        raise Fail("\n".join(bad[:10]))
    return (f"сценариев {len(res)}, проверок {sum(map(len, res.values()))}: счёт не больше числа вопросов, "
            "начатую викторину не пролистать до счёта, назад листается")


def check_f_notes():
    """замечания сборщика: доли, спойлеры викторины, слово после числа, нет факта"""
    sam_facts()
    work = os.path.join(TMP, "notes-work")                             # своя папка: рекап Сэма в sam/work остаётся образцом
    os.makedirs(work, exist_ok=True)
    for name in ("facts.json", "events.jsonl"):
        shutil.copy(os.path.join(sam(), name), work)
    with open(os.path.join(work, "facts.json"), encoding="utf-8") as f:
        F = json.load(f)
    ru = {"meta": {"lang": "ru"}, "cards": [
        {"type": "cover", "name": "СЭМ × CODEX", "note": "проверка"},
        {"type": "numbers", "title": "Год", "hero": {"value": "{total.messages}", "label": "{total.messages#сообщение|сообщения|сообщений}"},
         "tiles": [{"value": "{total.sessions}", "label": "{total.sessions#сессия|сессии|сессий}"}, {"value": "{rhythm.night}", "label": "% сообщений ночью"},
                   {"value": "{work.active_hours} ч", "label": "в переписке"}], "calendar": {"marks": [{"date": "2026-06-14", "label": "переезд"}]}},
        {"type": "rhythm", "title": "Ритм", "text": "Половина года — за {rhythm.half_days|день|дня|дней}.\nУтро и вечер: {rhythm.morning}–{rhythm.evening}%.",
         "note": "После 22:00 — {rhythm.late}, остальное днём."},
        {"type": "moment", "art": "home", "headline": "{records.pause.n|день|дня|дней}\nтишины", "text": "По 12–14 раз в час.\n14 июня, в 14:30 — переезд."},
        {"type": "records", "title": "Рекорды", "items": [{"value": "{records.day.n}", "text": "за день", "wear": "phones"},
                                                          {"value": "14", "text": "раз «ну что там»", "wear": "lens"}]},
        {"type": "quiz", "questions": [{"q": "Сколько раз ты спросил «ну что там»?", "options": ["9", "14", "31"], "answer": 1, "comment": "Там всё было."}]},
        {"type": "letter", "greeting": "Сэм,", "paragraphs": ["Ты сходил в {custom.why} похода.", "«почему» — {custom.why} — рекорд. {work.active_hours} ч, {rhythm.late}% ночью."],
         "sign": "— твой Codex"}]}
    p = recap(work, ru)
    out = (p.stdout or "") + (p.stderr or "")
    if p.returncode:
        raise Fail(f"build.py упал с кодом {p.returncode}:\n{tail(p)}")
    notes = [x for x in out.splitlines() if x.startswith("? ")]
    share = [x for x in notes if "доля в процентах" in x]
    if [x for x in share if "{rhythm.late}" not in x] or not share:   # half_days — дни; диапазон и % в подписи плитки — не замечание
        raise Fail("доли: ждали одно замечание про {rhythm.late}, получили:\n" + "\n".join(share or ["ничего"]))
    spoil = [x for x in notes if "викторина" in x]
    if len(spoil) != 1 or "карточке 5:records" not in spoil[0]:          # 2026-06-14, 12–14, 14 июня, 14:30 — не ответ «14»
        raise Fail("спойлер: ждали «14» на карточке 5:records, получили:\n" + "\n".join(spoil or ["ничего"]))
    words = [x for x in notes if "число пересчитают" in x]
    if len(words) != 1 or "{custom.why} похода" not in words[0]:      # «— рекорд», «ч», «%» — не замечание
        raise Fail("слово после числа: ждали одно замечание про «{custom.why} похода», получили:\n" + "\n".join(words or ["ничего"]))
    la = F["records"].get("longest_active") or {}
    have = "minutes" if "minutes" in la else "hours"
    ru["cards"][4]["items"][1] = {"value": "{records.longest_active.%s}" % ("hours" if have == "minutes" else "minutes"), "text": "без перерыва"}
    p = recap(work, ru)
    out = (p.stdout or "") + (p.stderr or "")
    if not p.returncode or "нет факта {records.longest_active." not in out or la and have not in out:
        raise Fail(f"нет факта: ждали остановку и подсказку, что в records.longest_active есть {have}:\n{tail(p)}")
    return "доли, спойлер «14», «{custom.why} похода» и подсказка для records.longest_active — как ждали"


def check_g():
    """--public ловит папку проекта и номер задачи"""
    sam_facts()
    work = sam()
    full = sam_recap()
    keep = [c for c in full["cards"] if c["type"] in ("cover", "numbers", "letter")]
    clean = dict(meta=dict(full["meta"]), cards=keep)
    p = recap(work, clean, "--public")
    if p.returncode:
        raise Fail(f"чистый рекап с --public не собрался:\n{tail(p)}")
    bad = keep[:1] + [dict(type="moment", art="rocket", headline="Invoice API", text="Three releases in one week")] + keep[1:-1] + \
          [dict(keep[-1], ps="P.S. Closed ABC-123 at last.")]
    for how, data, flags in (("--public", dict(meta=dict(full["meta"]), cards=bad), ["--public"]),
                             ('"public": true', dict(meta=dict(full["meta"], public=True), cards=bad), [])):
        p = recap(work, data, *flags)
        out = (p.stdout or "") + (p.stderr or "")
        if not p.returncode:
            raise Fail(f"с {how} собрался рекап с названием проекта и номером задачи")
        for what in ("Invoice API", "ABC-123"):
            if what not in out:
                raise Fail(f"с {how} сборщик не назвал «{what}»:\n{tail(p)}")
    return "чистый собирается, «Invoice API» (папка invoice-api) и «ABC-123» останавливают и --public, и \"public\": true"


def check_h():
    """сжатые .jsonl.zst: без zstd collect.py предупреждает, а не падает"""
    way = zstd_way()
    if not way:
        raise Skip("нет программы zstd, а у Python нет compression.zstd (он есть с 3.14) — генераторы оставили файлы "
                   "несжатыми, a–g проверены на них, чтение .zst не проверено")
    need_tz("UTC")
    n = zst_files(fixture())
    if not n:
        raise Fail("в эталоне нет сжатых файлов, хотя zstd есть")
    # Отнимаем zstd у дочернего процесса: прячем модуль и убираем из PATH папки с программой
    path = os.pathsep.join(d for d in os.environ.get("PATH", "").split(os.pathsep) if d and not shutil.which("zstd", path=d))
    shim = ("import runpy, sys; sys.modules['compression.zstd'] = None; sys.argv = sys.argv[1:]; "
            "runpy.run_path(sys.argv[0], run_name='__main__')")
    work = os.path.join(TMP, "no-zstd-work")
    p = run([sys.executable, "-c", shim, os.path.join(SKILL, "scripts", "collect.py"), "--home", fixture(), "--out", work,
             "--year", YEAR], env=dict(CHILD, PATH=path))
    if p.returncode:
        raise Fail(f"без zstd collect.py упал с кодом {p.returncode}:\n{tail(p)}")
    if "zstd" not in p.stderr or str(n) not in p.stderr:
        raise Fail(f"без zstd нет предупреждения о {n} непрочитанных файлах:\n{tail(p)}")
    F = facts(work, "--tz", "UTC")
    if not 0 < F["total"]["messages"] < CODEX["messages"]:
        raise Fail(f"без zstd насчитано {F['total']['messages']} сообщений — ждали меньше {CODEX['messages']}, но не ноль")
    return f"читает {way}; без него сжатые файлы ({n}) пропущены с предупреждением, остальное посчитано"


def check_i():
    """выброшенная сессия не считается нигде, ручные ревью — не расписание, digest.md в бюджете; ответ посчитан вручную"""
    need_tz("UTC")
    work, big, rows, t0 = os.path.join(TMP, "drop-work"), os.path.join(TMP, "big-work"), [], 1772366400000   # 01.03.2026 12:00 UTC
    at = lambda m: t0 + int(m * 60000)                                 # m — минуты от t0
    u = lambda m, sid, text: rows.append(dict(k="user", ts=at(m), sid=sid, source="claude-code", text=text, project="/Users/anya/work/pottery", images=0, title=""))
    a = lambda m, sid, model, text="готово": rows.append(dict(k="reply", ts=at(m), sid=sid, source="claude-code", text=text, model=model))
    tl = lambda m, sid, name, sub=False: rows.append(dict(k="tool", ts=at(m), sid=sid, source="claude-code", name=name, detail="x", sub=sub))
    ev = lambda m, sid, name, value=1: rows.append(dict(k="event", ts=at(m), sid=sid, source="claude-code", name=name, value=value))
    O, H, S4 = "claude-opus-4-5-20251101", "claude-haiku-4-5-20251001", "claude-sonnet-4-5-20250929"
    u(0, "keep", "сделай сайт мастерской"), a(1, "keep", O), tl(2, "keep", "shell"), tl(2.5, "agent-k", "read", True)
    u(1440, "cmd", "/model"), a(1441, "cmd", H), tl(1442, "cmd", "shell")              # без сообщений человека: в счёте остаётся
    u(2880, "test", "/model"), u(2881, "test", "прогони тест рекапа"), a(2882, "test", S4, "Я ошибся")   # --drop видит второе
    tl(2883, "test", "mcp"), tl(2883.5, "agent-t", "read", True), ev(2884, "test", "interrupt"), ev(2884, "test", "pr", "https://git.example.com/pull/2")
    for i, m in enumerate((4993, 7480, 9885, 13170, 15235)):            # одна ручная просьба, разные ссылки, случайное время
        u(m, f"review{i}", f"Сделай ревью https://git.example.com/pottery/pull/81{i} — проверь тесты, стиль и миграции")
    for d in range(20, 27):                                            # расписание: неделю каждый день в 09:0x
        u(d * 1440 - 180 + d % 3, f"daily{d}", "Собери сводку по входящим письмам и задачам за вчера и предложи план на день")
        a(d * 1440 - 179, f"daily{d}", S4), tl(d * 1440 - 178, f"daily{d}", "mcp")
    for d in range(30, 35):                                            # расписание дважды в день: два окна времени суток
        for n, off in enumerate((-130, 170)):
            u(d * 1440 + off + d % 4, f"twice{d}-{n}", "Проверь новые объявления о мастерских в Казани и пришли короткий список подходящих")
    words = "стол полка заказ клиент доска лак морилка сайт каталог оплата склад отчёт сервер ошибка тест сборка ветка релиз".split()
    for d, data in ((work, sorted(rows, key=lambda r: r["ts"])), (big, [dict(k="user", ts=1767312000000 + s * 20000000 + j * 60000, sid=f"b{s}",
            source="claude-code", text=" ".join(words[(s * 7 + j * 3 + i * i) % len(words)] for i in range(40)), project=f"/Users/boris/work/p{s % 60}" if s % 10 else "",
            images=0, title="") for s in range(1500) for j in range(8)])):
        os.makedirs(d)
        with open(os.path.join(d, "events.jsonl"), "w", encoding="utf-8") as f:
            f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in data)
        with open(os.path.join(d, "sources.json"), "w", encoding="utf-8") as f:
            json.dump(dict(year=2026, sources={}), f)
    facts(work, "--tz", "UTC", "--drop", "тест рекапа")
    py("scripts/facts.py", work, "--count", "oops", "ошиб", "--who", "reply"), py("scripts/facts.py", work, "--count", "-", "ревью")
    F = facts(work)                                                    # --drop не повторяем: он сохранён в facts.json
    w = F["work"]
    expect("выброшенная сессия (с ответами, вызовами и подагентом) после --drop", dict(
        calls=w["calls"], interrupts=w["interrupts"], prs=w["prs"], models={m["name"]: m["replies"] for m in F["models"]}, custom=F["custom"]),
        dict(calls=3, interrupts=0, prs=0, models={"Claude Opus 4.5": 1, "Claude Haiku 4.5": 1}, custom={"oops": 0}))
    expect("расписание против ручных ревью", dict(sessions=F["total"]["sessions"], scheduled=F["total"]["scheduled_sessions"]), dict(sessions=6, scheduled=17))
    facts(big, "--tz", "UTC")
    with open(os.path.join(big, "digest.md"), encoding="utf-8") as f:
        head, size = f.readline(), os.path.getsize(os.path.join(big, "digest.md"))
    if size > 46 * 1024 or "сокращено" not in head:
        raise Fail(f"digest.md на 12 000 сообщений: {size // 1024} КБ, ждали до 45 и пометку о сокращении в первой строке: {head.strip()}")
    return f"--drop убрал ответы, вызовы и модели; 5 ревью остались, 17 запусков двух расписаний отсеяны; digest.md большой истории {size // 1024} КБ"


CHECKS = [("a", "эталон Codex", check_a), ("b", "выдуманный Сэм", check_b), ("c", "--home=ПАПКА и --home ПАПКА", check_c),
          ("d", "--add копии .codex", check_d), ("e", "границы года и активное время", check_e),
          ("f", "сборка рекапа Сэма", check_f), ("f", "вёрстка в браузере", check_f_layout),
          ("f", "викторина в браузере", check_f_quiz), ("f", "замечания сборщика", check_f_notes),
          ("g", "--public", check_g), ("h", "zstd", check_h), ("i", "--drop, расписания, бюджет выжимки", check_i)]
LAYOUT, SELECTED, TMP = {}, set(), ""


def main():
    global TMP
    for s in (sys.stdout, sys.stderr):                                 # Windows: вывод в трубу иначе в cp1252
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--keep", action="store_true", help="не удалять временную папку")
    a.add_argument("--only", help="только эти проверки, через запятую: a,b,c,d,e,f,g,h,i")
    a.add_argument("--strict", action="store_true", help="пропуск считать провалом")
    a = a.parse_args()
    SELECTED.update(x.strip() for x in (a.only or "abcdefghi").replace(",", ""))
    exe = browser()
    print(f"year-recap check: Python {sys.version.split()[0]} ({sys.executable}), {sys.platform}; "
          f"zstd: {zstd_way() or 'нет'}; браузер: {exe or 'нет'}")
    TMP = os.path.realpath(tempfile.mkdtemp(prefix="year-recap-check-"))
    started, counts = time.time(), dict(ok=0, skip=0, FAIL=0)
    try:
        for key, title, fn in CHECKS:
            if key not in SELECTED:
                continue
            t = time.time()
            try:
                status, text = "ok", fn()
            except Skip as e:
                status, text = "skip", f"пропущено: {e}"
            except Fail as e:
                status, text = "FAIL", str(e)
            except Exception as e:                                     # ошибка самой проверки — тоже провал
                status, text = "FAIL", f"{type(e).__name__}: {e}"
            counts[status] += 1
            first, *rest = text.splitlines() or [""]
            print(f"{status:4}  {key}  {title}: {first} ({time.time() - t:.1f} с)")
            for line in rest:
                print("            " + line)
            sys.stdout.flush()
    finally:
        if a.keep:
            print(f"временная папка оставлена: {TMP}")
        else:
            shutil.rmtree(TMP, ignore_errors=True)
    print(f"итог: ok {counts['ok']}, skip {counts['skip']}, FAIL {counts['FAIL']} за {time.time() - started:.0f} с"
          + (" — с --strict пропуск считается провалом" if a.strict and counts["skip"] else ""))
    return 1 if counts["FAIL"] or a.strict and counts["skip"] else 0


if __name__ == "__main__":
    sys.exit(main())
