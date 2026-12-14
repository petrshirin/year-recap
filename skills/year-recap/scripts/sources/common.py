"""Общий формат записей и мелкие помощники. Только стандартная библиотека, Python 3.9+."""
from __future__ import annotations
import datetime as dt, io, json, os, re, shutil, subprocess, sys

OTHER_HOME = os.environ.get("YEAR_RECAP_HOME")                          # ставит collect.py --home
HOME = OTHER_HOME or os.path.expanduser("~")
# Папки автоматических прогонов: тесты скиллов, временные каталоги, фоновые задания.
AUTO_DIR = re.compile(r"scratchpad|claude-jobs|/tmp/|/T/|-tmp-|private-var-folders|trigger-proj|[-/]evals?[-/]", re.I)
SERVICE = re.compile(r"<(system-reminder|command-message|local-command-stdout|local-command-stderr|command-args|"
                     r"environment_context|user_instructions|ide_[a-z_]+)>.*?</\1>", re.S)


def ms(value):
    """ISO-строка, секунды или миллисекунды -> миллисекунды."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return int(value if value > 1e11 else value * 1000)
    try:
        s = re.sub(r"(\.\d{6})\d+", r"\1", str(value).replace("Z", "+00:00"))
        s = re.sub(r"\.(\d{1,5})(?=[+-])", lambda m: "." + m.group(1).ljust(6, "0"), s)
        d = dt.datetime.fromisoformat(s)
        return int((d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)).timestamp() * 1000)
    except ValueError:
        return None


def jsonl(path):
    """Построчно читает .jsonl и .jsonl.zst; битые строки пропускает."""
    with open_text(path) as f:
        for line in f:
            if line.startswith("{"):
                try:
                    yield json.loads(line)
                except ValueError:
                    continue


def open_text(path):
    if not path.endswith(".zst"):
        return open(path, encoding="utf-8", errors="replace")
    try:
        from compression import zstd            # Python 3.14+
        return io.TextIOWrapper(zstd.open(path, "rb"), encoding="utf-8", errors="replace")
    except ImportError:
        pass
    if shutil.which("zstd"):
        return Unzstd(path)
    raise RuntimeError("zst")


class Unzstd(io.TextIOWrapper):
    """Вывод `zstd -dc` построчно, без распаковки в память. close() закрывает трубу и дожидается процесса."""

    def __init__(self, path):
        self.cmd = ["zstd", "-dcq", path]
        self.proc = subprocess.Popen(self.cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        super().__init__(self.proc.stdout, encoding="utf-8", errors="replace")

    def close(self):
        if self.closed:
            return
        try:
            super().close()                     # бросили читать раньше конца — zstd получит SIGPIPE и выйдет
        finally:
            code = self.proc.wait()
        if code > 0:                            # битый файл — как раньше с check=True; < 0 — остановлен сигналом
            raise subprocess.CalledProcessError(code, self.cmd)


def walk(root, suffixes):
    """Как glob('**'), но заходит и в скрытые папки."""
    for d, _, files in os.walk(root):
        for f in files:
            if f.endswith(suffixes):
                yield os.path.join(d, f)


def clean(text):
    return SERVICE.sub("", text or "").strip()


def text_of(content):
    if isinstance(content, str):
        return content
    return "\n".join(x.get("text") or "" for x in content or [] if isinstance(x, dict) and x.get("type") in
                     ("text", "input_text", "output_text", "Text"))


def user(ts, sid, source, text, project="", images=0, title=""):
    return dict(k="user", ts=ts, sid=sid, source=source, text=text, project=project or "", images=images, title=title)


def reply(ts, sid, source, text, model=""):
    """model — какая модель ответила; пусто, если неизвестно (<synthetic> — заглушка Claude Code, не модель)."""
    model = model.strip() if isinstance(model, str) else ""
    return dict(k="reply", ts=ts, sid=sid, source=source, text=text, model="" if model == "<synthetic>" else model)


def tool(ts, sid, source, name, detail="", sub=False):
    return dict(k="tool", ts=ts, sid=sid, source=source, name=name, detail=detail, sub=sub)


def event(ts, sid, source, name, value=1):
    return dict(k="event", ts=ts, sid=sid, source=source, name=name, value=value)


def command_word(cmd):
    """Первая программа в командной строке: 'cd x && FOO=1 git log' -> 'git'."""
    if isinstance(cmd, list):
        cmd = cmd[-1] if len(cmd) > 2 and cmd[1] in ("-lc", "-c") else " ".join(map(str, cmd))
    cmd = re.sub(r"^(cd [^&;\n]+(&&|;|\n)\s*|[A-Za-z_]+=\S*\s+)+", "", (cmd or "").strip())
    word = (cmd.split() or ["?"])[0].split("/")[-1]
    return word if re.fullmatch(r"[\w.+-]{1,24}", word) else "?"


def warn(text):
    print("! " + text, file=sys.stderr)
