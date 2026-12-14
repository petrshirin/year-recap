# year-recap

English | [Русский](README.ru.md)

A skill for Claude Code and Codex that makes a playful recap of your year with AI assistants: a deck of story cards with real numbers from your history, quotes from your own messages, a quiz about your year and a letter from the assistant at the end. The result is one HTML file that opens without internet. Most year-in-review tools for coding assistants count tokens and spending. This one is built from what you wrote and what happened along the way.

<p>
  <img src="docs/cards/cover.png" width="200" alt="Cover card">
  <img src="docs/cards/numbers.png" width="200" alt="Year in numbers">
  <img src="docs/cards/quiz.png" width="200" alt="Quiz card">
  <img src="docs/cards/letter.png" width="200" alt="Letter from the assistant">
</p>

Cards from the recap of Sam, a made-up person from the test data.

## Install

Claude Code, from a terminal:

    claude plugin install year-recap --marketplace petrshirin/year-recap

or inside a session:

    /plugin marketplace add petrshirin/year-recap
    /plugin install year-recap@petrshirin

Codex (installing from Codex has not been tested):

    codex plugin marketplace add petrshirin/year-recap
    codex plugin add year-recap@petrshirin

The skill is the folder `skills/year-recap`. For Claude Code you can also copy it into `~/.claude/skills/`.

## Use

Ask the assistant to "make my year recap" (or "сделай рекап года", "year in review", "wrapped"). It checks what history is on the computer and sends one message with questions: what it found and what else you used (another assistant, another computer, chats in a browser or on a phone); whether the recap is for you or for showing to others; and your time zone, only if you seem to have moved. Answering "go" means: use what was found, make it for yourself, use the computer's time zone. After that it works without questions.

At the end you get a path like `~/year-recap/2026/recap-2026.html` and separate card images in `~/year-recap/2026/cards/`. The assistant does not retell what is on the cards. The file opens with `open` (macOS), `xdg-open` (Linux) or `start` (Windows). Cards flip with the arrow keys, a tap on the edge or a swipe. In the quiz you scratch off a layer or tap an answer.

A version for others leaves out clients, ticket numbers, names and personal topics, and goes into separate files (`recap-2026-public.html`), so your own version stays. The build stops if a card contains a project folder name or a ticket number like `ABC-123`; names and personal details are left to the assistant to catch.

## Sources

| What you used | Where the history is | What happens |
|---|---|---|
| Claude Code (terminal, IDE) and the Code tab of Claude Desktop | `~/.claude` or `$CLAUDE_CONFIG_DIR` | found automatically |
| Claude Desktop, Cowork tab | `local-agent-mode-sessions` in the app folder | found automatically; cloud tasks only through an export, and the script cannot read that export yet |
| claude.ai, Claude on a phone, chats in Claude Desktop | Anthropic's servers | export: claude.ai → Settings → Privacy → Export data |
| Codex: CLI, IDE extension, desktop app | `~/.codex` or `$CODEX_HOME` | found automatically; compressed `.jsonl.zst` files need `zstd` or Python 3.14+ |
| ChatGPT | OpenAI's servers | export: Settings → Data controls → Export data. Not available on Business and Enterprise; takes up to 7 days |
| Another computer | a copy of its `.claude` or `.codex` folder | passed with `collect.py --add`, or a whole copied home folder with `--home` |
| Gemini CLI, Cursor, OpenCode, Antigravity, Copilot | | not supported. The instructions describe how the assistant can add a reader; not tested |

Exports are picked up from `~/Downloads` if the file name looks like an export, or passed with `--add`. ZIP archives are read in place, not unpacked. Runs of `claude -p`, the Agent SDK and `codex exec` are skipped as automation, and subagent messages are not counted as yours.

## What each script touches

`WORK` is the working folder, `~/year-recap/<year>` by default. Paths are relative to `skills/year-recap`.

| Command | Reads | Writes | Starts | Network |
|---|---|---|---|---|
| `collect.py --detect` | Whether the folders from the table above exist; file names in `~/Downloads` and the list of files inside ZIP archives there whose names look like an export. Not the conversations (with `--add FOLDER`, only the first record of its `history.jsonl`, to tell Claude Code from Codex) | nothing, prints what it found | nothing | no |
| `collect.py --out WORK` | All history in those places: Claude Code transcripts and `history.jsonl`, Cowork session logs, Codex `rollout-*` files and `history.jsonl`, chat exports, anything given with `--add` | creates `WORK` with permissions 0700; `events.jsonl`, `sources.json` | `zstd -dcq FILE` for each compressed Codex file, only on Python older than 3.14; read through a pipe, nothing unpacked to disk | no |
| `facts.py WORK` (also with `--drop`) | `events.jsonl`, `sources.json`, `facts.json`, `projects.json` in `WORK`; commit history of the project folders you worked in | `facts.json`, `digest.md` | `git`, read-only, see below | no |
| `facts.py WORK --find`, `--count`, `--set`, `--themes` | files in `WORK`, `themes.json` for `--themes` | `--find` nothing, it prints quotes; the others update `facts.json` | nothing | no |
| `build.py WORK` | `facts.json`, `recap.json`, `events.jsonl` (to check quotes), `projects.json` (with `--public`); `assets/template.html`, `assets/fonts.css` | `WORK/recap-<year>.html`, with `--public` `recap-<year>-public.html`, or the `--out` path | a headless browser once with `--dump-dom` to check the layout, if one is installed | see below |
| `build.py WORK --shots` | same | also `WORK/all.png` (`all-public.png`), all cards and quiz answers on one image | the browser once more with `--screenshot` | see below |
| `build.py WORK --cards` | same | also `WORK/cards/01.png`, `02.png`… at 1080×1920 (`cards-public/`); card images from an earlier build in that folder are deleted first | the browser once per card | see below |

`events.jsonl` holds the full text of your messages and the assistant's replies for the year, including anything you pasted into a chat, plus session titles, working folder paths, model names and links to pull requests. For tool calls it keeps only the kind and one word: the program name, a file extension, the MCP server or skill name. Tool output and file contents are not copied.

**git in `facts.py`.** For each folder where you wrote messages and that still exists:

    git -C FOLDER rev-parse --path-format=absolute --git-common-dir   # find the repository
    git config --global user.email                                    # your addresses
    git --git-dir REPO config user.email
    git --git-dir REPO log --all --no-merges --since=FIRST_DAY --until=LAST_DAY+1 --format=%at%x09%ae%x09%s

Nothing is fetched or changed, and each call has a 60-second timeout. Only three numbers reach `facts.json`: your commits, automatic commits (subjects like "auto commit" or "wip") and the number of repositories. Subjects and addresses are not saved. Without `git` installed the commit counts are simply zero.

**Browser in `build.py`.** It looks for Chrome, Chromium, Edge or Brave in `/Applications` on macOS, Chrome or Edge in Program Files on Windows, then `google-chrome`, `chromium`, `microsoft-edge` and similar names in `PATH`. Without one, the HTML is still written and the layout is not checked. Every run uses these flags, plus `--window-size`, `--force-device-scale-factor` and `--dump-dom` or `--screenshot`:

    --headless=new --disable-gpu --hide-scrollbars --no-first-run --use-mock-keychain
    --password-store=basic --user-data-dir=<new temporary folder> --virtual-time-budget=4000

The profile is a new empty folder, deleted after the run, so your own profile, cookies and saved passwords are not used, and the two keychain flags keep the browser away from the system keychain.

**Network.** The Python code opens no connections and imports no network modules. The page is a local file: the template has no external links and the fonts are embedded as `data:` URLs. The browser is a separate program. The flags above do not turn off its own background traffic, such as update checks, and that traffic has not been measured. To check the code yourself, from the repository root:

    # network modules and other ways to start programs: prints nothing
    grep -rnwE 'urllib|urllib3|http|httpx|socket|ssl|requests|aiohttp|asyncio|urlopen|webbrowser|os\.(system|popen|spawn\w*|exec\w*)' skills/year-recap/scripts
    # files that import subprocess: build.py, facts.py, sources/common.py, sources/codex.py (codex.py only for an error type)
    grep -rlE '(import|from) .*subprocess' skills/year-recap/scripts
    # calls that start a program: build.py (browser), facts.py (git), sources/common.py (zstd)
    grep -rnE 'subprocess\.(run|Popen|call|check_call|check_output|getoutput|getstatusoutput)' skills/year-recap/scripts
    # links in the page template and fonts: only the SVG namespace http://www.w3.org/2000/svg
    grep -oE 'https?://[A-Za-z0-9./_-]+' skills/year-recap/assets/template.html skills/year-recap/assets/fonts.css

### What the assistant reads

The scripts send nothing anywhere, but the assistant running the skill reads your history. Following the instructions, it reads `digest.md` in full, the quotes and samples printed by `facts.py --find`, `--count` and `--themes`, `facts.json`, and looks at `all.png`; it can also open any other file, as in any session. All of that becomes part of the conversation and goes to the provider of the model you run the skill with, the same as any other message in that session. "Nothing leaves your computer" would not be true. The instructions tell the assistant not to publish the recap or send parts of it to other services; that is an instruction to the model, not a technical lock.

`digest.md` and the output of `--find`, `--count` and `--themes` go through a mask that replaces private keys, tokens such as `sk-…` or `ghp_…`, values after words like "password", email addresses, phone numbers, strings of 32+ characters and passwords in URLs. It is a set of regular expressions and can miss things. `facts.json` lists your most frequent words without that mask, and up to 20 short repeated messages with it. `build.py` stops if a card text matches the same patterns.

### What stays on disk

- `WORK`, permissions 0700. `events.jsonl` is a full copy of your conversations as they were, secrets included, with no masking. Next to it are `sources.json`, `facts.json`, `digest.md`, the files the assistant writes (`projects.json`, `themes.json`, `recap.json`), the HTML and the images.
- The HTML contains the card texts and four sets of numbers from `facts.json` (messages per day and per hour, daily rhythm, the period), not the conversations.
- Outside `WORK`: the browser's temporary profile is deleted after each run; Python may leave `__pycache__` next to the scripts.

Once no more changes are needed, the folder can be deleted after the HTML is copied elsewhere: `rm -rf ~/year-recap/2026`.

## Tested and not tested

Tested: counts on one real Claude Code history matched a recap checked by hand; the Codex reader on fake files built from the openai/codex source gave the expected 642 messages and 164 sessions; the full run on macOS with the system Python 3.9.6; a small model (Claude Haiku) built a recap from the instructions on its own; the plugin passed `claude plugin validate --strict` and installed into a clean Claude Code profile.

Not tested:

- real Codex, Cowork and ChatGPT export data. These readers follow the formats from source code and made-up files; the format of the Cowork cloud export is unknown and not read;
- installing and running from Codex;
- Windows and Linux;
- viewing the recap in Safari and on a phone.

Claude Code history is incomplete. `history.jsonl` keeps the messages you typed in the terminal for all time but no replies, and full transcripts are deleted after 30 days by default (`cleanupPeriodDays`). So for most of the year there are your messages but not the assistant's answers, and cards about the assistant's work say from which date they count. At the end the skill offers to raise `cleanupPeriodDays` and explains the cost: a year of full transcripts on disk, with command output and anything pasted, passwords included. It does not change the setting itself.

## Requirements

- Python 3.9 or newer, standard library only.
- Optional: `git`, which `facts.py` runs to count commits.
- Optional: Chrome, Edge or Chromium, for the layout check and card images.
- Optional: `zstd` or Python 3.14+, for compressed Codex files older than a week. Without either, those files are skipped with a warning, and most of a year of Codex history can be missing.

## License

The code is under the MIT license, see [LICENSE](LICENSE). The page embeds subsets of four fonts: Dela Gothic One, Onest, Caveat and JetBrains Mono. They are under the SIL Open Font License 1.1, not MIT. Full license texts are in `skills/year-recap/assets/licenses/`, sources and copyrights in `skills/year-recap/assets/FONTS.txt`.

The Codex history format was cross-checked against the open-source project [agentyear](https://github.com/ValenFelizia/agentyear) (MIT). No code was taken from it.
