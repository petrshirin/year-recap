#!/usr/bin/env python3
"""Шаг 4. recap.json + facts.json -> один HTML-файл без внешних ссылок, затем проверка вёрстки в Chrome.

  build.py DIR [--out recap.html] [--shots] [--cards] [--public]     по умолчанию DIR/recap-ГГГГ.html
  --shots — все карточки и вопросы викторины на одной картинке DIR/all.png, для проверки
  --cards — каждая карточка отдельным PNG 1080×1920 в DIR/cards, когда рекап готов
  --public — рекап для других: остановиться, если на карточках есть название папки проекта или номер задачи.
             То же включает "public": true в meta recap.json. Файлы свои: recap-ГГГГ-public.html, all-public.png, cards-public
Подстановки в текстах: {total.messages}, {total.messages|сообщение|сообщения|сообщений}, {records.day.date:date}, {rhythm.peak_hour:hour}
{total.pages#страница|страницы|страниц} — только слово, без числа
"""
from __future__ import annotations
import argparse, datetime as dt, difflib, html, json, os, re, shutil, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from facts import GENERIC, SECRET, TICKET  # noqa: E402   TICKET — номер задачи вида ABC-123, тот же, что в total.tickets
# Части путей, по которым проект не узнать: служебные папки и имена самих помощников (.claude, .codex)
PLAIN = GENERIC | {"library", "application support", "mobile documents", "com~apple~clouddocs", "volumes", "mnt", "private", "var", "tmp", "temp", "opt",
                   "srv", "root", "sessions", "outputs", "uploads", "config", "dropbox", "onedrive", "claude", "codex", "chatgpt", "openai", "anthropic",
                   "gemini", "cursor", "copilot", "frontend", "backend", "server", "client", "apps", "packages", "services", "libs", "docs", "notes", "tests", "scripts"}
CHOICE = {"type", "art", "scene", "wear", "shape", "theme", "mascots", "lang"}   # значения из списка, а не текст
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UI = {
 "ru": dict(open="Открыть", again="Посмотреть ещё раз", peak="твой час пик", morning="утро", day="день", evening="вечер", night="ночь", less="тише", more="громче",
            me="я", you="ты", score="Счёт", replay="Сыграть ещё раз", next="Дальше", nextq="Следующий", result="Узнать счёт", scratch="Сотри слой или нажми на ответ",
            verdicts=["Ты точно не подсматривал в логи?", "Знаешь нас лучше, чем grep.", "Память сжалась, бывает.", "Зато теперь точно запомнишь."]),
 "en": dict(open="Open the box", again="Watch again", peak="your peak hour", morning="morning", day="day", evening="evening", night="night", less="less", more="more",
            me="me", you="you", score="Score", replay="Play again", next="Next", nextq="Next question", result="See the score", scratch="Scratch or tap an answer",
            verdicts=["Sure you didn't peek at the logs?", "You know us better than grep does.", "Context got compacted. It happens.", "Well, now you'll remember."])}
NEED = dict(cover="name note", numbers="title hero tiles", ranking="title items", layers="title text items", trend="title chart_title", eras="title items",
            moment="art headline text", postcard="title scene hero quotes", rhythm="title text", records="title items", receipt="title header groups total footer",
            language="title words", quiz="questions", persona="label title text", summary="who title columns tiles", letter="greeting paragraphs sign")
MONTHS = "января февраля марта апреля мая июня июля августа сентября октября ноября декабря".split()
WHEN = "январ|феврал|март|апрел|ма[йя]|июн|июл|август|сентябр|октябр|ноябр|декабр|jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec"
MONTH = (r"(?:январ|феврал|март|апрел|июн|июл|август|сентябр|октябр|ноябр|декабр)\w*|ма[йяе]|січня|лютого|березня|квітня|травня|червня|липня|серпня"
         r"|вересня|жовтня|листопада|грудня|jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?")
QUOTED = {"quote", "quotes", "when", "date", "quote_date", "options", "year", "name", "before", "after", "type", "scene", "art", "wear"}
PCT = r"%|процент|відсот|працэнт|percent|per ?cent|prozent|pour ?cent|por ?cien|por ?cent"
# Доли в процентах из facts.py: rhythm (peak_hour — час, half_days — число дней), share у projects, themes и models, themes_by_month, themes_unknown.
# custom.* — свои счётчики, это числа, даже если метрика названа share
SHARE = re.compile(r"\{(rhythm\.(?:morning|day|evening|night|weekend_days|weekend|late)|themes_by_month\.[^{}|:#]+|themes_unknown|(?!custom\.)[\w.]+\.share)"
                   r"((?:[|#:][^{}]*)?)\}")
# Слова, которые после числа с ним не согласуются, несклоняемые слова и сокращения единиц: формы через | им не нужны (ru, uk, be; слова до 2 букв не в счёт)
LOOSE = set("""для без при через над под про между против после перед среди вместо кроме около вокруг сверх или что чтобы как когда если нет уже ещё еще
только лишь почти ровно примерно больше меньше раньше позже назад подряд всего итого плюс минус это так тоже даже вот там тут где был была было были
будет есть стало стали осталось прошло прошли пришлось ушло ушли она оно они его её ее их мне тебе ему нам вам меня тебя нас вас ночью днём днем утром
вечером сегодня вчера тогда теперь сейчас всегда снова опять вместе сразу потом почему зачем спасибо пожалуйста окей кофе кафе метро кино такси фото
видео демо меню хобби эмодзи мин сек тыс млн млрд руб грн коп мес нед стр чел сут від під між після або але щоб коли якщо вже ще лише тільки поспіль
разом всього мінус теж навіть ось був була було були буде залишилось вона воно вони його її мені тобі мене дякую праз пад пра паміж пасля перад што
калі ужо яшчэ толькі запар усяго гэта таксама нават вось быў былі будзе яна яно яны яго іх табе мяне цябе дзякуй""".split())


def look(F, path):
    v = F
    for k in path.split("."):
        v = v[int(k)] if isinstance(v, list) else v[k]
    return v


def lost(F, path):
    """Почему по пути нет числа или текста: где путь оборвался и что там есть рядом."""
    v, done = F, []
    for k in path.split("."):
        at = ".".join(done) or "facts.json"
        if v is None:
            return f"{at} = null, данных нет"
        if isinstance(v, dict) and k not in v:
            near = difflib.get_close_matches(k, list(v), 1)
            got = f"есть: {', '.join(list(v)[:15])}{', …' if len(v) > 15 else ''}" if v else "там пусто"
            how = f". Посчитай: facts.py DIR --count {k} 'регулярка'" if done == ["custom"] else ""
            return f"в {at} нет {k}" + (f" (может, {near[0]}?)" if near else "") + f"; {got}{how}"
        if isinstance(v, list):
            if not re.fullmatch(r"-?\d+", k) or not -len(v) <= int(k) < len(v):
                return f"в {at} " + (f"номера от 0 до {len(v) - 1}" if v else "пустой список")
            v = v[int(k)]
        elif isinstance(v, dict):
            v = v[k]
        else:
            return f"{at} = {json.dumps(v, ensure_ascii=False)}, глубже ключей нет"
        done.append(k)
    if v is None:
        return f"{path} = null, данных нет: такую строку не показывай"
    if not isinstance(v, (dict, list)):
        return f"{path} = {json.dumps(v, ensure_ascii=False)}: к такому значению не подходит формат или формы"
    return f"{path} — не число и не текст, а " + (f"набор: {', '.join(v)}" if isinstance(v, dict) else f"список из {len(v)}, бери элемент по номеру: {path}.0")


def plural(n, forms, lang):
    n = round(abs(float(n)), 1)                                        # как на карточке: один знак после запятой
    if n != int(n):                                                    # после дроби — «3,4 раза», «3.4 times»
        return forms[1] if len(forms) == 3 and lang in ("ru", "uk", "be") else forms[-1]
    n = int(n)
    if len(forms) == 3 and lang in ("ru", "uk", "be"):
        return forms[0] if n % 10 == 1 and n % 100 != 11 else forms[1] if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else forms[2]
    return forms[0] if n == 1 else forms[-1]


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("dir"), a.add_argument("--out"), a.add_argument("--shots", action="store_true"), a.add_argument("--cards", action="store_true")
    a.add_argument("--public", action="store_true")
    a = a.parse_args()
    F = json.load(open(os.path.join(a.dir, "facts.json"), encoding="utf-8"))
    D = json.load(open(os.path.join(a.dir, "recap.json"), encoding="utf-8"))
    meta, errors, notes = D.setdefault("meta", {}), [], []
    lang = meta.setdefault("lang", "ru")
    space = "," if lang == "en" else " "
    point = "." if lang in ("en", "zh", "ja", "ko", "he", "hi", "th") else ","     # десятичный разделитель

    flat = lambda t: re.sub(r"[\W_]+", "", t.lower())
    log = os.path.join(a.dir, "events.jsonl")
    said, folders = [], set()                                          # реплики — сверять цитаты, папки — для --public
    for r in map(json.loads, open(log, encoding="utf-8")) if os.path.exists(log) else ():
        if r["k"] in ("user", "reply"):
            said.append(flat(r["text"]))
        if r["k"] == "user" and r.get("project"):
            folders.add(r["project"])
    corpus = "\n".join(said)
    public = a.public or meta.get("public") is True
    leaks = private(a.dir, F, folders) if public else None
    tag = "-public" if public else ""                                  # у версии для показа свои файлы: личную она не затирает

    def show(v, fmt, forms):
        if fmt == "date":
            d = dt.date.fromisoformat(v)
            return f"{d.day} {MONTHS[d.month - 1]}" if lang == "ru" else d.strftime("%B ") + str(d.day) if lang == "en" else d.strftime("%d.%m")
        if fmt == "hour":
            return f"{v}:00"
        if isinstance(v, (int, float)):
            v = round(v, 1)                                            # 3.4 -> «3,4» (en — «3.4»), 3.0 и 3.04 -> «3»
            s = (f"{v:,.1f}" if v != int(v) else f"{int(v):,}").translate({ord(","): space, ord("."): point})
            return f"{s} {plural(v, forms, lang)}" if forms else s
        return str(v)

    def fill(v, where, key="", near=""):
        if isinstance(v, dict):                                        # near — соседние поля: % бывает в подписи, а число в value
            return {k: fill(x, f"{where}.{k}", k, " ".join(y for j, y in v.items() if j != k and isinstance(y, str))) for k, x in v.items()}
        if isinstance(v, list):
            return [fill(x, f"{where}[{i}]", key) for i, x in enumerate(v)]
        if not isinstance(v, str):
            return v
        whole = re.fullmatch(r"\{([^{}|:#]+)\}", v)
        if whole and key in ("share", "n", "crowd") or whole and key == "value" and (".bars[" in where or ":ranking.items[" in where):
            try:
                return look(F, whole.group(1))
            except (KeyError, IndexError, ValueError, TypeError):
                errors.append(f"{where}: нет факта {v} — {lost(F, whole.group(1))}")
                return 0

        def sub(m):
            try:
                got = look(F, m.group(1))
                if isinstance(got, (dict, list)) or got is None:
                    raise KeyError
                if m.group(4):
                    return plural(got, m.group(4).split("|"), lang)
                return show(got, m.group(2), m.group(3).split("|") if m.group(3) else None)
            except (KeyError, IndexError, ValueError, TypeError):
                errors.append(f"{where}: нет факта {m.group(0)} — {lost(F, m.group(1))}")
                return "?"
        out = re.sub(r"\{([^{}|:#]+)(?::(\w+))?(?:\|([^{}]+))?(?:#([^{}]+))?\}", sub, v)
        bare = re.sub(r"\{[^{}]*\}|«[^»]*»|“[^”]*”|\"[^\"]*\"", "", v)
        bare = re.sub(rf"\b\d{{1,2}}(st|nd|rd|th)?[ .]+({WHEN})\w*|\b({WHEN})\w*\.? \d{{1,2}}\b|\b\d{{1,2}}:\d\d\b", "", bare, flags=re.I)  # даты и время
        if key not in QUOTED and re.search(r"(?<![\w.-])\d{2,}(?![\w-])", bare.replace(str(meta.get("year", "")), "")):
            notes.append(f"{where}: число вписано руками — «{v[:70]}». Замените подстановкой или убедитесь, что оно верное")
        said = [v] if key in ("quote", "quotes") else ["".join(q) for q in re.findall(r"«([^»]{8,})»|“([^”]{8,})”|\"([^\"]{8,})\"", v)]
        for q in said if corpus else ():
            parts = [flat(x) for x in re.split(r"…|\.\.\.|\{[^{}]*\}", q)]        # многоточие — пропуск внутри цитаты
            if any(len(x) > 7 and x not in corpus for x in parts):
                notes.append(f"{where}: такой цитаты нет в переписке — «{q[:70]}». Цитируй дословно или убери кавычки")
        for m in SHARE.finditer(v):                                    # «{rhythm.late}%», «{rhythm.late|процент|…}», «{a}–{b}%», «{a} и {b} %»
            if re.search(PCT, m.group(2), re.I) or re.match(rf"(?:\s*(?:[-–—/]|[^\W\d_]{{1,3}})?\s*\{{[^{{}}]*\}})?\s*(?:{PCT})", v[m.end():], re.I):
                continue
            if not whole or not re.search(PCT, near, re.I):            # одно число в поле — % может стоять в подписи рядом
                notes.append(f"{where}: {{{m.group(1)}}} — это доля в процентах, а знака % рядом нет: «{v[:70]}»")
        for m in re.finditer(r"\{([^{}|:#]+)\}[ \u00a0\u202f]*([^\W\d_]+)", v) if lang in ("ru", "uk", "be") else ():   # «{custom.hikes} похода», в той же строке
            w, got = m.group(2), None
            try:
                got = look(F, m.group(1))
            except (KeyError, IndexError, ValueError, TypeError):
                pass
            if (isinstance(got, (int, float)) and not isinstance(got, bool) and not m.group(1).endswith("year") and len(w) > 2
                    and w.lower() not in LOOSE and not re.fullmatch(r"[A-Za-z]+", w) and not (w[0].isupper() and not w.isupper())):
                notes.append(f"{where}: «{{{m.group(1)}}} {w}» — число пересчитают, а слово останется. "
                             f"Запиши слово формами для 1, 2 и 5: {{{m.group(1)}|…|…|…}}")
        for r, _ in SECRET:
            if r.search(out) and key != "type":
                errors.append(f"{where}: похоже на личные данные или секрет — «{out[:40]}…»")
                break
        for h in leaks(out) if leaks and key not in CHOICE else ():
            errors.append(f"{where}: {h}; для показа другим убери или перепиши")
        return re.sub(rf"\b(\d{{1,2}}) (?=({WHEN}))", "\\1\u00a0", out, flags=re.I)         # «8 декабря» не разрывается переносом

    meta["year"] = str(meta.get("year") or F["period"]["year"])
    for i, c in enumerate(D.get("cards") or [], 1):
        t = c.get("type")
        if t not in NEED:
            errors.append(f"карточка {i}: нет типа {t!r}; есть {', '.join(NEED)}")
            continue
        errors += [f"карточка {i}:{t}: не хватает поля {k}" for k in NEED[t].split() if c.get(k) in (None, "", [])]
        if t == "trend" and c.get("theme"):
            names = "янв фев мар апр май июн июл авг сен окт ноя дек".split() if lang == "ru" else "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
            got = {m: s.get(c["theme"]) for m, s in (F.get("themes_by_month") or {}).items()}
            if not got or None in got.values():
                errors.append(f"карточка {i}:trend: темы {c['theme']!r} нет в themes.json")
            else:
                c["bars"] = [dict(label=names[int(m[5:]) - 1], value=v) for m, v in got.items()]
        if t == "trend" and not c.get("bars"):
            errors.append(f"карточка {i}:trend: нужен theme или bars")
        if t == "quiz":
            errors += [f"карточка {i}:quiz: вопрос {n}: answer — номер варианта с нуля" for n, q in enumerate(c.get("questions") or [], 1)
                       if not (isinstance(q.get("answer"), int) and 0 <= q["answer"] < len(q.get("options") or []))]
    if errors:
        sys.exit("Не собрано:\n- " + "\n- ".join(errors))
    cards = [fill(c, f"карточка {i}:{c['type']}") for i, c in enumerate(D["cards"], 1)]
    meta = fill(meta, "meta", "name")
    if errors:
        sys.exit("Не собрано:\n- " + "\n- ".join(errors))
    meta.update(ui={**UI.get(lang, UI["en"]), **(meta.get("ui") or {})}, thousands=space, title=meta.get("title") or f"Recap {meta['year']}")
    src = set(F["sources"])
    meta.setdefault("mascots", [k for k, s in (("claude", {"claude-code", "claude-cowork", "claude-chat"}), ("codex", {"codex", "chatgpt"})) if src & s] or ["robot"])
    data = dict(meta=meta, cards=cards, facts={k: F[k] for k in ("days", "hours", "rhythm", "period")})
    s = open(os.path.join(ROOT, "assets", "template.html"), encoding="utf-8").read()
    s = re.sub(r"(?<![\w#.$}])(-?(?:\d+\.\d+|\.\d+|\d+))u\b", r"calc(var(--u)*\1)", s)          # 12u -> calc(...)
    s = re.sub(r"(\$\{[^{}]*\})u\b", r"calc(var(--u)*\1)", s)
    for k, v in (("LANG", html.escape(lang)), ("TITLE", html.escape(meta["title"])), ("FONTS", open(os.path.join(ROOT, "assets", "fonts.css")).read()),
                 ("DATA", json.dumps(data, ensure_ascii=False).replace("</", "<\\/").replace(" ", " "))):
        s = s.replace(f"/*{k}*/", v)
    out = os.path.abspath(os.path.expanduser(a.out or os.path.join(a.dir, f"recap-{meta['year']}{tag}.html")))
    open(out, "w", encoding="utf-8").write(s)
    print(f"Собрано: {out} ({len(s.encode()) // 1024} КБ, карточек: {len(cards)})")
    print("Для других: папок проектов и номеров задач на карточках нет. Имена, клиентов и личное сборщик не ловит — проверь сам") if leaks else None
    print(*("? " + n for n in notes), sep="\n") if notes else None
    for n in spoilers(cards):
        print("? " + n)
    quiz = next(((i, len(c["questions"])) for i, c in enumerate(cards, 1) if c["type"] == "quiz"), (0, 0))
    check(out, a.dir, len(cards), a.shots, a.cards, quiz, tag)


def private(d, F, folders):
    """Для --public: функция, которая находит в тексте названия папок проектов и номера задач.
    Папки — из переписки, projects.json (ключи и куски путей) и facts.json; общие слова и имена короче 4 знаков не в счёт."""
    own = os.path.join(d, "projects.json")
    own = json.load(open(own, encoding="utf-8")) if os.path.exists(own) else {}
    names = set(own) | {p["name"] for p in F.get("projects") or []}
    for p in list(folders) + [x for v in own.values() for x in ([v] if isinstance(v, str) else v)]:
        p = re.sub(r"^.*?/(Users|home)/[^/]+", "", p.replace("\\", "/"))     # без домашней папки с именем: /Users/kate, C:/Users/kate, /mnt/c/Users/kate
        names.update(p.split("/"))
    rules = []
    for w in sorted(names):
        parts = [x for x in re.split(r"[\s_.-]+", re.sub(r"(?<=[a-z])(?=[A-Z])", " ", w)) if x]   # InvoiceApi, invoice_api -> invoice api
        if len("".join(parts)) < 4 or w.lower().strip(". ") in PLAIN or all(x.lower() in PLAIN for x in parts) or not re.search(r"[^\W\d_]", w):
            continue
        rules.append((w, re.compile(r"(?<!\w)" + r"[\s_.-]?".join(map(re.escape, parts)) + r"(?!\w)", re.I)))   # «Invoice API» = invoice-api
    return lambda t: list(dict.fromkeys([f"«{m.group(0)}» — это проект {w}" for w, r in rules for m in [r.search(t)] if m]
                                        + [f"«{m}» — это номер задачи" for m in TICKET.findall(t)]))


def spoilers(cards):
    """Вопросы викторины, ответ на которые человек уже прочитал на карточках до неё.
    Число из ответа должно стоять само по себе: «14» не находится в «12–14», «3,14», «14:30», «14 июня», «July 14», «2026-06-14», «14%»."""
    def texts(v):
        return [x for y in (v.values() if isinstance(v, dict) else v) for x in texts(y)] if isinstance(v, (dict, list)) else [str(v)]
    norm = lambda s: re.sub(r"(?<=\d)[\s,](?=\d{3}\b)|(?<=\d)\s(?=%)", "", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s))).lower().strip(" .!?«»“”\"'")

    def seen(answer, t):
        for m in re.finditer(rf"(?<![\w.]){re.escape(answer)}(?!\w)", t):
            before, after = t[:m.start()], t[m.end():]
            if answer[0].isdigit() and re.search(rf"\d(?:[,:/]|\s?[-–]\s?|—)$|['’]$|\b(?:{MONTH})\.?\s$", before):   # 3,14 · 10:14 · 12–14 · ’14 · july 14
                continue
            if answer[-1].isdigit() and re.match(rf"[.,:/]\d|(?:\s?[-–]\s?|—)\d|\s?(?:{PCT})|(?:-\w{{1,3}})?\s(?:{MONTH})(?!\w)", after):   # 14.06 · 14–20 · 14% · 14 июня
                continue
            if re.fullmatch(r"(19|20)\d\d", answer) and re.match(r"\s?(?:год|г\.|year)", after):   # 2026 год — это год, а не счёт
                continue
            return True
        return False
    at = next((i for i, c in enumerate(cards) if c["type"] == "quiz"), 0)
    for n, q in enumerate(cards[at]["questions"] if at else (), 1):
        answer = norm(str(q["options"][q["answer"]]))
        if len(answer) < (2 if re.search(r"\d", answer) else 4):          # числа короткие: «14», «14%», «×3»
            continue
        for i, c in enumerate(cards[:at], 1):
            if any(seen(answer, norm(t)) for t in texts({k: v for k, v in c.items() if k not in ("type", "bars")})):
                yield f"викторина, вопрос {n}: ответ «{answer}» уже есть на карточке {i}:{c['type']}. Убери его оттуда или смени вопрос"
                break


def browser():
    mac = ["/Applications/%s.app/Contents/MacOS/%s" % (n, n) for n in ("Google Chrome", "Chromium", "Microsoft Edge", "Brave Browser")]
    win = [os.path.join(os.environ.get(v, ""), p) for v in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")
           for p in (r"Google\Chrome\Application\chrome.exe", r"Microsoft\Edge\Application\msedge.exe")]
    names = [shutil.which(n) for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge")]
    return next((p for p in mac + win + names if p and os.path.exists(p)), None)


def real_home():
    """Окружение для браузера. С чужой HOME Chrome на macOS не находит связку ключей и засыпает экран системными окнами."""
    env = dict(os.environ)
    if os.name == "posix":
        import pwd
        env["HOME"] = pwd.getpwuid(os.getuid()).pw_dir
    return env


def check(out, d, n, shots, separate, quiz, tag=""):
    exe = browser()
    if not exe:
        print("Вёрстка не проверена: нет Chrome, Edge или Chromium. Откройте файл и пролистайте карточки.")
        return
    url = "file:///" + out.replace("\\", "/").lstrip("/")
    env = real_home()
    with tempfile.TemporaryDirectory() as tmp:
        base = [exe, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--use-mock-keychain", "--password-store=basic", f"--user-data-dir={tmp}", "--virtual-time-budget=4000"]
        dom = subprocess.run(base + ["--window-size=540,1100", "--dump-dom", url + "?check"], capture_output=True, text=True, timeout=90, encoding="utf-8", env=env).stdout
        m = re.search(r'<pre id="report">(.*?)</pre>', dom, re.S)
        if not m:
            print("! страница не дорисовалась — в скрипте ошибка, откройте файл и посмотрите консоль браузера")
            return
        bad = 0
        for r in json.loads(html.unescape(m.group(1))):
            if r["outside"] or r["zoom"] < .8:
                bad += 1
                print(f"! карточка {r['card']} ({r['type']}): " + ("; ".join(filter(None, [r["zoom"] < .8 and f"текста слишком много, сжата до {r['zoom']:.0%}", r["outside"] and f"выходит за край: {r['outside']}"]))))
        print("Вёрстка: замечаний нет" if not bad else f"Вёрстка: замечаний {bad}")
        snap = lambda size, scale, to, address: subprocess.run(
            base + [f"--window-size={size}", f"--force-device-scale-factor={scale}", f"--screenshot={os.path.abspath(to)}", address], capture_output=True, timeout=120, env=env)
        if shots:                                                      # один запуск браузера на все карточки
            views = [f"{url}?shot#{i}" for i in range(1, n + 1)] + [f"{url}?shot&quiz={q}#{quiz[0]}" for q in range(quiz[1])]
            sheet = os.path.join(tmp, "all.html")
            with open(sheet, "w", encoding="utf-8") as f:
                f.write("<style>body{margin:0;background:#222;display:grid;grid-template-columns:repeat(4,540px);gap:12px}iframe{width:540px;height:960px;border:0}</style>"
                        + "".join(f'<iframe src="{html.escape(v)}"></iframe>' for v in views))
            snap(f"2196,{(len(views) + 3) // 4 * 972}", .75, os.path.join(d, f"all{tag}.png"), "file:///" + sheet.replace(os.sep, "/").lstrip("/"))
            print(f"Все карточки на одной картинке: {os.path.join(d, f'all{tag}.png')}")
        if separate:
            cards = os.path.join(d, f"cards{tag}")
            os.makedirs(cards, exist_ok=True)
            for f in os.listdir(cards):                                # снимки прошлой сборки: карточек могло быть больше
                os.remove(os.path.join(cards, f)) if re.fullmatch(r"\d\d\.png", f) else None
            for i in range(1, n + 1):
                snap("540,960", 2, os.path.join(cards, f"{i:02}.png"), f"{url}?shot#{i}")
            print(f"Карточки по одной: {cards}")


if __name__ == "__main__":
    main()
