# Карточки: формат recap.json

```json
{"meta": {"lang": "ru", "title": "Рекап 2026"}, "cards": [{"type": "cover", "...": "..."}]}
```

`meta`: `lang` — язык карточек; `title` — подпись сверху; `mascots` — герои, `["claude"]`, `["codex"]`, `["claude", "codex"]` или `["robot"]` (по умолчанию — по источникам); `ui` — надписи кнопок, если язык не русский и не английский (ключи — в `UI` в `scripts/build.py`); `public` — `true` для рекапа «показать другим»: сборщик остановится, если на карточках есть название папки проекта (из переписки или `projects.json`) или номер задачи вида `ABC-123`. То же делает `build.py --public`, но флаг легко забыть при пересборке. Такой рекап пишется в `recap-ГГГГ-public.html` (снимки — `all-public.png` и `cards-public`) и не затирает личный `recap-ГГГГ.html`.

## Подстановки

Работают в любом тексте. Пути — как в `facts.json`, элементы списков по номеру с нуля.

- `{total.messages}` → 5 480; `{projects.0.share}%` → 41%
- `{total.messages|сообщение|сообщения|сообщений}` → 5 480 сообщений: `|` — число и слово, формы для 1, 2 и 5 (для английского две)
- `{total.pages#страница|страницы|страниц}` → страниц: `#` — только слово, число стоит в соседнем поле. Так пиши подписи плиток: `{"value": "{total.pages}", "label": "{total.pages#страница|страницы|страниц}"}`
- `{themes_by_month.2026-08.Код и баги}%` — имена с пробелами и дефисами годятся
- `{records.day.date:date}` → 9 октября; `{rhythm.peak_hour:hour}` → 23:00
- `{custom.имя}` — то, что посчитано через `--count`

Слово при числе — только формами: в `{custom.hikes} похода` число пересчитают, а слово останется («5 похода»). Числа словами («четырнадцатью способами») не пиши: при пересчёте они не обновятся.

Подстановки годятся и для числовых полей (`value`, `share`, `n`, `crowd`): `"n": "{custom.please}"`. Нули и `null` в `commits`, `work.prs`, `work.hours`, `work.active_hours`, `records.day.ratio`, `records.longest_active` значат, что данных нет, а не что работы не было: такие строки не показывай.

`*слово*` — жирный, `\n` — новая строка. Короткие тексты выглядят лучше: карточка сама уменьшит лишнее, но мелкий шрифт читать неприятно.

`wear` — наряд героя: `bow hat straw helmet box doc lens antenna santa phones crown beanie cape coffee party`. Можно списком: `["hat", "bow"]`.

## Типы

Обязательные поля — без пометки, необязательные — с «?».

| type | Поля | Заметки |
|---|---|---|
| `cover` | `name`, `note`, `button`? | `name`: «АНЯ × CODEX», `note` — надпись на коробке |
| `numbers` | `title`, `hero {value, label}`, `tiles` ×3 `{value, label}`, `calendar {marks: [{date, label}]}`? | календарь рисуется сам; 1–4 отметки по 1–2 слова, `date` — `2026-06-12` |
| `ranking` | `title`, `items` 3–5: `{name, value, right, note, right_label}` | `value` — число для полоски, `note` и `right_label` нужны первому |
| `layers` | `title`, `text`, `items` 3–6 `{name, note, share}`, `shape`? `sandwich`/`cake`, `footer`? | темы года слоями еды, `share`: `{themes.0.share}` |
| `trend` | `title`, `chart_title`, `theme` или `bars [{label, value}]`, `quote`?, `quote_date`?, `fact {value, text}`?, `unit`? | `theme` — имя из `themes.json`, столбики по месяцам соберутся сами |
| `eras` | `title`, `items` 4–8 `{when, name, text, wear}` | `when`: «мар\nапр»; `name` до 20 знаков, `text` до 45 |
| `moment` | `art`, `headline`, `text`, `before {date, text}`?, `after {date, text}`?, `wear`? | `art`: `rings plane moon coffee home heart rocket`. Одно событие крупно |
| `postcard` | `title`, `scene`, `hero {value, text}`, `quotes` 3–5, `panel`? | `scene`: `sea city mountains`. Для личного и для мест |
| `rhythm` | `title`, `text`, `note`? | круг по часам и доли суток рисуются сами: утро 5–12, день 12–18, вечер 18–24, ночь 0–5 |
| `records` | `title`, `items` 3–4 `{value, text, wear}` | |
| `receipt` | `title`, `header`, `groups [{title?, rows [{name, value, sub?}]}]`, `total {title, rows}`, `footer`, `note`? | до 12 строк; `sub: 1` — строка с отступом |
| `language` | `title`, `words` 5–8 `{who, text, n}`, `panel {value, text}`?, `left`?, `right`? | `who`: `me` — человек, `ai` — помощник. Размер зависит от `n` |
| `quiz` | `questions` 4–6 `{q, options ×3, answer, comment}`, `verdicts` ×4? | `answer` — номер варианта с нуля; ставь верный на разные места |
| `persona` | `label`, `title`, `text`, `crowd`?, `scene`? `night`/`day`, `wear`? | `crowd` от 4 — оркестр из стольких героев, меньше — герой крупно |
| `summary` | `who`, `title`, `columns` ×2 `{title, items ×3}`, `tiles` ×6 `{value, label}`, `footer`? | картинка, которой делятся |
| `letter` | `greeting`, `paragraphs`, `sign`, `ps`?, `button`? | всегда последняя |

## Пример

```json
{"type": "moment", "art": "home", "headline": "{records.pauses.1.n|день|дня|дней}\nтишины", "text": "Ты переезжала в Казань.\nКоробки оказались убедительнее меня.",
 "wear": "box", "before": {"date": "12 июня, 23:40", "text": "«как упаковать 14 кружек»"}, "after": {"date": "19 июня", "text": "«интернет есть! где мой терминал»"}}
```
```json
{"type": "records", "title": "Рекорды", "items": [{"value": "{records.day.n}", "text": "сообщений за один день,\n{records.day.date:date}", "wear": "phones"},
 {"value": "{records.streak.n}", "text": "дней подряд без выходных", "wear": "cape"}, {"value": "{records.latest.time}", "text": "самое позднее сообщение", "wear": "coffee"}]}
```

## Полезные факты

`total` messages, sessions, active_days, words, pages, images, questions, tickets, multi_source_days · `period` first, last, span_days · `rhythm` peak_hour, morning, day, evening, night, late, weekend, weekend_days, half_days (доли в процентах все, кроме peak_hour и half_days) · `records` day (n, date, ratio), sessions_day, projects_day, streak, pause, pauses.0–4 (несколько самых долгих, с датами before и after), longest_session, longest_active, latest · `work` since, calls, kinds.shell/edit/read/web/agent, shell, mcp, skills, extensions, interrupts, compactions, prs, hours, active_hours · `commits` own, auto · `language` thanks, first_words, words, repeated, short · `themes`, `themes_by_month` · `projects` · `months` · `models` (name, replies, share, first, last), `models_by_month` · `sources`

`language.words` и `repeated` — сырьё для поиска словечек; само слово перепроверь через `--count`.

`work.active_hours` — часы, когда переписка шла без пауз длиннее получаса; параллельные сессии не складываются. Это оценка снизу: Claude Code хранит ответы и вызовы инструментов только за последние недели, раньше видны одни сообщения человека. `records.longest_active` — сессия с самым долгим таким временем, в `hours` от двух часов, иначе в `minutes`.

`records.day.ratio` — во сколько раз рекордный день больше обычного (медианного); число дробное, на карточке выйдет с одним знаком после запятой: `в {records.day.ratio|раз|раза|раз}` → в 3,4 раза. `rhythm.half_days` — за сколько самых громких дней написана половина сообщений года. `total.multi_source_days` — дни, когда человек писал двум помощникам и больше. `rhythm.late` — доля сообщений с 22:00 до 04:00, `rhythm.weekend_days` — доля активных дней на выходных. `models` — модели по числу ответов, `models_by_month` — главная модель месяца; список пуст, если программа модель не записывала.
