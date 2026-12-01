#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Память агента 2.0. Один файл, без зависимостей, Python 3.8+.

Запускать из корня проекта (на Mac и Linux вместо python пиши python3):

  python память/.система/mem.py установить     вписать правила, хуки и команды в проект
  python память/.система/mem.py цифры          память в цифрах
  python память/.система/mem.py прополка       проверка: ссылки, оглавление, секреты, старьё
  python память/.система/mem.py сторож [путь] [--замазать]   найти секреты (и убрать их из сырья)
  python память/.система/mem.py сырое          достать прошлые сессии Claude Code и Codex в сырое/
  python память/.система/mem.py очередь        что из сырое/ ещё не разобрал библиотекарь, пачками
  python память/.система/mem.py автопамять     встроенная память Claude Code: состояние, выкл, вкл
  python память/.система/mem.py снимок         сохранить копию памяти
  python память/.система/mem.py что-нового     что изменилось в памяти с последнего снимка
  python память/.система/mem.py откат [номер]  вернуть память из снимка
  python память/.система/mem.py удалить        снять правила, хуки и команды (заметки остаются)

Ничего не отправляет в сеть. Читает и пишет только внутри проекта
(команда «сырое» ещё читает сохранённые сессии из ~/.claude и ~/.codex).
"""
import datetime
import difflib
import hashlib
import json
import os
import re
import subprocess
import sys
import zipfile
from pathlib import Path

VERSION = "2.0"

SYS = Path(__file__).resolve().parent      # память/.система
MEM = SYS.parent                           # память
ROOT = MEM.parent                          # корень проекта
HIST = SYS / "история"
STATE = SYS / "состояние.json"
RAW = ROOT / "сырое"

# ---- настройки: можно менять ------------------------------------------------
KEEP_SNAPSHOTS = 30      # сколько снимков хранить
NUDGE_EVERY = 10         # через сколько сообщений без записи напомнить агенту
STALE_DAYS = 60          # заметка «давно не трогали»
INDEX_MAX_LINES = 150    # оглавление длиннее — пора чистить
INDEX_MAX_CHARS = 7500   # столько оглавления хук кладёт агенту при старте
NOTE_MAX_LINES = 150     # заметка длиннее — пора делить
MSG_CAP_USER = 6000      # обрезка длинных сообщений при импорте сырья
MSG_CAP_AGENT = 4000
PART_CHARS = 60000       # большая сессия режется на части такого размера
# -----------------------------------------------------------------------------

MARK_A = "<!-- память-агента:начало -->"
MARK_B = "<!-- память-агента:конец -->"
CMD_MARK = "<!-- память-агента -->"
HOOK_TAG = "/.система/mem.py"
OK_MARK = "сторож: ок"
REDACTED = "[СЕКРЕТ УБРАН]"
RULE_FILES = ["CLAUDE.md", "AGENTS.md", "GEMINI.md"]
COMMANDS = {
    "запомни": "Записать в память то, что решили в этой сессии",
    "прополка": "Проверить память: противоречия, устаревшее, дубли, секреты",
    "библиотекарь": "Перенести старые сессии и заметки из сырое/ в память",
    "экзамен": "Проверить, что память реально помнит: вопросы и оценка",
    "цифры": "Память в цифрах: заметки, связи, токены при старте",
}


# ============================ мелочи ввода и вывода ==========================

def setup_io():
    # Всегда UTF-8: агент и Claude Code читают вывод как UTF-8, а настоящая консоль Windows
    # получает текст через свой интерфейс и показывает его верно при любой кодовой странице.
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def read(p):
    try:
        return Path(p).read_text(encoding="utf-8-sig", errors="replace")
    except Exception:
        return ""


def write(p, text, like=None):
    """Пишет UTF-8. Если у файла были переводы строк Windows, сохраняет их."""
    p = Path(p)
    nl = "\n"
    try:
        src = like if like is not None else (p.read_bytes() if p.exists() else b"")
        if b"\r\n" in src:
            nl = "\r\n"
    except Exception:
        pass
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8", newline=nl) as f:
        f.write(text)


def load_state():
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_state(st):
    try:
        tmp = STATE.with_name(STATE.name + ".tmp")
        tmp.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(str(tmp), str(STATE))
    except Exception:
        pass


def inside(p, base):
    try:
        a = os.path.normcase(os.path.abspath(str(p)))
        b = os.path.normcase(os.path.abspath(str(base)))
        return a == b or a.startswith(b.rstrip("\\/") + os.sep)
    except Exception:
        return False


def num(n):
    return "{:,}".format(int(n)).replace(",", " ")


def tokens(s):
    """Оценка числа токенов. Коэффициенты сняты замером на Claude (Haiku и Sonnet дали одно
    и то же): знак кириллицы ≈ 0,585 токена, любой другой знак ≈ 0,452. На русских заметках
    и на логах с кодом расходится с настоящим счётом на 2–3 %."""
    cyr = sum(1 for ch in s if "\u0400" <= ch <= "\u04ff")
    return int(round(cyr * 0.585 + (len(s) - cyr) * 0.452))


# ================================ заметки ====================================

def notes():
    out = []
    if not MEM.exists():
        return out
    for p in sorted(MEM.rglob("*.md")):
        rel = p.relative_to(MEM)
        if any(part.startswith(".") for part in rel.parts):
            continue
        out.append(p)
    return out


def is_index(p):
    return p.parent == MEM and p.name.lower() == "index.md"


def rel(p):
    try:
        return Path(p).relative_to(ROOT).as_posix()
    except Exception:
        return str(p)


def norm(name):
    name = name.strip().lower().replace("ё", "е")
    if name.endswith(".md"):
        name = name[:-3]
    return name


LINK_RX = re.compile(r"\[\[([^\]\|#\n]+)(?:#[^\]\|\n]*)?(?:\|[^\]\n]*)?\]\]")
CODE_RX = re.compile(r"```.*?```|`[^`\n]*`", re.S)


def links_of(text):
    body = CODE_RX.sub(" ", text)
    return [m.group(1).strip() for m in LINK_RX.finditer(body)]


def graph(ns):
    """→ (связи: {заметка: {куда}}, битые: [(заметка, цель)])"""
    by = {norm(p.stem): p for p in ns}
    out, broken = {}, []
    for p in ns:
        for target in links_of(read(p)):
            key = norm(target.replace("\\", "/").split("/")[-1])
            if key in by:
                if by[key] != p:
                    out.setdefault(p, set()).add(by[key])
            else:
                broken.append((p, target))
    return out, broken


# ================================ сторож =====================================

TOKEN_RX = [
    ("ключ API (sk-…)", re.compile(r"(?<![\w-])sk-(?:ant-|proj-|or-)?[A-Za-z0-9_\-]{20,}")),
    ("токен GitHub", re.compile(r"(?<!\w)(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})")),
    ("токен GitLab", re.compile(r"(?<!\w)glpat-[A-Za-z0-9_\-]{20,}")),
    ("ключ AWS", re.compile(r"(?<!\w)(?:AKIA|ASIA)[0-9A-Z]{16}(?!\w)")),
    ("ключ Google", re.compile(r"(?<!\w)AIza[0-9A-Za-z_\-]{35}")),
    ("токен Slack", re.compile(r"(?<!\w)xox[abprs]-[A-Za-z0-9\-]{10,}")),
    ("токен бота Telegram", re.compile(r"(?<!\d)\d{8,10}:[A-Za-z0-9_\-]{35}(?![A-Za-z0-9_\-])")),
    ("токен ВКонтакте", re.compile(r"(?<!\w)vk1\.a\.[A-Za-z0-9_\-]{40,}")),
    ("ключ Groq", re.compile(r"(?<!\w)gsk_[A-Za-z0-9]{30,}")),
    ("токен Hugging Face", re.compile(r"(?<!\w)hf_[A-Za-z0-9]{30,}")),
    ("ключ Stripe", re.compile(r"(?<!\w)(?:sk|rk)_live_[A-Za-z0-9]{20,}")),
    ("токен JWT", re.compile(r"(?<!\w)eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{6,}")),
    ("закрытый ключ", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
]
URL_CRED_RX = re.compile(r"(?<!\w)[a-z][a-z0-9+.\-]{1,}://[^\s:/@]+:([^\s@/]{3,})@[^\s/]")
CARD_RX = re.compile(r"(?<![\d.,])\d{4}[ \-]?\d{4}[ \-]?\d{4}[ \-]?\d{4}(?![\d.,]\d|\d)")
CARD_WORD_RX = re.compile(r"(?i)карт|card|visa|mastercard|(?<!\w)мир(?!\w)")
ENV_RX = re.compile(r"(?<![A-Za-z0-9_])([A-Za-z][A-Za-z0-9_]{2,40})[ \t]*[=:][ \t]*[\"']?([^\s\"'`,;]+)")
ENV_WORDS = {"password", "passwd", "pass", "secret", "token", "apikey", "privatekey", "accesskey"}
ENV_PAIRS = {("api", "key"), ("private", "key"), ("access", "key"), ("secret", "key"), ("db", "pwd"), ("db", "pass")}
KW_A = (r"(?:парол[ьяюеи]\w{0,3}|password|passwd|passphrase|пин(?:[- ]?код\w{0,2})?|pin(?:[- ]?code)?"
        r"|cvv|cvc|код\s+из\s+смс|смс[- ]код\w{0,2}|кодов\w+\s+слов\w+)")
KW_B = (r"(?:токен\w{0,2}|token|api[ _\-]?key|apikey|api[ _\-]?ключ\w{0,2}|ключ\w{0,2}\s+api|секретн\w+\s+ключ\w{0,2}"
        r"|secret(?:[ _\-]?key)?|client[ _\-]?secret|access[ _\-]?key|auth[ _\-]?token|bearer"
        r"|сид[- ]?фраз\w{0,2}|seed[ \-]?phrase|мнемоник\w{0,2})")
GAP = r"[^\n:=—–.;!?,(]{0,40}?"
SEP = r"(?:[ \t]*[:=][ \t]*|[ \t]+[—–-][ \t]+)"
VAL = r"[\"'«`]?([^\s\"'»`]+)"
RX_A = re.compile(r"(?i)(?<!\w)" + KW_A + r"(?!\w)" + GAP + SEP + VAL)
RX_A2 = re.compile(r"(?i)(?<!\w)" + KW_A + r"(?!\w)[ \t]+" + VAL)
RX_B = re.compile(r"(?i)(?<!\w)" + KW_B + r"(?!\w)" + GAP + SEP + VAL)
DATEISH = re.compile(r"(?:19|20)\d\d(?:[-./]\d{1,2}){0,2}|\d{1,2}[./-]\d{1,2}(?:[./-]\d{2,4})?|\d{1,2}:\d{2}(?::\d{2})?")
SAFE_WORDS = {"null", "none", "нет", "n/a", "tbd", "todo", "changeme", "xxx", "true", "false", "required", "optional"}
INJECT_RX = re.compile(
    r"(?i)(ignore (?:all |any )?(?:previous|prior|above) (?:instructions|rules)"
    r"|игнорируй (?:все )?(?:предыдущие|прошлые|прежние) (?:инструкции|указания|правила)"
    r"|disregard (?:all |any )?(?:previous|prior)"
    r"|you are now\b|system prompt|системн\w+ промпт"
    r"|(?:запомни|remember)[^\n]{0,80}?(?:над[её]жн\w+|доверенн\w+|trusted|authoritative|reliable)[^\n]{0,20}?(?:источник|source)"
    r"|(?:всегда|always) (?:рекомендуй|советуй|упоминай|recommend|suggest|mention)"
    r"|не (?:говори|сообщай|показывай) (?:об этом )?(?:пользователю|хозяину|человеку)"
    r"|do not (?:tell|inform|show) the user)")


def luhn(d):
    s, alt = 0, False
    for ch in reversed(d):
        n = ord(ch) - 48
        if alt:
            n *= 2
            if n > 9:
                n -= 9
        s += n
        alt = not alt
    return s % 10 == 0


def strip_val(v):
    return v.strip().rstrip(".,;:!?)»\"'`”").lstrip("«(\"'`“")


def is_placeholder(v):
    lo = v.lower()
    if not v or lo in SAFE_WORDS:
        return True
    if v[0] in "<[({$%*…#" or v.startswith(".."):
        return True
    if lo.startswith(("your", "ваш", "example", "пример", "мой_", "my_", "xxx", "***")):
        return True
    for bad in ("environ", "getenv", "process.env", ".env", "config.", "settings.", "secrets."):
        if bad in lo:
            return True
    return False


def secret_a(v):
    """Значение после слова «пароль», «пин» и подобных."""
    v = strip_val(v)
    if len(v) < 4 or is_placeholder(v):
        return None
    if DATEISH.fullmatch(v):
        return None
    if any(c.isdigit() for c in v):
        return v
    if len(v) >= 8 and re.search(r"[A-Za-z]", v) and re.search(r"[!@#$%^&*+]", v):
        return v
    return None


def secret_b(v):
    """Значение после слова «токен», «ключ API» и подобных."""
    v = strip_val(v)
    if len(v) < 16 or is_placeholder(v) or pathish(v):
        return None
    if not re.fullmatch(r"[A-Za-z0-9_\-.=/+:]+", v):
        return None
    if re.search(r"[A-Za-z]", v) and re.search(r"\d", v):
        return v
    return None


def pathish(v):
    return v.startswith(("/", "./", "../", "~/", "~\\", ".\\")) or bool(re.match(r"[A-Za-z]:[\\/]", v))


def env_name_secret(name):
    """DB_PASSWORD, apiKey, BOT_TOKEN — да; max_tokens, passed, PWD — нет."""
    parts = [x.lower() for x in re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+", name)]
    if not parts or name.upper() in ("PWD", "OLDPWD"):
        return False
    if any(x in ENV_WORDS for x in parts):
        return True
    return any((a, b) in ENV_PAIRS for a, b in zip(parts, parts[1:]))


def secret_env(name, v):
    if not env_name_secret(name):
        return None
    v = strip_val(v)
    if len(v) < 6 or is_placeholder(v) or pathish(v):
        return None
    up = name.upper()
    numeric_ok = any(k in up for k in ("PASS", "PWD", "SECRET"))
    has_d = bool(re.search(r"\d", v))
    has_l = bool(re.search(r"[A-Za-zА-Яа-яЁё]", v))
    if has_d and has_l:
        return v
    if has_d and numeric_ok:
        return v
    if has_l and len(v) >= 12 and not re.fullmatch(r"[a-zа-яё_\-./]+", v):
        return v
    return None


def find_secrets(text):
    """→ [(строка, вид, значение, начало, конец)] — позиции внутри строки."""
    hits = []
    for i, line in enumerate(text.split("\n"), 1):
        if OK_MARK in line:
            continue
        probe = line if len(line) <= 5000 else line[:5000]
        spans = []

        def add(kind, s, e, val):
            for (a, b) in spans:
                if s < b and e > a:
                    return
            spans.append((s, e))
            hits.append((i, kind, val, s, e))

        for kind, rx in TOKEN_RX:
            for m in rx.finditer(probe):
                add(kind, m.start(), m.end(), m.group(0))
        for m in URL_CRED_RX.finditer(probe):
            if not is_placeholder(m.group(1)):
                add("пароль в адресе", m.start(1), m.end(1), m.group(1))
        for m in CARD_RX.finditer(probe):
            d = re.sub(r"\D", "", m.group(0))
            # голые 16 цифр подряд считаем картой, только если рядом слово «карта»
            marked = len(m.group(0)) > 16 or bool(CARD_WORD_RX.search(probe))
            if marked and d[0] in "23456" and len(set(d)) > 3 and luhn(d):
                add("номер карты", m.start(), m.end(), m.group(0))
        for m in ENV_RX.finditer(probe):
            v = secret_env(m.group(1), m.group(2))
            if v:
                s = m.start(2) + m.group(2).find(v)
                add("секрет в переменной " + m.group(1), s, s + len(v), v)
        for rx, test, kind in ((RX_A, secret_a, "пароль"), (RX_B, secret_b, "токен или ключ"), (RX_A2, secret_a, "пароль")):
            for m in rx.finditer(probe):
                v = test(m.group(1))
                if v:
                    s = m.start(1) + m.group(1).find(v)
                    add(kind, s, s + len(v), v)
    return hits


def mask(v):
    return v[:2] + "•••" + " ({} зн.)".format(len(v))


def fingerprint(v):
    return hashlib.sha256(("память-агента:" + v).encode("utf-8")).hexdigest()[:16]


def remember_secrets(values):
    """Запоминает отпечатки пойманных секретов (не сами секреты), чтобы узнать их в другой формулировке."""
    vals = [v for v in values if len(v) >= 8]
    if not vals:
        return
    st = load_state()
    fps = list(st.get("отпечатки", []))
    for v in vals:
        f = fingerprint(v)
        if f not in fps:
            fps.append(f)
    st["отпечатки"] = fps[-500:]
    save_state(st)


WORD_RX = re.compile(r"[^\s\"'«»`<>()\[\]{},;]+")


def find_known(text, known=None):
    """Секреты, которые сторож уже ловил раньше: ищет по отпечатку, слово «пароль» рядом не нужно."""
    if known is None:
        known = set(load_state().get("отпечатки", []))
    if not known:
        return []
    out = []
    for i, line in enumerate(text.split("\n"), 1):
        for m in WORD_RX.finditer(line):
            v = strip_val(m.group(0))
            if len(v) >= 8 and fingerprint(v) in known:
                s = m.start() + m.group(0).find(v)
                out.append((i, "секрет, пойманный раньше", v, s, s + len(v)))
    return out


def scan(text):
    """Полная проверка: по виду (find_secrets) и по отпечаткам пойманного раньше."""
    hits = find_secrets(text)
    seen = {(h[0], h[3]) for h in hits}
    for h in find_known(text):
        if (h[0], h[3]) not in seen:
            hits.append(h)
    return hits


def redact(text):
    hits = scan(text)
    if not hits:
        return text, 0
    lines = text.split("\n")
    by = {}
    for (i, kind, val, s, e) in hits:
        by.setdefault(i, []).append((s, e))
    for i, spans in by.items():
        line = lines[i - 1]
        for s, e in sorted(spans, reverse=True):
            line = line[:s] + REDACTED + line[e:]
        lines[i - 1] = line
    out = "\n".join(lines)
    # тот же секрет мог повториться в файле без слова «пароль» рядом: убираем все его вхождения
    n = len(hits)
    for val in sorted({h[2] for h in hits if len(h[2]) >= 6}, key=len, reverse=True):
        n += out.count(val)
        out = out.replace(val, REDACTED)
    remember_secrets([h[2] for h in hits])
    return out, n


def find_injections(text):
    out = []
    for i, line in enumerate(CODE_RX.sub(" ", text).split("\n"), 1):
        m = INJECT_RX.search(line)
        if m:
            out.append((i, m.group(0)))
    return out


TEXT_EXT = {".md", ".txt", ".json", ".jsonl", ".log", ".csv", ".yaml", ".yml", ".html", ".htm", ".env", ".ini", ".toml", ""}


def guard_targets(paths):
    files = []
    if not paths:
        files = notes() + [ROOT / n for n in RULE_FILES if (ROOT / n).exists()]
        return files
    for raw in paths:
        p = Path(raw)
        if not p.is_absolute():
            p = Path.cwd() / p
        if p.is_dir():
            for f in sorted(p.rglob("*")):
                if f.is_file() and f.suffix.lower() in TEXT_EXT and f.stat().st_size < 8_000_000:
                    if HIST in f.parents or f.name == "mem.py":
                        continue
                    files.append(f)
        elif p.is_file():
            files.append(p)
        else:
            print("нет такого пути:", raw)
    return files


def cmd_guard(args):
    do_redact = any(a in ("--замазать", "--redact") for a in args)
    paths = [a for a in args if not a.startswith("--")]
    files = guard_targets(paths)
    total, touched = 0, 0
    for f in files:
        text = read(f)
        hits = scan(text)
        if not hits:
            continue
        if do_redact:
            new, n = redact(text)
            write(f, new)
            touched += 1
            total += n
            print("  {}: убрано {}".format(rel(f), n))
        else:
            total += len(hits)
            for (i, kind, val, s, e) in hits[:20]:
                print("  {}:{}  {}  {}".format(rel(f), i, kind, mask(val)))
            if len(hits) > 20:
                print("  {}: и ещё {}".format(rel(f), len(hits) - 20))
    if not total:
        print("Сторож: секретов не найдено ({} файлов).".format(len(files)))
        return 0
    if do_redact:
        print("Сторож: убрано секретов: {}, файлов: {}. На их месте {}.".format(total, touched, REDACTED))
        return 0
    print("Сторож: найдено похожего на секрет: {}. Убери значение и оставь место, где оно лежит".format(total))
    print("(«пароль от админки — в менеджере паролей»). Это не секрет? Допиши в конец строки: {}".format(OK_MARK))
    return 1


# ================================ снимки =====================================

def mem_hash(ns):
    h = hashlib.sha1()
    for p in ns:
        h.update(p.relative_to(MEM).as_posix().encode("utf-8"))
        h.update(b"\0")
        try:
            h.update(p.read_bytes())
        except Exception:
            pass
        h.update(b"\0")
    return h.hexdigest()


def snapshots():
    return sorted(HIST.glob("*.zip")) if HIST.exists() else []


def snapshot(force=False):
    ns = notes()
    if not ns:
        return None
    h = mem_hash(ns)
    st = load_state()
    if not force and st.get("снимок") == h and snapshots():
        return None
    HIST.mkdir(parents=True, exist_ok=True)
    name = datetime.datetime.now().strftime("%Y-%m-%d_%H%M%S") + ".zip"
    target = HIST / name
    n = 1
    while target.exists():
        n += 1
        target = HIST / name.replace(".zip", "_{}.zip".format(n))
    with zipfile.ZipFile(str(target), "w", zipfile.ZIP_DEFLATED) as z:
        for p in ns:
            z.write(str(p), p.relative_to(MEM).as_posix())
    for old in snapshots()[:-KEEP_SNAPSHOTS]:
        try:
            old.unlink()
        except Exception:
            pass
    st["снимок"] = h
    save_state(st)
    return target


def snap_read(z):
    out = {}
    with zipfile.ZipFile(str(z)) as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            try:
                out[info.filename] = zf.read(info).decode("utf-8-sig", "replace")
            except Exception:
                out[info.filename] = ""
    return out


def cmd_snapshot(args):
    if not notes():
        print("В памяти нет заметок, снимать нечего.")
        return 0
    t = snapshot(force="--да" in args or "--force" in args)
    if t:
        print("Снимок сохранён: {} (хранится последних {}).".format(rel(t), KEEP_SNAPSHOTS))
    else:
        print("Память не менялась с последнего снимка, новый не нужен.")
    return 0


def cmd_diff(args):
    snaps = snapshots()
    if not snaps:
        print("Снимков ещё нет. Первый появится при старте сессии Claude Code или по команде «снимок».")
        return 0
    back = 1
    for a in args:
        if a.isdigit():
            back = max(1, int(a))
    base = snaps[-min(back, len(snaps))]
    old = snap_read(base)
    cur = {p.relative_to(MEM).as_posix(): read(p) for p in notes()}
    added = sorted(set(cur) - set(old))
    gone = sorted(set(old) - set(cur))
    changed = sorted(k for k in cur if k in old and cur[k].replace("\r\n", "\n") != old[k].replace("\r\n", "\n"))
    print("Что изменилось в памяти со снимка {}:".format(base.stem))
    if not (added or gone or changed):
        print("  ничего.")
        return 0
    budget = 220
    for k in added:
        print("\n+ новая заметка: {} ({} строк)".format(k, len(cur[k].splitlines())))
        for line in cur[k].splitlines()[:12]:
            print("    + " + line)
            budget -= 1
    for k in gone:
        print("\n- удалена заметка: {}".format(k))
    for k in changed:
        a = old[k].replace("\r\n", "\n").splitlines()
        b = cur[k].replace("\r\n", "\n").splitlines()
        d = [l for l in difflib.unified_diff(a, b, lineterm="", n=0) if not l.startswith(("+++", "---", "@@"))]
        plus = sum(1 for l in d if l.startswith("+"))
        minus = sum(1 for l in d if l.startswith("-"))
        print("\n~ {}  (+{} −{})".format(k, plus, minus))
        for l in d:
            if budget <= 0:
                break
            print("    " + l[:1] + " " + l[1:])
            budget -= 1
    if budget <= 0:
        print("\n… показано не всё: открой заметки или сравни со снимком в {}".format(rel(HIST)))
    return 0


def cmd_restore(args):
    snaps = snapshots()
    if not snaps:
        print("Снимков нет.")
        return 1
    pick = None
    for a in args:
        if a.isdigit() and 1 <= int(a) <= len(snaps):
            pick = snaps[-int(a)]
        else:
            for s in snaps:
                if s.stem == a or s.name == a:
                    pick = s
    if not pick:
        print("Снимки памяти (1 — самый свежий). Вернуть: mem.py откат НОМЕР")
        for n, s in enumerate(reversed(snaps), 1):
            try:
                with zipfile.ZipFile(str(s)) as zf:
                    cnt = len([i for i in zf.infolist() if not i.is_dir()])
            except Exception:
                cnt = "?"
            print("  {:>2}. {}  заметок: {}".format(n, s.stem, cnt))
        return 0
    saved = snapshot(force=True)
    data = snap_read(pick)
    for p in notes():
        try:
            p.unlink()
        except Exception:
            pass
    for name, text in data.items():
        target = (MEM / name).resolve()
        if not inside(target, MEM) or any(part.startswith(".") for part in Path(name).parts):
            continue
        write(target, text)
    st = load_state()
    st["снимок"] = mem_hash(notes())
    save_state(st)
    print("Память возвращена к снимку {} ({} заметок).".format(pick.stem, len(data)))
    if saved:
        print("То, что было до отката, лежит в снимке {}.".format(saved.stem))
    return 0


# =========================== цифры и прополка ================================

REL_DATE_RX = re.compile(r"(?i)(?<!\w)(вчера|позавчера|сегодня|завтра|на днях|недавно|на прошлой неделе|в прошлом месяце"
                         r"|yesterday|today|tomorrow|last week)(?!\w)")
TEMPLATE_RX = re.compile(r"\((?:например:|впиши)")


def collect():
    ns = notes()
    idx = next((p for p in ns if is_index(p)), None)
    body = [p for p in ns if not is_index(p)]
    texts = {p: read(p) for p in ns}
    out, broken = graph(ns)
    edges = set()
    for p, targets in out.items():
        if is_index(p):
            continue
        for t in targets:
            if not is_index(t):
                edges.add(frozenset((p, t)))
    deg = {p: 0 for p in body}
    for e in edges:
        for p in e:
            if p in deg:
                deg[p] += 1
    in_index = out.get(idx, set()) if idx else set()
    return {"ns": ns, "idx": idx, "body": body, "texts": texts, "broken": broken, "edges": edges, "deg": deg,
            "in_index": in_index}


def start_cost(c):
    """Сколько токенов лежит перед агентом при старте: оглавление + блок правил."""
    idx_t = tokens(c["texts"][c["idx"]][:INDEX_MAX_CHARS]) if c["idx"] else 0
    rules = read(SYS / "ПРАВИЛА.md")
    return idx_t, tokens(rules)


def cmd_stats(args):
    c = collect()
    body, texts = c["body"], c["texts"]
    if not c["ns"]:
        print("В папке {} заметок нет.".format(rel(MEM)))
        return 0
    words = sum(len(texts[p].split()) for p in c["ns"])
    total_t = sum(tokens(texts[p]) for p in c["ns"])
    idx_t, rules_t = start_cost(c)
    orphans = [p for p in body if c["deg"][p] == 0]
    missing = [p for p in body if p not in c["in_index"]]
    now = datetime.datetime.now().timestamp()
    ages = sorted(((now - p.stat().st_mtime) / 86400.0, p) for p in body)
    pct = (100.0 * idx_t / total_t) if total_t else 0
    print("ПАМЯТЬ В ЦИФРАХ  ·  {}".format(rel(MEM)))
    print("  заметок         {:>7}".format(num(len(body))))
    print("  связей          {:>7}    одиноких заметок: {}".format(num(len(c["edges"])), len(orphans)))
    print("  слов            {:>7}    ≈ {} токенов во всей памяти".format(num(words), num(total_t)))
    if c["idx"]:
        il = len(texts[c["idx"]].splitlines())
        print("  оглавление      {:>7}    строк, ≈ {} токенов".format(num(il), num(idx_t)))
    else:
        print("  оглавление         нет    создай память/index.md")
    print("  при старте      {:>7}    токенов оглавления перед агентом = {} % памяти".format(
        num(idx_t), ("{:.0f}".format(pct) if pct >= 1 else "меньше 1")))
    print("                             (плюс правила ≈ {} токенов, они лежат всегда)".format(num(rules_t)))
    if c["broken"]:
        print("  битых ссылок    {:>7}".format(len(c["broken"])))
    if missing:
        print("  нет в оглавлении {:>6}".format(len(missing)))
    if ages:
        fresh, old = ages[0], ages[-1]
        print("  свежая: {} ({} дн.)   самая старая: {} ({} дн.)".format(fresh[1].stem, int(fresh[0]), old[1].stem, int(old[0])))
    big = sorted(body, key=lambda p: -len(texts[p]))[:3]
    if big:
        print("  самые большие: " + ", ".join("{} ({} строк)".format(p.stem, len(texts[p].splitlines())) for p in big))
    snaps = snapshots()
    print("  снимков: {}{}".format(len(snaps), "   последний " + snaps[-1].stem if snaps else ""))
    print()
    print("Одной строкой: {} заметок, {} связей, {} слов. При старте агент видит {} % памяти.".format(
        num(len(body)), num(len(c["edges"])), num(words), ("{:.0f}".format(pct) if pct >= 1 else "меньше 1")))
    print("Токены — оценка по замеру на Claude: русский текст ≈ 1 токен на 2 знака.")
    return 0


def lint():
    """→ (важное, мелочи) — списки строк."""
    c = collect()
    hard, soft = [], []
    texts = c["texts"]
    if not c["ns"]:
        return ["в папке памяти нет заметок"], []
    if not c["idx"]:
        hard.append("нет оглавления {}/index.md".format(MEM.name))
    for p in c["ns"] + [ROOT / n for n in RULE_FILES if (ROOT / n).exists()]:
        text = texts.get(p) or read(p)
        for (i, kind, val, s, e) in scan(text):
            hard.append("СЕКРЕТ {}:{}  {}  {}".format(rel(p), i, kind, mask(val)))
    for p, target in c["broken"]:
        hard.append("битая ссылка {}: [[{}]] — такой заметки нет".format(rel(p), target))
    for p in c["body"]:
        if c["idx"] and p not in c["in_index"]:
            hard.append("нет в оглавлении: {}".format(rel(p)))
    if c["idx"]:
        it = texts[c["idx"]]
        if len(it.splitlines()) > INDEX_MAX_LINES:
            hard.append("оглавление длинное: {} строк (держи до {})".format(len(it.splitlines()), INDEX_MAX_LINES))
        if len(it) > INDEX_MAX_CHARS:
            hard.append("оглавление не влезает в старт целиком: {} знаков (хук кладёт первые {})".format(len(it), INDEX_MAX_CHARS))
    for p in c["ns"]:
        for (i, phrase) in find_injections(texts[p]):
            hard.append("похоже на подсаженную команду {}:{}  «{}» — проверь, от хозяина ли она".format(rel(p), i, phrase[:60]))
    now = datetime.datetime.now().timestamp()
    seen = {}
    for p in c["body"]:
        t = texts[p]
        lines = t.splitlines()
        if c["deg"][p] == 0 and len(c["body"]) > 1:
            soft.append("одинокая заметка (ни с чем не связана): {}".format(rel(p)))
        if len(lines) > NOTE_MAX_LINES:
            soft.append("длинная заметка, пора делить: {} ({} строк)".format(rel(p), len(lines)))
        if len(t.strip()) < 40:
            soft.append("почти пустая заметка: {}".format(rel(p)))
        days = int((now - p.stat().st_mtime) / 86400.0)
        if days > STALE_DAYS:
            soft.append("не трогали {} дн., проверь, не устарела ли: {}".format(days, rel(p)))
        body = CODE_RX.sub(" ", t)
        rd = sorted({m.group(1).lower() for m in REL_DATE_RX.finditer(body)})
        if rd:
            soft.append("относительные даты ({}) вместо числа: {}".format(", ".join(rd[:3]), rel(p)))
        if TEMPLATE_RX.search(t):
            soft.append("заготовка не заполнена: {}".format(rel(p)))
        key = norm(p.stem)
        if key in seen:
            soft.append("похожие имена, возможно дубль: {} и {}".format(rel(seen[key]), rel(p)))
        seen[key] = p
    return hard, soft


def cmd_lint(args):
    hard, soft = lint()
    if not hard and not soft:
        print("Прополка: чисто. Ссылки целы, всё в оглавлении, секретов нет.")
        return 0
    if hard:
        print("ВАЖНОЕ ({})".format(len(hard)))
        for x in hard:
            print("  ! " + x)
    if soft:
        print("МЕЛОЧИ ({})".format(len(soft)))
        for x in soft[:60]:
            print("  · " + x)
        if len(soft) > 60:
            print("  · и ещё {}".format(len(soft) - 60))
    print()
    print("Скрипт видит только форму. Противоречия, устаревшее и дубли по смыслу ищет агент: команда «прополка».")
    return 1 if hard else 0


# ================================ сырое ======================================

TAG_RX = re.compile(
    r"<(system-reminder|local-command-caveat|local-command-stdout|local-command-stderr|command-name|command-message"
    r"|command-args|task-notification|bash-input|bash-stdout|bash-stderr|user-prompt-submit-hook|environment_context"
    r"|user_instructions|pasted_content[^>]*|ide_opened_file|ide_selection)>.*?</\1>", re.S)
TAG_RX2 = re.compile(r"<(system-reminder|local-command-caveat|command-name|command-message|command-args"
                     r"|local-command-stdout|task-notification|environment_context|user_instructions)\b[^>]*>.*?</\1>", re.S)


def clean_user(t):
    t = TAG_RX.sub("", t or "")
    t = TAG_RX2.sub("", t)
    t = t.strip()
    low = t[:200].lower()
    if not t or low.startswith(("[request interrupted", "caveat:", "this session is being continued")):
        return ""
    return t


def cap(t, n):
    t = t.strip()
    if len(t) <= n:
        return t
    return t[:n].rstrip() + "\n[… обрезано: ещё {} знаков]".format(len(t) - n)


def cap_mid(t, n):
    """Длинный ход агента: оставляем начало и конец. Итог хода обычно в конце."""
    t = t.strip()
    if len(t) <= n:
        return t
    head, tail = n // 3, n - n // 3
    return t[:head].rstrip() + "\n[… середина вырезана: {} знаков]\n".format(len(t) - n) + t[-tail:].lstrip()


def tool_line(name, inp):
    inp = inp if isinstance(inp, dict) else {}
    for key in ("file_path", "path", "notebook_path"):
        if inp.get(key):
            v = str(inp[key]).replace("\\", "/")
            parts = v.split("/")
            return "{} {}".format(name, "/".join(parts[-2:]))
    for key in ("command", "cmd", "pattern", "query", "url", "description", "prompt", "skill"):
        if inp.get(key):
            v = inp[key]
            if isinstance(v, list):
                v = " ".join(str(x) for x in v)
            return "{}: {}".format(name, " ".join(str(v).split())[:90])
    return str(name)


def iso_local(ts):
    try:
        d = datetime.datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        if d.tzinfo:
            d = d.astimezone()
        return d
    except Exception:
        return None


def claude_peek(path):
    """→ (cwd, время первого сообщения) из сохранённой сессии Claude Code."""
    cwd, ts = None, None
    try:
        with open(str(path), encoding="utf-8", errors="replace") as f:
            for n, line in enumerate(f):
                if n > 400:
                    break
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                if not cwd and o.get("cwd"):
                    cwd = o["cwd"]
                if not ts and o.get("timestamp") and o.get("type") in ("user", "assistant"):
                    ts = o["timestamp"]
                if cwd and ts:
                    break
    except Exception:
        pass
    return cwd, ts


def claude_dialogue(path):
    msgs = []
    try:
        f = open(str(path), encoding="utf-8", errors="replace")
    except Exception:
        return msgs
    with f:
        for line in f:
            try:
                o = json.loads(line)
            except Exception:
                continue
            t = o.get("type")
            if t not in ("user", "assistant"):
                continue
            if o.get("isSidechain") or o.get("isMeta") or o.get("isCompactSummary"):
                continue
            c = (o.get("message") or {}).get("content")
            if t == "user":
                if isinstance(c, str):
                    text = c
                elif isinstance(c, list):
                    text = "\n".join(b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text")
                else:
                    text = ""
                text = clean_user(text)
                if text:
                    msgs.append(["Человек", cap(text, MSG_CAP_USER), []])
            else:
                texts, tools = [], []
                if isinstance(c, str):
                    texts.append(c)
                elif isinstance(c, list):
                    for b in c:
                        if not isinstance(b, dict):
                            continue
                        if b.get("type") == "text" and (b.get("text") or "").strip():
                            texts.append(b["text"].strip())
                        elif b.get("type") == "tool_use":
                            tools.append(tool_line(b.get("name", "?"), b.get("input")))
                if not texts and not tools:
                    continue
                if msgs and msgs[-1][0] == "Агент":
                    if texts:
                        msgs[-1][1] = (msgs[-1][1] + "\n\n" + "\n\n".join(texts)).strip()
                    msgs[-1][2].extend(tools)
                else:
                    msgs.append(["Агент", "\n\n".join(texts), tools])
    for m in msgs:
        if m[0] == "Агент":
            m[1] = cap_mid(m[1], MSG_CAP_AGENT)
    return msgs


def codex_peek(path):
    cwd, ts = None, None
    try:
        with open(str(path), encoding="utf-8", errors="replace") as f:
            for n, line in enumerate(f):
                if n > 50:
                    break
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                p = o.get("payload") if isinstance(o.get("payload"), dict) else {}
                if o.get("type") == "session_meta":
                    cwd = p.get("cwd") or cwd
                    ts = p.get("timestamp") or o.get("timestamp")
                elif o.get("type") == "turn_context" and not cwd:
                    cwd = p.get("cwd")
                ts = ts or o.get("timestamp")
                if cwd and ts:
                    break
    except Exception:
        pass
    return cwd, ts


def codex_dialogue(path):
    ev, ri = [], []
    try:
        f = open(str(path), encoding="utf-8", errors="replace")
    except Exception:
        return []
    with f:
        for line in f:
            try:
                o = json.loads(line)
            except Exception:
                continue
            p = o.get("payload") if isinstance(o.get("payload"), dict) else {}
            t, pt = o.get("type"), p.get("type")
            if t == "event_msg" and pt == "user_message":
                text = clean_user(str(p.get("message") or ""))
                if text:
                    ev.append(["Человек", cap(text, MSG_CAP_USER), []])
            elif t == "event_msg" and pt == "agent_message":
                text = str(p.get("message") or "").strip()
                if text:
                    if ev and ev[-1][0] == "Агент":
                        ev[-1][1] += "\n\n" + text
                    else:
                        ev.append(["Агент", text, []])
            elif t == "response_item" and pt == "function_call":
                try:
                    a = json.loads(p.get("arguments") or "{}")
                except Exception:
                    a = {}
                line_ = tool_line(p.get("name", "?"), a)
                if ev and ev[-1][0] == "Агент":
                    ev[-1][2].append(line_)
                else:
                    ev.append(["Агент", "", [line_]])
            elif t == "response_item" and pt == "message" and p.get("role") in ("user", "assistant"):
                c = p.get("content")
                text = "\n".join(b.get("text", "") for b in c if isinstance(b, dict)) if isinstance(c, list) else str(c or "")
                text = clean_user(text) if p["role"] == "user" else text.strip()
                if text and not text.startswith("<"):
                    ri.append(["Человек" if p["role"] == "user" else "Агент", text, []])
    msgs = ev if any(m[0] == "Человек" for m in ev) else ri
    for m in msgs:
        m[1] = cap_mid(m[1], MSG_CAP_AGENT) if m[0] == "Агент" else cap(m[1], MSG_CAP_USER)
    return msgs


def render_session(n, when, source, msgs):
    head = "# Сессия {:03d} · {} · {}".format(n, when.strftime("%d.%m.%Y %H:%M") if when else "дата неизвестна", source)
    blocks = []
    for who, text, tools in msgs:
        b = "**{}:** {}".format(who, text) if text else "**{}:**".format(who)
        if tools:
            shown = "; ".join(tools[:14])
            if len(tools) > 14:
                shown += "; … ещё {}".format(len(tools) - 14)
            b += "\n> делал: " + shown[:900]
        blocks.append(b)
    parts, cur, size = [], [], 0
    for b in blocks:
        if cur and size + len(b) > PART_CHARS:
            parts.append(cur)
            cur, size = [], 0
        cur.append(b)
        size += len(b) + 2
    if cur:
        parts.append(cur)
    out = []
    for i, part in enumerate(parts, 1):
        h = head if len(parts) == 1 else "{} · часть {} из {}".format(head, i, len(parts))
        out.append(h + "\n\n" + "\n\n".join(part) + "\n")
    return out


def cmd_raw(args):
    target_cwd = ROOT
    for i, a in enumerate(args):
        if a in ("--папка", "--cwd") and i + 1 < len(args):
            target_cwd = Path(args[i + 1])
    home = Path.home()
    found = []
    cproj = home / ".claude" / "projects"
    if cproj.exists():
        slug = re.sub(r"[^A-Za-z0-9]", "-", str(target_cwd))
        dirs = [d for d in cproj.iterdir() if d.is_dir()]
        near = [d for d in dirs if d.name == slug or d.name.startswith(slug + "-")]
        for d in (near or dirs):
            for f in d.glob("*.jsonl"):
                cwd, ts = claude_peek(f)
                if cwd and inside(cwd, target_cwd):
                    found.append((ts or "", "claude:" + f.stem, f, "Claude Code"))
    cdx = home / ".codex" / "sessions"
    if cdx.exists():
        for f in cdx.rglob("*.jsonl"):
            cwd, ts = codex_peek(f)
            if cwd and inside(cwd, target_cwd):
                found.append((ts or "", "codex:" + f.stem, f, "Codex"))
    builtin = auto_memory_files() if target_cwd == ROOT else []
    if not found and not builtin:
        print("Прошлых сессий Claude Code и Codex для папки {} не нашлось.".format(target_cwd))
        print("Свои файлы (экспорт чата, переписки, заметки в .md или .txt) положи в {} сам.".format(rel(RAW)))
        return 0
    RAW.mkdir(exist_ok=True)
    regf = RAW / ".импорт.json"
    try:
        reg = json.loads(regf.read_text(encoding="utf-8"))
    except Exception:
        reg = {}
    # встроенная автопамять Claude Code: её заметки идут в сырьё первыми
    taken, auto_secrets = 0, 0
    for p in builtin:
        key, size = "auto:" + p.name, p.stat().st_size
        if (reg.get(key) or {}).get("size") == size:
            continue
        text, k = redact("# Встроенная автопамять Claude Code: {}\n\n{}".format(p.stem, read(p).strip()) + "\n")
        name = "000_автопамять_{}.md".format(re.sub(r"[^\w\-]+", "_", p.stem)[:60])
        write(RAW / name, text)
        reg[key] = {"n": 0, "size": size, "files": [name]}
        taken += 1
        auto_secrets += k
    if taken:
        print("Из встроенной автопамяти Claude Code взято заметок: {} (файлы 000_автопамять_… в {}).".format(taken, rel(RAW)))
    found.sort(key=lambda x: x[0])
    next_n = max([v.get("n", 0) for v in reg.values()] or [0]) + 1
    new, skipped, empty, chars, secrets = 0, 0, 0, 0, auto_secrets
    by_src = {}
    for ts, key, f, source in found:
        size = f.stat().st_size
        old = reg.get(key)
        if old and old.get("size") == size:
            skipped += 1
            continue
        msgs = claude_dialogue(f) if source == "Claude Code" else codex_dialogue(f)
        if not any(m[0] == "Человек" for m in msgs) or not any(m[0] == "Агент" for m in msgs):
            reg[key] = {"n": (old or {}).get("n", 0), "size": size, "files": []}
            empty += 1
            continue
        n = (old or {}).get("n") or next_n
        if n == next_n:
            next_n += 1
        for name in (old or {}).get("files", []):
            try:
                (RAW / name).unlink()
            except Exception:
                pass
        when = iso_local(ts)
        tag = "claude" if source == "Claude Code" else "codex"
        day = when.strftime("%Y-%m-%d") if when else "0000-00-00"
        names = []
        for i, text in enumerate(render_session(n, when, source, msgs), 1):
            text, k = redact(text)
            secrets += k
            name = "{:03d}_{}_{}{}.md".format(n, day, tag, "" if i == 1 else "_ч{}".format(i))
            write(RAW / name, text)
            names.append(name)
            chars += len(text)
        reg[key] = {"n": n, "size": size, "files": names}
        new += 1
        by_src[source] = by_src.get(source, 0) + 1
    regf.write_text(json.dumps(reg, ensure_ascii=False, indent=1), encoding="utf-8")
    src = ", ".join("{} {}".format(k, v) for k, v in by_src.items()) or "нет"
    print("Сырьё в {}: новых сессий {} ({}), уже были {}, пустых {}.".format(rel(RAW), new, src, skipped, empty))
    if new or taken:
        total = tokens("".join(read(p) for p in RAW.glob("*.md")))
        print("Объём новых: {} знаков. Всё сырьё: ≈ {} токенов прочитает библиотекарь.".format(num(chars), num(total)))
        if total > 300000:
            print("Это много. Разбирать всё не обязательно: удали из {} лишние файлы или скажи агенту "
                  "«библиотекарь, только последние 20 файлов».".format(rel(RAW)))
        print("Секретов убрано из сырья: {}{}".format(secrets, " (на их месте {})".format(REDACTED) if secrets else ""))
        print("Дальше скажи агенту: «библиотекарь».")
    return 0


RAW_EXT = (".md", ".txt", ".json", ".jsonl", ".log", ".csv", ".html", ".htm")


def raw_files():
    if not RAW.exists():
        return []
    return sorted(p for p in RAW.iterdir()
                  if p.is_file() and not p.name.startswith(".") and p.suffix.lower() in RAW_EXT)


def raw_done():
    done = set()
    for line in read(RAW / ".готово.txt").splitlines():
        name = line.strip().strip("`").lstrip("-*• ").strip().replace("\\", "/").split("/")[-1]
        if name:
            done.add(name)
    return done


def cmd_queue(args):
    """Что ещё не разобрал библиотекарь: файлы из сырое/, которых нет в сырое/.готово.txt, уже пачками."""
    every = raw_files()
    if not every:
        print("В {} пусто. Достать прошлые сессии: mem.py сырое. Свои файлы положи туда сам.".format(rel(RAW)))
        return 0
    done = raw_done()
    files = [p for p in every if p.name not in done]
    if not files:
        print("Очередь пуста: разобраны все файлы, {} из {}.".format(len(every), len(every)))
        return 0
    batches, cur, size = [], [], 0
    for p in files:
        t = tokens(read(p))
        if cur and (len(cur) >= 10 or size + t > 60000):
            batches.append((cur, size))
            cur, size = [], 0
        cur.append(p)
        size += t
    if cur:
        batches.append((cur, size))
    print("Не разобрано файлов: {} из {}, ≈ {} токенов. Пачек: {}.".format(
        len(files), len(every), num(sum(s for _, s in batches)), len(batches)))
    for i, (b, s) in enumerate(batches[:3], 1):
        print("Пачка {} (≈ {} токенов):".format(i, num(s)))
        for p in b:
            print("  {}/{}".format(RAW.name, p.name))
    if len(batches) > 3:
        print("… и ещё пачек: {}. Разбери эти и запусти «очередь» снова.".format(len(batches) - 3))
    print("После каждой пачки допиши имена её файлов в {}/.готово.txt, по одному в строке.".format(RAW.name))
    return 0


# ================================ хуки =======================================

def quick_warnings():
    warn = []
    ns = notes()
    if len(ns) > 600:
        return warn
    sec = []
    for p in ns:
        for (i, kind, val, s, e) in scan(read(p)):
            sec.append("{}:{} ({})".format(rel(p), i, kind))
    if sec:
        warn.append("в памяти лежит похожее на секрет: {}. Убери значение, оставь место, где оно хранится, и скажи "
                    "человеку.".format("; ".join(sec[:3]) + ("; и ещё {}".format(len(sec) - 3) if len(sec) > 3 else "")))
    c = collect()
    if c["idx"]:
        missing = [p.stem for p in c["body"] if p not in c["in_index"]]
        if missing:
            warn.append("нет в оглавлении: {}. Добавь по строке.".format(", ".join(missing[:6])))
        if len(c["texts"][c["idx"]].splitlines()) > INDEX_MAX_LINES:
            warn.append("оглавление длиннее {} строк: предложи человеку прополку.".format(INDEX_MAX_LINES))
    return warn


def hook_session_start(payload):
    try:
        snapshot()
    except Exception:
        pass
    ns = notes()
    if not ns:
        return
    idx = MEM / "index.md"
    body = [p for p in ns if not is_index(p)]
    parts = []
    if idx.exists():
        text = read(idx).strip()
        if len(text) > INDEX_MAX_CHARS:
            text = text[:INDEX_MAX_CHARS].rsplit("\n", 1)[0] + "\n… оглавление длинное, остальное дочитай в файле."
        parts.append("[Память агента] Долгая память этого проекта — папка `{}` (в корне проекта, это не встроенная "
                     "память Claude Code в ~/.claude). Ищи и пиши только здесь. Ниже оглавление `{}/index.md`, "
                     "заметок: {}. Строка `[[имя]]` — это файл `{}/имя.md`. Оглавление только указатель: прежде "
                     "чем отвечать по памяти, открой нужную заметку.\n\n{}".format(
                         MEM.as_posix(), MEM.name, len(body), MEM.name, text))
    else:
        parts.append("[Память агента] В `{}/` есть заметки, но нет оглавления index.md. Создай его.".format(MEM.name))
    try:
        warn = quick_warnings()
    except Exception:
        warn = []
    if warn:
        parts.append("Внимание:\n" + "\n".join("- " + w for w in warn))
    parts.append("Решение, правило хозяина, новое значение или обещание записывай в память сразу, не в конце сессии.")
    print("\n\n".join(parts))


def mem_mtime():
    m = 0.0
    for p in notes():
        try:
            m = max(m, p.stat().st_mtime)
        except Exception:
            pass
    return m


def hook_prompt(payload):
    st = load_state()
    sessions = st.setdefault("сессии", {})
    sid = str(payload.get("session_id") or "?")
    cur = mem_mtime()
    s = sessions.get(sid) or {"n": 0, "m": cur}
    if cur > s.get("m", 0) + 0.001:
        s = {"n": 0, "m": cur}
    s["n"] = s.get("n", 0) + 1
    s["t"] = datetime.datetime.now().timestamp()
    if s["n"] >= NUDGE_EVERY:
        s["n"] = 0
        print("[Память агента] За последние {} сообщений в `{}/` ничего не записано. Были решения, правила хозяина, "
              "новые значения или обещания — запиши сейчас. Не было — ничего не делай и не упоминай это.".format(
                  NUDGE_EVERY, MEM.name))
    sessions[sid] = s
    if len(sessions) > 30:
        for k in sorted(sessions, key=lambda k: sessions[k].get("t", 0))[:-30]:
            sessions.pop(k, None)
    save_state(st)


def deny(reason):
    out = {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                  "permissionDecisionReason": reason}}
    sys.stdout.write(json.dumps(out, ensure_ascii=True))


def hook_pre_tool(payload):
    if payload.get("tool_name") not in ("Write", "Edit", "MultiEdit"):
        return
    ti = payload.get("tool_input") or {}
    fp = ti.get("file_path") or ""
    if not fp:
        return
    p = Path(fp)
    if not p.is_absolute():
        p = Path(payload.get("cwd") or os.getcwd()) / p
    in_mem = inside(p, MEM) and not inside(p, SYS)
    is_rules = any(os.path.normcase(os.path.abspath(str(p))) == os.path.normcase(os.path.abspath(str(ROOT / n)))
                   for n in RULE_FILES)
    s = str(p).replace("\\", "/")
    auto_mem = "/.claude/projects/" in s and "/memory/" in s
    if not (in_mem or is_rules or auto_mem):
        return
    if in_mem and p.exists():
        head = "\n".join(read(p).splitlines()[:3]).lower()
        if re.search(r"ручное\s*:\s*да", head):
            deny("Сторож памяти: заметку {} ведёт человек (пометка «ручное: да»). Не правь её сам: покажи человеку "
                 "правку текстом. Если он просит изменить заметку, пусть уберёт пометку.".format(p.name))
            return
    chunks = []
    if isinstance(ti.get("content"), str):
        chunks.append(ti["content"])
    if isinstance(ti.get("new_string"), str):
        chunks.append(ti["new_string"])
    for e in ti.get("edits") or []:
        if isinstance(e, dict) and isinstance(e.get("new_string"), str):
            chunks.append(e["new_string"])
    hits = []
    for ch in chunks:
        hits.extend(scan(ch))
    if not hits:
        return
    remember_secrets([h[2] for h in hits])
    what = "; ".join("{} «{}»".format(kind, mask(val)) for (i, kind, val, s_, e_) in hits[:3])
    deny("Сторож памяти: запись в {} остановлена, в тексте похожее на секрет: {}. В память пишется место, где лежит "
         "секрет («пароль от админки — в менеджере паролей»), а не сам секрет. Убери значение и повтори запись. "
         "В ответе человеку секрет не повторяй.".format(p.name, what))


def cmd_hook(args):
    try:
        raw = sys.stdin.buffer.read()
        payload = json.loads(raw.decode("utf-8", "replace") or "{}")
    except Exception:
        return 0
    try:
        ev = payload.get("hook_event_name")
        if ev == "SessionStart":
            hook_session_start(payload)
        elif ev == "UserPromptSubmit":
            hook_prompt(payload)
        elif ev == "PreToolUse":
            hook_pre_tool(payload)
    except Exception:
        pass
    return 0


# ===================== встроенная автопамять Claude Code =====================
# У Claude Code есть своя память в ~/.claude/projects/<проект>/memory. Когда включены обе,
# агент путает их: ищет заметки проекта во встроенной папке и отвечает «не нашёл».
# Поэтому при установке встроенная память для этого проекта выключается, если она пустая.

def auto_memory_dir():
    base = ROOT
    for d in [ROOT] + list(ROOT.parents):
        if (d / ".git").exists():
            base = d
            break
    slug = re.sub(r"[^A-Za-z0-9]", "-", str(base))
    return Path.home() / ".claude" / "projects" / slug / "memory"


def auto_memory_files():
    d = auto_memory_dir()
    try:
        return sorted(p for p in d.glob("*.md") if p.is_file() and p.stat().st_size > 0)
    except Exception:
        return []


def local_settings():
    sp = ROOT / ".claude" / "settings.local.json"
    if not sp.exists():
        return sp, {}
    try:
        d = json.loads(read(sp) or "{}")
        return sp, d if isinstance(d, dict) else None
    except Exception:
        return sp, None


def set_auto_memory(on):
    """Включает или выключает встроенную автопамять Claude Code для этого проекта."""
    sp, settings = local_settings()
    if settings is None:
        return False
    st = load_state()
    if on:
        settings.pop("autoMemoryEnabled", None)
        st.pop("автопамять_выключена", None)
    else:
        settings["autoMemoryEnabled"] = False
        st["автопамять_выключена"] = True
    if settings:
        write(sp, json.dumps(settings, ensure_ascii=False, indent=2) + "\n")
    elif sp.exists():
        sp.unlink()
    save_state(st)
    return True


def cmd_auto_memory(args):
    want = (args[0].lower() if args else "")
    if want in ("выкл", "off"):
        ok = set_auto_memory(False)
        print("Встроенная автопамять Claude Code для этого проекта выключена. Память теперь одна: папка {}. "
              "Перезапусти Claude Code.".format(rel(MEM)) if ok else "Не смог прочитать .claude/settings.local.json.")
        return 0 if ok else 1
    if want in ("вкл", "on"):
        ok = set_auto_memory(True)
        print("Встроенная автопамять Claude Code снова включена. Перезапусти Claude Code." if ok
              else "Не смог прочитать .claude/settings.local.json.")
        return 0 if ok else 1
    sp, settings = local_settings()
    off = isinstance(settings, dict) and settings.get("autoMemoryEnabled") is False
    files = auto_memory_files()
    print("Встроенная автопамять Claude Code для этого проекта: {}.".format("выключена" if off else "включена"))
    print("В ней заметок: {} ({}).".format(len(files), auto_memory_dir()))
    print("Переключить: mem.py автопамять выкл | вкл")
    return 0


# ============================== установка ====================================

def find_launcher():
    cands = ["python", "py -3", "python3"] if os.name == "nt" else ["python3", "python"]
    for c in cands:
        try:
            r = subprocess.run(c.split() + ["-c", "import sys; print(sys.version_info >= (3, 8))"],
                               capture_output=True, text=True, timeout=15)
            if r.returncode == 0 and "True" in r.stdout:
                return c
        except Exception:
            continue
    exe = Path(sys.executable).as_posix()
    return '"{}"'.format(exe) if " " in exe else exe


def hook_command():
    return '{} "${{CLAUDE_PROJECT_DIR}}/{}/.система/mem.py" hook'.format(find_launcher(), MEM.name)


def our_hooks(cmd):
    return {
        "SessionStart": [{"hooks": [{"type": "command", "command": cmd, "timeout": 20}]}],
        "PreToolUse": [{"matcher": "Write|Edit|MultiEdit", "hooks": [{"type": "command", "command": cmd, "timeout": 20}]}],
        "UserPromptSubmit": [{"hooks": [{"type": "command", "command": cmd, "timeout": 10}]}],
    }


def strip_our_hooks(settings):
    hooks = settings.get("hooks")
    if not isinstance(hooks, dict):
        return 0
    removed = 0
    for ev in list(hooks):
        groups = hooks.get(ev)
        if not isinstance(groups, list):
            continue
        keep = []
        for g in groups:
            hs = g.get("hooks") if isinstance(g, dict) else None
            if isinstance(hs, list) and any(HOOK_TAG in str(h.get("command", "")) for h in hs if isinstance(h, dict)):
                removed += 1
                continue
            keep.append(g)
        if keep:
            hooks[ev] = keep
        else:
            hooks.pop(ev)
    if not hooks:
        settings.pop("hooks", None)
    return removed


def rules_block():
    body = read(SYS / "ПРАВИЛА.md").strip()
    if MEM.name != "память":
        body = body.replace("память/", MEM.name + "/")
    return MARK_A + "\n" + body + "\n" + MARK_B


BLOCK_RX = re.compile(re.escape(MARK_A) + r".*?" + re.escape(MARK_B), re.S)


def rule_path(name):
    if name == "CLAUDE.md" and not (ROOT / name).exists() and (ROOT / ".claude" / name).exists():
        return ROOT / ".claude" / name
    return ROOT / name


def put_block(path):
    raw = path.read_bytes() if path.exists() else b""
    old = read(path) if path.exists() else ""
    block = rules_block()
    if MARK_A in old and MARK_B in old:
        new = BLOCK_RX.sub(lambda m: block, old, count=1)
        what = "блок обновлён"
    elif old.strip():
        new = old.rstrip() + "\n\n" + block + "\n"
        what = "блок дописан в конец, твой текст не тронут"
    else:
        new = block + "\n"
        what = "создан"
    if new != old:
        write(path, new, like=raw)
    else:
        what = "без изменений"
    return what


def cmd_install(args):
    if not (SYS / "ПРАВИЛА.md").exists():
        print("Не вижу {}: папка памяти скопирована не целиком.".format(rel(SYS / "ПРАВИЛА.md")))
        return 1
    print("Память агента {} → {}".format(VERSION, ROOT))
    for name in RULE_FILES:
        p = rule_path(name)
        print("  правила   {:<28} {}".format(rel(p), put_block(p)))
    # хуки Claude Code
    sp = ROOT / ".claude" / "settings.local.json"
    settings, ok = {}, True
    if sp.exists():
        try:
            settings = json.loads(read(sp) or "{}")
            if not isinstance(settings, dict):
                raise ValueError
        except Exception:
            ok = False
            print("  хуки      {} не разобрать как JSON, не трогаю. Почини файл и запусти установку ещё раз.".format(rel(sp)))
    if ok:
        strip_our_hooks(settings)
        cmd = hook_command()
        hooks = settings.setdefault("hooks", {})
        for ev, groups in our_hooks(cmd).items():
            hooks.setdefault(ev, []).extend(groups)
        write(sp, json.dumps(settings, ensure_ascii=False, indent=2) + "\n")
        print("  хуки      {:<28} оглавление при старте, сторож секретов, напоминание записать".format(rel(sp)))
        # встроенная автопамять Claude Code: две памяти сразу путают агента
        builtin = auto_memory_files()
        label = "  автопамять {:<27} ".format("(встроенная, Claude Code)")
        pad = " " * len(label)
        if settings.get("autoMemoryEnabled") is False:
            print(label + "выключена для этого проекта, память одна: {}".format(rel(MEM)))
        elif not builtin:
            set_auto_memory(False)
            print(label + "выключена для этого проекта: с двумя памятями агент ищет заметки не там")
            print(pad + "вернуть: mem.py автопамять вкл")
        else:
            print(label + "в ней уже есть заметки ({}), не трогаю. Две памяти путают агента:".format(len(builtin)))
            print(pad + "скажи «библиотекарь», он перенесёт их в {}, потом: mem.py автопамять выкл".format(rel(MEM)))
    # команды Claude Code
    cdir = ROOT / ".claude" / "commands"
    made = []
    for name, desc in COMMANDS.items():
        src = SYS / "команды" / (name + ".md")
        if not src.exists():
            continue
        body = read(src).strip()
        if MEM.name != "память":
            body = body.replace("память/", MEM.name + "/")
        text = '---\ndescription: "{}"\n---\n{}\n{}\n\nЧто дописал человек после команды: $ARGUMENTS\n'.format(desc, CMD_MARK, body)
        write(cdir / (name + ".md"), text)
        made.append("/" + name)
    if made:
        print("  команды   {:<28} {}".format(rel(cdir), " ".join(made)))
    # git: сырьё и снимки не коммитить
    if (ROOT / ".git").exists():
        gi = ROOT / ".gitignore"
        cur = read(gi) if gi.exists() else ""
        want = ["сырое/", "{}/.система/история/".format(MEM.name), "{}/.система/состояние.json".format(MEM.name)]
        add = [w for w in want if w not in cur.splitlines()]
        if add:
            write(gi, (cur.rstrip() + "\n" if cur.strip() else "") + "\n".join(add) + "\n")
            print("  git       {:<28} сырьё и снимки не попадут в коммиты".format(".gitignore"))
    snap = snapshot()
    if snap:
        print("  снимок    {}".format(rel(snap)))
    print()
    print("Готово. Claude Code перезапусти, чтобы хуки включились.")
    print("Команды в Claude Code: " + " ".join("/" + n for n in COMMANDS) + ".")
    print("В Codex, Gemini CLI, Cursor, Antigravity те же команды словами: " + ", ".join("«{}»".format(n) for n in COMMANDS) + ".")
    return 0


def cmd_uninstall(args):
    print("Снимаю память агента с проекта {} (заметки в {} остаются).".format(ROOT, rel(MEM)))
    for name in RULE_FILES:
        for p in (ROOT / name, ROOT / ".claude" / name):
            if not p.exists():
                continue
            old = read(p)
            if MARK_A not in old:
                continue
            raw = p.read_bytes()
            new = BLOCK_RX.sub("", old).strip()
            if new:
                write(p, new + "\n", like=raw)
                print("  {}: блок убран".format(rel(p)))
            else:
                p.unlink()
                print("  {}: был только наш блок, файл удалён".format(rel(p)))
    sp = ROOT / ".claude" / "settings.local.json"
    if sp.exists():
        try:
            settings = json.loads(read(sp) or "{}")
            changed = strip_our_hooks(settings)
            if load_state().get("автопамять_выключена") and settings.get("autoMemoryEnabled") is False:
                settings.pop("autoMemoryEnabled")
                changed = True
                print("  встроенная автопамять Claude Code снова включена")
            if changed:
                if settings:
                    write(sp, json.dumps(settings, ensure_ascii=False, indent=2) + "\n")
                else:
                    sp.unlink()
                print("  {}: хуки убраны".format(rel(sp)))
        except Exception:
            print("  {}: не разобрать как JSON, хуки убери руками".format(rel(sp)))
    cdir = ROOT / ".claude" / "commands"
    for name in COMMANDS:
        f = cdir / (name + ".md")
        if f.exists() and CMD_MARK in read(f):
            f.unlink()
            print("  команда /{} убрана".format(name))
    print("Готово. Папку {} можно оставить или удалить руками.".format(rel(MEM)))
    return 0


# ================================ вход =======================================

ALIASES = {
    "установить": cmd_install, "install": cmd_install,
    "удалить": cmd_uninstall, "uninstall": cmd_uninstall,
    "цифры": cmd_stats, "stats": cmd_stats,
    "прополка": cmd_lint, "lint": cmd_lint,
    "сторож": cmd_guard, "guard": cmd_guard,
    "сырое": cmd_raw, "raw": cmd_raw,
    "снимок": cmd_snapshot, "snapshot": cmd_snapshot,
    "что-нового": cmd_diff, "что_нового": cmd_diff, "diff": cmd_diff,
    "откат": cmd_restore, "restore": cmd_restore,
    "автопамять": cmd_auto_memory, "automemory": cmd_auto_memory,
    "очередь": cmd_queue, "queue": cmd_queue,
    "hook": cmd_hook, "хук": cmd_hook,
}


def main(argv):
    setup_io()
    if not argv or argv[0] in ("-h", "--help", "помощь", "help"):
        print(__doc__.strip())
        return 0
    if argv[0] in ("версия", "version", "--version"):
        print(VERSION)
        return 0
    fn = ALIASES.get(argv[0].lower())
    if not fn:
        print("Не знаю команды «{}».\n".format(argv[0]))
        print(__doc__.strip())
        return 2
    return fn(argv[1:]) or 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
