#!/usr/bin/env python3
"""Маленькая рабочая папка с ответом, посчитанным вручную: границы года в разных поясах, активное время, имена моделей.

  make_year_edges.py ПАПКА      events.jsonl и sources.json (год 2026) для facts.py, ответ — в expected.json

collect.py не нужен: events.jsonl пишется сразу в его формате. Человек выдуманный — Аня, гончарная мастерская, пёс Кекс.
Повторный запуск в ту же папку перезаписывает файлы; facts.json от прошлого прогона удаляется, иначе facts.py возьмёт из него пояс.
"""
import datetime as dt, json, os, sys

if len(sys.argv) != 2:
    sys.exit(__doc__)
out = sys.argv[1]
Z = dt.timezone.utc
ms = lambda s: int(dt.datetime.fromisoformat(s).replace(tzinfo=Z).timestamp() * 1000)   # все времена ниже — UTC
R = []


def u(t, sid, src, text, proj=""):
    R.append(dict(k="user", ts=ms(t), sid=sid, source=src, text=text, project=proj, images=0, title=""))


def a(t, sid, src, model=None, text="ок"):
    r = dict(k="reply", ts=ms(t), sid=sid, source=src, text=text)
    if model is not None:                                              # без ключа model — как в старых записях
        r["model"] = model
    R.append(r)


def tl(t, sid, src):
    R.append(dict(k="tool", ts=ms(t), sid=sid, source=src, name="shell", detail="ls", sub=False))


P, K = "/Users/anya/work/pottery", "/Users/anya/work/kazan"
O, S4 = "claude-opus-4-5-20251101", "claude-sonnet-4-5-20250929"

# s1, 10.03: паузы 50 мин (не считается) и ровно 30 мин (считается): 10:00–10:25 и 11:15–11:50 = 25 + 35 = 60 мин
u("2026-03-10T10:00", "s1", "claude-code", "сделай сайт для гончарной мастерской", P); a("2026-03-10T10:01", "s1", "claude-code", O)
tl("2026-03-10T10:05", "s1", "claude-code"); a("2026-03-10T10:10", "s1", "claude-code", S4)
u("2026-03-10T10:20", "s1", "claude-code", "добавь Кекса на главную", P); a("2026-03-10T10:25", "s1", "claude-code", S4)
u("2026-03-10T11:15", "s1", "claude-code", "ещё раз про глазурь", P); a("2026-03-10T11:20", "s1", "claude-code", S4)
u("2026-03-10T11:50", "s1", "claude-code", "спасибо", P)
R.append(dict(k="title", ts=None, sid="s1", source="claude-code", text="Сайт мастерской"))
# s2, 10.03, параллельно s1: 10:10–11:40 без пауз длиннее 30 мин = 90 мин. Вместе с s1 по часам на стене 10:00–11:50 = 110 мин
u("2026-03-10T10:10", "s2", "codex", "как упаковать 14 кружек", K); a("2026-03-10T10:12", "s2", "codex", "gpt-5-codex")
tl("2026-03-10T10:30", "s2", "codex"); a("2026-03-10T10:40", "s2", "codex"); tl("2026-03-10T11:10", "s2", "codex")
u("2026-03-10T11:30", "s2", "codex", "а коробки где взять", K); a("2026-03-10T11:40", "s2", "codex", "gpt-5-codex")
# s3: 31.12.2025 20:00–23:00 UTC — это уже 1 января 2026 в Токио (UTC+9). Шаг 20 мин, 180 мин активного времени
u("2025-12-31T20:00", "s3", "claude-code", "с наступающим! план на январь", P); a("2025-12-31T20:05", "s3", "claude-code", O)
for m in range(25, 170, 20):
    tl((dt.datetime(2025, 12, 31, 20) + dt.timedelta(minutes=m)).isoformat(), "s3", "claude-code")
a("2025-12-31T23:00", "s3", "claude-code", O)
R.append(dict(k="title", ts=None, sid="s3", source="claude-code", text="Планы на год"))
# s4: 01.01.2027 03:00 UTC — ещё 31 декабря 2026, 22:00, в Нью-Йорке (UTC−5). 10 мин
u("2027-01-01T03:00", "s4", "claude-code", "последнее сообщение года про Кекса", P)
a("2027-01-01T03:10", "s4", "claude-code", "us.anthropic.claude-haiku-4-5-20251001-v1:0")
# апрель, по сессии в день: s5 10 мин, s6 4, s7 0 (одна пауза 45 мин), s8 2, s9 3, s10 6, s11 1 = 26 мин
u("2026-04-01T09:00", "s5", "claude-code", "проверь глазурь", P); a("2026-04-01T09:03", "s5", "claude-code", "<synthetic>")
u("2026-04-01T09:10", "s5", "claude-code", "ещё раз", P)
u("2026-04-02T09:00", "s6", "claude-code", "почини форму заказа", P); a("2026-04-02T09:04", "s6", "claude-code", O)
u("2026-04-03T09:00", "s7", "claude-code", "что с печью", P); a("2026-04-03T09:45", "s7", "claude-code", "claude-opus-4-5@20251101")
u("2026-04-04T09:00", "s8", "codex", "запусти тесты", K); a("2026-04-04T09:01", "s8", "codex", ""); u("2026-04-04T09:02", "s8", "codex", "ещё", K)
u("2026-04-05T09:00", "s9", "claude-code", "обнови цены", P); a("2026-04-05T09:02", "s9", "claude-code", O); tl("2026-04-05T09:03", "s9", "claude-code")
u("2026-04-06T09:00", "s10", "claude-code", "поправь шапку", P); a("2026-04-06T09:05", "s10", "claude-code"); u("2026-04-06T09:06", "s10", "claude-code", "готово?", P)
u("2026-04-06T09:30", "s11", "chatgpt", "рецепт пирога с вишней"); a("2026-04-06T09:31", "s11", "chatgpt", "gpt-4o-2024-08-06")

# Ответ, посчитанный вручную по записям выше.
# UTC: s1 4 + s2 2 + апрель 10 = 16 сообщений, 9 сессий, дни 10.03 и 01–06.04 = 7. Активно 110 + 26 = 136 мин -> 2 ч.
# Токио: + s3 (1 января), s4 уже 2027 год: 17, 10, 8 дней, с 2026-01-01. Активно 136 + 180 = 316 мин -> 5 ч.
# Нью-Йорк: s3 ещё 2025 год, + s4 (31 декабря): 17, 10, 8 дней, по 2026-12-31. Активно 136 + 10 = 146 мин -> 2 ч.
# Самая долгая сессия (records.longest_active): s2, 90 мин — только если пауза ровно 30 мин (10:40–11:10) считается;
# часы округляются и такую ошибку не заметят. В Токио — s3, 180 мин -> {"hours": 3}.
# Модели по UTC: Opus — s1 10:01, s6, s7 (@-версия), s9; Sonnet — три в s1; gpt-5-codex — два в s2 (без ключа model не в счёт);
# gpt-4o — s11; <synthetic> и пустая строка не модели.
EXPECTED = {
    "UTC": dict(messages=16, sessions=9, active_days=7, active_hours=2, first="2026-03-10", last="2026-04-06",
                longest=dict(minutes=90, date="2026-03-10"),
                models={"Claude Opus 4.5": 4, "Claude Sonnet 4.5": 3, "GPT-5-codex": 2, "GPT-4o": 1}),
    "Asia/Tokyo": dict(messages=17, sessions=10, active_days=8, active_hours=5, first="2026-01-01", last="2026-04-06",
                       longest=dict(hours=3, date="2026-01-01")),
    "America/New_York": dict(messages=17, sessions=10, active_days=8, active_hours=2, first="2026-03-10", last="2026-12-31",
                             longest=dict(minutes=90, date="2026-03-10")),
}

R.sort(key=lambda r: r["ts"] or 0)
os.makedirs(out, exist_ok=True)
if os.path.exists(os.path.join(out, "facts.json")):
    os.remove(os.path.join(out, "facts.json"))
with open(os.path.join(out, "events.jsonl"), "w", encoding="utf-8", newline="\n") as f:
    f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in R)
with open(os.path.join(out, "sources.json"), "w", encoding="utf-8") as f:
    json.dump(dict(year=2026, sources={}), f)
with open(os.path.join(out, "expected.json"), "w", encoding="utf-8") as f:
    json.dump(EXPECTED, f, ensure_ascii=False, indent=1)
print(f"{len(R)} записей, ответ в expected.json")
