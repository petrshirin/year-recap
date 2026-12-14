#!/usr/bin/env python3
"""Шаг 1. Находит историю работы с LLM на этом компьютере и сводит её в один файл. Ничего не отправляет в сеть.

  collect.py --detect                          что есть на компьютере (ничего не записывает)
  collect.py --out DIR [--year 2026] [--add ПУТЬ ...] [--skip codex ...] [--home ПАПКА]
"""
from __future__ import annotations
import argparse, collections, datetime as dt, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# --home разбираем до импорта: источники запоминают папку при загрузке. Тот же argparse, что в main(): --home X и --home=X.
_pre = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
_pre.add_argument("--home")
_home = _pre.parse_known_args()[0].home
if _home is not None:
    os.environ["YEAR_RECAP_HOME"] = os.path.abspath(os.path.expanduser(_home))
from sources import ALL, chat_export, claude_code, codex, common  # noqa: E402


def assistant(p):
    """Чья это папка — по содержимому, а не по имени: копию называют как угодно (claude-laptop, backup)."""
    j, found = lambda n: os.path.join(p, n), {}
    hist = next(common.jsonl(j("history.jsonl")), {}) if os.path.isfile(j("history.jsonl")) else {}   # первая запись
    rollouts = [j(d) for d in ("sessions", "archived_sessions")
                if any(os.path.basename(f).startswith("rollout-") for f in common.walk(j(d), (".jsonl", ".jsonl.zst")))]
    if os.path.isdir(j("projects")) or "display" in hist:              # Claude Code: транскрипты или набранные сообщения
        found[claude_code] = [j("projects")] * os.path.isdir(j("projects")) + [j("history.jsonl")] * ("display" in hist)
    if rollouts or "session_id" in hist:                               # Codex: rollout-* или его history.jsonl
        found[codex] = rollouts + [j("history.jsonl")] * ("session_id" in hist)
    return found


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, allow_abbrev=False)
    a.add_argument("--home", help="искать историю в этой домашней папке вместо своей: копия с другого компьютера или тест. "
                                  "Переменную HOME не подменяйте, от неё зависят системные программы")
    a.add_argument("--detect", action="store_true")
    a.add_argument("--out")
    today = dt.date.today()
    a.add_argument("--year", type=int, default=today.year - (today.month == 1), help="по умолчанию текущий, в январе — прошлый")
    a.add_argument("--add", nargs="*", default=[], help="выгрузки чатов или папка .codex/.claude с другого компьютера")
    a.add_argument("--skip", nargs="*", default=[], choices=[s.NAME for s in ALL])
    a = a.parse_args()
    if a.home is not None:                                             # страховка: читать свою папку вместо --home нельзя
        want = os.path.abspath(os.path.expanduser(a.home))
        if common.OTHER_HOME != want:
            sys.exit(f"--home не применился (источники смотрят в {common.HOME}) — запустите как: collect.py --home ПАПКА ...")
        if not a.home.strip() or not os.path.isdir(want):
            sys.exit(f"--home: нет такой папки: {a.home!r}")
    plan = {s: s.detect() for s in ALL if s.NAME not in a.skip}
    for p in map(os.path.expanduser, a.add):
        if not os.path.exists(p):
            sys.exit(f"нет такого пути: {p}")
        found = assistant(p) if os.path.isdir(p) else {}
        for s, paths in found.items():
            have = plan.setdefault(s, [])
            have += [q for q in paths if os.path.realpath(q) not in {os.path.realpath(x) for x in have}]
        if found:
            continue
        if not chat_export.members(p):
            home = any(os.path.isdir(os.path.join(p, d)) for d in (".claude", ".codex"))
            sys.exit(f"не похоже на историю Claude Code, Codex или выгрузку чатов: {p}\n"
                     "Подходят: папка Claude Code (внутри projects/ или history.jsonl), папка Codex (внутри sessions/ или "
                     "archived_sessions/ с файлами rollout-*), архив выгрузки .zip или conversations.json."
                     + ("\nПохоже на домашнюю папку целиком — передайте её через --home или укажите вложенную .claude/.codex." * home))
        if p not in plan.setdefault(chat_export, []):
            plan[chat_export].append(p)
    if a.detect or not a.out:
        for s, paths in plan.items():
            print(f"{s.NAME:14} {'есть' if paths else 'нет'}  {', '.join(paths)}")
        return
    os.makedirs(a.out, exist_ok=True)
    os.chmod(a.out, 0o700)                                             # внутри переписка
    rows, stat = [], collections.defaultdict(lambda: dict(messages=0, sessions=set(), first=None, last=None, replies=0))
    # В events.jsonl — год по UTC с запасом 14 ч с каждой стороны: так он накрывает год в любом поясе (от −12 до +14),
    # точно по выбранному поясу обрезает facts.py --tz. Статистика ниже — по году в поясе компьютера, как раньше.
    utc = lambda y: dt.datetime(y, 1, 1, tzinfo=dt.timezone.utc).timestamp() * 1000
    lo, hi = utc(a.year) - 14 * 3600e3, utc(a.year + 1) + 14 * 3600e3
    own = dt.datetime(a.year, 1, 1).timestamp() * 1000, dt.datetime(a.year + 1, 1, 1).timestamp() * 1000
    for s, paths in plan.items():
        for r in s.read(paths) if paths else ():
            if r["ts"] is not None and not lo <= r["ts"] < hi:
                continue
            rows.append(r)
            if r["ts"] is not None and not own[0] <= r["ts"] < own[1]:   # хвост соседнего года — только в events.jsonl
                continue
            q = stat[r["source"]]
            if r["k"] == "user":
                q["messages"] += 1
                q["sessions"].add(r["sid"])
                q["first"], q["last"] = min(q["first"] or r["ts"], r["ts"]), max(q["last"] or 0, r["ts"])
            if r["k"] == "reply":
                q["replies"] += 1
                q["replies_from"] = min(q.get("replies_from") or r["ts"], r["ts"])
    rows.sort(key=lambda r: r["ts"] or 0)
    with open(os.path.join(a.out, "events.jsonl"), "w", encoding="utf-8") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    day = lambda t: dt.datetime.fromtimestamp(t / 1000).date().isoformat() if t else None
    info = {k: dict(messages=v["messages"], sessions=len(v["sessions"]), first=day(v["first"]), last=day(v["last"]),
                    replies=v["replies"], replies_from=day(v.get("replies_from"))) for k, v in stat.items()}
    json.dump(dict(year=a.year, sources=info), open(os.path.join(a.out, "sources.json"), "w"), ensure_ascii=False, indent=1)
    print(json.dumps(info, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
