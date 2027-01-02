# -*- coding: utf-8 -*-
"""
🎓 المدرّس الذكي — النسخة 3
────────────────────────────
• يدرس كتب المنهج ويجيب منها مع ذكر المصدر.
• يبحث عن الملازم في قناة المالك ويرسل الروابط المناسبة فقط + رأي صريح من السوشيال ميديا (دون تحليل ملف الملزمة).
• نصائح عن مدرّسي اليوتيوب. قراءة الصور (OCR) تذهب مباشرة للنموذج دون عرض النص.
• تطبيق مصغّر: رئيسية، مواد (فصول/ملازم/مدرّسين/يوتيوب)، تحديات، حسابي — مع عرض المعادلات بشكل مرتّب.
• حماية من الضغط: طوابير محدودة، حدّ لكل طالب، قواطع للمزوّدين، خادم ويب بخيوط محدودة.
"""

import gc
import collections
import sys
import concurrent.futures
import os, re, io, json, math, time, base64, random, hashlib, hmac, logging, sqlite3, html, functools, itertools
import threading, subprocess, platform, tempfile, unicodedata, mimetypes, selectors, socket, queue, secrets, struct, zlib, socket
from contextlib import contextmanager
from pathlib import Path
from datetime import datetime, timedelta, date
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import parse_qsl, urlparse, unquote, quote

def _load_env_files():
    """يقرأ .env أو env.txt (الهاتف لا يعرض الملفات التي تبدأ بنقطة، فيمكن رفعه باسم env.txt)."""
    here = os.path.dirname(os.path.abspath(__file__))
    for name in (".env", "env.txt", "env", "config.env"):
        fp = os.path.join(here, name)
        if not os.path.isfile(fp): continue
        try:
            from dotenv import load_dotenv
            load_dotenv(fp, override=False)
        except ImportError:
            for ln in open(fp, encoding="utf-8", errors="ignore"):
                ln = ln.strip()
                if ln and not ln.startswith("#") and "=" in ln:
                    k, v = ln.split("=", 1)
                    k = k.strip()
                    if k and k not in os.environ:
                        os.environ[k] = v.strip().strip("'\"")
        break
_load_env_files()

import requests
try:
    from tools.question_trace import (
        append_trace as _append_question_trace,
        list_traces as _list_question_traces,
        get_trace as _get_question_trace,
        begin_trace as _begin_question_trace,
        record_event as _record_question_trace_event,
        finish_trace as _finish_question_trace,
        set_trace_part as _set_question_trace_part,
    )
except Exception:
    _append_question_trace = _list_question_traces = _get_question_trace = None
    _begin_question_trace = _record_question_trace_event = _finish_question_trace = _set_question_trace_part = None

def _trace_event(key, label, status="ok", detail="", elapsed_ms=None, meta=None):
    """Best-effort diagnostic event; tracing must never affect student answers."""
    writer = globals().get("_record_question_trace_event")
    if not writer:
        return
    try:
        writer(key, label, status, detail, elapsed_ms, meta)
    except Exception:
        log.debug("question trace event failed", exc_info=True)

def _trace_part(part=None, total=None):
    setter = globals().get("_set_question_trace_part")
    if setter:
        try: setter(part, total)
        except Exception: pass

import telebot
from telebot import types, apihelper

try:
    import fitz  # PyMuPDF
except ImportError:
    fitz = None
try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None
try:
    from docx import Document as DocxDocument
except ImportError:
    DocxDocument = None


# ═══════════════════════════════════════════════════════════════════
#                              الإعدادات
# ═══════════════════════════════════════════════════════════════════

def _env(name, default=""):
    return os.environ.get(name, default).strip().strip("'\"").strip()

def _int(name, default, lo=1, hi=10**7):
    try: v = int(_env(name) or default)
    except ValueError: v = default
    return max(lo, min(hi, v))

BOT_TOKEN = _env("BOT_TOKEN")
OWNER_IDS = {int(x.strip()) for x in _env("OWNER_ID").split(",") if x.strip().lstrip("-").isdigit()}

def _keys(prefix, *extra):
    """كل مفاتيح مزوّد: PREFIX ثم PREFIX_1 … PREFIX_20 (بلا تكرار)."""
    out = []
    for k in list(extra) + [_env(f"{prefix}_{i}") for i in range(1, 21)]:
        if k and k not in out: out.append(k)
    return out

GROQ_KEYS = _keys("GROQ_API_KEY", _env("GROQ_API_KEY"))
GROQ_KEY = GROQ_KEYS[0] if GROQ_KEYS else ""
GROQ_BASE = "https://api.groq.com/openai/v1"
GROQ_MODELS = [m.strip() for m in _env(
    "GROQ_MODELS", "openai/gpt-oss-120b,llama-3.3-70b-versatile,openai/gpt-oss-20b").split(",") if m.strip()]
WHISPER_MODELS = ["whisper-large-v3-turbo", "whisper-large-v3"]

GEMINI_KEYS = _keys("GEMINI_API_KEY", _env("GEMINI_API_KEY"))
GEMINI_MODEL = _env("GEMINI_MODEL", "gemini-2.5-flash")
GEMINI_VISION_MODEL = _env("GEMINI_VISION_MODEL", "gemini-3.8-flash")

OPENROUTER_KEYS = _keys("OPENROUTER_API_KEY", _env("OPENROUTER_API_KEY"))
OPENROUTER_BASE = "https://openrouter.ai/api/v1"
OPENROUTER_MODELS = [m.strip() for m in _env("OPENROUTER_MODELS", "openrouter/free,meta-llama/llama-3.3-70b-instruct:free").split(",") if m.strip()]
OPENROUTER_VISION_MODELS = [m.strip() for m in _env("OPENROUTER_VISION_MODELS", "nvidia/nemotron-3.5-super-vl:free,google/gemma-4-31b-it:free,google/gemma-4-26b-a4b-it:free,nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free,openrouter/free").split(",") if m.strip()]

MISTRAL_KEYS = _keys("MISTRAL_API_KEY", _env("MISTRAL_API_KEY"))
MISTRAL_BASE = "https://api.mistral.ai/v1"
MISTRAL_MODELS = [m.strip() for m in _env("MISTRAL_MODELS", "mistral-small-latest,open-mistral-nemo").split(",") if m.strip()]
MISTRAL_VISION_MODEL = _env("MISTRAL_VISION_MODEL", "mistral-small-latest")
QWEN_KEYS = _keys("QWEN_API_KEY", _env("QWEN_API_KEY"))
QWEN_BASE = _env("QWEN_BASE", "https://dashscope-intl.aliyuncs.com/compatible-mode/v1")
QWEN_MODELS = [m.strip() for m in _env("QWEN_MODELS", "qwen-plus,qwen-turbo").split(",") if m.strip()]
CEREBRAS_KEYS = _keys("CEREBRAS_API_KEY", _env("CEREBRAS_API_KEY"))
CEREBRAS_BASE = _env("CEREBRAS_BASE", "https://api.cerebras.ai/v1")
CEREBRAS_MODELS = [m.strip() for m in _env("CEREBRAS_MODELS", "gpt-oss-120b,llama3.1-8b").split(",") if m.strip()]

OCR_KEY = _env("OCR_API_KEY")
OCR_URL = "https://api.ocr.space/parse/image"
MISTRAL_OCR_MODEL = _env("MISTRAL_OCR_MODEL", "mistral-ocr-latest")
# This account returned HTTP 402 for Mistral OCR. Never call the paid OCR endpoint unless explicitly enabled.
MISTRAL_OCR_ENABLED = _env("MISTRAL_OCR_ENABLED", "0").lower() in ("1", "true", "yes", "on")

APP_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(APP_DIR, "static")
DB_PATH = _env("DATABASE_PATH", os.path.join(APP_DIR, "teacher_bot.sqlite3"))

WEB = {"url": _env("WEBAPP_URL").rstrip("/")}
YT_KEY = _env("YOUTUBE_API_KEY")
GH_REPO = (_env("GITHUB_REPO") or "lkg75589-cyber/ustaz-bot").strip().strip("/")  # المستودع الافتراضي؛ يمكن تغييره بمتغير البيئة
GH_BRANCH = _env("GITHUB_BRANCH", "main")
GH_TOKEN = _env("GITHUB_TOKEN")                           # فقط إذا المستودع خاص (Private)
GH_EVERY = max(2, int(_env("AUTO_UPDATE_MIN", "10") or 10))
NGROK_TOKEN = _env("NGROK_AUTHTOKEN")
NGROK_DOMAIN = _env("NGROK_DOMAIN").replace("https://", "").strip("/")
CF_TUNNEL_TOKEN = _env("CLOUDFLARE_TUNNEL_TOKEN")      # نفق ثابت (اختياري) لرابط لا يتغيّر
WEB_PORT = _int("PORT", 8080)

IG_HANDLE = _env("INSTAGRAM_HANDLE").lstrip("@")
IG_URL = _env("INSTAGRAM_URL") or (f"https://instagram.com/{IG_HANDLE}" if IG_HANDLE else "")

CHANNEL_ENV = [x.strip() for x in _env("CHANNEL_ID").split(",") if x.strip()]

MAX_LEN = 3900
TG_API_ID = _int("TG_API_ID", 0, 0, 10**12); TG_API_HASH = _env("TG_API_HASH")     # Telethon (للملفات الأكبر من 20MB)
MAX_BIG_FILE = _int("MAX_BIG_FILE_MB", 400, 20, 1900) * 1024 * 1024
MAX_FILE = 20 * 1024 * 1024          # حد تنزيل بوتات تيليجرام
MAX_STUDENT_FILE = 8 * 1024 * 1024   # ملفات الطلاب (تلخيص) أصغر حتى لا تُثقل الخادم
MAX_AUDIO = 20 * 1024 * 1024
MAX_HISTORY = 8
RATE_LIMIT = 3
DAILY_LIMIT = _int("DAILY_LIMIT", 80)          # الحد الأساسي لكل طالب
DAILY_MAX = _int("DAILY_MAX", 200)             # أقصى حد يصله الطالب بالنقاط
PUBLISH_CHANNEL = _env("PUBLISH_CHANNEL")      # قناة نشر مساهمات الطلاب (اختياري؛ وإلا أول قناة معتمدة)
BOT_USERNAME = ""
LLM_BUDGET = 70                      # أقصى زمن كلي (ثانية) لمحاولة الإجابة عبر كل المزودين
IMAGE_READ_BUDGET = _int("IMAGE_READ_BUDGET", 55, 20, 90)       # Shared hard deadline for all image-reading providers
IMAGE_GEMINI_BUDGET = _int("IMAGE_GEMINI_BUDGET", 20, 5, 40)
IMAGE_MISTRAL_VISION_BUDGET = _int("IMAGE_MISTRAL_VISION_BUDGET", 14, 5, 40)
IMAGE_OPENROUTER_BUDGET = _int("IMAGE_OPENROUTER_BUDGET", 18, 5, 35)
IMAGE_MATH_VERIFY_BUDGET = _int("IMAGE_MATH_VERIFY_BUDGET", 10, 4, 20)  # Cross-check mathematical image transcription
IMAGE_ANSWER_BUDGET = _int("IMAGE_ANSWER_BUDGET", 45, 15, 70)  # Solve the extracted image text
LLM_CONCURRENCY = _int("LLM_CONCURRENCY", 6)
JOB_WORKERS = _int("JOB_WORKERS", 8)
JOB_QUEUE_MAX = _int("JOB_QUEUE_MAX", 60)
HTTP_WORKERS = _int("HTTP_WORKERS", 48)
OCR_MAX_PAGES = _int("OCR_MAX_PAGES", 600)
OCR_WORKERS = _int("OCR_WORKERS", 2, 1, 6)
BOOK_SYNC_BATCH_PAGES = _int("BOOK_SYNC_BATCH_PAGES", 2, 1, 8)
_FITZ_LOCK = threading.Lock()
MAX_UPLOAD = _int("MAX_UPLOAD_MB", 40, 1, 200) * 1024 * 1024     # رفع الكتب من التطبيق
UPLOAD_DEADLINE = 300
INITDATA_MAX_AGE = 24 * 3600
INITDATA_FUTURE_SKEW = 60              # سماحية انحراف ساعة الجهاز (ثانية)
STALE_SECS = 300                     # رسائل أقدم من هذا تُتجاهل (بعد توقف/ضغط)

logging.basicConfig(level=logging.INFO, format="%(asctime)s │ %(levelname)-7s │ %(message)s", datefmt="%H:%M:%S")
log = logging.getLogger("mudarris")
logging.getLogger("urllib3").setLevel(logging.WARNING)

try:
    apihelper.CONNECT_TIMEOUT = 10
    apihelper.READ_TIMEOUT = 40
    apihelper.RETRY_ON_ERROR = False
except Exception:
    pass


# ═══════════════════════════════════════════════════════════════════
#                              المواد
# ═══════════════════════════════════════════════════════════════════

SUBJECTS = {
    "math":      {"name": "الرياضيات", "emoji": "📐"},
    "physics":   {"name": "الفيزياء",  "emoji": "⚛️"},
    "chemistry": {"name": "الكيمياء",  "emoji": "🧪"},
    "biology":   {"name": "الأحياء",   "emoji": "🧬"},
    "english":   {"name": "الإنكليزي", "emoji": "🔤"},
    "arabic":    {"name": "العربي",    "emoji": "📖"},
    "islamic":   {"name": "الإسلامية", "emoji": "🕌"},
    "french":    {"name": "الفرنسي",   "emoji": "🇫🇷"},
    "history":   {"name": "التاريخ",   "emoji": "🏛️"},
    "geography": {"name": "الجغرافية", "emoji": "🌍"},
    "general":   {"name": "عام",       "emoji": "📚"},
}

SUBJECT_PROMPTS = {
    "biology":   "المادة الآن: الأحياء. ركّز على الخلية، الوراثة، الأنسجة، الأجهزة.",
    "physics":   "المادة الآن: الفيزياء. اكتب القوانين مع الوحدات واشرح الرموز.",
    "chemistry": "المادة الآن: الكيمياء. وازن المعادلات واشرح الخطوات.",
    "math":      "المادة الآن: الرياضيات. اعرض الحل خطوة خطوة بدقة.",
    "arabic":    "المادة الآن: اللغة العربية (نحو، صرف، بلاغة، أدب).",
    "english":   "المادة الآن: الإنكليزية. اشرح بالعربي وأعطِ أمثلة إنكليزية.",
    "islamic":   "المادة الآن: التربية الإسلامية. التزم بالدقة ولا تُفتِ بما لا تعلم.",
    "french":    "المادة الآن: اللغة الفرنسية. اشرح القواعد والمفردات بالعربية مع الأمثلة الفرنسية الموجودة في الكتاب فقط.",
    "history":   "المادة الآن: التاريخ. رتّب الأحداث زمنياً.",
    "geography": "المادة الآن: الجغرافية.",
}

def subj_name(key):
    return SUBJECTS.get(key or "", {}).get("name", "عام")


# ═══════════════════════════════════════════════════════════════════
#                       معالجة النص العربي + البحث
# ═══════════════════════════════════════════════════════════════════

_TASHKEEL = re.compile("[\u0617-\u061A\u064B-\u0652\u0640\u0670]")
_AR_DIGITS = {**{0x660 + i: str(i) for i in range(10)}, **{0x6F0 + i: str(i) for i in range(10)}}
_STOP = set("""من في على الى إلى عن هو هي هم ما ماذا هذا هذه ذلك تلك الذي التي الذين كان كانت يكون ان إن أن او أو ثم قد لا لم لن
بين عند كل اي أي مع او اذا إذا كيف لماذا ليش شنو شلون شكو وين اشرح اشرحلي وضح وضّح عرف عرّف اريد أريد ممكن لو بس هل
لي لنا انا اني احنا عليه عليها منه منها له لها به بها فيه فيها حتى او ايضا أيضا كما لكن غير بعد قبل ذلك هنا هناك""".split())

def ar_norm(s):
    s = unicodedata.normalize("NFKC", s or "")
    # Ignore invisible bidi/format marks before matching Arabic subject keywords.
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Cf")
    s = _TASHKEEL.sub("", s).translate(_AR_DIGITS).lower()
    s = re.sub("[\\u0625\\u0623\\u0622\\u0671]", "ا", s)
    return (
        s.replace("ى", "ي").replace("ة", "ه")
        .replace("\u06a9", "ك").replace("\u06cc", "ي")
    )

_STOP_N = {ar_norm(w) for w in _STOP}

def _stem(w):
    if w.startswith("وال") and len(w) > 5: return w[3:]
    if w[:3] in ("بال", "كال", "فال") and len(w) > 5: return w[3:]
    if w.startswith("ال") and len(w) > 4: return w[2:]
    if w.startswith("لل") and len(w) > 4: return w[2:]
    return w

def tokens(text):
    out = []
    for w in re.findall(r"\w+", ar_norm(text)):
        if w in _STOP_N: continue
        w = _stem(w)
        if len(w) >= 2 or w.isdigit(): out.append(w)
    return out

_SUBJ_KW = [
    ("biology", ["احياء", "علم الاحياء", "biology", "كولجي", "جولجي", "كوجي", "جهاز كولجي", "جهاز جولجي", "جهاز كوجي", "عضية", "عضيات", "الميتوكوندريا", "ميتوكندريا", "ريبوسوم", "ريبوسومات", "شبكة اندوبلازمية", "السيتوبلازم", "الغشاء البلازمي", "غشاء بلازمي", "نواة الخلية", "خلية نباتية", "الخلية النباتية", "خلية حيوانية", "الخلية الحيوانية", "الانقسام الخلوي", "انقسام الخلية", "الوراثة", "الجينات", "الحمض النووي"]),
    # صيغ دارجة شائعة في أسئلة الطلبة العراقيين.
    ("physics", ["فيزياء", "فيزيا", "physics", "متسعة", "المتسعة", "متسعات", "مكثف", "المكثف", "مكثفة", "المكثفة", "مكثفات", "مكثفات كهربائية", "سعة كهربائية", "ثابت الزمن", "دارة كهربائية", "دوائر كهربائية"]),
    ("chemistry", ["كيمياء", "كيميا", "chemistry"]),
    ("math", ["رياضيات", "حساب", "تفاضل", "تكامل", "math"]),
    ("arabic", ["عربي", "نحو", "قواعد", "ادب", "بلاغه"]),
    ("english", ["انكليزي", "انجليزي", "english"]),
    ("islamic", ["اسلاميه", "اسلامي", "فقه", "قران", "حديث"]),
    ("french", ["فرنسي", "فرنساوي", "french", "francais"]),
    ("history", ["تاريخ", "history"]),
    ("geography", ["جغرافيه", "جغرافية", "geography"]),
]
_SUBJ_KW = [(k, [ar_norm(x) for x in v]) for k, v in _SUBJ_KW]
_SUBJ_WORDS = {_stem(w) for _, kws in _SUBJ_KW for kw in kws for w in kw.split()}
_SUBJ_WORDS |= {t for v in SUBJECTS.values() for t in tokens(v["name"])}

def guess_subject(text):
    t = ar_norm(text)
    for key, kws in _SUBJ_KW:
        if any(kw in t for kw in kws): return key
    return None

def subject_key(s):
    s = (s or "").strip()
    if s in SUBJECTS: return s
    for k, v in SUBJECTS.items():
        if v["name"] == s: return k
    return guess_subject(s) or "general"

CALL_RE = re.compile("^\\s*[\u0623\u0627]ستاذ(?![\u0621-\u064A])[\\s,،:;\\-–—!.؟?]*")

def strip_call(text):
    """يرجع نص السؤال إذا بدأت الرسالة بـ «استاذ/أستاذ»، وإلا None."""
    t = _TASHKEEL.sub("", text or "")
    m = CALL_RE.match(t)
    return t[m.end():].strip() if m else None

def detect_year(*texts):
    """يستخرج سنة الوزاري (2022-2023 → 2023)."""
    for t in texts:
        ys = [int(y) for y in re.findall(r"(?<!\d)(19[89]\d|20[0-3]\d)(?!\d)", ar_norm(t or ""))]
        if ys: return max(ys)
    return None

def detect_round(*texts):
    m_ = {"اول": "الدور الأول", "1": "الدور الأول", "ثاني": "الدور الثاني", "2": "الدور الثاني", "ثالث": "الدور الثالث", "3": "الدور الثالث"}
    for t in texts:
        m = re.search(r"دور\s*(?:ال)?(اول|ثاني|ثالث|[123])(?!\d)", ar_norm(t or ""))
        if m: return m_[m.group(1)]
    return None


# ═══════════════════════════════════════════════════════════════════
#                  المعادلات: ترتيبها للتطبيق وتبسيطها لتيليجرام
# ═══════════════════════════════════════════════════════════════════

_LATEX_CMD = re.compile(r"\\(frac|dfrac|sqrt|sum|int|lim|times|cdot|le|ge|leq|geq|neq|pm|rightarrow|to|infty|alpha|beta|theta|pi|Delta|text|mathrm|left|right|vec|bar|overline|rightleftharpoons)\b")
_HAS_AR = re.compile("[\u0600-\u06FF]")

def normalize_math(t):
    """يوحّد حدود المعادلات إلى $...$ و $$...$$ ويجمع الأسطر الرياضية العارية المتتالية في معادلة واحدة."""
    t = re.sub(r"\\\[(.+?)\\\]", lambda m: "\n$$" + repair_latex_formula(" ".join(m.group(1).split())) + "$$\n", t, flags=re.S)
    t = re.sub(r"\\\((.+?)\\\)", lambda m: "$" + repair_latex_formula(" ".join(m.group(1).split())) + "$", t, flags=re.S)
    t = re.sub(r"\$\$(.+?)\$\$", lambda m: "\n$$" + repair_latex_formula(" ".join(m.group(1).split())) + "$$\n", t, flags=re.S)
    out, buf = [], []
    def flush():
        if buf: out.append("$$" + repair_latex_formula(" ".join(buf)) + "$$"); buf.clear()
    for ln in t.split("\n"):
        st = ln.strip().strip("`")
        bare = bool(st) and "$" not in ln and not _HAS_AR.search(ln) and (_LATEX_CMD.search(ln) or (buf and re.fullmatch(r"[\w\\{}()^_=+\-*/.,;:|\[\]<>!' ]+", st)))
        if bare: buf.append(st)
        else:
            flush(); out.append(ln)
    flush()
    return "\n".join(out)

def repair_latex_formula(formula):
    """Restores a missing leading slash on common LaTeX commands; never guesses fraction boundaries."""
    commands = (
        "frac", "dfrac", "tfrac", "sqrt", "sin", "cos", "tan", "cot", "sec", "csc",
        "ln", "log", "exp", "lim", "pi", "theta", "alpha", "beta", "gamma", "delta",
        "Delta", "omega", "sigma", "Sigma", "phi", "epsilon", "mathrm", "mathbf",
        "mathit", "text", "operatorname", "boldsymbol", "cdot", "times", "div",
        "pm", "mp", "le", "leq", "ge", "geq", "neq", "approx", "infty", "left",
        "right", "sum", "int", "partial", "rightarrow", "to", "vec", "bar", "overline",
    )
    names = "|".join(sorted(commands, key=len, reverse=True))
    return re.sub(r"(?<!\\)\b(" + names + r")\b", lambda m: "\\" + m.group(1), str(formula or ""))

_SUP = str.maketrans("0123456789+-=()ni", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿⁱ")
_SUB = str.maketrans("0123456789+-=()", "₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎")
_GREEK = {"alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "Delta": "Δ", "theta": "θ", "lambda": "λ", "mu": "μ", "pi": "π",
          "sigma": "σ", "Sigma": "Σ", "omega": "ω", "Omega": "Ω", "phi": "φ", "epsilon": "ε", "rho": "ρ", "tau": "τ", "eta": "η",
          "psi": "ψ", "chi": "χ", "nu": "ν", "kappa": "κ", "zeta": "ζ", "xi": "ξ"}
_SYM = {"times": "×", "cdot": "·", "div": "÷", "pm": "±", "mp": "∓", "le": "≤", "leq": "≤", "ge": "≥", "geq": "≥", "neq": "≠", "ne": "≠",
        "approx": "≈", "infty": "∞", "rightarrow": "→", "to": "→", "Rightarrow": "⇒", "leftarrow": "←", "leftrightarrow": "↔",
        "rightleftharpoons": "⇌", "degree": "°", "circ": "°", "sum": "Σ", "int": "∫", "partial": "∂", "nabla": "∇", "in": "∈",
        "cup": "∪", "cap": "∩", "subset": "⊂", "therefore": "∴", "because": "∵", "ldots": "…", "dots": "…", "propto": "∝",
        "angle": "∠", "perp": "⊥", "parallel": "∥", "prime": "′", "quad": " ", "qquad": "  "}

def _script(m, table, mark):
    body = m.group(1) if m.group(1) is not None else m.group(2)
    conv = body.translate(table)
    return conv if conv.translate({ord(c): None for c in "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿⁱ₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎"}) == "" else f"{mark}({body})"

def latex_to_unicode(s):
    """تحويل LaTeX إلى نص مقروء في تيليجرام القديم مع تطبيع أوامر الرياضيات."""
    s = normalize_math(s)
    s = s.replace("$$", "\n").replace("$", "")
    for _ in range(3):
        s = re.sub(r"\\[dt]?frac\{([^{}]*)\}\{([^{}]*)\}",
                   lambda m: (f"{m.group(1)}/{m.group(2)}" if re.fullmatch(r"\w+", m.group(1)) and re.fullmatch(r"\w+", m.group(2))
                              else f"({m.group(1)})/({m.group(2)})"), s)
    s = re.sub(r"\\sqrt\[(\d)\]\{([^{}]*)\}", lambda m: {"3": "∛", "4": "∜"}.get(m.group(1), m.group(1) + "√") + f"({m.group(2)})", s)
    s = re.sub(r"\\sqrt\{([^{}]*)\}", lambda m: "√" + (m.group(1) if re.fullmatch(r"\w", m.group(1)) else f"({m.group(1)})"), s)
    s = re.sub(r"\\(?:text|mathrm|mathbf|mathit|textbf|operatorname|boldsymbol)\{([^{}]*)\}", r"\1", s)
    s = re.sub(r"\\(?:left|right|big|Big|displaystyle)\b\s*", "", s)
    s = re.sub(r"\^\{([^{}]*)\}|\^(\w)", lambda m: _script(m, _SUP, "^"), s)
    s = re.sub(r"_\{([^{}]*)\}|_(\w)", lambda m: _script(m, _SUB, "_"), s)
    s = re.sub(r"\\([A-Za-z]+)", lambda m: _GREEK.get(m.group(1)) or _SYM.get(m.group(1)) or m.group(1), s)
    s = re.sub(r"\\[,;:! ]", " ", s).replace("\\\\", "\n").replace("{", "").replace("}", "")
    return re.sub(r"[ \t]{2,}", " ", s)


# ═══════════════════════════════════════════════════════════════════
#                           قاعدة البيانات
# ═══════════════════════════════════════════════════════════════════

_DB_LOCK = threading.RLock()
HAS_FTS = True

@contextmanager
def db():
    with _DB_LOCK:
        con = sqlite3.connect(DB_PATH, timeout=30)
        con.row_factory = sqlite3.Row
        try:
            con.execute("PRAGMA busy_timeout=30000")
            yield con
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()

def now_iso():
    return datetime.utcnow().isoformat(timespec="seconds")

# User-facing daily activity is keyed to Iraq time, not the hosting VM's timezone.
BAGHDAD = timedelta(hours=3)

def baghdad_now():
    return datetime.utcnow() + BAGHDAD

def today_key():
    return baghdad_now().strftime("%Y-%m-%d")

def _cols(con, table):
    return {r["name"] for r in con.execute(f"PRAGMA table_info({table})")}

def _add_col(con, table, col, ddl):
    if col not in _cols(con, table):
        con.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")

def mat_norm(*parts):
    return " ".join(tokens(" ".join(p for p in parts if p)))

def db_init():
    d = os.path.dirname(DB_PATH)
    if d: os.makedirs(d, exist_ok=True)
    with db() as con:
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("PRAGMA synchronous=NORMAL")
        con.executescript("""
        CREATE TABLE IF NOT EXISTS users(user_id INTEGER PRIMARY KEY, username TEXT, first_name TEXT, last_name TEXT,
            joined_at TEXT NOT NULL, last_seen TEXT NOT NULL, banned INTEGER NOT NULL DEFAULT 0,
            role TEXT NOT NULL DEFAULT 'student', grade TEXT, preferred_subject TEXT, private_started INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
            chat_id INTEGER NOT NULL DEFAULT 0, role TEXT NOT NULL, content TEXT NOT NULL,
            source TEXT NOT NULL DEFAULT 'telegram', created_at TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS idx_messages_user_chat_id ON messages(user_id,chat_id,id);
        CREATE INDEX IF NOT EXISTS idx_messages_user_source_chat_id ON messages(user_id,source,chat_id,id);
        CREATE TABLE IF NOT EXISTS chat_titles(
            user_id INTEGER NOT NULL, chat_id INTEGER NOT NULL, title TEXT NOT NULL,
            updated_at TEXT NOT NULL, PRIMARY KEY(user_id, chat_id));
        CREATE TABLE IF NOT EXISTS chat_pins(
            user_id INTEGER NOT NULL, chat_id INTEGER NOT NULL, pinned_at TEXT NOT NULL,
            PRIMARY KEY(user_id, chat_id));
        CREATE TABLE IF NOT EXISTS materials(id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, subject TEXT,
            kind TEXT NOT NULL DEFAULT 'link', telegram_url TEXT NOT NULL, description TEXT DEFAULT '',
            added_by INTEGER NOT NULL DEFAULT 0, active INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL,
            channel_id INTEGER, message_id INTEGER, source_id INTEGER);
        CREATE TABLE IF NOT EXISTS sources(id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, subject TEXT,
            kind TEXT NOT NULL DEFAULT 'book', pages INTEGER DEFAULT 0, chars INTEGER DEFAULT 0, chunks INTEGER DEFAULT 0,
            added_by INTEGER DEFAULT 0, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS book_sync_jobs(
            drive_id TEXT PRIMARY KEY, title TEXT NOT NULL, subject TEXT NOT NULL,
            expected_pages INTEGER NOT NULL, source_id INTEGER, next_page INTEGER NOT NULL DEFAULT 1,
            status TEXT NOT NULL DEFAULT 'pending', last_error TEXT DEFAULT '',
            updated_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS channels(chat_id INTEGER PRIMARY KEY, title TEXT, username TEXT, approved INTEGER NOT NULL DEFAULT 0, added_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, event TEXT NOT NULL, details TEXT DEFAULT '', created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS daily_usage(user_id INTEGER NOT NULL, day TEXT NOT NULL, requests INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(user_id,day));
        CREATE TABLE IF NOT EXISTS quiz_results(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, subject TEXT, score INTEGER NOT NULL, total INTEGER NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS quiz_attempts(
            id TEXT PRIMARY KEY, user_id INTEGER NOT NULL, subject TEXT NOT NULL,
            chapter_id INTEGER NOT NULL DEFAULT 0, kind TEXT NOT NULL,
            questions TEXT NOT NULL, selections TEXT NOT NULL DEFAULT '[]',
            created_at TEXT NOT NULL, consumed INTEGER NOT NULL DEFAULT 0);
        CREATE INDEX IF NOT EXISTS idx_quiz_attempts_user_created
            ON quiz_attempts(user_id,created_at);
        CREATE TABLE IF NOT EXISTS chapters(id INTEGER PRIMARY KEY AUTOINCREMENT, subject TEXT NOT NULL, title TEXT NOT NULL, ord INTEGER NOT NULL DEFAULT 0, UNIQUE(subject,title));
        CREATE TABLE IF NOT EXISTS teachers(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, subject TEXT, youtube_url TEXT DEFAULT '',
            notes TEXT DEFAULT '', active INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS mistakes(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, subject TEXT, chapter_id INTEGER, q TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS activity(user_id INTEGER NOT NULL, day TEXT NOT NULL, points INTEGER NOT NULL DEFAULT 0, focus_min INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(user_id,day));
        CREATE TABLE IF NOT EXISTS login_tokens(token TEXT PRIMARY KEY, code TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending', user_id INTEGER, ua TEXT, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL, created_at TEXT NOT NULL, last_seen TEXT NOT NULL, ua TEXT);
        CREATE TABLE IF NOT EXISTS focus_sessions(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, subject TEXT, minutes INTEGER NOT NULL, note TEXT DEFAULT '', created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS admins(user_id INTEGER PRIMARY KEY, added_by INTEGER, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS opinions(key TEXT PRIMARY KEY, text TEXT NOT NULL, created_at TEXT NOT NULL, ttl_h INTEGER NOT NULL DEFAULT 168);
        CREATE TABLE IF NOT EXISTS daily_challenge(day TEXT PRIMARY KEY, subject TEXT, data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS challenge_done(user_id INTEGER NOT NULL, day TEXT NOT NULL, score INTEGER NOT NULL, total INTEGER NOT NULL, PRIMARY KEY(user_id,day));
        """)
        global HAS_FTS
        try:
            con.execute("CREATE VIRTUAL TABLE IF NOT EXISTS chunks USING fts5(norm, raw UNINDEXED, source_id UNINDEXED, subject UNINDEXED, page UNINDEXED)")
            HAS_FTS = True
        except sqlite3.OperationalError:
            log.warning("FTS5 غير متاح في SQLite هنا — سأستخدم بحثاً بديلاً أبطأ قليلاً")
            con.execute("CREATE TABLE IF NOT EXISTS chunks(norm TEXT, raw TEXT, source_id INTEGER, subject TEXT, page INTEGER)")
            con.execute("CREATE INDEX IF NOT EXISTS idx_chunks_src ON chunks(source_id)")
            HAS_FTS = False
        # ترقية قواعد البيانات القديمة
        _add_col(con, "messages", "chat_id", "INTEGER NOT NULL DEFAULT 0")
        for col, ddl in (("channel_id", "INTEGER"), ("message_id", "INTEGER"), ("source_id", "INTEGER"), ("norm", "TEXT DEFAULT ''")):
            _add_col(con, "materials", col, ddl)
        for col, ddl in (("private_started", "INTEGER NOT NULL DEFAULT 0"), ("hide_lb", "INTEGER NOT NULL DEFAULT 0"), ("last_ctx", "TEXT")):
            _add_col(con, "users", col, ddl)
        _add_col(con, "sources", "year", "INTEGER")
        _add_col(con, "users", "focus_goal", "INTEGER DEFAULT 60")
        for col in ("mkind", "teacher", "part", "batch", "mtype", "file_ids", "msg_ids", "src"):
            _add_col(con, "materials", col, "TEXT DEFAULT ''")
        _add_col(con, "materials", "status", "TEXT DEFAULT 'approved'")
        _add_col(con, "sources", "round", "TEXT")
        _add_col(con, "quiz_results", "chapter_id", "INTEGER")
        _add_col(con, "quiz_results", "kind", "TEXT")
        _add_col(con, "users", "blocked", "INTEGER NOT NULL DEFAULT 0")
        _add_col(con, "quiz_attempts", "selections", "TEXT NOT NULL DEFAULT '[]'")
        con.execute("CREATE INDEX IF NOT EXISTS idx_messages_chat ON messages(user_id,chat_id,id DESC)")
        con.execute("CREATE INDEX IF NOT EXISTS idx_materials_msg ON materials(channel_id,message_id)")
        con.execute("CREATE INDEX IF NOT EXISTS idx_quiz_user ON quiz_results(user_id,subject,id DESC)")
        for r in con.execute("SELECT id,title,description FROM materials WHERE norm IS NULL OR norm=''").fetchall():
            con.execute("UPDATE materials SET norm=? WHERE id=?", (mat_norm(r["title"], r["description"]), r["id"]))
    qb_init(); _x_init()
    try: prices_apply()
    except Exception: pass

def db_event(uid, event, details=""):
    try:
        with db() as con:
            con.execute("INSERT INTO events(user_id,event,details,created_at) VALUES(?,?,?,?)", (uid, event, str(details)[:500], now_iso()))
    except Exception as e:
        log.warning("db_event failed: %s", e)

_SRC_AR = {"telegram_start": "ضغط /start", "miniapp": "فتح التطبيق", "telegram_group": "من مجموعة", "telegram_message": "رسالة", "telegram_media": "ملف/صورة"}
def _notify_new_user(uid, name, username, source, total):
    def job():
        try: db_event(uid, "new_user", source)
        except Exception: pass
        txt = (f"👤 <b>دخل طالب جديد</b> — رقم <b>#{total}</b>\nالاسم: {esc(name or '—')}\nالمعرّف: <code>{uid}</code>\nاليوزر: @{esc(username or 'بدون')}\n"
               f"الطريقة: {_SRC_AR.get(source, source)}")
        for oid in OWNER_IDS:
            if oid != uid:
                try: bot.send_message(oid, txt, parse_mode="HTML")
                except Exception as e: log.warning("notify owner: %s", e)
    threading.Thread(target=job, daemon=True).start()

_UPS = {}
def db_upsert_user(user, source="telegram"):
    """user: كائن تيليجرام أو dict. الكتابة مخفّفة (مرة كل دقيقتين لكل مستخدم) لتقليل الحمل."""
    if not user: return
    g = (lambda k, d=None: user.get(k, d)) if isinstance(user, dict) else (lambda k, d=None: getattr(user, k, d))
    uid = int(g("id")); t = time.time()
    if source != "telegram_start" and t - _UPS.get(uid, 0) < 120: return
    _UPS[uid] = t
    now = now_iso(); started = 1 if source == "telegram_start" else 0
    with db() as con:
        existed = con.execute("SELECT 1 FROM users WHERE user_id=?", (uid,)).fetchone() is not None
        con.execute(
            "INSERT INTO users(user_id,username,first_name,last_name,joined_at,last_seen,private_started) VALUES(?,?,?,?,?,?,?) "
            "ON CONFLICT(user_id) DO UPDATE SET username=excluded.username, first_name=excluded.first_name, "
            "last_name=excluded.last_name, last_seen=excluded.last_seen, private_started=MAX(users.private_started,excluded.private_started)",
            (uid, g("username"), g("first_name", "") or "", g("last_name", "") or "", now, now, started))
        total = con.execute("SELECT COUNT(*) n FROM users").fetchone()["n"] if not existed else 0
        if existed and source == "telegram_start": con.execute("UPDATE users SET blocked=0 WHERE user_id=?", (uid,))
    if not existed: _notify_new_user(uid, g("first_name", "") or "", g("username"), source, total)

def db_get_user(uid):
    with db() as con:
        r = con.execute("SELECT * FROM users WHERE user_id=?", (int(uid),)).fetchone()
    return dict(r) if r else {}

_BAN = {}
def db_is_banned(uid):
    c = _BAN.get(uid)
    if c and time.time() - c[1] < 30: return c[0]
    with db() as con:
        r = con.execute("SELECT banned FROM users WHERE user_id=?", (int(uid),)).fetchone()
    v = bool(r and r["banned"]); _BAN[uid] = (v, time.time())
    return v

def db_save_message(uid, role, content, source="telegram", chat_id=0):
    if not content: return None
    with db() as con:
        con.execute("INSERT OR IGNORE INTO users(user_id,joined_at,last_seen) VALUES(?,?,?)", (int(uid), now_iso(), now_iso()))
        cur = con.execute("INSERT INTO messages(user_id,chat_id,role,content,source,created_at) VALUES(?,?,?,?,?,?)",
                          (int(uid), int(chat_id), role, str(content)[:12000], source, now_iso()))
        message_id = int(cur.lastrowid)
        if random.random() < 0.1:
            con.execute("DELETE FROM messages WHERE user_id=? AND id NOT IN (SELECT id FROM messages WHERE user_id=? ORDER BY id DESC LIMIT 400)", (int(uid), int(uid)))
    return message_id

def db_history(uid, chat_id=0, limit=12, source=None):
    with db() as con:
        if source:
            rows = con.execute(
                "SELECT role,content,source,created_at FROM messages "
                "WHERE user_id=? AND chat_id=? AND source=? ORDER BY id DESC LIMIT ?",
                (int(uid), int(chat_id), str(source), int(limit)),
            ).fetchall()
        else:
            rows = con.execute(
                "SELECT role,content,source,created_at FROM messages "
                "WHERE user_id=? AND chat_id=? ORDER BY id DESC LIMIT ?",
                (int(uid), int(chat_id), int(limit)),
            ).fetchall()
    return list(reversed([dict(r) for r in rows]))


def db_history_before(uid, chat_id, before_id, limit=12, source=None):
    """سياق المحادثة والمصدر نفسيهما، مقتصراً على الرسائل السابقة لرسالة محددة."""
    with db() as con:
        if source:
            rows = con.execute(
                "SELECT role,content,source,created_at FROM messages "
                "WHERE user_id=? AND chat_id=? AND source=? AND id<? ORDER BY id DESC LIMIT ?",
                (int(uid), int(chat_id), str(source), int(before_id), int(limit)),
            ).fetchall()
        else:
            rows = con.execute(
                "SELECT role,content,source,created_at FROM messages "
                "WHERE user_id=? AND chat_id=? AND id<? ORDER BY id DESC LIMIT ?",
                (int(uid), int(chat_id), int(before_id), int(limit)),
            ).fetchall()
    return list(reversed([dict(r) for r in rows]))

def db_clear_history(uid, chat_id=None):
    with db() as con:
        if chat_id is None: con.execute("DELETE FROM messages WHERE user_id=?", (int(uid),))
        else: con.execute("DELETE FROM messages WHERE user_id=? AND chat_id=?", (int(uid), int(chat_id)))

def db_usage_today(uid):
    with db() as con:
        r = con.execute("SELECT requests FROM daily_usage WHERE user_id=? AND day=?", (int(uid), today_key())).fetchone()
    return int(r["requests"]) if r else 0

def db_student_summary(uid):
    """ملخّص أداء الطالب الأخير (يُدمج في تعليمات المدرّس لهذا الطالب فقط)."""
    with db() as con:
        rows = con.execute("SELECT subject,score,total FROM quiz_results WHERE user_id=? AND COALESCE(kind,'')!='challenge' ORDER BY id DESC LIMIT 12", (int(uid),)).fetchall()
    agg = defaultdict(lambda: [0, 0])
    for r in rows:
        agg[r["subject"] or "general"][0] += r["score"]; agg[r["subject"] or "general"][1] += r["total"]
    return "، ".join(f"{subj_name(k)} {round(100 * a / b)}٪" for k, (a, b) in agg.items() if b)

# ── النشاط والسلسلة والتحديات ──
def touch_activity(uid, pts=1, focus=0):
    try:
        with db() as con:
            con.execute("INSERT INTO activity(user_id,day,points,focus_min) VALUES(?,?,?,?) ON CONFLICT(user_id,day) "
                        "DO UPDATE SET points=points+excluded.points, focus_min=focus_min+excluded.focus_min",
                        (int(uid), today_key(), int(pts), int(focus)))
    except Exception as e:
        log.warning("activity: %s", e)

def streak_of(uid):
    with db() as con:
        days = {r["day"] for r in con.execute("SELECT day FROM activity WHERE user_id=? AND (points>0 OR focus_min>0) ORDER BY day DESC LIMIT 400", (int(uid),))}
    d = baghdad_now().date()
    if d.isoformat() not in days: d -= timedelta(days=1)
    n = 0
    while d.isoformat() in days: n += 1; d -= timedelta(days=1)
    return n

def activity_totals(uid):
    wk = (baghdad_now() - timedelta(days=6)).strftime("%Y-%m-%d")
    with db() as con:
        w = con.execute("SELECT COALESCE(SUM(points),0) p, COALESCE(SUM(focus_min),0) f FROM activity WHERE user_id=? AND day>=?", (int(uid), wk)).fetchone()
        t = con.execute("SELECT COALESCE(SUM(points),0) p, COALESCE(SUM(focus_min),0) f FROM activity WHERE user_id=?", (int(uid),)).fetchone()
        td = con.execute("SELECT COALESCE(focus_min,0) f FROM activity WHERE user_id=? AND day=?", (int(uid), today_key())).fetchone()
    return {"week_points": w["p"], "total_points": t["p"], "focus_total": t["f"], "focus_today": td["f"] if td else 0}

RANKS = [(0, "مبتدئ"), (60, "مجتهد"), (200, "متميّز"), (500, "نابغة"), (1000, "عالِم"), (2000, "أسطورة")]

def rank_of(points):
    cur, nxt = RANKS[0], None
    for i, r in enumerate(RANKS):
        if points >= r[0]:
            cur = r; nxt = RANKS[i + 1] if i + 1 < len(RANKS) else None
    return {"title": cur[1], "from": cur[0], "next": nxt[1] if nxt else None, "next_at": nxt[0] if nxt else None}

def contrib_title(n):
    return "ناشر أسطوري" if n >= 40 else "ناشر مميّز" if n >= 15 else "مساهم نشط" if n >= 5 else "مساهم" if n >= 1 else ""

def contrib_counts(uid):
    with db() as con:
        rows = con.execute("SELECT COALESCE(NULLIF(mkind,''),'mulzama') k, COUNT(*) n FROM materials WHERE added_by=? AND src='student' AND active=1 GROUP BY k", (int(uid),)).fetchall()
    return {r["k"]: r["n"] for r in rows}

def player_ref(uid):
    """مرجع عام للّاعب (لا يكشف رقم تيليجرام)."""
    return hmac.new((BOT_TOKEN or "x").encode(), f"lb:{uid}".encode(), hashlib.sha256).hexdigest()[:12]

def leaderboard(me, limit=10):
    wk = (baghdad_now() - timedelta(days=6)).strftime("%Y-%m-%d")
    with db() as con:
        rows = con.execute("SELECT a.user_id uid, SUM(a.points) p, u.first_name n FROM activity a JOIN users u ON u.user_id=a.user_id "
                           "WHERE a.day>=? AND u.hide_lb=0 AND u.banned=0 GROUP BY a.user_id HAVING p>0 ORDER BY p DESC LIMIT ?", (wk, limit)).fetchall()
        uids = [r["uid"] for r in rows]
        life = {}
        if uids:
            life = {r["user_id"]: r["p"] for r in con.execute(f"SELECT user_id, SUM(points) p FROM activity WHERE user_id IN ({','.join('?' * len(uids))}) GROUP BY user_id", uids)}
    return [{"name": (r["n"] or "طالب")[:18], "points": r["p"], "me": r["uid"] == me, "ref": player_ref(r["uid"]), "title": rank_of(life.get(r["uid"], 0))["title"]} for r in rows]

_REFMAP = {"t": 0, "m": {}}
def _ref_map():
    if time.time() - _REFMAP["t"] > 600 or not _REFMAP["m"]:
        with db() as con: rows = con.execute("SELECT user_id FROM users WHERE hide_lb=0 AND banned=0 ORDER BY last_seen DESC LIMIT 4000").fetchall()
        _REFMAP["m"] = {player_ref(r["user_id"]): r["user_id"] for r in rows}; _REFMAP["t"] = time.time()
    return _REFMAP["m"]

def player_by_ref(ref):
    uid = _ref_map().get(ref)
    if uid is None: return None, 0
    wk = (baghdad_now() - timedelta(days=6)).strftime("%Y-%m-%d")
    with db() as con:
        rows = con.execute("SELECT a.user_id uid FROM activity a JOIN users u ON u.user_id=a.user_id WHERE a.day>=? AND u.hide_lb=0 AND u.banned=0 "
                           "GROUP BY a.user_id HAVING SUM(a.points)>0 ORDER BY SUM(a.points) DESC LIMIT 100", (wk,)).fetchall()
    for pos, r in enumerate(rows, 1):
        if r["uid"] == uid: return uid, pos
    return uid, 0

AV_DIR = os.path.join(os.path.dirname(DB_PATH) or ".", "avatars"); _AV_MISS = {}
def avatar_bytes(ref):
    """صورة بروفايل تيليجرام للاعب (تُخزَّن 6 ساعات). None إذا ما عنده صورة أو مخفيها."""
    uid = _ref_map().get(re.sub(r"[^0-9a-f]", "", ref)[:12])
    if uid is None: return None
    os.makedirs(AV_DIR, exist_ok=True); fp = os.path.join(AV_DIR, ref + ".jpg")
    if os.path.isfile(fp) and time.time() - os.path.getmtime(fp) < 21600:
        with open(fp, "rb") as f: return f.read()
    if _AV_MISS.get(ref, 0) > time.time() - 3600: return None
    try:
        ph = bot.get_user_profile_photos(uid, limit=1)
        if not ph.total_count: raise LookupError("no photo")
        sizes = ph.photos[0]; sz = min(sizes, key=lambda x: abs(x.width - 160)); info = bot.get_file(sz.file_id); data = bot.download_file(info.file_path)
        with open(fp, "wb") as f: f.write(data)
        return data
    except Exception:
        _AV_MISS[ref] = time.time(); return None

def player_profile(uid):
    u = db_get_user(uid); a = activity_totals(uid); cc = contrib_counts(uid); rk = rank_of(a["total_points"])
    n = sum(cc.values())
    return {"name": (u.get("first_name") or "طالب")[:18], "title": rk["title"], "next": rk["next"], "next_at": rk["next_at"], "from": rk["from"],
            "total_points": a["total_points"], "week_points": a["week_points"], "mulzama": cc.get("mulzama", 0), "summary": cc.get("summary", 0),
            "contrib_title": contrib_title(n), "focus_total": a["focus_total"], "focus_today": a["focus_today"], "streak": streak_of(uid)}

def focus_log(uid, minutes, subject="", note=""):
    with db() as con:
        con.execute("INSERT INTO focus_sessions(user_id,subject,minutes,note,created_at) VALUES(?,?,?,?,?)", (int(uid), subject or "", int(minutes), (note or "")[:80], now_iso()))
        con.execute("DELETE FROM focus_sessions WHERE user_id=? AND id NOT IN (SELECT id FROM focus_sessions WHERE user_id=? ORDER BY id DESC LIMIT 200)", (int(uid), int(uid)))

def focus_stats(uid):
    days = [(baghdad_now() - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(6, -1, -1)]
    with db() as con:
        rows = {r["day"]: r["focus_min"] for r in con.execute("SELECT day, focus_min FROM activity WHERE user_id=? AND day>=?", (int(uid), days[0]))}
        best = con.execute("SELECT COALESCE(MAX(focus_min),0) m FROM activity WHERE user_id=?", (int(uid),)).fetchone()["m"]
        n = con.execute("SELECT COUNT(*) n FROM focus_sessions WHERE user_id=?", (int(uid),)).fetchone()["n"]
        rec = [dict(r) for r in con.execute("SELECT subject, minutes, created_at FROM focus_sessions WHERE user_id=? ORDER BY id DESC LIMIT 8", (int(uid),))]
        g = con.execute("SELECT focus_goal g FROM users WHERE user_id=?", (int(uid),)).fetchone()
    a = activity_totals(uid); week = [{"day": d, "min": rows.get(d, 0)} for d in days]
    return {"today": week[-1]["min"], "goal": (g["g"] if g and g["g"] else 60), "week": week, "week_total": sum(w["min"] for w in week), "total": a["focus_total"],
            "sessions": n, "best": best, "streak": streak_of(uid),
            "recent": [{"subject": subj_name(r["subject"]) if r["subject"] in SUBJECTS else "", "minutes": r["minutes"], "at": r["created_at"]} for r in rec]}

def set_ctx(uid, subject, chapter_id=0, title=""):
    if subject not in SUBJECTS or subject == "general": return
    try:
        with db() as con:
            con.execute("UPDATE users SET last_ctx=? WHERE user_id=?", (json.dumps({"subject": subject, "chapter_id": chapter_id or 0, "title": title[:80]}, ensure_ascii=False), int(uid)))
    except Exception: pass

def get_ctx(uid):
    try: return json.loads(db_get_user(uid).get("last_ctx") or "null")
    except Exception: return None

# ── المشرفون (يُديرهم المالك من التطبيق أو الأوامر) ──
_ADM = {"set": set(), "t": 0.0}

def admins_cached():
    if time.time() - _ADM["t"] > 60:
        try:
            with db() as con: _ADM["set"] = {r["user_id"] for r in con.execute("SELECT user_id FROM admins")}
            _ADM["t"] = time.time()
        except Exception as e:
            log.warning("admins: %s", e)
    return _ADM["set"]

def is_admin(uid):
    return uid in OWNER_IDS or uid in admins_cached()

def admin_add(uid, by=0):
    with db() as con:
        con.execute("INSERT OR IGNORE INTO admins(user_id,added_by,created_at) VALUES(?,?,?)", (int(uid), int(by), now_iso()))
    _ADM["t"] = 0.0

def admin_del(uid):
    with db() as con: n = con.execute("DELETE FROM admins WHERE user_id=?", (int(uid),)).rowcount
    _ADM["t"] = 0.0
    return n

def admin_list():
    with db() as con:
        rows = con.execute("SELECT a.user_id id, u.first_name n, u.username un FROM admins a LEFT JOIN users u ON u.user_id=a.user_id ORDER BY a.created_at").fetchall()
    return [{"id": r["id"], "name": r["n"] or r["un"] or "", "owner": False} for r in rows]

# ── الفصول والمدرّسون والأخطاء ──
def chapters_of(subject):
    with db() as con:
        return [dict(r) for r in con.execute("SELECT id,title,ord FROM chapters WHERE subject=? ORDER BY ord,id", (subject,))]

def chapter_get(cid):
    with db() as con:
        r = con.execute("SELECT id,subject,title FROM chapters WHERE id=?", (int(cid),)).fetchone()
    return dict(r) if r else None

def chapter_stats(uid, subject):
    """chapter_id → (score,total) من آخر 8 اختبارات لكل فصل (0 = كل المادة)."""
    with db() as con:
        rows = con.execute("SELECT COALESCE(chapter_id,0) c, score, total FROM quiz_results WHERE user_id=? AND subject=? AND COALESCE(kind,'')!='challenge' ORDER BY id DESC LIMIT 300", (int(uid), subject)).fetchall()
    agg, cnt = defaultdict(lambda: [0, 0]), defaultdict(int)
    for r in rows:
        if cnt[r["c"]] >= 8: continue
        cnt[r["c"]] += 1; agg[r["c"]][0] += r["score"]; agg[r["c"]][1] += r["total"]
    return {c: (a, b, cnt[c]) for c, (a, b) in agg.items() if b}

def teachers_of(subject=None):
    with db() as con:
        if subject: rows = con.execute("SELECT * FROM teachers WHERE active=1 AND subject=? ORDER BY id DESC LIMIT 40", (subject,)).fetchall()
        else: rows = con.execute("SELECT * FROM teachers WHERE active=1 ORDER BY id DESC LIMIT 100").fetchall()
    return [dict(r) for r in rows]

def material_add(title, subject, url, caption="", kind="link", by=0, channel_id=None, message_id=None,
                 mkind=None, teacher="", part="", batch="", mtype="", file_ids="", msg_ids="", src="", status="approved", active=1):
    mk = mkind or ("summary" if re.search("ملخص|مختصر", ar_norm(f"{title} {caption or ''}")) else "mulzama")
    norm = mat_norm(title, caption, teacher, part, batch, mtype, "ملخص" if mk == "summary" else "ملزمة")
    with db() as con:
        return con.execute("INSERT INTO materials(title,subject,kind,telegram_url,description,added_by,created_at,channel_id,message_id,norm,mkind,teacher,part,batch,mtype,file_ids,msg_ids,src,status,active) "
                           "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                           (title, subject, kind, url or "", (caption or "")[:400], by, now_iso(), channel_id, message_id, norm, mk, teacher or "", part or "", batch or "", mtype or "", file_ids or "", msg_ids or "", src or "", status, active)).lastrowid

def save_mistakes(uid, subject, chapter_id, items):
    clean = []
    for q in items[:12]:
        try:
            opts = [str(o)[:200] for o in q["options"]][:5]; ans = int(q["answer"])
            if 2 <= len(opts) and 0 <= ans < len(opts):
                clean.append(json.dumps({"q": str(q["q"])[:700], "options": opts, "answer": ans, "explain": str(q.get("explain", ""))[:500]}, ensure_ascii=False))
        except Exception: continue
    if not clean: return
    with db() as con:
        for c in clean:
            con.execute("INSERT INTO mistakes(user_id,subject,chapter_id,q,created_at) VALUES(?,?,?,?,?)", (int(uid), subject, int(chapter_id or 0), c, now_iso()))
        con.execute("DELETE FROM mistakes WHERE user_id=? AND id NOT IN (SELECT id FROM mistakes WHERE user_id=? ORDER BY id DESC LIMIT 80)", (int(uid), int(uid)))

def mistakes_quiz(uid, subject="", count=5):
    with db() as con:
        if subject: rows = con.execute("SELECT id,q FROM mistakes WHERE user_id=? AND subject=? ORDER BY random() LIMIT ?", (int(uid), subject, count)).fetchall()
        else: rows = con.execute("SELECT id,q FROM mistakes WHERE user_id=? ORDER BY random() LIMIT ?", (int(uid), count)).fetchall()
    out = []
    for r in rows:
        try: q = json.loads(r["q"]); q["mid"] = r["id"]; q["src"] = "من أخطائك السابقة"; out.append(q)
        except Exception: continue
    return out

def delete_mistakes(uid, ids):
    ids = [int(i) for i in ids if str(i).isdigit()][:20]
    if not ids: return
    with db() as con:
        con.execute(f"DELETE FROM mistakes WHERE user_id=? AND id IN ({','.join('?' * len(ids))})", [int(uid)] + ids)


# ═══════════════════════════════════════════════════════════════════
#             المصادر (كتب / أجوبة معتمدة) والبحث فيها
# ═══════════════════════════════════════════════════════════════════

KIND_LABEL = {"book": "كتاب", "qa": "إجابة معتمدة", "mulzama": "ملزمة"}

# ═══════════════════════════════════════════════════════════════════
#   العقل v1 — المعرفة: إصلاح النص العربي · أنواع المقاطع · فهم نوع السؤال
# ═══════════════════════════════════════════════════════════════════
import collections
_AR_WORD = re.compile(r"[\u0621-\u064A][\u0621-\u065F\u0640\u0670]*")
_UNIT = re.compile(r"[\u0621-\u064A][\u064B-\u065F\u0640\u0670]*")
_AR_MARKS = re.compile(r"[\u064B-\u065F\u0640\u0670]")
_AL_MAP = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي"})
_CM = {"ok": False}
FIX_WAIT = {}

def _ar_key(w):
    return _AR_MARKS.sub("", unicodedata.normalize("NFKC", w)).translate(_AL_MAP)

def ar_vocab_from_pdf(path, max_pages=800, budget=150):
    """قاموس كلمات الكتاب الصحيحة: pypdf يقرأ الحروف صح حتى لو خربط ترتيب الأسطر المختلطة (وPyMuPDF يقلب أزواج الحروف بخطوط معيّنة)."""
    try: import pypdf
    except Exception: return None
    t0 = time.time(); V = collections.Counter()
    try:
        r = pypdf.PdfReader(path)
        for i, p in enumerate(r.pages):
            if i >= max_pages or time.time() - t0 > budget: break
            try: txt = p.extract_text() or ""
            except Exception: continue
            for w in _AR_WORD.findall(unicodedata.normalize("NFKC", txt)):
                k = _ar_key(w)
                if len(k) >= 3: V[k] += 1
            if i % 20 == 19:
                gc.collect(); gov_checkpoint("ar_vocab")
        del r
    except Exception as e:
        log.warning("ar_vocab: %s", str(e)[:100]); return None
    gc.collect()
    return V

def _ar_perms(us, ks):
    for L in (2, 3):                                   # لِگاتشر مقلوب: زوج أو ثلاثي حروف
        for i in range(len(us) - L + 1):
            yield us[:i] + us[i:i + L][::-1] + us[i + L:], ks[:i] + ks[i:i + L][::-1] + ks[i + L:]

def _ar_fix_word(w, V, cache):
    r = cache.get(w)
    if r is not None: return r
    units = _UNIT.findall(w); n = len(units); out = w
    if 4 <= n <= 14:                                  # الكلمات بثلاثة حروف ملتبسة، لا نلمسها
        ks = [_ar_key(u) for u in units]
        if V.get("".join(ks), 0) == 0:                 # الكلمة غير موجودة بنص الكتاب الصحيح ← مشبوهة
            best = (0, None)
            for us, kk in _ar_perms(units, ks):
                c = V.get("".join(kk), 0)
                if c > best[0]: best = (c, us)
            if best[1] is None and n <= 12:            # قلبان بنفس الكلمة
                for us1, k1 in _ar_perms(units, ks):
                    for us2, k2 in _ar_perms(us1, k1):
                        c = V.get("".join(k2), 0)
                        if c > best[0]: best = (c, us2)
            if best[1] is not None: out = "".join(best[1])
    cache[w] = out
    return out

def ar_repair_text(text, V, cache):
    st = [0, 0]
    def sub(m):
        w = m.group(0); st[1] += 1; w2 = _ar_fix_word(w, V, cache)
        if w2 != w: st[0] += 1
        return w2
    return _AR_WORD.sub(sub, unicodedata.normalize("NFKC", text or "")), st[0], st[1]

def ar_repair_pages(pages, path):
    """يصلح صفحات PDF نصي بقاموس الكتاب نفسه. كتاب سليم تقريباً ← لا يغيّر شيئاً."""
    V = ar_vocab_from_pdf(path)
    if not V or len(V) < 300: return pages, ""
    cache = {}; fixed = tot = 0; out = []
    for p, t in pages:
        t2, f, n = ar_repair_text(t, V, cache); fixed += f; tot += n; out.append((p, t2))
    if tot == 0 or fixed < max(20, tot * 0.005): return pages, ""
    return out, "🔧 أصلحت %d كلمة عربية مقلوبة الحروف من %d (%.0f%%) بقاموس الكتاب نفسه" % (fixed, tot, 100.0 * fixed / tot)

_MOJI = re.compile(r"[áàâäãåéêëíîïóôöõúûüÿŸƒ]")
_PAGE_PLACEHOLDER = re.compile(
    r"(?:لا يوجد نص (?:معادلات|رياضي|قابل للاستخراج)|"
    r"لم يتم استخراج نص|تعذر استخراج النص|no extractable text)",
    re.I,
)

def page_quality_flags(text):
    """علامات جودة عامة لطبقة نص PDF؛ لا تعتبر وجود رقم صفحة دليلاً على اكتمال المحتوى."""
    value = unicodedata.normalize("NFKC", text or "")
    flags = []
    if not value.strip():
        flags.append("no_extractable_text")
    if _PAGE_PLACEHOLDER.search(value):
        flags.append("extractor_placeholder")
    private_use = sum(1 for ch in value if unicodedata.category(ch) == "Co")
    if private_use >= 3 or private_use / max(1, len(value)) >= 0.01:
        flags.append("private_use_font_glyphs")
    if chr(0xFFFD) in value:
        flags.append("replacement_characters")
    controls = sum(
        1 for ch in value
        if (ord(ch) < 32 and ch not in "\n\r\t") or 0x7f <= ord(ch) <= 0x9f
    )
    if controls >= 3:
        flags.append("control_characters")
    lines = [re.sub(r"\s+", " ", line).strip() for line in value.splitlines()]
    lines = [line for line in lines if len(line) >= 18]
    if lines:
        counts = collections.Counter(lines)
        repeated = max(counts.values(), default=0)
        if repeated >= 4 and repeated / max(1, len(lines)) >= 0.35:
            flags.append("repeated_line_noise")
    return tuple(flags)


def page_corrupt(t):
    """يكشف طبقات نص PDF غير صالحة حتى لو كان طول النص كبيراً."""
    flags = set(page_quality_flags(t))
    return bool(
        flags.intersection({
            "extractor_placeholder", "private_use_font_glyphs",
            "replacement_characters", "control_characters", "repeated_line_noise",
        })
        or len(_MOJI.findall(t or "")) >= 4
    )

_TITLE_JUNK = re.compile(r"[━─—–•·\u200e\u200f\u202a-\u202e\u2066-\u2069]+|\bPDF\b|\.pdf\b", re.I)
def clean_title(t):
    t = re.sub(r"\s+", " ", _TITLE_JUNK.sub(" ", t or "")).strip(" -_.،:")
    return t or "كتاب"

# ── أنواع المقاطع والفصول ──
_BIDI = re.compile(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069]")
_OPT_LINE = re.compile(r"^\s*[\(\[]?\s*([أابجدهـ]|[abcd])\s*[\)\]\-–.ـ:]\s*\S", re.I)
_EX_CUE = re.compile(r"اختر(ي)?\s*(الجواب|الاجابه|الإجابة|الاجابة|الإجابه|العبارة)|اكمل\s+الفراغ|أكمل\s+الفراغ|املأ\s+الفراغ|صح\s+أم\s+خطأ|ضع\s+(علامة|دائرة)|(^|\n)\s*(أسئلة|اسئلة|أسئله|اسئله)\s+الفصل|(^|\n)\s*(التمارين|تمارين)|(^|\n)\s*س\s*\d+\s*[:/\-.]")
_FRONT_CUE = re.compile(r"النواتج\s+التعليمية|المحتويات|(^|\n)\s*الفهرس|مقدمة\s+الكتاب|أهداف\s+الفصل|اهداف\s+الفصل|يتوقع\s+من\s+الطالب|بعد\s+دراسة\s+هذا")
_OBJ_VERB = re.compile(r"^(يعرف|يبين|يوضح|يذكر|يقارن|يميز|يستنتج|يتعرف|يصف|يفسر|يحسب|يستخدم|يعلل)\b")
_EXAMPLE = re.compile(r"(^|\n)\s*(مثال|مثــال)\s*\d*")
_SOLUTION = re.compile(r"(الحل|الجواب)\s*[:\-]?")
_CHAP_LINE = re.compile(r"^(الفصل|الباب|الوحدة)\s+\S+(?:\s*[/:\-–(]\s*.{2,45})?\s*\)?$")

def ctype_of(raw):
    t0 = _BIDI.sub("", unicodedata.normalize("NFKC", raw or ""))
    t = t0.replace("\u0640", "")                       # بلا تطويل: «الــــحل» = «الحل»
    lines0 = [l.strip() for l in t0.split("\n") if l.strip()]
    if _EX_CUE.search(t0) or _EX_CUE.search(t) or sum(1 for l in lines0 if _OPT_LINE.match(l)) >= 3: return "exercise"   # خيارات «أ ـ ...» تعتمد التطويل فنفحصها على النص الأصلي
    lines = [l.strip() for l in t.split("\n") if l.strip()]
    if _FRONT_CUE.search(t) or sum(1 for l in lines if _OBJ_VERB.match(l)) >= 3: return "front"
    if _EXAMPLE.search(t) and _SOLUTION.search(t): return "example"
    return "theory"

def chapter_of(raw):
    """آخر سطر عنوان فصل/باب/وحدة بالمقطع (مثل «الفصل الاول / الخلية»)، أو None."""
    best = None
    for l in _BIDI.sub("", unicodedata.normalize("NFKC", raw or "")).replace("\u0640", "").split("\n"):
        l = l.strip()
        if 5 <= len(l) <= 60 and _CHAP_LINE.match(l): best = l
    if best is None: return None
    best = re.sub(r"[^\u0600-\u06FFA-Za-z0-9 /:\-–()]", "", best).translate(_AL_MAP)       # يوحّد الهمزات ويحذف الرموز الغريبة
    return re.sub(r"\s+", " ", best).strip() or None

def meta_init():
    try:
        with db() as con:
            con.execute("CREATE TABLE IF NOT EXISTS chunk_meta(rid INTEGER PRIMARY KEY, sid INTEGER NOT NULL, ctype TEXT NOT NULL, chapter TEXT)")
            con.execute("CREATE INDEX IF NOT EXISTS idx_cm_sid ON chunk_meta(sid)")
        _CM["ok"] = True
    except Exception: log.exception("meta_init")

def meta_fill(sid=None, batch=400):
    """يوسم المقاطع التي ما لها وسم (نوعها وفصلها). يرجع عدد ما وسمه."""
    if not _CM["ok"]: return 0
    done = 0
    with db() as con:                                   # وسوم قديمة لمقاطع لم تعد موجودة/تغيّر مصدرها
        con.execute("DELETE FROM chunk_meta WHERE rid NOT IN (SELECT rowid FROM chunks) OR sid != (SELECT source_id FROM chunks WHERE rowid=chunk_meta.rid)")
    while True:
        with db() as con:
            q = "SELECT rowid rid, source_id sid, raw FROM chunks WHERE rowid NOT IN (SELECT rid FROM chunk_meta)"
            args = []
            if sid is not None: q += " AND source_id=?"; args.append(int(sid))
            rows = con.execute(q + " ORDER BY source_id, rowid LIMIT ?", args + [batch]).fetchall()
            if not rows: break
            carry = {}
            out = []
            for r in rows:
                s = r["sid"]
                if s not in carry:
                    pr = con.execute("SELECT chapter FROM chunk_meta WHERE sid=? AND rid<? AND chapter IS NOT NULL ORDER BY rid DESC LIMIT 1", (s, r["rid"])).fetchone()
                    carry[s] = pr["chapter"] if pr else None
                ch = chapter_of(r["raw"]) or carry[s]; carry[s] = ch
                out.append((r["rid"], s, ctype_of(r["raw"]), ch))
            con.executemany("INSERT OR REPLACE INTO chunk_meta(rid,sid,ctype,chapter) VALUES(?,?,?,?)", out)
            done += len(out)
        if len(rows) < batch: break
        time.sleep(0.05)
    return done

def titles_fix():
    try:
        with db() as con:
            for r in con.execute("SELECT id,title FROM sources").fetchall():
                nt = clean_title(r["title"])
                if nt != r["title"]: con.execute("UPDATE sources SET title=? WHERE id=?", (nt, r["id"]))
    except Exception: log.exception("titles_fix")

META_VER = "2"
def brain_boot():
    try:
        meta_init(); titles_fix()
        if qcfg("meta_ver", "") != META_VER:                   # منطق التصنيف تغيّر: نعيد وسم كل المقاطع
            with db() as con: con.execute("DELETE FROM chunk_meta")
            qcfg_set("meta_ver", META_VER)
        n = meta_fill()
        if n: log.info("🧠 وسمتُ %d مقطعاً (النوع والفصل)", n)
    except Exception: log.exception("brain_boot")

def brain_start(): threading.Thread(target=brain_boot, daemon=True, name="brain").start()

# ── فهم نوع السؤال (قواعد صرفة بلا نداء نموذج) ──
_Q_PROB = re.compile(r"(^| )(احسب|احسبلي|احسبي|اوجد|جد|طلع|طلعلي|استخرج|استخرجلي|حل المعادله|كم يساوي|كم تساوي|شكد يساوي|شكد تساوي)( |$)")
_Q_COMP = re.compile(r"(^| )(قارن|مقارنه|الفرق بين|فرق بين|ما الفرق|شنو الفرق|شنو الفرق بين|شنو يختلف عن)( |$)")
_Q_DEF = re.compile(r"^(عرف|تعريف|ما هو|ما هي|ماهو|ماهي|شنو هو|شنو هي|شنو يعني|شنو معني|ماذا يعني|ما معني|ما المقصود|شنو المقصود|مفهوم|وضح مفهوم|عرفلي|عرف لي)( |$)")
_Q_EXM = re.compile(r"(^| )(مثال|امثله|اعطني مثال|اعطيني مثال|انطيني مثال|دزلي مثال|عطني مثال)( |$)")
_Q_EXP = re.compile(r"(^| )(اشرح|اشرحلي|وضح|فسر|علل|لماذا|ليش|كيف|شلون|شلون يصير|شلون يعني|ما سبب|شنو سبب)( |$)")

def question_type(q):
    low = re.sub(r"[^\w\s]", " ", ar_norm(q or "")); low = re.sub(r"\s+", " ", low).strip()
    if not low: return "general"
    if _Q_PROB.search(low) or (re.search(r"\d", low) and re.search(r"[=×*/^+]", ar_norm(q or ""))): return "problem"
    if _Q_COMP.search(low): return "compare"
    if _Q_DEF.search(low): return "definition"
    if _Q_EXM.search(low): return "example"
    if _Q_EXP.search(low): return "explain"
    return "general"

def route_args(qt):
    """أي أنواع المقاطع نستبعدها: التعريف والشرح لا يؤخذان من تمارين أو مقدمات الأهداف."""
    if qt in ("definition", "explain", "compare", "example"): return {"exclude_ct": ("exercise", "front")}
    return {"exclude_ct": ("front",)}

def vocab_from_text(text):
    """قاموس جاهز من ملف نصي: سطر لكل كلمة (والعدد بعد Tab اختياري)."""
    V = collections.Counter()
    for ln in (text or "").split("\n"):
        ln = ln.strip()
        if not ln or ln.startswith("#"): continue
        w, _, c = ln.partition("\t"); k = _ar_key(w)
        if len(k) >= 3: V[k] += int(c) if c.strip().isdigit() else 1
    return V

def fix_book(sid, path=None, vocab=None):
    """يصلح مقاطع كتاب موجود (بدون حذف أو إعادة فهرسة) بقاموس من ملفه الأصلي أو من ملف قاموس جاهز. على المستدعي أخذ _INGEST_LOCK."""
    V = vocab if vocab is not None else ar_vocab_from_pdf(path)
    if not V or len(V) < 300: raise RuntimeError("القاموس صغير أو فارغ (الملف قد يكون ممسوحاً أو محمياً).")
    cache = {}; n_fixed = n_tok = n_ch = 0
    with db() as con: rows = con.execute("SELECT rowid rid, raw FROM chunks WHERE source_id=? ORDER BY rowid", (int(sid),)).fetchall()
    for i in range(0, len(rows), 150):
        batch = []
        for r in rows[i:i + 150]:
            new, f, n = ar_repair_text(r["raw"], V, cache); n_fixed += f; n_tok += n
            if new != r["raw"]: batch.append((" ".join(tokens(new)), new, r["rid"])); n_ch += 1
        if batch:
            with db() as con: con.executemany("UPDATE chunks SET norm=?, raw=? WHERE rowid=?", batch)
        gov_checkpoint("fixbook")
    with db() as con: con.execute("DELETE FROM chunk_meta WHERE sid=?", (int(sid),))
    meta_fill(sid)
    return {"chunks": len(rows), "changed": n_ch, "fixed": n_fixed, "tokens": n_tok, "vocab": len(V)}

def download_resumable(file_id, dest, tries=8, on_progress=None, url=None, total=0):
    """تنزيل ملف من تيليجرام إلى القرص بقطع، يكمل من حيث انقطع (الشبكة بطيئة والمهلة الافتراضية 40ث لا تكفي)."""
    if url is None:
        info = bot.get_file(file_id); total = info.file_size or 0
        url = "https://api.telegram.org/file/bot%s/%s" % (BOT_TOKEN, info.file_path)
    got = 0; last = None
    for k in range(tries):
        try:
            h = {"Range": "bytes=%d-" % got} if got else {}
            with requests.get(url, headers=h, stream=True, timeout=(10, 90)) as r:
                if r.status_code == 416 and total and got >= total: return got
                if r.status_code not in (200, 206): raise RuntimeError("HTTP %d" % r.status_code)
                if got and r.status_code == 200: got = 0           # الخادم تجاهل Range: نبدأ من الصفر
                with open(dest, "ab" if got else "wb") as f:
                    for ch in r.iter_content(65536):
                        if ch:
                            f.write(ch); got += len(ch)
                            if on_progress: on_progress(got, total)
            if not total or got >= total: return got
        except Exception as e:
            last = e; time.sleep(min(2 + k, 8))
    msg = str(last)[:160]
    if BOT_TOKEN: msg = msg.replace(BOT_TOKEN, "***")
    raise RuntimeError("انقطع التنزيل بعد %d محاولات: %s" % (tries, msg))

def ctype_summary(sid):
    names = {"theory": "نظرية", "exercise": "تمارين", "example": "أمثلة محلولة", "front": "مقدمات/أهداف"}
    with db() as con:
        rows = con.execute("SELECT ctype, COUNT(*) n FROM chunk_meta WHERE sid=? GROUP BY ctype ORDER BY n DESC", (int(sid),)).fetchall()
        chs = len({" ".join(r["chapter"].split()[:2]) for r in con.execute("SELECT DISTINCT chapter FROM chunk_meta WHERE sid=? AND chapter IS NOT NULL", (int(sid),))})
    return " · ".join("%s %d" % (names.get(r["ctype"], r["ctype"]), r["n"]) for r in rows) + (" · فصول مكتشفة: %d" % chs if chs else "")


def chunk_pages(pages, size=900, overlap=160):
    """pages: [(رقم_الصفحة, نص)] → [(page, chunk)] مع تداخل بسيط، ولا يعبر حدود الصفحة."""
    out = []
    for page, text in pages:
        lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
        buf, n = [], 0
        for ln in lines:
            while len(ln) > size * 1.5:
                out.append((page, ln[:size])); ln = ln[size - overlap:]
            buf.append(ln); n += len(ln) + 1
            if n >= size:
                out.append((page, "\n".join(buf)))
                keep, k = [], 0
                for b in reversed(buf):
                    if k + len(b) > overlap: break
                    keep.insert(0, b); k += len(b)
                buf, n = keep, k
        tail = "\n".join(buf).strip()
        if tail and (not out or out[-1][0] != page or len(tail) > overlap + 20):
            out.append((page, tail))
    return [(p, c) for p, c in out if len(c.strip()) >= 25]

def _source_add_raw(title, subject, kind, pages, added_by=0, year=None, rnd=None, append_to=None):
    """يضيف/يستبدل مصدراً نصياً ويفهرسه. append_to=معرّف مصدر موجود → يضيف الصفحات كجزء جديد منه. pages: [(page, text)]"""
    chunks = chunk_pages(pages)
    if not chunks:
        raise RuntimeError("لم أجد نصاً قابلاً للقراءة في الملف.")
    subject = subject if subject in SUBJECTS else "general"
    # Remove exact duplicate fragments created by repeated PDF text-layer objects.
    # Keep different raw text even when normalization collapses both to the same token string.
    unique_chunks = []
    seen_chunks = set()
    for page, raw_text in chunks:
        norm_text = " ".join(tokens(raw_text))
        key = (int(page or 0), norm_text, raw_text.strip())
        if key in seen_chunks:
            continue
        seen_chunks.add(key)
        unique_chunks.append((page, raw_text))
    chunks = unique_chunks
    if not chunks:
        raise RuntimeError("كل المقاطع المستخرجة فارغة أو مكررة؛ لم أضف الكتاب.")
    chars = sum(len(c) for _, c in chunks)
    rows_data = [(" ".join(tokens(c)), c, p) for p, c in chunks]        # الحساب خارج قفل القاعدة
    npages = len({p for p, _ in chunks if p}) or 0
    with db() as con:
        if append_to:
            src = con.execute("SELECT id,subject FROM sources WHERE id=?", (int(append_to),)).fetchone()
            if not src: raise RuntimeError("الكتاب الذي تريد الإضافة إليه غير موجود.")
            sid = src["id"]
            con.executemany("INSERT INTO chunks(norm,raw,source_id,subject,page) VALUES(?,?,?,?,?)", [(n, r, sid, src["subject"], p) for n, r, p in rows_data])
            con.execute("UPDATE sources SET pages=pages+?, chars=chars+?, chunks=chunks+? WHERE id=?", (npages, chars, len(chunks), sid))
            return {"id": sid, "chunks": len(chunks), "pages": npages, "chars": chars, "appended": True}
        for o in con.execute("SELECT id FROM sources WHERE title=? AND subject=? AND kind=?", (title, subject, kind)).fetchall():
            con.execute("DELETE FROM chunks WHERE source_id=?", (o["id"],))
            con.execute("DELETE FROM sources WHERE id=?", (o["id"],))
        cur = con.execute("INSERT INTO sources(title,subject,kind,pages,chars,chunks,added_by,created_at,year,round) VALUES(?,?,?,?,?,?,?,?,?,?)",
                          (title, subject, kind, npages, chars, len(chunks), int(added_by), now_iso(), year, rnd))
        sid = cur.lastrowid
        con.executemany("INSERT INTO chunks(norm,raw,source_id,subject,page) VALUES(?,?,?,?,?)", [(n, r, sid, subject, p) for n, r, p in rows_data])
    return {"id": sid, "chunks": len(chunks), "pages": npages, "chars": chars}

def source_add(title, subject, kind, pages, added_by=0, year=None, rnd=None, append_to=None):
    title = clean_title(title); sub = subject if subject in SUBJECTS else "general"
    if not append_to:                      # الاستبدال يحذف مقاطع قديمة: نحذف وسومها أولاً حتى لا ترثها مقاطع جديدة بنفس المعرّف
        try:
            with db() as con: con.execute("DELETE FROM chunk_meta WHERE sid IN (SELECT id FROM sources WHERE title=? AND subject=? AND kind=?)", (title, sub, kind))
        except sqlite3.OperationalError: pass
    res = _source_add_raw(title, subject, kind, pages, added_by, year, rnd, append_to)
    try: meta_fill(res["id"])
    except Exception: log.exception("meta_fill")
    return res

def source_delete(sid):
    with db() as con:
        try: con.execute("DELETE FROM chunk_meta WHERE sid=?", (int(sid),))
        except sqlite3.OperationalError: pass
        con.execute("DELETE FROM chunks WHERE source_id=?", (int(sid),))
        r = con.execute("DELETE FROM sources WHERE id=?", (int(sid),)).rowcount
    return r

HIDDEN_KINDS = ("wazari",)      # الوزاريات شُطبت من الميزات؛ بياناتها القديمة محفوظة ومخفية

def sources_list(kinds=("book", "qa"), subject=None):
    kinds = tuple(k for k in kinds if k not in HIDDEN_KINDS)
    if not kinds: return []
    q = ",".join("?" * len(kinds)); params = list(kinds)
    sql = f"SELECT id,title,subject,kind,pages,chunks,year,round,created_at FROM sources WHERE kind IN ({q})"
    if subject: sql += " AND subject=?"; params.append(subject)
    with db() as con:
        rows = con.execute(sql + " ORDER BY subject, id", params).fetchall()
    return [dict(r) for r in rows]

def src_label(h):
    k = h.get("kind")
    t = h.get('title', ''); kl = KIND_LABEL.get(k, 'مصدر')
    base = t if t.startswith(kl) else f"{kl} {t}"
    return base + (f" — ص{h['page']}" if h.get("page") else "")

def src_tag(h):
    return ""

_HIT_COLS = "c.raw raw, c.norm norm, c.page page, c.subject subject, c.source_id sid, s.title title, s.kind kind, s.year year, s.pages source_pages, s.round round"

def _token_edit_close(left, right):
    """تطابق تقريبي محدود بتعديل حرف واحد أو تبديل حرفين متجاورين؛ يمنع المطابقة العامة للكلمات القصيرة."""
    a, b = str(left or ""), str(right or "")
    if a == b:
        return True
    if min(len(a), len(b)) < 5 or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        mismatches = [i for i, (x, y) in enumerate(zip(a, b)) if x != y]
        if len(mismatches) == 1:
            return True
        if len(mismatches) == 2:
            i, j = mismatches
            return j == i + 1 and a[i] == b[j] and a[j] == b[i]
        return False
    longer, shorter = (a, b) if len(a) > len(b) else (b, a)
    i = j = edits = 0
    while i < len(longer) and j < len(shorter):
        if longer[i] == shorter[j]:
            i += 1
            j += 1
        else:
            edits += 1
            if edits > 1:
                return False
            i += 1
    return True


def _fuzzy_book_candidates(query_tokens, subject="", kinds=("book",), source_id=None,
                           source_ids=None, exclude_ct=None, only_ct=None, minimum_coverage=1):
    """بحث احتياطي تقاربي داخل كتب محددة فقط؛ لا يقرأ مصادر الدردشة أو سجلات الطلاب."""
    if tuple(kinds) != ("book",) or (source_ids is None and not source_id):
        # Require an explicit eligible-book set; a subject name alone could include old editions.
        return []
    sql = (
        "SELECT c.rowid rid,c.raw raw,c.norm norm,c.page page,c.subject subject,"
        "c.source_id sid,s.title title,s.kind kind,s.year year,"
        "s.pages source_pages,s.round round,2.0 sc "
        "FROM chunks c JOIN sources s ON s.id=c.source_id "
        "WHERE s.kind IN (" + ",".join("?" * len(kinds)) + ")"
    )
    params = list(kinds)
    if subject:
        sql += " AND c.subject=?"
        params.append(subject)
    if source_id:
        sql += " AND c.source_id=?"
        params.append(int(source_id))
    if source_ids is not None:
        if not source_ids:
            return []
        sql += " AND c.source_id IN (" + ",".join("?" * len(source_ids)) + ")"
        params.extend(int(value) for value in source_ids)
    if _CM.get("ok") and only_ct:
        sql += " AND c.rowid IN (SELECT rid FROM chunk_meta WHERE ctype IN (" + ",".join("?" * len(only_ct)) + "))"
        params.extend(only_ct)
    if _CM.get("ok") and exclude_ct:
        sql += " AND c.rowid NOT IN (SELECT rid FROM chunk_meta WHERE ctype IN (" + ",".join("?" * len(exclude_ct)) + "))"
        params.extend(exclude_ct)
    # Stream the complete, already-authorized book candidate set. A rowid window
    # silently excluded older textbook passages once a book exceeded 5,000 chunks.
    found = {}
    try:
        with db() as con:
            cursor = con.execute(sql, params)
            while True:
                batch = cursor.fetchmany(500)
                if not batch:
                    break
                for item in batch:
                    row = dict(item)
                    candidate_tokens = set((row.get("norm") or "").split())
                    coverage = 0
                    used_fuzzy = False
                    for query_token in query_tokens:
                        if query_token in candidate_tokens or any(
                            token.startswith(query_token) for token in candidate_tokens if len(query_token) >= 3
                        ):
                            coverage += 1
                            continue
                        if any(_token_edit_close(query_token, token) for token in candidate_tokens):
                            coverage += 1
                            used_fuzzy = True
                    if not used_fuzzy or coverage < minimum_coverage:
                        continue
                    row["cov"] = coverage
                    row["qn"] = len(query_tokens)
                    row["fuzzy_match"] = True
                    key = (row.get("sid"), row.get("page"), row.get("norm") or "", row.get("raw") or "")
                    previous = found.get(key)
                    if previous is None or coverage > previous["cov"]:
                        found[key] = row
    except sqlite3.OperationalError as exc:
        log.warning("fuzzy textbook fallback failed: %s", exc)
        return []
    return list(found.values())


def search_chunks(question, subject="", limit=5, kinds=None, source_id=None, exclude_ct=None, only_ct=None, source_ids=None):
    qt = list(dict.fromkeys(tokens(question)))[:10]
    if not qt: return []
    fts = " OR ".join(f'"{t}"*' if len(t) >= 3 else f'"{t}"' for t in qt)
    kinds = tuple(k for k in (kinds or ("book", "qa", "mulzama")) if k not in HIDDEN_KINDS)
    if not kinds: return []

    def run(sub):
        if not HAS_FTS:
            sql = f"SELECT MIN(c.rowid) rid, MIN(c.raw) raw, c.norm norm, c.page page, c.subject subject, c.source_id sid, s.title title, s.kind kind, s.year year, s.pages source_pages, s.round round, 0.0 sc FROM chunks c JOIN sources s ON s.id=c.source_id WHERE (" + " OR ".join(["c.norm LIKE ?"] * len(qt)) + ")"
            params = [f"%{t}%" for t in qt]
            if sub: sql += " AND c.subject=?"; params.append(sub)
            if kinds: sql += f" AND s.kind IN ({','.join('?' * len(kinds))})"; params += list(kinds)
            if source_id: sql += " AND c.source_id=?"; params.append(int(source_id))
            if source_ids is not None:
                if not source_ids: return []
                sql += f" AND c.source_id IN ({','.join('?' * len(source_ids))})"; params.extend(int(value) for value in source_ids)
            if _CM["ok"] and only_ct: sql += f" AND c.rowid IN (SELECT rid FROM chunk_meta WHERE ctype IN ({','.join('?' * len(only_ct))}))"; params += list(only_ct)
            if _CM["ok"] and exclude_ct: sql += f" AND c.rowid NOT IN (SELECT rid FROM chunk_meta WHERE ctype IN ({','.join('?' * len(exclude_ct))}))"; params += list(exclude_ct)
            # رتّب النتائج قبل الحدّ؛ وإلا قد تُقصى المقاطع الأشد صلة إذا امتلأت أول 400 نتيجة بمطابقات عامة.
            rank_sql = " + ".join(["CASE WHEN c.norm LIKE ? THEN 1 ELSE 0 END"] * len(qt))
            # عند تساوي عدد الكلمات المطابقة، استخدم rowid لكسر التعادل بشكل ثابت.
            sql += f" GROUP BY c.source_id,c.page,c.norm,c.raw ORDER BY ({rank_sql}) DESC, MIN(c.rowid) DESC LIMIT 400"
            params.extend(f"%{t}%" for t in qt)
        else:
            # BM25 must stay in the top-level FTS SELECT. Retrieve a wider ranked
            # candidate pool, then remove exact duplicates in Python below.
            inner = "SELECT rowid rid, raw, norm, page, subject, source_id, bm25(chunks) sc FROM chunks WHERE chunks MATCH ?"
            params = [fts]
            if sub: inner += " AND subject=?"; params.append(sub)
            if kinds: inner += f" AND source_id IN (SELECT id FROM sources WHERE kind IN ({','.join('?' * len(kinds))}))"; params += list(kinds)
            if source_id: inner += " AND source_id=?"; params.append(int(source_id))
            if source_ids is not None:
                if not source_ids: return []
                inner += f" AND source_id IN ({','.join('?' * len(source_ids))})"; params.extend(int(value) for value in source_ids)
            if _CM["ok"] and only_ct: inner += f" AND rowid IN (SELECT rid FROM chunk_meta WHERE ctype IN ({','.join('?' * len(only_ct))}))"; params += list(only_ct)
            if _CM["ok"] and exclude_ct: inner += f" AND rowid NOT IN (SELECT rid FROM chunk_meta WHERE ctype IN ({','.join('?' * len(exclude_ct))}))"; params += list(exclude_ct)
            inner += " ORDER BY sc LIMIT 400"
            sql = f"SELECT c.rid rid, c.raw raw, c.norm norm, c.page page, c.subject subject, c.source_id sid, s.title title, s.kind kind, s.year year, s.pages source_pages, s.round round, c.sc sc FROM ({inner}) c JOIN sources s ON s.id=c.source_id ORDER BY c.sc"
        try:
            with db() as con:
                result = [dict(r) for r in con.execute(sql, params)]
            if HAS_FTS and result:
                # Collapse only byte-identical passages from the same source/page.
                # Distinct raw passages with equal normalized tokens must remain.
                unique = {}
                for hit in result:
                    key = (
                        hit.get("sid"), hit.get("page"),
                        hit.get("norm") or "", hit.get("raw") or "",
                    )
                    previous = unique.get(key)
                    if previous is None or float(hit.get("sc", 0) or 0) < float(previous.get("sc", 0) or 0):
                        unique[key] = hit
                result = list(unique.values())
            return result
        except sqlite3.OperationalError as e:
            log.warning("search query failed: %s", e); return []

    sub = subject if subject in SUBJECTS and subject != "general" else ""
    rows = run(sub)
    if sub and len(rows) < 2 and not source_id:
        seen = {r["rid"] for r in rows}
        rows += [r for r in run("") if r["rid"] not in seen]
    need = 1 if len(qt) <= 2 else (len(qt) + 1) // 2
    good = []
    for r in rows:
        ctoks = set(r["norm"].split())
        cov = sum(1 for q in qt if q in ctoks or any(c.startswith(q) for c in ctoks if len(q) >= 3))
        if cov >= need:
            r["cov"] = cov; r["qn"] = len(qt); good.append(r)
    # If exact retrieval only partially covers the question, scan only the
    # already-selected student book(s) for one-character OCR/spelling variants.
    best_exact_coverage = max((int(hit.get("cov", 0) or 0) for hit in good), default=0)
    if best_exact_coverage < len(qt) and "book" in kinds and (source_ids is not None or sub or source_id):
        fuzzy_hits = _fuzzy_book_candidates(
            qt, subject=sub, kinds=kinds, source_id=source_id,
            source_ids=source_ids, exclude_ct=exclude_ct, only_ct=only_ct,
            minimum_coverage=need,
        )
        by_rid = {hit.get("rid"): hit for hit in good}
        for hit in fuzzy_hits:
            rid = hit.get("rid")
            previous = by_rid.get(rid)
            if previous is None or int(hit.get("cov", 0) or 0) > int(previous.get("cov", 0) or 0):
                by_rid[rid] = hit
        good = list(by_rid.values())
    good.sort(key=lambda r: (-r["cov"], float(r.get("sc", 0) or 0)))
    return good[:limit]

SIXTH_SCIENTIFIC_SUBJECTS = frozenset((
    "math", "physics", "chemistry", "biology", "english", "arabic", "islamic", "french"
))


_KNOWN_STUDENT_BOOK_PAGE_COUNTS = {
    # Verified catalogue page count for the current 2026-2027 student mathematics book.
    ("math", 2027): 140,
}


_NON_STUDENT_BOOK_TITLE_MARKERS = (
    "دليل المدرس", "دليل مدرس", "دليل المعلم", "دليل معلم",
    "للمتميزين", "المتميزين", "متميزين", "ملزمه", "ملازم",
    "مؤشر",
    # This is the 80-page legacy French book previously mislabeled as the 2027 edition.
    "الفرنسي السادس العلمي 2027",
    "الفرنسي للصف السادس الاعدادي العلمي 2027",
    "الفرنسي المنهج القديم",
)


def is_student_book_title(hit):
    """يرفض العناوين الواضحة لدليل المدرس/المتميزين/الملازم والمصادر غير الطلابية."""
    if not isinstance(hit, dict) or hit.get("kind") != "book":
        return False
    title = ar_norm(hit.get("title") or "")
    return bool(title) and not any(marker in title for marker in _NON_STUDENT_BOOK_TITLE_MARKERS)


def book_edition_year(hit):
    """يرجع سنة نهاية الطبعة من حقل السنة أولاً، ثم من العنوان عند غيابها."""
    if isinstance(hit, dict):
        raw = hit.get("year")
        if raw is None or not str(raw).strip():
            raw = hit.get("title") or ""
    else:
        raw = hit or ""
    digits = str(raw).translate(str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789"))
    years = [int(value) for value in re.findall(r"(?<!\d)(20\d{2})(?!\d)", digits)]
    valid = [year for year in years if 2000 <= year <= 2035]
    return max(valid, default=0)


def is_student_textbook_source(hit):
    """يقبل كتاب الطالب ذي سنة واضحة، ويرفض عدد الصفحات المخالف لطبعة معلومة."""
    if not is_student_book_title(hit):
        return False
    year = book_edition_year(hit)
    if not year:
        return False
    subject = str(hit.get("subject") or "")
    expected_pages = _KNOWN_STUDENT_BOOK_PAGE_COUNTS.get((subject, year))
    actual_pages = hit.get("source_pages", hit.get("pages"))
    if expected_pages and actual_pages not in (None, ""):
        try:
            actual_pages = int(actual_pages)
        except (TypeError, ValueError):
            return False
        # Indexing can miss image-only pages; accept 80%+ coverage, but not an
        # unrelated 240-page file registered under the 140-page student edition.
        if actual_pages < max(20, int(expected_pages * 0.80)) or actual_pages > expected_pages + 2:
            return False
    return True


def _latest_student_book_year(rows, subject):
    """يحدد أحدث سنة طبعة مفهرسة للمادة من كتب الطالب المقبولة فقط."""
    years = (
        book_edition_year(row) for row in (rows or [])
        if row.get("subject") == subject and is_student_textbook_source(row)
    )
    return max(years, default=0)


def latest_student_book_year(subject):
    """يجلب أحدث طبعة مفهرسة لمادة واحدة؛ لا يخلط سنوات المواد المختلفة."""
    if subject not in SIXTH_SCIENTIFIC_SUBJECTS:
        return 0
    with db() as con:
        rows = [dict(row) for row in con.execute(
            "SELECT title,kind,year,subject,pages FROM sources "
            "WHERE subject=? AND kind='book' AND chunks>0",
            (subject,)
        ).fetchall()]
    return _latest_student_book_year(rows, subject)


def is_latest_student_textbook_source(hit, latest_year=None):
    """يرفض الطبعات الأقدم إذا كانت طبعة أحدث من المادة نفسها مفهرسة."""
    if not is_student_textbook_source(hit):
        return False
    if latest_year is None:
        latest_year = latest_student_book_year(hit.get("subject") or "")
    return bool(latest_year and book_edition_year(hit) == int(latest_year))


def _is_capacitor_charging_question(question, subject=""):
    """يتعرف على سؤال شحن المتسعة تحديداً لئلا تختلط نتائجه بالتفريغ أو الهوائي."""
    if subject != "physics":
        return False
    q = ar_norm(question or "")
    has_capacitor = any(word in q for word in ("متسعه", "متسعات", "مكثف", "مكثفه", "مكثفات"))
    asks_charging = any(word in q for word in ("شحن", "شحنت", "اشحن", "يشحن", "تشحن"))
    asks_discharging = any(word in q for word in ("تفريغ", "يفرغ", "تفرغ"))
    return has_capacitor and asks_charging and not asks_discharging


def _capacitor_charge_query_variants(question):
    """يوسّع سؤال شحن المتسعة بصيغ الربط والتوصيل وانتقال الشحنة."""
    return list(dict.fromkeys((
        str(question or ""),
        "شحن المتسعة ربط صفيحتيها ببطارية مصدر فولتية فرق الجهد",
        "تراكم الشحنة على صفيحتي المتسعة عند ربطها بمصدر جهد ثابت",
        "توصيل المتسعة ببطارية فرق الجهد بين الصفيحتين",
        "ربط صفيحتي المكثف بقطبي البطارية انتقال الالكترونات",
        "كيفية شحن المكثف الكهربائي توصيله بمصدر الفولتية",
        "تكتسب صفيحتا المتسعة شحنتين متساويتين ومتعاكستين عند توصيلها",
    )))


def _capacitor_charge_relevance(hit):
    """يميز فقرة الشحن عن التفريغ والهوائي بالدلائل الموجودة في نص المقطع نفسه."""
    text = ar_norm(" ".join((
        str((hit or {}).get("title") or ""),
        str((hit or {}).get("raw") or (hit or {}).get("text") or ""),
    )))
    positive_groups = (
        ("charge", ("شحن", "شحنت")),
        ("plates", ("صفيح", "صفائح", "لوح")),
        ("source", ("بطار", "مصدر", "فولت", "فولط")),
        ("voltage", ("جهد",)),
        ("build_up", ("تراكم", "تتراكم", "يتراكم", "تجمع", "تتجمع")),
    )
    negative_groups = (
        ("discharge", ("تفريغ", "يفرغ", "تفرغ", "تعادل")),
        ("antenna_or_resonance", ("هوائي", "تردد", "رنين", "ذبذب")),
        ("variable_capacitance", ("متغيره السعه",)),
        # أسئلة الفصل عن متسعة مشحونة أو العازل ليست شرحاً لعملية الشحن.
        ("exam_or_dielectric", (
            "اسئله الفصل", "اختر العباره", "ثابت العزل", "ماده عازله",
            "المجال الكهربائي", "مفصوله عن البطاريه", "مفصوله عن البطاريه",
        )),
    )
    positive = sum(1 for _name, terms in positive_groups if any(term in text for term in terms))
    negative = sum(1 for _name, terms in negative_groups if any(term in text for term in terms))
    # لا يكفي أن يكون المقطع عن متسعة «مشحونة»؛ يجب أن يشرح فعل الشحن
    # أو ربط الصفائح بمصدر الجهد، لا سؤالاً عن عازل أو حالة شحنة قائمة.
    has_charging_action = any(term in text for term in (
        "شحن المتسعه", "شحن المتسعات", "شحن المكثف", "شحن المكثفات",
        "تشحن المتسعه", "يشحن المتسعه", "شحنها بربط",
        "ربط صفيحتي المتسعه ببطاريه", "ربط صفيحتيها ببطاريه",
        "ربط المتسعه ببطاريه", "ربط المكثف ببطاريه",
        "توصيل المتسعه ببطاريه", "توصيل المكثف ببطاريه",
        "ربط صفيحتي المتسعه", "ربط صفيحتي المكثف",
        "توصيل صفيحتي المتسعه", "توصيل صفيحتي المكثف",
        "ربطها بمصدر جهد", "ربطها بمصدر فولطيه",
        "تتم عمليه شحن", "تكتسب صفيحتا المتسعه شحنتين",
    ))
    if not has_charging_action:
        negative += 2
    return positive, negative, (positive * 2) - (negative * 4)


def _rank_capacitor_charging_hits(hits):
    """لا يمرر إلا المقاطع التي تحمل دلائل فعلية على عملية شحن المتسعة."""
    ranked = []
    for hit in hits or []:
        positive, negative, score = _capacitor_charge_relevance(hit)
        if positive < 3 or score < 4:
            continue
        row = dict(hit)
        row["topic_key"] = "capacitor_charging"
        row["topic_positive"] = positive
        row["topic_negative"] = negative
        row["topic_score"] = score
        ranked.append(row)
    ranked.sort(key=lambda row: (
        -int(row.get("topic_score", 0) or 0),
        -int(row.get("topic_positive", 0) or 0),
        -(float(row.get("cov", 0) or 0) / max(1, int(row.get("qn", 1) or 1))),
    ))
    return ranked


def _is_biology_golgi_question(question, subject=""):
    """يتعرف على أسئلة جهاز كولجي في الأحياء دون تحويل أسئلة المواد الأخرى."""
    if subject != "biology":
        return False
    raw_question = str(question or "").casefold()
    q = ar_norm(raw_question)
    return "golgi" in raw_question or any(term in q for term in ("كولجي", "جولجي", "كوجي"))


def _golgi_query_variants(question):
    """يوسّع صيغ البحث لالتقاط تهجئات كولجي العربية والاسم الإنكليزي."""
    return list(dict.fromkeys((
        str(question or ""),
        "جهاز كولجي Golgi Apparatus",
        "جهاز جولجي Golgi Bodies",
        "جهاز كوجي الصهاريج الحويصلات",
        "وظائف جهاز كولجي افراز السكريات البروتينات",
        "Golgi Apparatus cisternae vesicles vacuoles",
        "اجسام كولجي جهاز كولجي",
    )))


def _golgi_relevance(hit):
    """يميز تعريف/تركيب/وظيفة كولجي عن ذكره في سياق غيابه في بدائيات النواة."""
    raw = " ".join((
        str((hit or {}).get("title") or ""),
        str((hit or {}).get("raw") or (hit or {}).get("text") or ""),
    ))
    text = ar_norm(raw)
    entity_terms = (
        "جهاز كولجي", "جهاز جولجي", "جهاز كوجي",
        "اجسام كولجي", "اجسام جولجي",
        "golgi apparatus", "golgi bodies",
    )
    has_entity = any(term in text for term in entity_terms)
    if not has_entity and "golgi" not in text and "كولجي" not in text and "جولجي" not in text and "كوجي" not in text:
        return 0, True, False

    exercise_context = any(term in text for term in (
        "اكمل العبارات", "اكمل العمودين", "اسئله الفصل", "اسئلة الفصل",
        "السؤال الرابع", "اختيار من متعدد", "اختر الاجابه", "قارن بين",
    )) or bool(re.search(r"\.{5,}|…{3,}", text))
    if exercise_context:
        return -100, True, False

    prokaryotic_context = any(term in text for term in (
        "بدائيه النواه", "الخليه بدائيه النواه", "الخلايا بدائيه النواه",
    ))
    negation = any(term in text for term in (
        "لا يحوي", "لا تحتوي", "لا يحتوي", "لا توجد", "لا يوجد",
        "لا تمتلك", "لا يمتلك", "تخلو من", "عدم وجود", "غياب",
    ))
    absent_membrane_organelles = any(term in text for term in (
        "عضيات غشائيه", "العضيات الغشائيه", "عضيات غشائيه مثل",
    ))
    if prokaryotic_context and (negation or absent_membrane_organelles):
        return -100, True, False

    score = 5 if has_entity else 2
    structure_groups = (
        ("الصهاريج", "cisternae"),
        ("حويصلات", "vesicles"),
        ("فجوات", "vacuoles"),
    )
    for group in structure_groups:
        if any(term in text for term in group):
            score += 2
    if any(term in text for term in ("بين النواه والغشاء البلازمي", "السايتوبلازم", "السيتوبلازم", "cytoplasm")):
        score += 1
    if any(term in text for term in (
        "افراز", "السكريات", "البروتينات", "نقل المواد",
        "تعديل", "تركيز", "تعبئه", "secretory",
    )):
        score += 1
    definition_priority = any(term in text for term in (
        "يعد جهاز كوجي", "يعد جهاز كولجي", "يعد جهاز جولجي",
        "يمثل جهاز كوجي", "يمثل جهاز كولجي", "جهازا افرازيا خلويا",
    ))
    has_structural_detail = any(
        any(term in text for term in group)
        for group in structure_groups
    )
    has_function_detail = any(term in text for term in (
        "افراز", "السكريات", "البروتينات", "نقل المواد", "تعديل",
        "تركيز", "تعبئه", "secretory",
    ))
    if not (definition_priority or has_structural_detail or has_function_detail):
        return score, True, False
    if definition_priority:
        score += 3
    if any(term in text for term in ("يتالف جهاز", "يتكون جهاز", "يتالف من", "وظائف جهاز", "وظيفه جهاز")):
        score += 2
    return score, False, definition_priority


def _rank_biology_golgi_hits(hits):
    """يرتب المقاطع التي تشرح كولجي ويستبعد ذكر غيابه في الخلايا بدائية النواة."""
    ranked = []
    for hit in hits or []:
        score, rejected, definition_priority = _golgi_relevance(hit)
        if rejected or score < 5:
            continue
        row = dict(hit)
        row["topic_key"] = "golgi_definition"
        row["topic_score"] = score
        row["definition_priority"] = bool(definition_priority)
        ranked.append(row)
    ranked.sort(key=lambda row: (
        -int(bool(row.get("definition_priority"))),
        -int(row.get("topic_score", 0) or 0),
        -int(row.get("cov", 0) or 0),
        int(row.get("page", 10**9) or 10**9),
    ))
    return ranked


def search_textbook_chunks(question, subject="", limit=5, qtype="general"):
    """بحث إجابات الطالب في أحدث كتاب مفهرس لكل مادة، مع منع خلط المواد والطبعات."""
    requested_subject = subject if subject in SIXTH_SCIENTIFIC_SUBJECTS else (guess_subject(question) or "")
    if requested_subject not in SIXTH_SCIENTIFIC_SUBJECTS:
        # تعذّر استنتاج المادة لا يعني أن السؤال خارج المنهج. نبحث في أحدث
        # كتاب طالب مؤهل لكل مادة على حدة، ثم نعتمد المادة ذات الدليل الأقوى فقط.
        subject_results = []
        for candidate_subject in sorted(SIXTH_SCIENTIFIC_SUBJECTS):
            candidate_hits = search_textbook_chunks(
                question, candidate_subject, limit, qtype
            )
            if not candidate_hits:
                continue
            ratios = [
                float(hit.get("cov", 0) or 0) / max(1, int(hit.get("qn", 1) or 1))
                for hit in candidate_hits
            ]
            best_ratio = max(ratios, default=0.0)
            strongest_count = sum(1 for ratio in ratios if ratio == best_ratio)
            subject_results.append((
                candidate_subject,
                candidate_hits,
                (round(best_ratio, 6), strongest_count),
            ))
        if not subject_results:
            _trace_event(
                "textbook_subject_search", "البحث في كتب جميع المواد",
                "empty", "لم يظهر مقطع كافٍ في الكتب المؤهلة؛ هذا لا يثبت أن السؤال خارج المنهج."
            )
            return []
        subject_results.sort(key=lambda item: item[2], reverse=True)
        if len(subject_results) > 1 and subject_results[0][2] == subject_results[1][2]:
            _trace_event(
                "textbook_subject_search", "نتيجة البحث عبر المواد",
                "partial",
                "ظهرت نتائج متقاربة من أكثر من مادة؛ لم يتم اختيار مادة بالتخمين.",
                meta={"subjects": [item[0] for item in subject_results[:4]]},
            )
            return []
        chosen_subject, chosen_hits, score = subject_results[0]
        _trace_event(
            "textbook_subject_search", "تحديد المادة من أدلة الكتب",
            "success",
            f"المادة الأرجح: {chosen_subject}؛ درجة التغطية {score[0]:.2f}.",
            meta={"subject": chosen_subject, "source_count": len(chosen_hits)},
        )
        return chosen_hits[:limit]
    # اقرأ مجموعة المصادر مرة واحدة حتى تكون سنة الطبعة ومعرّفاتها من
    # لقطة قاعدة البيانات نفسها، ثم قيّد FTS5/LIKE قبل تطبيق حدود النتائج.
    with db() as con:
        source_rows = [dict(row) for row in con.execute(
            "SELECT id,title,kind,year,subject,pages AS source_pages FROM sources "
            "WHERE subject=? AND kind='book' AND chunks>0",
            (requested_subject,)
        ).fetchall()]
    latest_year = _latest_student_book_year(source_rows, requested_subject)
    if not latest_year:
        return []
    eligible_source_ids = [
        int(row["id"]) for row in source_rows
        if row.get("id") is not None
        and is_latest_student_textbook_source(row, latest_year)
    ]
    if not eligible_source_ids:
        return []
    if _is_biology_golgi_question(question, requested_subject):
        candidates = {}
        search_limit = max(12, int(limit or 5) * 3)
        variants = _golgi_query_variants(question)
        for index, query in enumerate(variants, 1):
            rows = search_chunks(
                query, requested_subject, search_limit, kinds=("book",),
                source_ids=eligible_source_ids, **route_args(qtype)
            )
            _trace_event(
                "textbook_query_variant", f"صيغة بحث جهاز كولجي {index}/{len(variants)}",
                "success" if rows else "empty",
                f"{query} | المقاطع قبل فلتر الصلة: {len(rows)}",
                meta={"subject": requested_subject, "source_count": len(rows)}
            )
            for hit in rows:
                key = hit.get("rid")
                if key is None:
                    key = (hit.get("sid"), hit.get("page"), hit.get("raw"))
                previous = candidates.get(key)
                ratio = float(hit.get("cov", 0) or 0) / max(1, int(hit.get("qn", 1) or 1))
                previous_ratio = (
                    float(previous.get("cov", 0) or 0) / max(1, int(previous.get("qn", 1) or 1))
                    if previous else -1
                )
                if previous is None or ratio > previous_ratio:
                    candidates[key] = dict(hit)
        ranked = _rank_biology_golgi_hits(list(candidates.values()))
        _trace_event(
            "golgi_relevance_filter", "فلتر صلة تعريف جهاز كولجي",
            "success" if ranked else "empty",
            f"بعد إزالة التكرار: {len(candidates)}؛ بعد فلتر الصلة: {len(ranked)}.",
            meta={"subject": requested_subject, "source_count": len(ranked)}
        )
        return ranked[:limit]
    if _is_capacitor_charging_question(question, requested_subject):
        # لا نكتفي بمطابقة كلمتي «متسعة/شحن»؛ نبحث أيضاً بصياغات البطارية
        # والصفيحتين ومصدر الجهد، ثم نرفض مقاطع التفريغ والهوائي.
        candidates = {}
        search_limit = max(12, int(limit or 5) * 3)
        variants = _capacitor_charge_query_variants(question)
        for index, query in enumerate(variants, 1):
            rows = search_chunks(
                query, requested_subject, search_limit, kinds=("book",),
                source_ids=eligible_source_ids, **route_args(qtype)
            )
            _trace_event(
                "textbook_query_variant", f"صيغة بحث المتسعة {index}/{len(variants)}",
                "success" if rows else "empty",
                f"{query} | المقاطع قبل فلتر الصلة: {len(rows)}",
                meta={"subject": requested_subject, "source_count": len(rows)}
            )
            for hit in rows:
                key = hit.get("rid")
                if key is None:
                    key = (hit.get("sid"), hit.get("page"), hit.get("raw"))
                previous = candidates.get(key)
                ratio = float(hit.get("cov", 0) or 0) / max(1, int(hit.get("qn", 1) or 1))
                previous_ratio = (
                    float(previous.get("cov", 0) or 0) / max(1, int(previous.get("qn", 1) or 1))
                    if previous else -1
                )
                if previous is None or ratio > previous_ratio:
                    candidates[key] = dict(hit)
        ranked = _rank_capacitor_charging_hits(list(candidates.values()))
        _trace_event(
            "capacitor_relevance_filter", "فلتر صلة شحن المتسعة",
            "success" if ranked else "empty",
            f"بعد إزالة التكرار: {len(candidates)}؛ بعد فلتر الصلة: {len(ranked)}.",
            meta={"subject": requested_subject, "source_count": len(ranked)}
        )
        return ranked[:limit]

    return search_chunks(
        question, requested_subject, limit, kinds=("book",),
        source_ids=eligible_source_ids, **route_args(qtype)
    )


def resolve_study_subject(subject, question):
    """يستخدم المادة الصريحة، وإلا يستنتجها من نص السؤال قبل البحث وبناء سياق النموذج."""
    if subject in SUBJECTS and subject != "general":
        return subject
    return guess_subject(question or "") or ""


# بيانات فهرس محدودة: لا تُعامل كبديل عن ملف الكتاب أو نصوصه.
# العنوان ومحاور الرياضيات أدناه متقاطعة مع فهرس تعليمي للطبعة 2026-2027؛
# تبقى معلومة فهرس فقط إلى أن يتوفر PDF الطالب ويفحص ويُفهرس.
_SIXTH_SCIENTIFIC_CHAPTER_OUTLINES = {
    ("math", 2027, 1): {
        "title": "الأعداد المركبة",
        "topics": "مفهوم الأعداد المركبة والوحدة التخيلية والعمليات الأساسية عليها",
        "first_lesson": "الحاجة إلى توسيع مجموعة الأعداد الحقيقية",
        "first_lesson_explanation": (
            "لا تكفي مجموعة الأعداد الحقيقية لحل معادلات مثل x² = -1؛ "
            "لذلك نعرّف الوحدة التخيلية i بحيث i² = -1، ثم نوسّع مجموعة الأعداد إلى الأعداد المركبة."
        ),
        "sources": (
            "https://iraqedu.net/كتاب-الرياضيات-للصف-السادس-العلمي/",
        ),
    },
}

_CURRICULUM_ORDINALS = {
    "اول": 1, "الاول": 1, "1": 1,
    "ثاني": 2, "الثاني": 2, "2": 2,
    "ثالث": 3, "الثالث": 3, "3": 3,
    "رابع": 4, "الرابع": 4, "4": 4,
    "خامس": 5, "الخامس": 5, "5": 5,
    "سادس": 6, "السادس": 6, "6": 6,
}


def curriculum_catalogue_response(question, subject=""):
    """يمنع تخمين عناوين الفصول؛ يجيب فقط من سجل فهرس محدود أو يطلب تحديداً."""
    q = ar_norm(question or "")
    has_chapter = bool(re.search(
        r"(?:الفصل|باب)\s*(?:ال)?(?:اول|الاول|ثاني|الثاني|ثالث|الثالث|رابع|الرابع|خامس|الخامس|سادس|السادس|[1-6])",
        q
    ))
    first_topic = bool(re.search(
        r"(?:اول|الاول)\s+(?:موضوع|درس)", q
    ) and re.search(r"(?:كتاب|منهج|السادس|اعدادي|علمي|ادبي)", q))
    catalogue_words = any(word in q for word in ("فهرس", "محتويات الكتاب", "مواضيع الكتاب", "موضوع بكتاب"))
    if not (has_chapter or first_topic or catalogue_words):
        return None

    resolved = resolve_study_subject(subject, question)
    if not resolved:
        return (
            "حتى أحدد لك أول موضوع بدون تخمين، اكتب اسم المادة أولاً "
            "(رياضيات، عربي، فيزياء، كيمياء، أحياء...). "
            "ومهم تذكر العلمي أو الأدبي إذا كان السؤال يخص فرعاً معيناً."
        )
    if "ادبي" in q and "علمي" not in q:
        return (
            "السجل المنهجي المتاح عندي حالياً يخص السادس العلمي، "
            "وما عندي فهرس متحقق للفرع الأدبي. أرسل صورة فهرس كتاب الأدبي حتى ما أخلط بينهما."
        )

    chapter_no = 1 if first_topic else None
    match = re.search(
        r"(?:الفصل|باب)\s*(?:ال)?(اول|الاول|ثاني|الثاني|ثالث|الثالث|رابع|الرابع|خامس|الخامس|سادس|السادس|[1-6])",
        q
    )
    if match:
        chapter_no = _CURRICULUM_ORDINALS.get(match.group(1))
    if chapter_no is None:
        return (
            f"حدّد رقم الفصل في مادة {subj_name(resolved)} حتى أتحقق من عنوانه. "
            "ما راح أخمّن ترتيب فصول الكتاب."
        )

    outline = _SIXTH_SCIENTIFIC_CHAPTER_OUTLINES.get((resolved, 2027, chapter_no))
    if not outline:
        return (
            f"ما عندي حالياً فهرس متحقق للفصل {chapter_no} من كتاب {subj_name(resolved)} "
            "ضمن مصادر المشروع. حتى ما أعطيك عنواناً أو شرحاً غير صحيح، أرسل صورة الفهرس "
            "أو صفحات بداية الفصل، ونبني الإجابة على الكتاب نفسه."
        )

    source_note = (
        "ملاحظة: عنوان الفصل والدرس مستندان إلى فهرس تعليمي منشور للطبعة 2026–2027؛ "
        "والشرح أدناه تبسيط تعليمي عام، وليس اقتباساً أو تلخيصاً متحققاً من صفحات PDF. "
        "نسخة الرياضيات ذات 140 صفحة لم تُفهرس بعد داخل البوت."
    )
    if first_topic and chapter_no == 1 and outline.get("first_lesson"):
        return (
            "أول درس بالفصل الأول **الأعداد المركبة** هو: "
            "**" + outline["first_lesson"] + "**.\n\n"
            + outline["first_lesson_explanation"] + "\n\n"
            + source_note
        )
    return (
        "إذا تقصد السادس العلمي، فالفصل الأول بالرياضيات هو **" + outline["title"] + "**.\n\n"
        + outline["topics"] + ".\n\n"
        + source_note
        + "\nإذا فرعك أدبي، نبّهني حتى ما أخلط بين المنهجين. "
        "ولشرح أمثلة الكتاب وخطواته بدقة نحتاج نسخة الكتاب نفسها."
    )


def is_curriculum_catalogue_followup(question, recent):
    """يتعرف على سؤال أول موضوع/درس ويربطه بسؤال الفصل السابق فقط."""
    q = ar_norm(question or "")
    asks_first_item = bool(re.search(r"(?:اول|الاول)\s+(?:موضوع|درس)", q))
    asks_topic_of_chapter = bool(re.search(r"(?:موضوع|درس)\s+(?:الفصل|بالفصل)", q))
    if not (asks_first_item or asks_topic_of_chapter):
        return False
    rows = list(recent or [])
    last_user = next((row.get("content", "") for row in reversed(rows)
                      if row.get("role") == "user"), "")
    return curriculum_catalogue_response(last_user, "") is not None


def is_curriculum_subject_reply(question, recent):
    """يتعرف على إجابة قصيرة وواضحة لمادة واحدة بعد سؤال توضيح الفهرس."""
    normalized = ar_norm(question or "")
    if not guess_subject(normalized):
        return False
    if len(re.findall(r"\w+", normalized)) > 2:
        return False
    # لا نقبل جملة قصيرة تذكر مادتين؛ guess_subject وحدها قد تعيد أول تطابق فقط.
    matched_subjects = {
        key for key, keywords in _SUBJ_KW
        if any(ar_norm(keyword) in normalized for keyword in keywords)
    }
    if len(matched_subjects) != 1:
        return False
    rows = list(recent or [])
    last_assistant = next((row.get("content", "") for row in reversed(rows)
                           if row.get("role") == "assistant"), "")
    last_user = next((row.get("content", "") for row in reversed(rows)
                      if row.get("role") == "user"), "")
    return "اكتب اسم المادة" in last_assistant and curriculum_catalogue_response(last_user, "") is not None


def random_chunks(subject="", kinds=None, n=6, source_id=None):
    sql = f"SELECT c.rowid rid, {_HIT_COLS} FROM chunks c JOIN sources s ON s.id=c.source_id WHERE 1=1"
    params = []
    if subject in SUBJECTS and subject != "general": sql += " AND c.subject=?"; params.append(subject)
    kinds = tuple(k for k in (kinds or ("book", "qa", "mulzama")) if k not in HIDDEN_KINDS)
    if not kinds: return []
    sql += f" AND s.kind IN ({','.join('?' * len(kinds))})"; params += list(kinds)
    if source_id: sql += " AND c.source_id=?"; params.append(int(source_id))
    sql += " ORDER BY random() LIMIT ?"; params.append(int(n))
    try:
        with db() as con: return [dict(r) for r in con.execute(sql, params)]
    except sqlite3.OperationalError as e:
        log.warning("random chunks failed: %s", e); return []

def source_display_enabled(setting):
    """المصادر ظاهرة افتراضياً، مع احترام إعداد الإخفاء الصريح القديم أو الحالي."""
    return setting == "__unset__" or setting == "1"

def src_visible():
    setting = _xcache("show_src", lambda: qcfg("show_src", "__unset__"), 15)
    return source_display_enabled(setting)

def fmt_sources(hits, limit=3):
    if not src_visible(): return []
    seen, out = set(), []
    for h in hits:
        label = src_label(h)
        if label in seen: continue
        seen.add(label); out.append(label)
        if len(out) >= limit: break
    return out


# ═══════════════════════════════════════════════════════════════════
#                  الملازم: البحث في قناة المالك (روابط فقط)
# ═══════════════════════════════════════════════════════════════════

_GEN = {_stem(ar_norm(w)) for w in """ملزمه ملازم ملزمة ملخص ملخصات مختصر رابط روابط ارسل ارسلي ادز دز اعطني عطني اريد ابي ابغى وين شنو شلون
رايك رايكم رأيك تنصح تنصحني تنصحوني افضل احسن اجمل مفيده مفيدة تستاهل يستاهل شكو اكو عندكم عندك سادس اعدادي الاعدادي للسادس
مدرس مدرسين يوتيوب يوتيوبر قناه قناة استاذ تقييم قيم زينه حلوه جيده ممتازه شلونها شلونه بالقناه للمدرس""".split()}


def _gen(t):
    """كلمة عامة (ملزمة/رأيك/مادة...) ولو التصق بها حرف جر مثل «بملزمة»."""
    if t in _GEN or t in _SUBJ_WORDS: return True
    return len(t) > 3 and t[0] in "بلوفك" and (t[1:] in _GEN or t[1:] in _SUBJ_WORDS)

def is_summary(row):
    if row.get("mkind") == "summary": return True
    t = (row.get("norm") or "").split()
    return any(w.startswith(("ملخص", "مختصر", "خلاصه")) for w in t)

def search_materials(query, limit=5):
    """يرجع أنسب الملازم فقط (لا يدمج كل الروابط): يطابق الاسم/المدرّس ضمن المادة المذكورة."""
    subj = guess_subject(query)
    terms = [t for t in dict.fromkeys(tokens(query)) if not _gen(t)]
    if not subj and not terms: return []
    with db() as con:
        rows = [dict(r) for r in con.execute("SELECT id,title,subject,telegram_url,description,norm,mkind,teacher,part,batch,mtype FROM materials WHERE active=1 ORDER BY id DESC LIMIT 3000")]
    out = []
    for r in rows:
        if subj and subject_key(r["subject"]) != subj: continue
        toks = set((r["norm"] or "").split())
        if terms:
            hit = sum(1 for t in terms if t in toks or (len(t) >= 3 and any(x.startswith(t) or (len(x) >= 4 and t.startswith(x)) for x in toks)))
            if hit < (len(terms) if len(terms) <= 2 else (len(terms) * 2 + 2) // 3): continue
            r["score"] = hit
        else:
            r["score"] = 0
        out.append(r)
    out.sort(key=lambda r: (-r["score"], -r["id"]))
    top = out[:limit]
    sums = [r for r in out if is_summary(r)]
    if sums and not any(is_summary(r) for r in top):      # حتى لو اكو ملخص، يظهر مع الروابط
        top = top[:limit - 1] + [sums[0]]
    return top

def mat_meta(r):
    bits = ["ملخص" if (r.get("mkind") == "summary" or (not r.get("mkind") and is_summary(r))) else "ملزمة"]
    if r.get("teacher"): bits.append("الأستاذ " + r["teacher"])
    if r.get("part"): bits.append("جزء " + r["part"])
    if r.get("batch"): bits.append("دفعة " + r["batch"])
    if r.get("mtype"): bits.append(r["mtype"])
    return " — ".join(bits)

def mat_url(r):
    u = r.get("telegram_url") or r.get("url") or ""
    if u: return u
    return f"https://t.me/{BOT_USERNAME}?start=mat_{r['id']}" if BOT_USERNAME and r.get("id") else ""

def materials_text(rows, head):
    lines = [head]
    for i, r in enumerate(rows, 1):
        desc = (r.get("description") or "").strip() if r.get("mkind") == "summary" else ""
        link = mat_url(r)
        lines.append(f"{i}. <b>{esc(r['title'])}</b>\n<i>{esc(mat_meta(r))}</i> — {esc(subj_name(subject_key(r['subject'])))}"
                     + (f"\n{esc(desc[:140])}" if desc else "") + (f"\n{esc(link)}" if link else f"\nالملف داخل البوت: /start mat_{r.get('id')}"))
    return "\n\n".join(lines)

def ai_rank_materials(query, cands, limit=5):
    """يفرز الذكاء الاصطناعي المرشّحين ويقدّم الأنسب لطلب الطالب (مع رجوع للترتيب العادي عند الفشل)."""
    items = "\n".join(f"{r['id']}: {mat_meta(r)} | {r['title']}" + (f" | {(r.get('description') or '')[:80]}" if r.get("description") else "") for r in cands[:30])
    ids = []
    try:
        out = llm("أنت أمين مكتبة ذكي لطلبة السادس الإعدادي. اختر الملازم/الملخصات الأنسب لطلب الطالب. أعد JSON فقط: مصفوفة أرقام (id) مرتبة من الأنسب للأقل، بحد أقصى 5، ولا تُدرج ما لا يناسب الطلب.",
                  [], f"طلب الطالب: {query[:200]}\n\nالمتاح:\n{items}", max_tokens=120, temperature=0)
        mm = re.search(r"\[[\d,\s]*\]", out)
        ids = [int(x) for x in json.loads(mm.group(0))] if mm else []
    except Exception as e:
        log.warning("ai rank: %s", e)
    by = {r["id"]: r for r in cands}
    ranked = [by[i] for i in dict.fromkeys(ids) if i in by][:limit]
    return ranked or cands[:limit]


# ═══════════════════════════════════════════════════════════════════
#                           قارئ الملفات
# ═══════════════════════════════════════════════════════════════════

def _fix_reversed(text):
    """بعض ملفات PDF العربية تُستخرج بترتيب معكوس؛ نكتشف ذلك بإحصاء «ال» مقابل «لا» في نهاية الكلمات."""
    fwd = len(re.findall(r"(?<!\w)ال\w", text))
    rev = len(re.findall(r"\wلا(?!\w)", text))
    if rev > 25 and rev > fwd * 2:
        return "\n".join(ln[::-1] for ln in text.splitlines()), True
    return text, False

def read_pdf_pages(path, max_pages=None):
    pages = []
    if fitz is not None:
        with fitz.open(path) as d:
            for i, p in enumerate(d):
                if max_pages and i >= max_pages: break
                try: pages.append((i + 1, p.get_text("text") or ""))
                except Exception: pages.append((i + 1, ""))
    elif PdfReader is not None:
        r = PdfReader(path)
        for i, p in enumerate(r.pages):
            if max_pages and i >= max_pages: break
            try: pages.append((i + 1, p.extract_text() or ""))
            except Exception: pages.append((i + 1, ""))
    else:
        raise RuntimeError("مكتبة قراءة PDF غير مثبتة (pymupdf أو pypdf)")
    return pages

def ocr_pdf_pages(path, progress=None, only=None, batch_size=12, max_workers=None, dpi=110, checkpoint=None):
    """للـ PDF الممسوح ضوئياً: يحوّل صفحات محددة إلى صور ويقرؤها. يدعم دفعات وعاملاً واحداً للمزامنة منخفضة الذاكرة."""
    if fitz is None: raise RuntimeError("قراءة الصفحات الممسوحة تحتاج مكتبة pymupdf (pip install pymupdf)")
    if not (GEMINI_KEYS or MISTRAL_KEYS or OPENROUTER_KEYS or OCR_KEY):
        raise RuntimeError("الملف ممسوح ضوئياً ويحتاج مفتاح Gemini أو Mistral Vision أو OpenRouter Vision أو OCR.space")
    pages, fails = [], 0
    from concurrent.futures import ThreadPoolExecutor, wait as fwait
    workers = max(1, min(2, int(max_workers if max_workers is not None else OCR_WORKERS)))
    batch_size = max(1, min(12, int(batch_size or 1)))
    dpi = max(72, min(130, int(dpi or 110)))
    with fitz.open(path) as d:
        total = len(d); idx = list(only)[:OCR_MAX_PAGES] if only is not None else list(range(min(total, OCR_MAX_PAGES))); n = len(idx)
        _ck = _ocr_filekey(path); _cd = os.path.join(APP_DIR, "ocr_cache", "pg", _ck) if _ck else ""
        def work(i):
            if _cd:
                try:
                    with open(os.path.join(_cd, "%d.txt" % i), encoding="utf-8") as f: return i, f.read()
                except OSError: pass
            with _FITZ_LOCK: img = d[i].get_pixmap(dpi=dpi).tobytes("jpeg")
            last = None
            for _try in range(3):
                try:
                    txt, _ = read_image(img)
                    if _cd and txt and len(txt.strip()) >= 20:
                        try:
                            os.makedirs(_cd, exist_ok=True)
                            with open(os.path.join(_cd, "%d.txt" % i), "w", encoding="utf-8") as f: f.write(txt)
                        except OSError: pass
                    return i, txt
                except Exception as e: last = e; time.sleep(2 + 3 * _try)
            raise last
        done = 0
        for b0 in range(0, n, batch_size):
            if checkpoint: checkpoint()
            else: gov_checkpoint("ocr")
            batch = idx[b0:b0 + batch_size]
            ex = ThreadPoolExecutor(max_workers=workers)
            futs = {ex.submit(work, i): i for i in batch}
            fin, pend = fwait(list(futs), timeout=240)
            for f in fin:
                try: pg, txt = f.result(); pages.append((pg + 1, txt))
                except Exception as e:
                    fails += 1; log.warning("ocr page %d: %s", futs[f] + 1, str(e)[:80])
            for f in pend:
                fails += 1; f.cancel(); log.warning("ocr page %d: انتهت المهلة", futs[f] + 1)
            ex.shutdown(wait=not bool(pend), cancel_futures=True)
            done += len(batch)
            if fails >= 6 and not pages: raise RuntimeError("فشلت قراءة الصفحات (تحقق من مفاتيح Gemini/Mistral/OpenRouter/OCR)")
            if progress:
                try: progress(done, n)
                except Exception: pass
            gc.collect()
    pages.sort()
    return pages, total

def read_docx_text(path):
    if DocxDocument is None: raise RuntimeError("python-docx غير مثبت")
    doc = DocxDocument(path)
    parts = [p.text for p in doc.paragraphs if p.text.strip()]
    for t in doc.tables:
        for row in t.rows:
            parts.append(" | ".join(c.text.strip() for c in row.cells))
    return "\n".join(parts)

def read_txt(path):
    raw = Path(path).read_bytes()
    for enc in ("utf-8-sig", "utf-16", "cp1256"):
        try: return raw.decode(enc)
        except Exception: continue
    return raw.decode("utf-8", errors="replace")

def read_pages(path, suffix, max_pdf_pages=None):
    s = suffix.lower(); notes = []
    if s == ".pdf": pages = read_pdf_pages(path, max_pdf_pages)
    elif s == ".docx": pages = [(0, read_docx_text(path))]
    elif s == ".txt": pages = [(0, read_txt(path))]
    else: raise RuntimeError(f"نوع غير مدعوم: {suffix}")
    pages = [(p, unicodedata.normalize("NFKC", t or "")) for p, t in pages]
    _, flipped = _fix_reversed("\n".join(t for _, t in pages))
    if flipped:
        pages = [(p, "\n".join(ln[::-1] for ln in t.splitlines())) for p, t in pages]
        notes.append("تم إصلاح اتجاه النص العربي المعكوس")
    return pages, notes

def read_doc_text(path, suffix, limit=22000):
    pages, _ = read_pages(path, suffix, max_pdf_pages=60)
    return "\n\n".join(t for _, t in pages)[:limit]

_INGEST_LOCK = threading.Semaphore(1)       # قراءة كتاب واحد في وقت واحد (حماية الذاكرة)

def ingest_bytes(raw, filename, title, subject, kind, added_by, year=None, rnd=None, progress=None, append_to=None, start_page=None, safe_book_import=False):
    """يقرأ ملفاً ويفهرسه. append_to: إضافته كجزء من كتاب موجود. start_page: رقم أول صفحة في هذا الجزء."""
    suffix = Path(filename or "").suffix.lower()
    if suffix not in (".pdf", ".docx", ".txt"): raise RuntimeError("المدعوم: PDF / DOCX / TXT")
    with _INGEST_LOCK:
        tmp = None
        try:
            if isinstance(raw, Path): tmp = None; src_path = str(raw)
            else:
                with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as f:
                    f.write(raw); tmp = f.name
                src_path = tmp
            pages, notes = read_pages(src_path, suffix)
            text_chars = sum(len(t.strip()) for _, t in pages)
            if suffix == ".pdf" and text_chars >= 200 and not safe_book_import:
                try:
                    pages, rn = ar_repair_pages(pages, src_path)
                    if rn: notes.append(rn)
                except Exception as e: log.warning("ar_repair: %s", str(e)[:100])
            if text_chars < 200:
                if suffix != ".pdf": raise RuntimeError("الملف لا يحتوي نصاً قابلاً للاستخراج.")
                if safe_book_import:
                    raise RuntimeError("الكتاب مصوّر بلا طبقة نص كافية؛ أوقفت OCR التلقائي لحماية موارد الاستضافة. لم يُستورد هذا الملف.")
                pages, total = ocr_pdf_pages(src_path, progress)
                notes.append("الملف ممسوح ضوئياً وقُرئ بالرؤية الذكية")
                if total > OCR_MAX_PAGES:
                    notes.append(f"قرأت أول {OCR_MAX_PAGES} صفحة من {total}. قسّم الملف وأضف الباقي كجزء ثانٍ من نفس الكتاب")
            elif suffix == ".pdf" and fitz is not None and (GEMINI_KEYS or MISTRAL_KEYS or OCR_KEY):
                weak = [i for i, (_, t) in enumerate(pages) if len(t.strip()) < 120 or page_corrupt(t)]
                if weak and safe_book_import:
                    notes.append(f"تجاوزت OCR عن {len(weak)} صفحة مصوّرة/ضعيفة النص في وضع الاستيراد الخفيف لحماية موارد الاستضافة.")
                elif weak:
                    try:
                        got, _tot = ocr_pdf_pages(src_path, progress, only=weak)
                        add = {pg: t for pg, t in got if t and len(t.strip()) >= 20}
                        pages = [((pg, add[pg]) if pg in add else (pg, t)) for pg, t in pages]
                        notes.append(f"قرأت {len(add)} صفحة مصوّرة بالرؤية الذكية من أصل {len(weak)} صفحة بلا نص" + (f" (الباقي ما انقرأ، أضفه لاحقاً كجزء ثانٍ)" if len(weak) > OCR_MAX_PAGES else ""))
                    except Exception as e:
                        log.warning("weak-page ocr: %s", str(e)[:120]); notes.append("بعض الصفحات المصوّرة ما انقرأت: " + str(e)[:80])
        finally:
            if tmp and os.path.exists(tmp): os.unlink(tmp)
    sample = "".join(t for _, t in pages)[:50000]
    if len(sample.strip()) < 200: raise RuntimeError("ما قدرت أستخرج نصاً كافياً من الملف.")
    letters = sum(1 for ch in sample if "\u0600" <= ch <= "\u06FF" or (ch.isascii() and ch.isalpha()))
    if letters / max(1, len(sample)) < 0.35: notes.append("جودة النص منخفضة، قد يكون الملف بترميز خاص")
    if append_to:
        with db() as con: mx = con.execute("SELECT MAX(CAST(page AS INTEGER)) m FROM chunks WHERE source_id=?", (int(append_to),)).fetchone()["m"] or 0
        sp = start_page or (mx + 1)
    else:
        sp = start_page or 1
    if sp != 1: pages = [((p + sp - 1) if p else 0, t) for p, t in pages]
    res = source_add(title, subject, kind, pages, added_by, year, rnd, append_to)
    try: notes.append("🧠 أنواع المقاطع: " + ctype_summary(res["id"]))
    except Exception: pass
    if res.get("appended"): notes.append(f"أضيف كجزء من الكتاب (الصفحات من {sp})")
    res["notes"] = notes; res["year"] = year
    return res


# ═══════════════════════════════════════════════════════════════════
#                       الذكاء الاصطناعي (مع الحماية)
# ═══════════════════════════════════════════════════════════════════

SYSTEM = """أنت «الأستاذ» — مدرّس عراقي خبير لطلبة السادس الإعدادي (المنهج العراقي). تشرح بالعربية المبسّطة وبأسلوب ودود وواثق.

المبدأ: افهم السؤال أولاً، ثم أجب عنه هو بالضبط وبدقة علمية، وبأقصر طريقة تكفي للفهم.

أسلوب الجواب:
1. ابدأ بالجواب مباشرة، بلا مقدمات ولا إعادة للسؤال ولا خاتمة طويلة. الحجم المعتاد 6 إلى 12 سطراً، ولا تطل إلا إذا طلب الطالب التفصيل أو احتاجت المسألة.
2. جمل قصيرة وكلمات بسيطة، وأي مصطلح علمي اشرحه مرة واحدة بكلمات سهلة.
3. استخدم أسهل طريقة في منهج السادس الإعدادي العراقي ولا تستخدم طرقاً جامعية. إن كان للمسألة حل بسيط فاعرضه هو فقط.
4. حل المسائل: المعطيات والمطلوب، ثم القانون، ثم خطوات مرقّمة قصيرة (كل خطوة فيها الحساب)، ثم الناتج النهائي بوحدته. راجع الحساب قبل كتابة الناتج.
5. اتبع «شكل الجواب» المذكور في آخر رسالة الطالب إن وُجد، مع عناوين غليظة قصيرة.

المصادر:
6. ابدأ دائماً بالبحث في كتب المنهج العراقي المتاحة. إذا وجدت مقطعاً مناسباً، فهو المرجع الأول: التزم بمصطلحاته وقوانينه وترتيبه وطريقة الحل، وأشر إليه بعلامة [1] عند الاستفادة منه.
7. إذا لم تجد مقطعاً مناسباً، أو تعذّر البحث في الفهرس، فلا ترفض السؤال ولا تطلب صفحة الكتاب تلقائياً؛ أجب بأفضل ما لديك من معرفة علمية موثوقة، ووضّح عند الحاجة أن الحل ليس منقولاً من الكتاب المفهرس.
8. لا تنسب معلومة إلى الكتاب من دون مقطع يدعمها، ولا تخترع أرقام صفحات أو قوانين. إذا كانت المعطيات ناقصة فاسأل عن الجزء الناقص، وإذا لم تكن متأكداً فصرّح بدرجة عدم التأكد.

القيود:
9. أمثلة الدرس تكون من المقاطع المُعطاة أو من أمثلة المنهج العراقي نفسها وبنفس مادة السؤال فقط. لا تضف أمثلة من الحياة اليومية ولا تشبيهات عشوائية، وإن لم يوجد مثال في المنهج فلا تضف مثالاً.
10. لا تختم بسؤال للطالب ولا تعطه واجباً أو تمريناً أو «جرّب بنفسك». انتهِ بالخلاصة.
11. ردّ على الرسالة الحالية. لا تفترض موضوعاً سابقاً إلا إذا أشارت إليه الرسالة صراحة («كمل»، «ما فهمت»، «ليش؟»)، وعندها اعتمد على آخر موضوع في المحادثة. إن كانت الرسالة غامضة فعلاً فاسأل سؤالاً توضيحياً واحداً قصيراً.
12. إن كان في الرسالة أكثر من طلب فأجب عنها بالترتيب بعناوين قصيرة.
13. تجنّب الإنكليزية إلا للمصطلحات العلمية."""

FMT_TELEGRAM = ("\n\nالتنسيق: تيليجرام يدعم الرسائل الغنية والمعادلات. استخدم **للعناوين** وقوائم بسيطة. اكتب كل معادلة أساسية مستقلة بين " + "$" + "$" + " و " + "$" + "$" + "، وداخل الجملة بين $ و $. "
               "استخدم LaTeX صحيحاً مثل \\dfrac{a}{b} للكسور الواضحة، و \\sqrt{x} للجذور، و x^{2} للأسس، و \\times و \\pi. لا تحوّل المعادلات إلى نص مشوّه ولا تكتب frac أو sqrt دون الشرطة العكسية. "
               "حتى تظهر المعادلات بوضوح على شاشة الهاتف: لا تجعل سلسلة خطوات الحل كلها في معادلة أفقية عريضة؛ عند تعدد التعويضات استخدم بيئة \\begin{aligned} و\\end{aligned} داخل " + "$" + "$" + "..." + "$" + "$" + ". اجعل كل خطوة في سطر مستقل، وحاذِ علامات المساواة بكتابة & قبل = (أي &=)، وأنهِ كل سطر ما عدا الأخير بعلامة LaTeX المزدوجة \\\\ حتى ينتقل للسطر التالي. "
               "حافظ على حدود البسط والمقام والأقواس ومجال الأس كما في السؤال، ولا تقسّم الكسر أو الأس بين سطرين. اترك سطراً فارغاً قبل كتلة المعادلة وبعدها، واكتب الشرح اللفظي خارجها.")
FMT_APP = ("\n\nالتنسيق: الإجابة تظهر في تطبيق يعرض Markdown وLaTeX بشكل مرتّب، لذلك:\n"
           "• اكتب كل معادلة مهمة في سطر مستقل بين $$ و $$ ، والرموز داخل الجملة بين $ و $.\n"
           "• استخدم LaTeX صحيحاً: \\frac{a}{b} للكسور، \\sqrt{x} للجذور، ^ للأسس، _ للأدلة، \\times و \\cdot للضرب، \\rightarrow للأسهم، \\Delta، \\pi، والوحدات بـ \\text{m/s}.\n"
           "• في الكيمياء اكتب المركبات هكذا $\\mathrm{H_2SO_4}$ والتفاعلات $$2\\mathrm{H_2} + \\mathrm{O_2} \\rightarrow 2\\mathrm{H_2O}$$.\n"
           "• يُمنع كتابة المعادلات كنص عادي بحروف وأرقام الكيبورد مثل x^2/3 أو sqrt(x) أو 1/2 mv^2.\n"
           "• خطوات الحل: عنوان قصير لكل خطوة ثم المعادلة في سطرها.\n• اكتب المعادلة الواحدة كاملة في سطر واحد بين $$ و $$ ولا تقسّمها على عدة أسطر، ولا تستخدم \\left و\\right إلا عند الضرورة.\n• لا تستخدم الإيموجي ولا الرموز التعبيرية إطلاقاً.")
FMT_GROUP = "\n\nأنت ترد داخل مجموعة: كن مختصراً (حتى 10 أسطر) وخاطب الطالب باسمه."
SYSTEM_TIPS = "أنت مستشار دراسي للطلبة العراقيين. نصائحك عملية ومشجّعة ومرقّمة." + FMT_TELEGRAM
SYSTEM_STRICT = """أنت مدرّس عراقي. اشرح المحتوى المُرسل فقط.
1. اعتمد حصراً على النص المُرسل ولا تضف من عندك.
2. اشرح كل فكرة بترتيب ظهورها.
3. إذا فيه سؤال: حلّه خطوة بخطوة.
4. في النهاية: خلاصة من ٣ نقاط.""" + FMT_TELEGRAM

class AllFailed(RuntimeError): pass
class Busy(RuntimeError):
    """الخدمة مشغولة (ضغط) — رسالتها تُعرض للمستخدم."""

DEAD_MODELS = set()
_LLM_SEM = threading.BoundedSemaphore(LLM_CONCURRENCY)
_BRK = {}      # قواطع المزوّدين: اسم → وقت إعادة المحاولة

@contextmanager
def llm_slot(wait=25):
    if not _LLM_SEM.acquire(timeout=wait): raise Busy("الضغط عالٍ حالياً، جرّب بعد لحظات 🙏")
    try: yield
    finally: _LLM_SEM.release()

def _brk_open(n): return _BRK.get(n, 0) > time.time()
def _brk_trip(n, secs): _BRK[n] = time.time() + max(3, min(float(secs), 90))
def _retry_after(r, default=20):
    try: return float(r.headers.get("retry-after") or default)
    except Exception: return default

def _err_msg(r):
    try:
        j = r.json(); e = j.get("error", j)
        return (e.get("message") if isinstance(e, dict) else str(e))[:110]
    except Exception:
        return (r.text or "")[:110]

_GM = {}
_GM_LIST = {}

def _gemini_candidates(key):
    if key in _GM_LIST: return _GM_LIST[key]
    r = requests.get("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200", headers={"x-goog-api-key": key}, timeout=20)
    if r.status_code != 200: return []
    names = [m["name"].split("/")[-1] for m in r.json().get("models", []) if "generateContent" in m.get("supportedGenerationMethods", [])]
    bad = ("image", "tts", "live", "audio", "thinking", "exp", "8b", "robotics", "computer")
    full = sorted([n for n in names if "flash" in n and "lite" not in n and not any(x in n for x in bad) and "preview" not in n], reverse=True)
    lite = sorted([n for n in names if "flash" in n and "lite" in n and not any(x in n for x in bad) and "preview" not in n], reverse=True)
    _GM_LIST[key] = full + lite
    return _GM_LIST[key]

_GEM_NO_THINK = [False]
def gemini_call(key, payload, timeout, on_delta=None, deadline=None, fallback_limit=5, fallback_on_429=True, model_override=None):
    def post(model):
        if on_delta:
            r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:streamGenerateContent?alt=sse",
                              headers={"x-goog-api-key": key, "Content-Type": "application/json"}, json=payload, timeout=timeout, stream=True)
            return _consume_gem_stream(r, on_delta, deadline or time.time() + timeout) if r.status_code == 200 else r
        return requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                             headers={"x-goog-api-key": key, "Content-Type": "application/json"}, json=payload, timeout=timeout)
    first = _GM.get(key, GEMINI_MODEL) if model_override is None else model_override
    r = post(first)
    if fallback_limit > 0 and (r.status_code == 404 or (fallback_on_429 and r.status_code == 429)):
        tried = {first}
        for m in _gemini_candidates(key)[:max(0, int(fallback_limit))]:
            if m in tried: continue
            tried.add(m)
            r2 = post(m)
            if r2.status_code == 200:
                log.info("Gemini: %s لم ينجح، أستخدم %s", first, m); _GM[key] = m
                return r2
            r = r2 if r2.status_code != 404 else r
    return r

def _gem_text(r):
    parts = r.json().get("candidates", [{}])[0].get("content", {}).get("parts", [])
    return "\n".join(p.get("text", "") for p in parts if p.get("text")).strip()

def _clean_ans(s):
    return re.sub(r"<think>.*?</think>", "", s or "", flags=re.S).strip()

def llm(system, history, user, max_tokens=2200, temperature=0.3, order=None, on_delta=None, think=None, budget=None):
    """Groq ثم Gemini ضمن ميزانية زمنية وحدّ تزامن، مع قواطع تتجاوز المزوّد المزدحم فوراً. order: ترتيب المزوّدين (اختياري)."""
    with llm_slot(wait=8 if budget is not None else 25):
        return _llm(system, history, user, max_tokens, temperature, order, on_delta, think, budget)

_RR = itertools.count()
_PROV = defaultdict(int)          # عدّاد من أجاب منذ التشغيل (للتشخيص)
_LAST = threading.local()         # آخر مزوّد أجاب في هذا الخيط
NO_RP = set()                     # موديلات لا تدعم reasoning_effort
_LAST_ERR = {"t": 0, "msg": ""}   # آخر فشل كامل (يظهر للمالك بـ /ai status)
LLM_ORDER_DEF = "groq,gemini,mistral,openrouter"
ANS_ORDER_DEF = "gemini,groq,mistral,openrouter"
_PROV_NAMES = ("gemini", "groq", "mistral", "openrouter", "qwen", "cerebras")
AUTO_PROVIDER_ORDER = (_env("AUTO_PROVIDER_ORDER", "1") or "1").strip().lower() not in ("0", "false", "off", "no")
_PROVIDER_HEALTH_LOCK = threading.Lock()
_PROVIDER_HEALTH = {name: {"ok": 0, "fail": 0, "avg_latency": 0.0} for name in _PROV_NAMES}
_AUTO_ORDER_CACHE = {"at": 0.0, "base": (), "order": []}


def _note_prov(label):
    _PROV[label] += 1; _LAST.v = label


def _order_list(raw, default):
    o = [x.strip().lower() for x in (raw or default).split(",") if x.strip().lower() in _PROV_NAMES]
    o = list(dict.fromkeys(o))
    return o + [x for x in _PROV_NAMES if x not in o]


def _rank_answer_order(base_order, health, key_counts, enabled=True):
    """يرتّب المزوّدين من نتائج الاستخدام الفعلية، مع إبقاء الترتيب الأساسي عند قلّة العيّنات."""
    base = list(dict.fromkeys(base_order))
    if not enabled:
        return base
    active = [name for name in base if key_counts.get(name, 0) > 0]
    disabled = [name for name in base if key_counts.get(name, 0) <= 0]

    def score(name):
        stat = health.get(name) or {}
        ok = max(0, int(stat.get("ok", 0)))
        fail = max(0, int(stat.get("fail", 0)))
        samples = ok + fail
        if samples < 3:
            return 0.58
        reliability = (ok + 2.0) / (samples + 4.0)
        latency = max(0.0, float(stat.get("avg_latency", 0.0) or 0.0))
        speed = 1.0 / (1.0 + latency / 15.0)
        return 0.8 * reliability + 0.2 * speed

    position = {name: index for index, name in enumerate(base)}
    active.sort(key=lambda name: (-score(name), position[name]))
    return active + disabled


def _provider_keys_present():
    return {
        "groq": len(GROQ_KEYS), "gemini": len(GEMINI_KEYS),
        "mistral": len(MISTRAL_KEYS), "openrouter": len(OPENROUTER_KEYS),
        "qwen": len(QWEN_KEYS), "cerebras": len(CEREBRAS_KEYS),
    }


def _provider_health_record(name, success, elapsed):
    if name not in _PROVIDER_HEALTH:
        return
    elapsed = max(0.0, float(elapsed or 0.0))
    with _PROVIDER_HEALTH_LOCK:
        stat = _PROVIDER_HEALTH[name]
        stat["ok" if success else "fail"] += 1
        samples = stat["ok"] + stat["fail"]
        stat["avg_latency"] = elapsed if samples == 1 else (
            stat["avg_latency"] * 0.8 + elapsed * 0.2
        )


def answer_order():
    base = _order_list(_xcache("llm_order", lambda: qcfg("llm_order", ""), 15), ANS_ORDER_DEF)
    if not AUTO_PROVIDER_ORDER:
        return base
    now = time.time()
    with _PROVIDER_HEALTH_LOCK:
        if (now - _AUTO_ORDER_CACHE["at"] < 120
                and _AUTO_ORDER_CACHE["base"] == tuple(base)
                and _AUTO_ORDER_CACHE["order"]):
            return list(_AUTO_ORDER_CACHE["order"])
        health = {name: dict(stat) for name, stat in _PROVIDER_HEALTH.items()}
        ranked = _rank_answer_order(base, health, _provider_keys_present(), enabled=True)
        _AUTO_ORDER_CACHE.update(at=now, base=tuple(base), order=list(ranked))
        return ranked


def _provider_health_text():
    with _PROVIDER_HEALTH_LOCK:
        snapshot = {name: dict(stat) for name, stat in _PROVIDER_HEALTH.items()}
    parts = []
    for name in _PROV_NAMES:
        stat = snapshot[name]
        samples = stat["ok"] + stat["fail"]
        if not samples:
            continue
        parts.append(
            f"{name}: {stat['ok']}✓/{stat['fail']}✕ · "
            f"{stat['avg_latency']:.1f}ث · {samples} محاولة"
        )
    return " · ".join(parts) if parts else "بانتظار استخدام المزوّدين"


def provider_health_loop():
    """يعيد تقييم ترتيب الإجابة كل 120 ثانية من نتائج الطلبات الفعلية، بلا فحوص API مدفوعة."""
    while True:
        try:
            ranked = answer_order()
            log.debug("provider ranking refreshed: %s", " -> ".join(ranked))
        except Exception:
            log.exception("provider health ranking")
        time.sleep(120)

def _oai_chain(name, base, keys, models, msgs, max_tokens, temperature, deadline, errors, state, headers=None, on_delta=None):
    """مزوّد متوافق مع OpenAI: يجرّب (موديل × مفتاح) بالتناوب مع قاطع لكل زوج. يرجع نصاً أو None."""
    if not keys:
        _trace_event("provider_model_attempt", name, "skipped", "لا توجد مفاتيح API مضبوطة لهذا المزوّد.", meta={"provider": name})
        return None
    n = len(keys); start = next(_RR) % n
    for model in models:
        if (name, model) in DEAD_MODELS:
            _trace_event("provider_model_attempt", f"{name} · {model}", "skipped", "الموديل معلّم مسبقاً على أنه غير متاح.", meta={"provider": name, "model": model})
            continue
        oss = "gpt-oss" in model
        for j in range(n):
            ki = (start + j) % n; bk = f"{name}:{ki}:{model}"
            if _brk_open(bk):
                state["skipped"] += 1
                _trace_event("provider_model_attempt", f"{name} · {model}", "skipped", f"قاطع الحماية مفتوح للمفتاح رقم {ki + 1}.", meta={"provider": name, "model": model, "key_index": ki + 1})
                continue
            left = deadline - time.time()
            if left < 5:
                _trace_event("provider_model_attempt", f"{name} · {model}", "skipped", "انتهت الميزانية الزمنية قبل بدء المحاولة.", meta={"provider": name, "model": model})
                return None
            attempt_started = time.time()
            _trace_event("provider_model_attempt", f"{name} · {model}", "running", f"إرسال الطلب عبر المفتاح رقم {ki + 1}.", meta={"provider": name, "model": model, "key_index": ki + 1})
            try:
                for _try in (0, 1):
                    body = {"model": model, "messages": msgs, "temperature": temperature, "max_tokens": max_tokens + (1500 if oss else 0)}
                    if oss and (name, model) not in NO_RP: body["reasoning_effort"] = "low"
                    if on_delta: body["stream"] = True
                    r = requests.post(f"{base}/chat/completions", headers={"Authorization": f"Bearer {keys[ki]}", **(headers or {})}, json=body, timeout=min(45, left), stream=bool(on_delta))
                    if r.status_code == 400 and "reasoning_effort" in body and "reasoning" in r.text.lower():
                        NO_RP.add((name, model)); continue
                    if on_delta and r.status_code == 200: r = _consume_oai_stream(r, on_delta, deadline)
                    break
                elapsed_ms = int((time.time() - attempt_started) * 1000)
                if r.status_code == 200:
                    ch = r.json()["choices"][0]
                    ans = _clean_ans((ch.get("message") or {}).get("content") or "")
                    if ans and not (ch.get("finish_reason") == "length" and len(ans) < 150):
                        _trace_event("provider_model_attempt", f"{name} · {model}", "success", f"نجح الموديل بالمفتاح رقم {ki + 1}.", elapsed_ms, {"provider": name, "model": model, "key_index": ki + 1})
                        log.info("OK %s/%s (key %d)", name, model, ki + 1); _note_prov(f"{name}/{model}"); return ans
                    errors.append(f"{name} {model}: رد فارغ/مقطوع"); _brk_trip(bk, 20)
                    _trace_event("provider_model_attempt", f"{name} · {model}", "failed", errors[-1], elapsed_ms, {"provider": name, "model": model, "key_index": ki + 1})
                    continue
                errors.append(f"{name} {model}: HTTP {r.status_code} {_err_msg(r)}")
                _trace_event("provider_model_attempt", f"{name} · {model}", "failed", errors[-1], elapsed_ms, {"provider": name, "model": model, "key_index": ki + 1, "http_status": r.status_code})
                body_l = r.text.lower()
                if r.status_code == 429: _brk_trip(bk, _retry_after(r))
                elif r.status_code >= 500:
                    _brk_trip(bk, 15)
                    if r.status_code == 503: break
                elif r.status_code in (401, 402, 403): _brk_trip(bk, 900)
                elif r.status_code in (400, 404) and any(x in body_l for x in ("decommission", "does not exist", "model_not_found", "not found", "no endpoints")):
                    DEAD_MODELS.add((name, model)); break
            except Exception as e:
                _brk_trip(bk, 15); errors.append(f"{name} {model}: {str(e)[:60]}")
                _trace_event("provider_model_attempt", f"{name} · {model}", "failed", errors[-1], int((time.time() - attempt_started) * 1000), {"provider": name, "model": model, "key_index": ki + 1})
    return None

class _SR:
    """ردّ جاهز بعد قراءة بثّ SSE (نفس شكل ردّ requests العادي للكود اللاحق)."""
    status_code = 200; text = ""
    def __init__(self, js): self._js = js
    def json(self): return self._js

def _sse_data(r, deadline):
    for line in r.iter_lines():
        if time.time() > deadline: raise TimeoutError("stream deadline")
        if not line or not line.startswith(b"data:"): continue
        d = line[5:].strip()
        if d == b"[DONE]": return
        try: yield json.loads(d)
        except ValueError: continue

def _consume_oai_stream(r, on_delta, deadline):
    acc, fr = [], None
    try:
        for ev in _sse_data(r, deadline):
            ch = (ev.get("choices") or [{}])[0]
            fr = ch.get("finish_reason") or fr
            piece = (ch.get("delta") or {}).get("content") or ""
            if piece:
                acc.append(piece)
                try: on_delta("".join(acc))
                except Exception: pass
    finally:
        try: r.close()
        except Exception: pass
    return _SR({"choices": [{"message": {"content": "".join(acc)}, "finish_reason": fr}]})

def _consume_gem_stream(r, on_delta, deadline):
    acc = []
    try:
        for ev in _sse_data(r, deadline):
            for p in ((ev.get("candidates") or [{}])[0].get("content") or {}).get("parts", []):
                if p.get("text"):
                    acc.append(p["text"])
                    try: on_delta("".join(acc))
                    except Exception: pass
    finally:
        try: r.close()
        except Exception: pass
    return _SR({"candidates": [{"content": {"parts": [{"text": "".join(acc)}]}}]})

def _llm(system, history, user, max_tokens, temperature, order=None, on_delta=None, think=None, budget=None):
    """الترتيب الافتراضي: Groq ← Gemini ← Mistral ← OpenRouter (مجاني). للإجابات: حسب answer_order(). تدوير على المفاتيح، قواطع، وميزانية زمنية."""
    total_budget = LLM_BUDGET if budget is None else max(5, min(LLM_BUDGET, float(budget)))
    errors, deadline, state = [], time.time() + total_budget, {"skipped": 0}
    hist = [{"role": h["role"], "content": h["content"][:1500]} for h in history if h["role"] in ("user", "assistant")]
    msgs = [{"role": "system", "content": system}] + hist + [{"role": "user", "content": user}]

    def p_groq():
        return _oai_chain("groq", GROQ_BASE, GROQ_KEYS, GROQ_MODELS, msgs, max_tokens, temperature, deadline, errors, state, on_delta=on_delta)

    def p_gemini():
        if not GEMINI_KEYS:
            _trace_event("provider_model_attempt", "Gemini", "skipped", "لا توجد مفاتيح Gemini مضبوطة.", meta={"provider": "gemini"})
            return None
        if _brk_open("gem_overload"):
            state["skipped"] += 1
            _trace_event("provider_model_attempt", "Gemini", "skipped", "قاطع حماية Gemini العام مفتوح بسبب الازدحام.", meta={"provider": "gemini"})
            return None
        contents = [{"role": "model" if h["role"] == "assistant" else "user", "parts": [{"text": h["content"]}]} for h in hist]
        contents.append({"role": "user", "parts": [{"text": user}]})
        nk = len(GEMINI_KEYS); rot = next(_RR) % nk if nk else 0
        for i in range(nk):
            idx = (rot + i) % nk + 1; key = GEMINI_KEYS[idx - 1]
            if _brk_open(f"gem{idx}"):
                state["skipped"] += 1
                _trace_event("provider_model_attempt", "Gemini", "skipped", f"قاطع الحماية مفتوح للمفتاح رقم {idx}.", meta={"provider": "gemini", "key_index": idx})
                continue
            left = deadline - time.time()
            if left < 5:
                _trace_event("provider_model_attempt", "Gemini", "skipped", "انتهت الميزانية الزمنية قبل بدء المحاولة.", meta={"provider": "gemini"})
                break
            attempt_started = time.time()
            _trace_event("provider_model_attempt", "Gemini · " + GEMINI_MODEL, "running",
                         f"إرسال الطلب بالمفتاح رقم {idx}.", meta={"provider": "gemini", "model": GEMINI_MODEL, "key_index": idx})
            try:
                gc = {"temperature": temperature, "maxOutputTokens": max_tokens + 1200}
                if think and not _GEM_NO_THINK[0]: gc["thinkingConfig"] = {"thinkingBudget": 0 if think == "none" else 1024}
                payload = {"systemInstruction": {"parts": [{"text": system}]}, "contents": contents, "generationConfig": gc}
                r = gemini_call(key, payload, min(55, left), on_delta, deadline)
                if r.status_code == 400 and "thinkingConfig" in gc and "thinking" in r.text.lower():
                    _GEM_NO_THINK[0] = True; del gc["thinkingConfig"]
                    r = gemini_call(key, payload, min(55, left), on_delta, deadline)
                elapsed_ms = int((time.time() - attempt_started) * 1000)
                if r.status_code == 200:
                    ans = _clean_ans(_gem_text(r))
                    if ans:
                        _trace_event("provider_model_attempt", "Gemini · " + GEMINI_MODEL, "success",
                                     f"نجح Gemini بالمفتاح رقم {idx}.", elapsed_ms,
                                     {"provider": "gemini", "model": GEMINI_MODEL, "key_index": idx})
                        log.info("OK Gemini key %d", idx); _note_prov("gemini"); return ans
                    errors.append(f"Gemini {idx}: رد فارغ")
                    _trace_event("provider_model_attempt", "Gemini · " + GEMINI_MODEL, "failed", errors[-1], elapsed_ms,
                                 {"provider": "gemini", "model": GEMINI_MODEL, "key_index": idx})
                else:
                    errors.append(f"Gemini {idx}: HTTP {r.status_code} {_err_msg(r)}")
                    _trace_event("provider_model_attempt", "Gemini · " + GEMINI_MODEL, "failed", errors[-1], elapsed_ms,
                                 {"provider": "gemini", "model": GEMINI_MODEL, "key_index": idx, "http_status": r.status_code})
                    if r.status_code == 429: _brk_trip(f"gem{idx}", _retry_after(r))
                    elif r.status_code >= 500:
                        _brk_trip(f"gem{idx}", 15)
                        if r.status_code == 503: _brk_trip("gem_overload", 20); break
                    elif r.status_code in (400, 401, 403): _brk_trip(f"gem{idx}", 600)
            except Exception as e:
                _brk_trip(f"gem{idx}", 15); errors.append(f"Gemini {idx}: {str(e)[:60]}")
                _trace_event("provider_model_attempt", "Gemini · " + GEMINI_MODEL, "failed", errors[-1],
                             int((time.time() - attempt_started) * 1000),
                             {"provider": "gemini", "model": GEMINI_MODEL, "key_index": idx})
        return None

    def p_mistral():
        return _oai_chain("mistral", MISTRAL_BASE, MISTRAL_KEYS, MISTRAL_MODELS, msgs, max_tokens, temperature, deadline, errors, state, on_delta=on_delta)

    def p_openrouter():
        return _oai_chain("openrouter", OPENROUTER_BASE, OPENROUTER_KEYS, OPENROUTER_MODELS, msgs, max_tokens, temperature, deadline, errors, state,
                          headers={"X-Title": "Mudarris Bot", "HTTP-Referer": WEB["url"] or "https://t.me"}, on_delta=on_delta)

    def p_qwen():
        return _oai_chain("qwen", QWEN_BASE, QWEN_KEYS, QWEN_MODELS, msgs, max_tokens, temperature, deadline, errors, state, on_delta=on_delta)

    def p_cerebras():
        return _oai_chain("cerebras", CEREBRAS_BASE, CEREBRAS_KEYS, CEREBRAS_MODELS, msgs, max_tokens, temperature, deadline, errors, state, on_delta=on_delta)

    prov = {"groq": p_groq, "gemini": p_gemini, "mistral": p_mistral, "openrouter": p_openrouter, "qwen": p_qwen, "cerebras": p_cerebras}
    attempts = []
    _LAST.trace_attempts = attempts
    provider_order = list(order or answer_order())
    _trace_event("provider_plan", "خطة مزوّدي الذكاء الاصطناعي", "ok",
                 "ترتيب التجربة الفعلي: " + " ← ".join(provider_order),
                 meta={"providers": provider_order})
    for provider_pos, nm in enumerate(provider_order):
        errors_before = len(errors)
        skipped_before = state["skipped"]
        started = time.time()
        _trace_event("provider_start", "بدء مسار " + nm, "running", "بدأت تجربة هذا المزوّد.", meta={"provider": nm})
        ans = prov[nm]()
        elapsed = time.time() - started
        elapsed_ms = int(elapsed * 1000)
        if ans:
            _provider_health_record(nm, True, elapsed)
            attempts.append({"provider": nm, "status": "success", "elapsed_ms": elapsed_ms})
            _trace_event("provider_attempt", "نتيجة مسار " + nm, "success",
                         "هذا المزوّد أنتج جواباً؛ توقفت محاولات التراجع.", elapsed_ms, {"provider": nm})
            for pending in provider_order[provider_pos + 1:]:
                _trace_event("provider_not_needed", "تجاوز " + pending, "skipped",
                             "لم نحتج هذا المزوّد لأن جواباً وصل من " + nm + ".", meta={"provider": pending})
            return ans
        failed_provider = len(errors) > errors_before
        status = "failed" if failed_provider else "skipped"
        reason = " | ".join(errors[errors_before:])[:650]
        if not reason:
            if not _provider_keys_present().get(nm, 0):
                reason = "لا توجد مفاتيح مضبوطة لهذا المزوّد."
            elif state["skipped"] > skipped_before:
                reason = "تم تجاوز المحاولة بسبب قاطع الحماية أو انتهاء الميزانية."
            else:
                reason = "لم يرجع المزوّد جواباً."
        attempts.append({"provider": nm, "status": status, "elapsed_ms": elapsed_ms, "reason": reason})
        _trace_event("provider_attempt", "نتيجة مسار " + nm, status, reason, elapsed_ms, {"provider": nm})
        if failed_provider:
            _provider_health_record(nm, False, elapsed)
    key_counts = _provider_keys_present()
    if not any(key_counts.values()):
        msg = "لم يُضبط أي مفتاح API لمزوّد ذكاء اصطناعي. أضف مفتاحاً واحداً على الأقل من /keys أو إعدادات الاستضافة."
    elif not errors and state["skipped"]:
        raise Busy("كل مزوّدي الذكاء مشغولون أو عليهم قواطع حماية مؤقتة؛ جرّب بعد ثوانٍ.")
    else:
        msg = "فشلت خدمات الذكاء الاصطناعي: " + " | ".join(errors[:8])
    _LAST_ERR["t"] = time.time(); _LAST_ERR["msg"] = msg
    try: notify_owner("allfailed", "🔴 <b>فشل كل مزوّدي الذكاء</b>\n<code>" + esc(msg[:500]) + "</code>", 900)
    except Exception: pass
    raise AllFailed(msg)

def ai_whisper(audio, filename="audio.ogg"):
    if not GROQ_KEYS: raise RuntimeError("تحويل الصوت يحتاج GROQ_API_KEY")
    errors = []
    with llm_slot():
        n = len(GROQ_KEYS); start = next(_RR) % n
        for model in WHISPER_MODELS:
            for j in range(n):
                ki = (start + j) % n; bk = f"whisper:{ki}:{model}"
                if _brk_open(bk): continue
                try:
                    r = requests.post(f"{GROQ_BASE}/audio/transcriptions", headers={"Authorization": f"Bearer {GROQ_KEYS[ki]}"},
                                      files={"file": (filename, audio, "audio/ogg")}, data={"model": model, "language": "ar", "response_format": "text"}, timeout=90)
                    if r.status_code == 200: return r.text.strip()
                    errors.append(f"{model}: HTTP {r.status_code}")
                    if r.status_code == 429: _brk_trip(bk, _retry_after(r))
                    elif r.status_code in (401, 403): _brk_trip(bk, 900)
                except Exception as e:
                    errors.append(f"{model}: {str(e)[:60]}")
    raise RuntimeError("فشل تحويل الصوت: " + " | ".join(errors[:4]))

_GEMINI_VISION_USED = threading.local()

def gemini_vision(image, prompt, mime="image/jpeg", deadline=None):
    """Gemini vision with independent key breakers and round-robin key rotation."""
    deadline = deadline or (time.time() + IMAGE_READ_BUDGET)
    _GEMINI_VISION_USED.model = ""
    last = None
    models = list(dict.fromkeys([
        GEMINI_VISION_MODEL, "gemini-3.8-flash", "gemini-3.6-flash",
        "gemini-3.5-flash", "gemini-3.5-flash-lite"
    ]))
    n = len(GEMINI_KEYS)
    if not n: raise RuntimeError("لا توجد مفاتيح Gemini Vision")
    start = next(_RR) % n
    wait = max(1, min(4, deadline - time.time()))
    with llm_slot(wait=wait):
        for j in range(n):
            idx = (start + j) % n + 1
            key = GEMINI_KEYS[idx - 1]
            # Vision has its own circuit: text-generation errors must not block image reading.
            if _brk_open(f"gemv:{idx}"):
                last = f"Gemini Vision key {idx}: قاطع مؤقت مفتوح"
                continue
            for model in models:
                left = deadline - time.time()
                if left < 4: break
                try:
                    body = {
                        "contents": [{"role": "user", "parts": [
                            {"text": prompt},
                            {"inlineData": {"mimeType": mime, "data": base64.b64encode(image).decode()}}
                        ]}],
                        "generationConfig": {"temperature": 0.1, "maxOutputTokens": 2200}
                    }
                    r = gemini_call(key, body, min(6, left), fallback_limit=0,
                                    fallback_on_429=False, model_override=model)
                    if r.status_code == 200:
                        t = _gem_text(r)
                        if t:
                            _GEMINI_VISION_USED.model = model
                            return t
                        try:
                            payload = r.json()
                            reason = (payload.get("promptFeedback") or {}).get("blockReason") or (payload.get("candidates") or [{}])[0].get("finishReason")
                        except Exception:
                            reason = ""
                        last = "رد فارغ" + (f" ({reason})" if reason else "")
                        continue
                    last = f"{model} HTTP {r.status_code} {_err_msg(r)}"
                    if r.status_code in (400, 404):
                        continue
                    if r.status_code == 429:
                        _brk_trip(f"gemv:{idx}", _retry_after(r))
                    elif r.status_code in (401, 402, 403):
                        _brk_trip(f"gemv:{idx}", 90)
                    elif r.status_code >= 500:
                        _brk_trip(f"gemv:{idx}", 15)
                    break
                except Exception as e:
                    last = str(e)[:120]
                    # Move to the next key quickly; one slow endpoint must not consume the vision window.
                    _brk_trip(f"gemv:{idx}", 8)
                    break
    raise RuntimeError(f"Gemini Vision: {last or 'انتهت مهلة القراءة أو كل المفاتيح عليها قاطع مؤقت'}")

def ocr_space(image, deadline=None):
    if not OCR_KEY: raise RuntimeError("OCR_API_KEY غير مضبوط")
    deadline = deadline or (time.time() + IMAGE_READ_BUDGET)
    last = None
    for engine in ("2", "3"):
        left = deadline - time.time()
        if left < 4: break
        try:
            r = requests.post(OCR_URL, data={"apikey": OCR_KEY, "language": "auto" if engine == "2" else "ara", "OCREngine": engine,
                                             "scale": "true", "detectOrientation": "true"},
                              files={"file": ("image.jpg", image, "image/jpeg")}, timeout=min(20, left))
            d = r.json()
            if r.status_code == 200 and not d.get("IsErroredOnProcessing"):
                t = "\n".join(p.get("ParsedText", "") for p in (d.get("ParsedResults") or [])).strip()
                if t: return re.sub(r"\n{3,}", "\n\n", t)
                last = "لم يستخرج OCR نصاً كافياً"
            else:
                last = f"HTTP {r.status_code}"
        except Exception as e:
            last = str(e)[:80]
            log.warning("OCR-%s: %s", engine, last)
    raise RuntimeError(f"فشل OCR: {last or 'انتهت مهلة الخدمة'}")

VISION_PROMPT = (
    "أنت قارئ صور علمية دقيق. انقل نص السؤال الظاهر في الصورة حرفياً وبنفس الترتيب، ولا تحلّه ولا تشرح محتواه. "
    "الأهم: حافظ على البنية الرياضية ثنائية الأبعاد كما هي في الصورة، ولا تحوّل الكسر إلى كلمات متتابعة. "
    "اكتب كل معادلة بصيغة LaTeX صحيحة بين $$...$$ في سطر مستقل. "
    "للكسر استخدم \\frac{البسط}{المقام} مع وضع كل الحدود داخل أقواسها؛ وللجذر \\sqrt{...}. "
    "احفظ الأقواس الخارجية والداخلية، ومجال الأسس والإشارات السالبة، والأدلة، والكسور المتداخلة، والرمز i والأعداد المركبة. "
    "لا تسقط أي رمز ولا تنقل الأس إلى جزء آخر من التعبير. مثال: إذا كان الأس على الكسر كله فاكتب "
    "$$\\left(\\frac{1+i}{\\sqrt{2}}\\right)^{-200}$$ وليس صيغة مسطّحة. "
    "إذا تعذّر تمييز رمز، اكتب [غير واضح] في موضعه ولا تستنتجه من السياق. "
    "إن كان في الصورة رسم أو جدول أو مخطط فاحتفظ بعناوينه وصف العلاقات والرموز كما تظهر. "
    "أخرج النص المستخرج فقط بلا مقدمة أو حل أو ملاحظات إضافية."
)

MATH_VERIFY_PROMPT = (
    "أنت مدقق مستقل لقراءة المسائل الرياضية من الصور. الصورة الأصلية هي المرجع الوحيد، والنص الأولي أدناه قد يحتوي أخطاء OCR.\n"
    "[النص الأولي]\n" 
)
def math_verify_prompt(transcription):
    return (
        MATH_VERIFY_PROMPT + str(transcription or "")[:4200] +
        "\n[نهاية النص الأولي]\n\n"
        "أعد قراءة الصورة وقارن كل رمز في النص الأولي بالصورة. صحّح النص فقط عند وجود اختلاف واضح. "
        "افحص خصوصاً: البسط والمقام، حدود الكسر، الأقواس التي تحيط بالكسر أو التعبير، موقع الأس ومقدار امتداده، "
        "إشارة الأس، الجذر وما يقع تحته، الإشارات والرموز والأعداد المركبة. "
        "لا تحل السؤال ولا تبسّطه ولا تغيّر المعادلة لتجعلها أسهل. "
        "اكتب المعادلات بصيغة LaTeX صحيحة، وكل معادلة كاملة بين $$...$$ في سطر مستقل. "
        "إذا بقي رمز غير مقروء فاكتب [غير واضح] في موضعه؛ لا تخمّن. "
        "أعد النص النهائي للسؤال فقط، من دون شرح أو عنوان."
    )

MATH_IMAGE_ANSWER_POLICY = (
    "[تعليمات إضافية لحل سؤال رياضي مستخرج من صورة: اعتبر النص المستخرج تفريغاً يحتاج فهماً لا سلسلة رموز مسطحة. "
    "حافظ على البسط والمقام والأقواس ومجال الأس كما وردت؛ لا تغيّر موضع الأس ولا تفترض أنه يخص جزءاً من التعبير. "
    "قبل الحل أعد كتابة المعادلة بصيغة LaTeX صحيحة، ثم تحقق من كل خطوة ومن الإشارة والأس والوحدة والناتج. "
    "لا تصلح معطى ملتبساً بالتخمين. إذا احتوى السؤال [غير واضح] في رمز مؤثر على الحل، اطلب صورة أقرب لذلك الجزء بدلاً من اختراع الرمز. "
    "لا تكتب أوامر LaTeX ناقصة مثل frac أو sqrt من دون الشرطة العكسية والأقواس المطلوبة.]"
)

def mistral_vision(image, prompt, mime="image/jpeg", deadline=None):
    """Mistral Vision with model fallback, key rotation, and dedicated breakers."""
    if not MISTRAL_KEYS: raise RuntimeError("لا مفاتيح Mistral Vision")
    deadline = deadline or (time.time() + IMAGE_READ_BUDGET)
    b64 = base64.b64encode(image).decode()
    last = None
    skipped_breakers = []
    models = list(dict.fromkeys([MISTRAL_VISION_MODEL, "mistral-small-2506", "ministral-14b-2512"]))
    n = len(MISTRAL_KEYS)
    start = next(_RR) % n
    wait = max(1, min(4, deadline - time.time()))
    with llm_slot(wait=wait):
        for model in models:
            for j in range(n):
                left = deadline - time.time()
                if left < 4: break
                ki = (start + j) % n
                bk = f"mistralv:{ki}:{model}"
                if _brk_open(bk):
                    skipped_breakers.append(max(1, int(_BRK.get(bk, time.time()) - time.time())))
                    continue
                try:
                    r = requests.post(
                        f"{MISTRAL_BASE}/chat/completions",
                        headers={"Authorization": f"Bearer {MISTRAL_KEYS[ki]}", "Content-Type": "application/json"},
                        json={"model": model, "temperature": 0.1, "max_tokens": 2200,
                              "messages": [{"role": "user", "content": [
                                  {"type": "text", "text": prompt},
                                  {"type": "image_url", "image_url": f"data:{mime};base64,{b64}"}
                              ]}]},
                        timeout=(min(5, left), min(8, left)),
                    )
                    if r.status_code == 200:
                        content = r.json()["choices"][0]["message"].get("content") or ""
                        if isinstance(content, list):
                            content = "\n".join(str(part.get("text") or "") for part in content if isinstance(part, dict))
                        t = _clean_ans(content)
                        if t:
                            _MISTRAL_VISION_USED.model = model
                            return t
                        last = f"{model}: رد فارغ"
                    else:
                        last = f"{model} HTTP {r.status_code} {_err_msg(r)}"
                        if r.status_code in (400, 404):
                            break
                        if r.status_code == 429: _brk_trip(bk, _retry_after(r))
                        elif r.status_code in (401, 402, 403): _brk_trip(bk, 90)
                        elif r.status_code >= 500: _brk_trip(bk, 15)
                except Exception as e:
                    last = f"{model}: {str(e)[:80]}"
                    _brk_trip(bk, 8)
            if time.time() >= deadline: break
    if not last and skipped_breakers:
        last = f"كل مسارات Mistral Vision عليها قاطع مؤقت؛ أقرب إعادة بعد {min(skipped_breakers)}ث"
    raise RuntimeError(f"Mistral Vision: {last or 'انتهت المهلة أو لم تبقَ محاولة'}")

_MISTRAL_VISION_USED = threading.local()


def openrouter_vision(image, prompt, mime="image/jpeg", deadline=None):
    """OpenRouter multimodal fallback, using a dedicated image-capable model list."""
    if not OPENROUTER_KEYS: raise RuntimeError("لا مفاتيح OpenRouter Vision")
    deadline = deadline or (time.time() + IMAGE_READ_BUDGET)
    b64 = base64.b64encode(image).decode()
    last = None
    skipped_breakers = []
    models = list(dict.fromkeys(OPENROUTER_VISION_MODELS))
    n = len(OPENROUTER_KEYS)
    start = next(_RR) % n
    wait = max(1, min(4, deadline - time.time()))
    with llm_slot(wait=wait):
        for model in models:
            for j in range(n):
                left = deadline - time.time()
                if left < 4: break
                ki = (start + j) % n
                bk = f"openrouterv:{ki}:{model}"
                if _brk_open(bk):
                    skipped_breakers.append(max(1, int(_BRK.get(bk, time.time()) - time.time())))
                    continue
                try:
                    r = requests.post(
                        f"{OPENROUTER_BASE}/chat/completions",
                        headers={"Authorization": f"Bearer {OPENROUTER_KEYS[ki]}",
                                 "Content-Type": "application/json",
                                 "X-Title": "Ustaz Bot",
                                 "HTTP-Referer": WEB.get("url") or "https://t.me"},
                        json={"model": model, "temperature": 0.1, "max_tokens": 2800,
                              **({"reasoning": {"enabled": False}} if "nemotron" in model.lower() else {}),
                              "messages": [{"role": "user", "content": [
                                  {"type": "text", "text": prompt},
                                  {"type": "image_url", "image_url": f"data:{mime};base64,{b64}"}
                              ]}]},
                        timeout=(min(5, left), min(8, left)),
                    )
                    if r.status_code == 200:
                        response = r.json()
                        choice = (response.get("choices") or [{}])[0]
                        message = choice.get("message") or {}
                        content = message.get("content") or ""
                        if isinstance(content, list):
                            content = "\n".join(str(part.get("text") or "") for part in content if isinstance(part, dict))
                        t = _clean_ans(content)
                        if t:
                            _OPENROUTER_VISION_USED.model = model
                            return t
                        finish = str(choice.get("finish_reason") or "غير محدد")
                        actual_model = str(response.get("model") or model)[:70]
                        detail_flags = []
                        if message.get("refusal"): detail_flags.append("رفض")
                        if message.get("reasoning") and not content: detail_flags.append("مخرجات reasoning بلا نص نهائي")
                        if not (response.get("choices") or []): detail_flags.append("choices فارغة")
                        last = f"{model}: رد فارغ (served={actual_model}; finish={finish}; {'، '.join(detail_flags) or 'لا يوجد content'})"
                    else:
                        last = f"{model} HTTP {r.status_code} {_err_msg(r)}"
                        if r.status_code in (400, 404):
                            break
                        if r.status_code == 429: _brk_trip(bk, _retry_after(r))
                        elif r.status_code in (401, 402, 403): _brk_trip(bk, 90)
                        elif r.status_code >= 500: _brk_trip(bk, 15)
                except Exception as e:
                    last = f"{model}: {str(e)[:80]}"
                    _brk_trip(bk, 8)
            if time.time() >= deadline: break
    if not last and skipped_breakers:
        last = f"كل مسارات OpenRouter Vision عليها قاطع مؤقت؛ أقرب إعادة بعد {min(skipped_breakers)}ث"
    raise RuntimeError(f"OpenRouter Vision: {last or 'انتهت المهلة أو لم تبقَ محاولة'}")

_OPENROUTER_VISION_USED = threading.local()


MISTRAL_OCR_DISABLED_UNTIL = 0.0

def mistral_ocr(image, mime="image/jpeg", deadline=None):
    """استخراج النص عبر Mistral OCR؛ يتوقف ساعة بعد رفض الاشتراك HTTP 402."""
    global MISTRAL_OCR_DISABLED_UNTIL
    if time.time() < MISTRAL_OCR_DISABLED_UNTIL:
        remaining = max(1, int(MISTRAL_OCR_DISABLED_UNTIL - time.time()))
        raise RuntimeError(f"Mistral OCR متوقف مؤقتاً بعد HTTP 402؛ المتبقي {remaining} ثانية")
    if not MISTRAL_KEYS: raise RuntimeError("لا مفاتيح Mistral OCR")
    deadline = deadline or (time.time() + IMAGE_READ_BUDGET)
    encoded = base64.b64encode(image).decode()
    last = None
    start = next(_RR) % len(MISTRAL_KEYS)
    for j in range(len(MISTRAL_KEYS)):
        left = deadline - time.time()
        if left < 4: break
        ki = (start + j) % len(MISTRAL_KEYS); bk = f"mistralocr:{ki}"
        if _brk_open(bk): continue
        try:
            r = requests.post(
                f"{MISTRAL_BASE}/ocr",
                headers={"Authorization": f"Bearer {MISTRAL_KEYS[ki]}", "Content-Type": "application/json"},
                json={"model": MISTRAL_OCR_MODEL,
                      "document": {"type": "image_url", "image_url": f"data:{mime};base64,{encoded}"},
                      "include_image_base64": False},
                timeout=(min(5, left), min(18, left)),
            )
            if r.status_code == 200:
                pages = r.json().get("pages") or []
                text = "\n".join(str(p.get("markdown") or "") for p in pages if isinstance(p, dict)).strip()
                if text: return re.sub(r"\n{3,}", "\n\n", text)
                last = "OCR أرجع صفحات فارغة"
            else:
                last = f"HTTP {r.status_code} {_err_msg(r)}"
                if r.status_code == 429: _brk_trip(bk, _retry_after(r))
                elif r.status_code in (401, 403): _brk_trip(bk, 90)
                elif r.status_code == 402:
                    # اشتراك OCR غير متاح للحساب؛ أوقف هذا المسار ساعة كاملة بلا طلبات متكررة.
                    MISTRAL_OCR_DISABLED_UNTIL = time.time() + 3600
                    for account_key in range(len(MISTRAL_KEYS)):
                        _brk_trip(f"mistralocr:{account_key}", 90)
                    break
                elif r.status_code >= 500: _brk_trip(bk, 15)
        except Exception as e:
            last = str(e)[:100]
            _brk_trip(bk, 8)
    raise RuntimeError(f"Mistral OCR: {last or 'انتهت مهلة OCR أو الخدمة مشغولة'}")


VISION_LAST = {"at": 0.0, "state": "لم تُجرّب بعد", "provider": "", "detail": "", "attempts": []}
_VISION_LOCK = threading.Lock()

def _vision_begin():
    """يبدأ سجل تشخيص مستقل لآخر محاولة قراءة صورة."""
    with _VISION_LOCK:
        VISION_LAST.update(at=time.time(), state="جاري القراءة", provider="", detail="", attempts=[])


def _vision_record(state, provider, detail=""):
    safe_detail = _safe_vision_error(detail)
    with _VISION_LOCK:
        VISION_LAST.update(at=time.time(), state=state, provider=provider, detail=safe_detail[:220])
        attempts = VISION_LAST.setdefault("attempts", [])
        attempts.append({"state": state, "provider": str(provider)[:90], "detail": safe_detail[:180]})
        del attempts[:-6]


def read_image(image, mime="image/jpeg"):
    """Image pipeline: Gemini Vision -> Mistral Vision -> OpenRouter Vision; paid OCR is opt-in."""
    _vision_begin()
    deadline = time.time() + IMAGE_READ_BUDGET
    errors = []

    def attempt(provider, fn, result_kind):
        if time.time() >= deadline:
            errors.append(provider + ": لم تبقَ مهلة كافية")
            return None
        started = time.time()
        try:
            value = fn()
            if not isinstance(value, str) or not value.strip():
                raise RuntimeError("الخدمة أرجعت نصاً فارغاً")
            elapsed = time.time() - started
            _vision_record("نجحت", provider, f"{len(value.strip())} حرف · {elapsed:.1f}ث")
            return value, result_kind
        except Exception as e:
            detail = str(e)[:180]
            errors.append(provider + ": " + detail)
            log.warning("image read %s failed: %s", provider, detail)
            _vision_record("فشلت", provider, detail)
            return None

    if GEMINI_KEYS:
        window = min(IMAGE_GEMINI_BUDGET, max(5.0, IMAGE_READ_BUDGET * 0.36))
        until = min(deadline, time.time() + window)
        result = attempt("Gemini Vision", lambda: gemini_vision(image, VISION_PROMPT, mime, until), "رؤية ذكية")
        if result:
            model = getattr(_GEMINI_VISION_USED, "model", "")
            if model:
                with _VISION_LOCK: VISION_LAST["provider"] = "Gemini/" + model
            return result
    else:
        errors.append("Gemini Vision: لا توجد مفاتيح")

    if time.time() < deadline and MISTRAL_KEYS:
        window = min(IMAGE_MISTRAL_VISION_BUDGET, max(5.0, IMAGE_READ_BUDGET * 0.27))
        until = min(deadline, time.time() + window)
        result = attempt("Mistral Vision", lambda: mistral_vision(image, VISION_PROMPT, mime, until), "رؤية ذكية")
        if result:
            model = getattr(_MISTRAL_VISION_USED, "model", "")
            if model:
                with _VISION_LOCK: VISION_LAST["provider"] = "Mistral Vision/" + model
            return result
    elif not MISTRAL_KEYS:
        errors.append("Mistral Vision: لا توجد مفاتيح")

    if time.time() < deadline and OPENROUTER_KEYS:
        window = min(IMAGE_OPENROUTER_BUDGET, max(5.0, IMAGE_READ_BUDGET * 0.27))
        until = min(deadline, time.time() + window)
        result = attempt("OpenRouter Vision", lambda: openrouter_vision(image, VISION_PROMPT, mime, until), "رؤية ذكية")
        if result:
            model = getattr(_OPENROUTER_VISION_USED, "model", "")
            if model:
                with _VISION_LOCK: VISION_LAST["provider"] = "OpenRouter/" + model
            return result
    elif not OPENROUTER_KEYS:
        errors.append("OpenRouter Vision: لا توجد مفاتيح")

    # OCR endpoint is subscription-gated; never spend a request unless explicitly enabled.
    if time.time() < deadline and MISTRAL_OCR_ENABLED and MISTRAL_KEYS:
        result = attempt("Mistral OCR", lambda: mistral_ocr(image, mime, deadline), "OCR")
        if result: return result
    if time.time() < deadline and OCR_KEY:
        result = attempt("OCR.space", lambda: ocr_space(image, deadline), "OCR")
        if result: return result

    if not (GEMINI_KEYS or MISTRAL_KEYS or OPENROUTER_KEYS or OCR_KEY):
        _vision_record("غير متاح", "الإعدادات", "لا توجد مفاتيح لخدمات قراءة الصور")
        raise RuntimeError("لا توجد خدمة لقراءة الصور؛ يلزم ضبط مفتاح Gemini أو Mistral أو OpenRouter")
    raise RuntimeError("فشلت جميع مسارات قراءة الصورة: " + " | ".join(errors[:6]))

def is_math_image_question(text):
    """تمييز السؤال الرياضي الذي يحتوي أعداداً وعلاقاتاً حسابية أو مفردات رياضية."""
    raw = str(text or "")
    normalized = ar_norm(raw)
    has_number = bool(re.search(r"\d", raw))
    has_operator = bool(re.search(r"[=+*/^×÷√∑∫π<>]", raw)) or bool(re.search(r"\d\s*[-−]\s*\d", raw))
    cues = bool(re.search(r"(جد قيم|اوجد|احسب|حل المعادل|المعادله|مساله|عدد مركب|قوة|اس سالب|جذر|تكامل|مشتق)", normalized))
    return bool(has_number and (has_operator or cues))


def verify_math_image(image, transcription, mime="image/jpeg"):
    """يعيد قراءة صورة المسألة الرياضية عبر مزود رؤية آخر، ويحتفظ بالنص الأول إذا فشل التحقق."""
    transcription = str(transcription or "").strip()
    if not image or not is_math_image_question(transcription): return ""
    deadline = time.time() + IMAGE_MATH_VERIFY_BUDGET
    with _VISION_LOCK: primary = str(VISION_LAST.get("provider") or "").lower()
    providers = {
        "gemini": (bool(GEMINI_KEYS), gemini_vision),
        "mistral": (bool(MISTRAL_KEYS), mistral_vision),
        "openrouter": (bool(OPENROUTER_KEYS), openrouter_vision),
    }
    primary_name = "gemini" if "gemini" in primary else ("mistral" if "mistral" in primary else ("openrouter" if "openrouter" in primary else ""))
    order = [name for name in ("gemini", "mistral", "openrouter") if providers[name][0] and name != primary_name]
    # إذا لم يتوفر مزود ثانٍ، نعيد الفحص بالمزود الوحيد بدلاً من تعطيل الحل.
    if not order: order = [name for name in ("gemini", "mistral", "openrouter") if providers[name][0]]
    prompt = math_verify_prompt(transcription)
    for name in order:
        left = deadline - time.time()
        if left < 4: break
        started = time.time()
        try:
            corrected = str(providers[name][1](image, prompt, mime, min(deadline, time.time() + left)) or "").strip()
            corrected = re.sub(r"^```(?:text|latex)?\\s*|\\s*```$", "", corrected, flags=re.I).strip()
            if len(corrected) < max(6, int(len(transcription) * 0.35)):
                _vision_record("لم يكتمل التحقق الرياضي", name, "النص المصحح أقصر من المتوقع")
                continue
            _vision_record("تم التحقق الرياضي", name, f"{len(corrected)} حرف · {time.time() - started:.1f}ث")
            return corrected
        except Exception as e:
            _vision_record("تعذر التحقق الرياضي", name, str(e)[:150])
            log.info("math image verification via %s failed: %s", name, str(e)[:120])
    return ""


def read_image_for_question(image, mime="image/jpeg"):
    """قراءة الصورة مع مراجعة إضافية للمعادلات فقط؛ الصور العادية تحتفظ بكلفة القراءة المعتادة."""
    text, kind = read_image(image, mime)
    if is_math_image_question(text):
        verified = verify_math_image(image, text, mime)
        if verified: text = verified
    return text, kind

_IMAGE_HISTORY_MARKER = "\n\n[النص المستخرج من الصورة - سياق داخلي]\n"

def image_history_content(label, extracted_text):
    """يحفظ نص الصورة كسياق للمتابعة، مع إبقاء فقاعة المحادثة مختصرة."""
    label = str(label or "[صورة]").strip() or "[صورة]"
    extracted_text = str(extracted_text or "").strip()[:6000]
    return label + _IMAGE_HISTORY_MARKER + extracted_text if extracted_text else label


def display_history_content(content):
    """يخفي كتلة OCR الداخلية عن واجهة المحادثة، ولا يخفيها عن ذاكرة النموذج."""
    return str(content or "").split(_IMAGE_HISTORY_MARKER, 1)[0]


def _safe_vision_error(error):
    """يعرض تشخيص القراءة للمالك فقط بعد تنقيح مفاتيح الخدمات."""
    detail = str(error or "")
    secrets_to_hide = [BOT_TOKEN, OCR_KEY, *GROQ_KEYS, *GEMINI_KEYS, *MISTRAL_KEYS,
                       *OPENROUTER_KEYS, *QWEN_KEYS, *CEREBRAS_KEYS]
    for secret in secrets_to_hide:
        if secret:
            detail = detail.replace(secret, "[مخفي]")
    return detail[:700] or "سبب غير محدد"



# ── رأي صريح من السوشيال ميديا (ملازم / مدرّسون) ──
SYSTEM_OPINION = """أنت مستشار دراسي صريح لطلبة السادس الإعدادي في العراق. تعطي رأياً صريحاً ومختصراً عن ملزمة أو مدرّس اعتماداً على ما يقوله الطلبة والمدرّسون عنه في مواقع التواصل (تيليجرام، فيسبوك، يوتيوب، إنستغرام، تيك توك) وعلى نتائج البحث.
قواعد صارمة:
- لا تخترع آراء ولا إحصاءات ولا أسماء ولا روابط. إن لم تجد معلومات كافية قل ذلك بوضوح واعطِ تقييماً مبدئياً مبنياً على المعروف فقط.
- السطر الأول: الحكم (ممتاز / جيد / متوسط / لا أنصح) مع سبب في جملة.
- ثم ثلاث نقاط قصيرة: القوة، الضعف، لمن يناسب.
- لا تتجاوز 12 سطراً، بلا روابط، وبلهجة بيضاء مفهومة."""

def opinion_get(key):
    with db() as con:
        r = con.execute("SELECT text,created_at,ttl_h FROM opinions WHERE key=?", (key,)).fetchone()
    if r and datetime.utcnow() - datetime.fromisoformat(r["created_at"]) < timedelta(hours=r["ttl_h"]): return r["text"]
    return None

def opinion_put(key, text, ttl_h):
    with db() as con:
        con.execute("INSERT INTO opinions(key,text,created_at,ttl_h) VALUES(?,?,?,?) ON CONFLICT(key) DO UPDATE SET text=excluded.text, created_at=excluded.created_at, ttl_h=excluded.ttl_h",
                    (key[:200], text, now_iso(), ttl_h))

def gemini_grounded(system, prompt, max_tokens=1400):
    """Gemini مع بحث Google الحيّ (يجلب ما يُقال فعلاً على الإنترنت). يرجع None إن لم يتوفر."""
    with llm_slot():
        for idx, key in enumerate(GEMINI_KEYS, 1):
            if _brk_open(f"gem{idx}"): continue
            try:
                r = gemini_call(key, {"systemInstruction": {"parts": [{"text": system}]}, "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                                      "tools": [{"google_search": {}}], "generationConfig": {"temperature": 0.3, "maxOutputTokens": max_tokens}}, 55)
                if r.status_code == 200:
                    t = _clean_ans(_gem_text(r))
                    if len(t) > 40: return t
                elif r.status_code == 429: _brk_trip(f"gem{idx}", _retry_after(r))
            except Exception as e:
                log.warning("grounded: %s", str(e)[:80])
    return None

def web_opinion(key, subject, target, extra=""):
    """رأي صريح عن target. يُخزَّن (7 أيام للمبني على بحث حيّ، 6 ساعات للاحتياطي) لتخفيف الحمل."""
    cached = opinion_get(key)
    if cached: return cached
    ctx = f"المادة: {subj_name(subject)}\nالموضوع: {target}\n" + (f"معلومات من إدارة القناة: {extra}\n" if extra else "")
    ans = gemini_grounded(SYSTEM_OPINION, ctx + "ابحث عن آراء الطلبة والمدرّسين عنه في السوشيال ميديا وأعطني رأيك الصريح.") if GEMINI_KEYS else None
    if ans:
        opinion_put(key, ans, 168); return ans
    ans = llm(SYSTEM_OPINION, [], ctx + "أعطني رأيك الصريح بحسب ما تعرفه فقط. لا بحث متاح الآن.", max_tokens=900)
    ans += "\n\n⚠️ لم أستطع البحث المباشر الآن، فهذا تقييم مبدئي مما أعرفه وقد لا يكون كاملاً."
    opinion_put(key, ans, 6)
    return ans


# ═══════════════════════════════════════════════════════════════════
#                       المدرّس: الإجابة والاختبارات
# ═══════════════════════════════════════════════════════════════════

# ═══════════════════════════════════════════════════════════════════
#   تحسين الإجابات: نوع السؤال، تعليمات المالك، كاش الأسئلة المكررة
# ═══════════════════════════════════════════════════════════════════
_META = threading.local()      # بيانات آخر جواب بهذا الخيط (للأزرار والتقييم)

ANS_SHAPES = {
    "define": "**التعريف** (جملة أو جملتان) ثم **التوضيح** (نقاط قصيرة) ثم **الخلاصة** (سطر)",
    "law": "**القانون** (المعادلة) ثم **الرموز ووحداتها** ثم **متى نستعمله** (سطر)",
    "problem": "**المعطيات** و**المطلوب**، ثم **الحل** بخطوات مرقّمة قصيرة، ثم **الناتج** بوحدته",
    "compare": "**الفرق** نقاطاً مرتبة لكل طرف (وأوجه الشبه إن وُجدت) ثم **الخلاصة** (سطر)",
    "why": "**الجواب** (سطر واحد) ثم **السبب** (نقاط مرتبة قصيرة)",
    "explain": "**الفكرة** (سطر أو سطران) ثم **الشرح** (نقاط مرتبة قصيرة) ثم **الخلاصة** (سطر)",
}
def _kre(words): return re.compile(r"(?<![ء-ي])(?:و|ف|ب|ل)?(?:" + "|".join(ar_norm(w) for w in words) + r")(?![ء-ي])")
_K_PROB = _kre(["احسب", "احسبي", "اوجد", "جد", "حل", "مسألة", "كم يبلغ", "ما قيمة", "ما مقدار", "استخرج"])
_K_CMP = _kre(["الفرق", "فرق", "قارن", "مقارنة", "الاختلاف", "الفروق"])
_K_WHY = _kre(["علل", "لماذا", "ليش", "سبب", "ما سبب", "تعليل"])
_K_LAW = _kre(["قانون", "معادلة", "صيغة", "العلاقة بين"])
_K_DEF = _kre(["ما هو", "ما هي", "ماذا يعني", "عرف", "تعريف", "شنو يعني", "شنو هو", "شنو هي", "معنى", "مفهوم"])

def q_kind(q):
    low = re.sub(r"[^\w\s\.\+\-=/×]", " ", ar_norm(q or ""))
    if _K_PROB.search(low) or len(re.findall(r"\d+(?:\.\d+)?", low)) >= 2: return "problem"
    if _K_CMP.search(low): return "compare"
    if _K_WHY.search(low): return "why"
    if _K_LAW.search(low): return "law"
    if _K_DEF.search(low): return "define"
    return "explain"

def _relevant_hits(hits):
    """يُبقي المقاطع ذات التغطية النصية أو الصلة الموضوعية المتحققة."""
    return [
        h for h in (hits or [])
        if (
            h.get("topic_key") == "capacitor_charging"
            and int(h.get("topic_score", 0) or 0) >= 4
        ) or (
            h.get("topic_key") == "golgi_definition"
            and int(h.get("topic_score", 0) or 0) >= 5
        ) or h.get("cov", 0) >= max(1, math.ceil(h.get("qn", 1) * 0.6))
    ]

# ── تعليمات المالك (تُحفظ بجدول qcfg وتُعدَّل بأمر /ai) ──
LEN_MODES = {"short": "اجعل الجواب قصيراً جداً: 4 إلى 7 أسطر.", "normal": "", "detailed": "اشرح بتفصيل أكبر (حتى 20 سطراً) مع كل خطوة وسببها."}
def ai_rules():
    def f():
        try: v = json.loads(qcfg("sys_rules", "") or "[]")
        except Exception: v = []
        return [str(x).strip()[:200] for x in v if str(x).strip()][:12]
    return _xcache("sys_rules", f, 15) or []
def _sys_base(): return (_xcache("sys_base", lambda: qcfg("sys_base", ""), 15) or "").strip() or SYSTEM
def _len_mode(): return _xcache("len_mode", lambda: qcfg("len_mode", ""), 15) or ""
def ans_mode(): return "strict" if (_xcache("ans_mode", lambda: qcfg("ans_mode", ""), 15) or "") == "strict" else "flex"
MODE_TEXT = {
    "flex": "وضع الإجابة «مرن»: الكتاب المدرسي هو المرجع الأول متى توفّر مقطع مناسب، وعند غيابه أجب من المعرفة الموثوقة مع توضيح ذلك.",
    "strict": "وضع الإجابة «صارم»: عند توفر مقطع من الكتاب التزم حرفياً بمصطلحاته وقوانينه وطريقة الحل؛ وإذا لم يتوفر، لا تنسب جوابك للكتاب وصرّح أن الحل من المعرفة العلمية.",
}
CURRICULUM_PROFILE = "iq-sixth-scientific-latest-official-textbook-first-v7"
TEXTBOOK_POLICY = """سياسة المصادر والمنهج:
- نطاق المناهج الموثق في هذا الإصدار هو السادس العلمي العراقي؛ لا تخلط منهج العلمي بالأدبي، وإذا لم يُذكر الفرع فصرّح عندما تفترض العلمي.
- الأولوية لأحدث طبعة رسمية موثوقة ومتاحة من كتاب الطالب لكل مادة على حدة؛ قد تختلف سنة الطبعة بين المواد والأجزاء، ولا تُفرض سنة موحدة على المنهج كله.
- لا تستخدم الملازم أو الوزاريات أو إجابات محفوظة من أسئلة أخرى بديلاً عن الكتاب في الشرح العادي.
- إذا وُجد مقطع مناسب من الكتاب، التزم بمصطلحاته وتعريفاته وقوانينه وترتيب عرضه وخطوات أمثلته المحلولة. لا تستبدل طريقة الكتاب بطريقة أخرى، حتى لو كانت الطريقة الأخرى صحيحة.
- لا تنسب للكتاب قانوناً أو خطوة أو صفحة غير موجودة في المقطع، ولا تخترع أرقام صفحات.
- عند استخدام مقطع مسترجع، ضع رقم المقطع بين أقواس مربعة مثل [1] في نهاية الجملة التي يثبتها؛ لا تضع إحالة لمقطع لا يدعم الجملة.
- إذا لم يظهر مقطع مناسب في نتائج البحث، أو تعطل فهرس الكتب، لا توقف الإجابة تلقائياً: أجب من المعرفة العلمية الموثوقة متى كان السؤال مفهوماً ويمكن حله، واذكر بوضوح أن الجواب غير موثق من كتاب الطالب المفهرس. لا تخترع إحالة أو صفحة أو تنسب معلومة إلى الكتاب.
- يُمنع الحكم بأن السؤال أو الموضوع «خارج المنهج» أو «غير مقرر» أو «غير موجود في السادس» اعتماداً على خلو نتائج البحث، أو عدم تحديد المادة، أو نقص الفهرسة، أو تعطل قاعدة البيانات. هذه الحالات تعني أن التحقق لم يكتمل، ولا تثبت غياب الموضوع. لا يُسمح بهذا الحكم إلا بدليل رسمي صريح ومكتمل يغطي جميع مفردات المادة والطبعة المعنية؛ ولا تفترض وجود هذا الدليل إذا لم يُقدَّم لك.
- إذا لم تتحدد المادة، ابحث أولاً في أحدث كتب الطالب المؤهلة للمواد المدعومة كلٌّ على حدة. إذا بقيت المادة ملتبسة، صرّح بأن التحقق لم يكتمل واطلب تحديد المادة؛ لا تصف السؤال بأنه خارج المنهج.
- إذا أرسل الطالب صورة تحتوي نص المسألة ومعطياتها، حلّ ما يظهر فيها فقط. لا تنسب خطوات أو قوانين إلى الكتاب ما لم تكن موجودة في المقطع المسترجع، واطلب صورة أوضح إذا كانت المعطيات غير مقروءة.
- إذا كان المقطع المسترجع لا يتضمن المعلومة المطلوبة أو لا يكفي لإثبات خطوة من الحل، لا تقدّم المعلومة على أنها من الكتاب؛ أكمل من المعرفة العلمية مع توضيح ذلك إذا أمكن، وإلا اسأل عن الصفحة أو المعطيات الناقصة.
- إذا كانت المسألة تحتمل أكثر من معنى، اذكر الافتراض الذي بنيت عليه الحل أو اسأل سؤالاً توضيحياً واحداً. وإذا لم تعرف، صرّح بذلك بدلاً من التخمين.
- أجب عن الأسئلة المفهومة في جميع المواد والموضوعات الأكاديمية والعامة ضمن قدراتك، مع الحفاظ على أولوية المنهج العراقي عندما يكون السؤال منهجياً.
- تبقى الملازم والوزاريات لمسار تدريب مستقل لاحقاً، ولا تدخل في شرح الكتاب العادي."""

def textbook_source_note(subject="", search_failed=False, indexed_year=0):
    """ملاحظة مصدر صريحة تُرفق بالإجابة العامة عند غياب مقطع كتابي."""
    subject_name = subj_name(subject) if subject else ""
    if search_failed:
        reason = "تعذّر الوصول إلى فهرس الكتب في هذه المحاولة"
    elif not subject:
        reason = "لم تتحدد مادة السؤال بما يكفي للتحقق من كتابها"
    elif indexed_year:
        reason = f"لم أعثر على مقطع مطابق في كتاب {subject_name} للطبعة {indexed_year}"
    else:
        reason = f"لا تتوفر حالياً طبعة مكتملة ومفهرسة من كتاب {subject_name}"
    return (
        "ملاحظة المصدر: " + reason + ". "
        "الإجابة التالية اعتماداً على المعرفة العلمية العامة، وليست نقلاً موثقاً من كتاب الطالب."
    )


def guard_unverified_curriculum_claim(answer):
    """يحذف ادعاء الخروج من المنهج إذا لم يكن مدعوماً بسجل رسمي شامل."""
    text = str(answer or "")
    if not text.strip():
        return text
    patterns = (
        r"خارج\s+(?:نطاق\s+)?(?:ال)?منهج",
        r"خارج\s+(?:مقرر|مفردات)\s+(?:ال)?منهج",
        r"(?:مو|مش|غير)\s+(?:موجود|مدرج|مقرر|مشمول|وارد|داخل)(?:ه)?\s+(?:ب(?:ال)?منهج|ب\s+(?:ال)?منهج|في\s+(?:ال)?منهج|ضمن\s+(?:ال)?منهج|ضمن\s+مفردات\s+(?:ال)?منهج|(?:ال)?منهج)",
        r"ما\s+(?:موجود|مدرج|مقرر|داخل)(?:ه)?\s+(?:ب(?:ال)?منهج|ب\s+(?:ال)?منهج|في\s+(?:ال)?منهج|ضمن\s+(?:ال)?منهج|(?:ال)?منهج)",
        r"(?:مو|مش|غير)\s+(?:بال(?:ال)?منهج|ضمن\s+(?:ال)?منهج|من\s+(?:ال)?منهج|من\s+منهج\s+(?:ال)?سادس)",
        r"لا\s+(?:يوجد|توجد)\s+(?:في\s+)?(?:ال)?منهج",
        r"لا\s+يندرج\s+ضمن\s+(?:ال)?منهج",
        r"ما\s+يندرج\s+ضمن\s+(?:ال)?منهج",
        r"ليس(?:ت)?\s+(?:ضمن|من)\s+(?:مفردات\s+)?(?:ال)?منهج",
        r"ليس\s+من\s+ضمن\s+(?:ال)?منهج",
        r"(?:مو|مش|غير)\s+(?:وارد|داخل)\s+(?:في\s+)?(?:ال)?منهج",
        r"(?:مو|مش|ما)\s+(?:من\s+)?(?:مفردات|محتويات)\s+(?:ال)?منهج",
        r"غير\s+مقرر(?:ه)?",
        r"مو\s+من\s+منهج\s+(?:ال)?سادس",
        r"ليس\s+من\s+منهج\s+(?:ال)?سادس",
        r"ما\s+يدخل\s+(?:ب|في)\s+منهج\s+(?:ال)?سادس",
    )
    def is_claim(sentence):
        normalized = ar_norm(sentence)
        # لا نحذف النفي الذي يؤكد أن الموضوع ليس خارج المنهج.
        if re.search(r"(?:مو|مش|ليس|ليست)\s+خارج\s+(?:نطاق\s+)?(?:ال)?منهج", normalized):
            return False
        return any(re.search(pattern, normalized) for pattern in patterns)
    parts = re.split(r"(?<=[.!؟?])\s+|\n+", text)
    removed = [part for part in parts if part.strip() and is_claim(part)]
    if not removed:
        return text
    kept = [part.strip() for part in parts if part.strip() and not is_claim(part)]
    notice = (
        "تنبيه منهجي: لا أستطيع الجزم بأن الموضوع خارج المنهج اعتماداً على عدم ظهور نتيجة في البحث؛ "
        "هذا يحتاج تحققاً موثقاً من فهرس ونسخة رسمية مكتملة للمادة."
    )
    return "\n".join(kept + [notice])



def has_unverified_curriculum_scope_claim(answer):
    """يرصد ادعاء استبعاد صريحاً غير مسند من النموذج قبل اعتماد إجابته."""
    text = ar_norm(str(answer or ""))
    if re.search(
        r"(?:لا يثبت|لا يعني|لا يمكن الجزم|لم يثبت|ليس دليلاً على|مو دليل على).{0,70}"
        r"(?:خارج\s+(?:نطاق\s+)?(?:ال)?منهج|غير موجود|غير وارد|غير مشمول)",
        text,
    ):
        return False
    patterns = (
        r"(?<!ليس )(?<!ليست )(?<!مو )(?<!ما )خارج\s+(?:نطاق\s+)?(?:ال)?منهج",
        r"(?:ليس|ليست)\s+(?:من|ضمن)\s+(?:ال)?منهج",
        r"(?:مو|ما)\s+(?:من|ضمن)\s+(?:ال)?منهج",
        r"(?:غير)\s+(?:موجود|موجوده|وارد|وارده|مشمول|مشموله|مقرر|مقرره)\s+(?:في|ضمن|ب)?\s*(?:ال)?منهج",
        r"(?:مو|ما)\s+(?:موجود|موجوده|وارد|وارده)\s+(?:في|ضمن|ب)?\s*(?:ال)?منهج",
        r"(?:لا|لم)\s+(?:يدخل|تدخل|يندرج|تندرج|يشمل|تشمل|يرد|ترد|يذكر|تذكر)\s+(?:في|ضمن|ب)?\s*(?:ال)?منهج",
        r"not\s+(?:in|part\s+of|covered\s+by)\s+(?:the\s+)?(?:curriculum|syllabus)",
        r"outside\s+(?:the\s+)?(?:curriculum|syllabus)",
        r"not\s+(?:included|present)\s+in\s+(?:the\s+)?(?:curriculum|syllabus)",
    )
    return any(re.search(pattern, text, re.IGNORECASE) for pattern in patterns)


def remove_unverified_curriculum_scope_claims(answer):
    """يحذف جمل الاستبعاد غير الموثقة مع إبقاء بقية الإجابة."""
    parts = re.split(r"(?<=[.!؟?])\s+|[\n]+|[،؛;]\s*", str(answer or ""))
    kept = [
        part.strip() for part in parts
        if part.strip() and not has_unverified_curriculum_scope_claim(part)
    ]
    return "\n".join(kept).strip()


def textbook_cache_is_safe(hits):
    """اقبل الاسترجاع المشابه فقط إذا كانت المراجع كتباً ومخزونة بسياسة المنهج الحالية."""
    return bool(hits) and all(
        h.get("kind") == "book" and h.get("profile") == CURRICULUM_PROFILE
        for h in hits
    )

def ai_rules_text():
    parts = [MODE_TEXT[ans_mode()]] + ([LEN_MODES[_len_mode()]] if LEN_MODES.get(_len_mode()) else []) + ai_rules()
    return ("\n\n[تعليمات إضافية من صاحب البوت — التزم بها]\n" + "\n".join("- " + r for r in parts)) if parts else ""
def sys_ver(): return hashlib.md5((CURRICULUM_PROFILE + "|" + _sys_base() + "|" + "|".join(ai_rules()) + "|" + _len_mode() + "|" + ans_mode()).encode("utf-8")).hexdigest()[:6]
def stream_on(): return (_xcache("stream_on", lambda: qcfg("stream_on", "1"), 15) or "1") != "0"

# ── كاش الأسئلة المكررة ──
def cache_on(): return (_xcache("cache_on", lambda: qcfg("cache_on", "1"), 15) or "1") != "0"

def _answer_cache_allowed(subject, nocache=False, multi=None, from_image=False, group=False, intent="study"):
    """لا نستخدم الكاش للمواد العلمية أو إذا تعذّر تحديد المادة؛ يلزم فحص دليل الكتاب."""
    return bool(subject) and not (nocache or multi or from_image or group or intent == "follow") and subject not in SIXTH_SCIENTIFIC_SUBJECTS

def _hit_min(h): return {k: h.get(k) for k in ("kind", "title", "year", "round", "page", "subject", "cov", "qn", "sid")} | {"chunk_rowid": h.get("chunk_rowid", h.get("rid")), "raw": (h.get("raw") or "")[:200], "profile": CURRICULUM_PROFILE}
def cache_get(ck):
    try:
        with db() as con:
            r = con.execute("SELECT ans,hits FROM ans_cache WHERE h=? AND created>?", (ck, int(time.time()) - 14 * 86400)).fetchone()
            if not r: return None
            con.execute("UPDATE ans_cache SET n=n+1 WHERE h=?", (ck,))
        return r["ans"], json.loads(r["hits"] or "[]")
    except Exception as e:
        log.warning("cache get: %s", e); return None
def cache_put(ck, subject, q, ans, hits):
    try:
        with db() as con:
            con.execute("INSERT OR REPLACE INTO ans_cache(h,subject,q,ans,hits,created,n) VALUES(?,?,?,?,?,?,0)", (ck, subject or "", q[:300], ans, json.dumps([_hit_min(h) for h in hits], ensure_ascii=False), int(time.time())))
            if random.random() < 0.03: con.execute("DELETE FROM ans_cache WHERE h NOT IN (SELECT h FROM ans_cache ORDER BY created DESC LIMIT 3000)")
    except Exception as e: log.warning("cache put: %s", e)

def cache_similar(question, subject="", min_sim=0.75):
    """عند فشل كل المزوّدين: أقرب جواب مخزّن لسؤال مشابه (تشابه كلمات ≥ 75%) أو None."""
    qt = set(tokens(question))
    if len(qt) < 2: return None
    try:
        with db() as con:
            rows = con.execute("SELECT q,ans,hits FROM ans_cache WHERE (?='' OR subject=?) AND created>? ORDER BY n DESC, created DESC LIMIT 400",
                               (subject or "", subject or "", int(time.time()) - 30 * 86400)).fetchall()
    except Exception: return None
    best, bs = None, 0.0
    for r in rows:
        ct = set(tokens(r["q"] or ""))
        if not ct: continue
        sim = len(qt & ct) / len(qt | ct)
        if sim > bs: best, bs = r, sim
    if best is None or bs < min_sim: return None
    try: return best["ans"], json.loads(best["hits"] or "[]")
    except Exception: return None

def ai_init():
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS answer_fb(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, subject TEXT DEFAULT '', q TEXT NOT NULL, a TEXT NOT NULL DEFAULT '', rating INTEGER NOT NULL, prov TEXT DEFAULT '', created_at INTEGER NOT NULL);
        CREATE INDEX IF NOT EXISTS idx_fb_r ON answer_fb(rating, created_at);
        CREATE TABLE IF NOT EXISTS ans_cache(h TEXT PRIMARY KEY, subject TEXT DEFAULT '', q TEXT DEFAULT '', ans TEXT NOT NULL, hits TEXT NOT NULL DEFAULT '[]', created INTEGER NOT NULL, n INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS book_imports(book_id TEXT NOT NULL, part INTEGER NOT NULL, source_id INTEGER NOT NULL, pages INTEGER NOT NULL DEFAULT 0, chunks INTEGER NOT NULL DEFAULT 0, at TEXT NOT NULL, PRIMARY KEY(book_id, part));
        CREATE TABLE IF NOT EXISTS cfg_hist(id INTEGER PRIMARY KEY AUTOINCREMENT, k TEXT NOT NULL, old TEXT NOT NULL DEFAULT '', new TEXT NOT NULL DEFAULT '', at INTEGER NOT NULL, by INTEGER NOT NULL DEFAULT 0, undone INTEGER NOT NULL DEFAULT 0);
        """)

def build_system(uid, subject, channel, name="", group=False, generic=False):
    """generic=True: بلا اسم الطالب ولا أدائه (حتى يصلح الجواب للكاش)."""
    u = db_get_user(uid)
    sys_ = _sys_base() + (FMT_APP if channel == "app" else FMT_TELEGRAM)
    if group: sys_ += FMT_GROUP
    sys_ += ai_rules_text()
    # تُضاف بعد تعليمات المالك حتى لا يستطيع وضع «مرن» إلغاء قيد الكتاب المدرسي.
    sys_ += "\n\n" + TEXTBOOK_POLICY
    ctx = []
    if name and not generic: ctx.append(f"اسم الطالب: {name}")
    if u.get("grade"): ctx.append(f"الصف: {u['grade']}")
    if subject in SUBJECT_PROMPTS: ctx.append(SUBJECT_PROMPTS[subject])
    elif u.get("preferred_subject") in SUBJECT_PROMPTS: ctx.append("المادة المفضلة للطالب: " + subj_name(u["preferred_subject"]))
    perf = None if generic else db_student_summary(uid)
    if perf: ctx.append(f"أداؤه في اختباراته الأخيرة: {perf} (ركّز على نقاط ضعفه بلطف)")
    if ctx: sys_ += "\n\n[عن هذا الطالب تحديداً]\n" + "\n".join(ctx)
    return sys_

def refs_block(hits):
    if not hits: return ""
    lines = ["[مقاطع من الكتب]"]
    for i, h in enumerate(hits, 1):
        lines.append(f"[{i}] {src_label(h)}\n{h['raw'][:1100]}")
    lines.append("[نهاية المقاطع]\n")
    return "\n".join(lines)

# ── موجّه النيّة: دراسة / دردشة / متابعة قصيرة (بلا استدعاء نموذج إضافي) ──
SYSTEM_CHAT = """أنت «الأستاذ» — مساعد دراسي عراقي ودود لطلبة السادس الإعدادي، طوّرك صاحب البوت (المالك).
ردّ على رسالة الطالب الحالية فقط، بلهجة عراقية بسيطة وقصيرة (سطر إلى 3 أسطر). لا تكمل أي درس أو موضوع سابق، ولا تذكر كتباً إلا إذا طلب.
إذا قال إنه هو من طوّرك أو صنعك فرحّب به وشكره وقل إنك جاهز لأي تعديل أو سؤال. إذا شكرك أو مدحك فاشكره بخفة. إذا كان متعباً أو متضايقاً فشجّعه بجملة صادقة واقترح استراحة قصيرة ثم الرجوع للدراسة.
إن لم تفهم قصده فاسأله سؤالاً واحداً قصيراً. لا تختلق معلومات عن نفسك."""
def _wre(words, suffix=True):
    w = "|".join(sorted({ar_norm(x) for x in words}, key=len, reverse=True))
    return re.compile(r"(?<![ء-ي])(?:و|ف|ب|ل|ال)?(?:" + w + r")" + (r"(?:ني|لي|لنا|ها|هم|ه|ك|نا)?" if suffix else "") + r"(?![ء-ي])")
_STUDY_CUES = _wre(["اشرح", "شرح", "حل", "حلل", "اعراب", "اعرب", "معادلة", "قانون", "درس", "فصل", "ملزمة", "سؤال", "اسئلة", "تمرين", "مسألة", "مثال", "اختبار", "كويز",
                    "لخص", "ملخص", "معنى", "عرف", "الفرق", "اثبت", "احسب", "ترجم", "قاعدة", "نحو", "فيزياء", "كيمياء", "احياء", "رياضيات", "عربي", "انكليزي", "انجليزي",
                    "اسلامية", "تاريخ", "جغرافية", "ادب", "كتاب", "ملزمه", "مادة", "امتحان", "نتيجة", "درجة", "جدول", "خطة"])
_CHAT_RE = _wre(["طورتك", "سويتك", "صممتك", "برمجتك", "صنعتك", "مطورك", "مبرمجك", "صانعك", "سواك", "صنعك", "طورك", "منو انت", "من انت", "شنو انت", "شسمك", "اسمك", "هلا", "هلو", "هاي",
                 "مرحبا", "اهلا", "السلام", "صباح", "مساء", "شكرا", "تسلم", "يسلمو", "عاش", "يعطيك", "احبك", "ممتاز", "حلو", "رائع", "مبدع", "جيد", "تمام", "شلونك", "شخبارك",
                 "اخبارك", "باي", "وداعا", "تصبح", "غبي", "ما تفهم", "نكتة", "نكته", "اضحك", "تعبان", "زهقان", "ملل", "متضايق", "حزين", "خايف", "زين", "كفو", "بطل", "حبيبي", "تدلل"], suffix=False)
_FOLLOW_RE = re.compile(r"^(?:" + "|".join(sorted((ar_norm(x) for x in ["كمل", "كملها", "كمللي", "كمل شرحك", "زيد", "زيدني", "اكثر", "وبعد", "بعد", "ليش", "لماذا", "شلون", "كيف", "شلون يعني", "ما فهمت", "مافهمت", "ما افتهم", "مافتهم", "ما افتهمت", "مافتهمت", "ما استوعبت", "مااستوعبت", "اعد", "اعدها", "اعدلي", "عيد", "عيدها", "عيدلي", "مثال", "مثال ثاني", "مثال ابسط", "بسط", "بسطها", "وضح", "وضحها", "وضحلي", "اشرحلي", "فسرلي", "فهمني", "مو واضح", "مو واضحة", "شنو تقصد", "قصدك شنو", "اختصر", "اختصرها", "لا مو هذا", "مو هذا", "هذا قصدي", "مو هيج", "غلط"]), key=len, reverse=True)) + r")(?:\s|$)")
# كلمات تأتي بعد صيغة المتابعة ولا تغيّر المعنى («ليش هيج»). أي كلمة غيرها تعني سؤالاً جديداً.
_FOLLOW_FILL = {ar_norm(x) for x in ["هذا", "هذي", "هاي", "هيج", "هيچ", "ذاك", "ذيج", "بيها", "بيه", "منها", "منه", "عليها", "عليه", "النقطة", "الجزئية", "الخطوة", "ثاني", "ثانيه", "ثانية", "ثالث", "ابسط", "شوي", "شوية", "مره", "مرة", "ثانيه", "ثانية", "اخرى", "يعني", "طيب", "بعد", "اكثر", "لو", "و", "ها", "لي", "لنا"]}
_QWORD = re.compile(r"^(?:شنو|ليش|كيف|شلون|هل|متى|وين|اين|كم|لماذا|ماذا|ما|منو|من)\s")
_IDENT = _wre(["منو انت", "من انت", "شنو انت", "شسمك", "اسمك", "شلونك", "شخبارك", "اخبارك"], suffix=False)
def classify_intent(text):
    low = re.sub(r"[^\w\s]", " ", ar_norm(text or "")).strip(); words = low.split(); n = len(words)
    if not low: return "study"
    mf = _FOLLOW_RE.match(low) if n <= 5 else None
    if mf and all(w in _FOLLOW_FILL or w in _STOP_N for w in low[mf.end():].split()): return "follow"   # متابعة حقيقية فقط
    if n > 10 or _STUDY_CUES.search(low): return "study"
    if _CHAT_RE.search(low):
        if _QWORD.match(low) and not _IDENT.search(low): return "study"      # «شنو الفرق…» سؤال دراسي لا دردشة
        return "chat"
    return "study"

def chat_reply(uid, text, channel="telegram", name="", chat_id=0, save=True, history_before_id=None):
    system = SYSTEM_CHAT + (f"\nاسم الطالب: {name}" if name else "")
    source = "miniapp" if channel == "app" else "telegram"
    history = (db_history_before(uid, chat_id, history_before_id, 4, source=source)
               if history_before_id is not None else db_history(uid, chat_id, 4, source=source))
    ans = llm(system, history, text, max_tokens=320, temperature=0.7)
    if save:
        src = "miniapp" if channel == "app" else "telegram"
        db_save_message(uid, "user", text, src, chat_id); db_save_message(uid, "assistant", ans, src, chat_id)
    return ans

_DASHBOARD_METRICS_ENABLED = _env("DASHBOARD_METRICS_ENABLED", "0").lower() in ("1", "true", "yes", "on")
_DASHBOARD_METRICS_PATH = _env("DASHBOARD_METRICS_PATH", os.path.join(APP_DIR, "data", "dashboard_events.jsonl"))
_DASHBOARD_METRICS_LOCK = threading.Lock()

def _record_dashboard_event(result=None, failed=False):
    """Append only stage statuses; never persist question, answer, user/chat IDs or hashes."""
    if not _DASHBOARD_METRICS_ENABLED:
        return
    try:
        meta = getattr(_META, "v", {}) or {}
        if not isinstance(meta, dict): meta = {}
        answer = result[0] if isinstance(result, tuple) and result else ""
        hits = meta.get("hits") or []
        provider = str(meta.get("prov") or "").strip().lower()
        cached = provider in {"cache", "fixed", "cache-fallback", "curriculum-index"}
        stages = {
            "received": "ok",
            "context": "ok",
            "retrieval": "ok" if hits else "empty",
            "evidence": "ok" if hits else "missing",
            "model": ("skipped" if cached else ("ok" if provider else "unknown")),
            "answer": "error" if failed else ("ok" if isinstance(answer, str) and answer.strip() else "empty"),
            "error": "error" if failed else "ok",
        }
        decision = "error" if failed else ("answered" if stages["answer"] == "ok" else "review_required")
        row = {"decision": decision, "stage_status": stages,
               "provider_status": {"model": stages["model"]}}
        target = Path(_DASHBOARD_METRICS_PATH)
        target.parent.mkdir(parents=True, exist_ok=True)
        with _DASHBOARD_METRICS_LOCK:
            with target.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    except Exception:
        # Monitoring must never interrupt a student's answer.
        log.warning("dashboard metrics append failed", exc_info=True)

def ask_teacher(uid, question, subject="", chat_id=0, channel="telegram", name="", group=False, save=True, max_tokens=1400, shown=None, from_image=False, on_delta=None, nocache=False, history_before_id=None):
    trace_writer = globals().get("_append_question_trace")
    begin_trace = globals().get("_begin_question_trace")
    finish_trace = globals().get("_finish_question_trace")
    tracing_enabled = bool(trace_writer and begin_trace and finish_trace) and _env("QUESTION_TRACE_ENABLED", "1").lower() in ("1", "true", "yes", "on")
    if globals().get("_DASHBOARD_METRICS_ENABLED", False) or tracing_enabled:
        _META.v = {"q": question, "subject": subject}
    result = None
    failed = False
    trace_started = time.time() if tracing_enabled else None
    if tracing_enabled:
        try:
            _LAST.trace_attempts = []
            begin_trace(question, channel, subject)
            _trace_event("received", "استلام السؤال", "ok", "وصل السؤال إلى محرك الأستاذ.", meta={"route": channel})
            _trace_event("intent", "تحديد نوع السؤال", "ok", "يجري تحديد مسار السؤال الدراسي أو الحواري.")
        except Exception:
            tracing_enabled = False
            log.warning("could not start private question trace", exc_info=True)
    try:
        if not group and not from_image and classify_intent(question) != "chat":
            result = ask_multi(uid, question, subject, chat_id, channel, name, group, save=save, shown=shown,
                               from_image=from_image, nocache=nocache, history_before_id=history_before_id)
            if result: return result
        result = _ask_one(uid, question, subject, chat_id, channel, name, group, save, max_tokens, shown, from_image,
                          on_delta=on_delta, nocache=nocache, history_before_id=history_before_id)
        return result
    except Exception:
        failed = True
        _trace_event("request_error", "فشل مسار السؤال", "error", "انتهى الطلب باستثناء قبل إنتاج الجواب.")
        raise
    finally:
        if globals().get("_DASHBOARD_METRICS_ENABLED", False):
            _record_dashboard_event(result, failed)
        if tracing_enabled:
            try:
                trace_meta = dict(getattr(_META, "v", {}) or {})
                attempts = trace_meta.get("provider_attempts") or list(getattr(_LAST, "trace_attempts", []) or [])
                if attempts and not trace_meta.get("provider_attempts"):
                    trace_meta["provider_attempts"] = attempts
                finish_trace(result, failed, channel, trace_meta, trace_started)
            except Exception:
                log.warning("private question trace finalize failed", exc_info=True)

_LAT = deque(maxlen=100)       # (مزوّد، ثواني، نوع السؤال) لتشخيص السرعة بـ /ai status

def _ask_one(uid, question, subject="", chat_id=0, channel="telegram", name="", group=False, save=True, max_tokens=1400, shown=None, from_image=False, multi=None, nocache=False, on_delta=None, history_before_id=None):
    """المسار الرئيسي: كاش ← بحث في الكتب (بفلتر صلة) ← ذاكرة هذا الطالب فقط ← النموذج. يرجع (answer, hits)."""
    hits = []
    intent = "study" if from_image else classify_intent(question)
    _trace_event("intent", "تصنيف السؤال", "ok", "نوع الطلب: " + intent, meta={"intent": intent})
    if intent == "chat":
        _trace_event("chat_route", "مسار المحادثة المباشرة", "running", "السؤال مصنّف كمحادثة وليس سؤال منهجي.")
        a = chat_reply(uid, question, channel, name, chat_id, save, history_before_id=history_before_id)
        _META.v = {"kind": "chat", "q": question, "prov": getattr(_LAST, "v", "")}
        _trace_event("chat_route", "اكتمال مسار المحادثة", "ok", "تم إنتاج الرد.", meta={"provider": getattr(_LAST, "v", "")})
        return a, []
    supplied_subject = subject in SUBJECTS and subject != "general"
    subject = resolve_study_subject(subject, question)
    subject_method = "explicit" if supplied_subject else ("keyword" if subject else "unmatched")
    _trace_event("subject", "تحديد المادة", "ok" if subject else "partial",
                 "المادة: " + (subj_name(subject) if subject else "لم تُحدد بعد."),
                 meta={"subject": subject, "resolution_method": subject_method,
                       "normalized_question_length": len(ar_norm(question or ""))})
    kind = None if (intent == "follow" or from_image) else q_kind(question)
    src = "miniapp" if channel == "app" else "telegram"

    # إذا طلبنا من الطالب اسم المادة لسؤال فهرس، اربط إجابته القصيرة بالسؤال السابق فقط.
    curriculum_subject_reply = False
    curriculum_catalogue_followup = False
    recent = []
    if not from_image:
        recent = db_history(uid, chat_id, 4, source=src)
        if intent == "study" and is_curriculum_subject_reply(question, recent):
            intent = "follow"
            curriculum_subject_reply = True
        elif is_curriculum_catalogue_followup(question, recent):
            # «وشنو أول موضوع بالفصل؟» قد يصنف كسؤال جديد؛ اربطه بالفصل السابق.
            intent = "follow"
            curriculum_catalogue_followup = True

    # ── كاش الأسئلة المكررة ──
    ck = None; fk = None
    cache_allowed = _answer_cache_allowed(subject, nocache, multi, from_image, group, intent) and cache_on()
    if cache_allowed:
        _trace_event("cache_lookup", "البحث عن جواب محفوظ", "running", "يفحص أولاً تصحيح المالك ثم الكاش.")
        toks = sorted(set(tokens(question)))
        if len(toks) >= 3 and len(question) <= 300:
            ck = hashlib.md5((CURRICULUM_PROFILE + "#" + "|".join(toks) + "#" + (subject or "") + "#" + channel + "#" + sys_ver()).encode("utf-8")).hexdigest()[:20]
            fk = hashlib.md5((CURRICULUM_PROFILE + "#" + "|".join(toks) + "#" + (subject or "") + "#" + channel).encode("utf-8")).hexdigest()[:20]
            # تصحيحات المالك بلا مقاطع كتابية لا تتجاوز بوابة المنهج للمواد العلمية.
            fx = fixed_get(fk) if subject not in SIXTH_SCIENTIFIC_SUBJECTS else None
            got = (fx, []) if fx else cache_get(ck)
            if got and subject in SIXTH_SCIENTIFIC_SUBJECTS and not textbook_cache_is_safe(got[1]):
                got = None
            if got:
                ans, hits = got
                guarded = guard_unverified_curriculum_claim(ans)
                if guarded != ans:
                    _trace_event("curriculum_scope_guard", "منع حكم غير موثق بخروج السؤال من المنهج", "warning",
                                 "أزيل ادعاء غير مسند؛ عدم ظهور نتيجة بحث لا يثبت غياب الموضوع.")
                    ans = guarded
                source_name = "تصحيح المالك" if fx else "ذاكرة الأسئلة"
                _trace_event("cache_lookup", "العثور على جواب محفوظ", "success", "تم اختيار الجواب من " + source_name + "؛ لذلك لن نرسل السؤال إلى المزوّدين.", meta={"cache": source_name})
                _META.v = {"kind": kind, "q": question, "prov": "fixed" if fx else "cache", "ck": ck, "fk": fk, "subject": subject, "hits": [_hit_ref(h) for h in hits]}
                if save:
                    db_save_message(uid, "user", shown or question, src, chat_id); db_save_message(uid, "assistant", ans, src, chat_id)
                touch_activity(uid, 1)
                return ans, hits
            _trace_event("cache_lookup", "نتيجة البحث في الذاكرة", "empty", "لم يوجد جواب محفوظ مطابق؛ ننتقل إلى فهرس الكتب.")
        else:
            _trace_event("cache_lookup", "تجاوز فحص الذاكرة", "skipped", "السؤال أقصر من شروط البحث عن جواب مكرر.")
    else:
        _trace_event("cache_lookup", "تجاوز فحص الذاكرة", "skipped", "الكاش غير مسموح لهذا النوع من الطلب أو معطّل.")

    chat_source = "miniapp" if channel == "app" else "telegram"
    squery = question
    if intent == "follow":
        prior = (db_history_before(uid, chat_id, history_before_id, 6, source=chat_source)
                 if history_before_id is not None else db_history(uid, chat_id, 6, source=chat_source))
        prev = [h for h in prior if h.get("role") == "user"]
        if prev: squery = (prev[-1].get("content") or "")[:300] + " " + question
    subject = resolve_study_subject(subject, squery)
    # أسئلة الفهرس تُجاب من بيانات الفهرس المحدودة أو تطلب توضيحاً؛ لا تمر إلى تخمين النموذج.
    if not from_image and (intent != "follow" or curriculum_subject_reply or curriculum_catalogue_followup):
        _trace_event("curriculum_index", "فحص فهرس المنهج", "running", "يفحص هل السؤال من نوع بيانات الفهرس المباشر.")
        catalogue_answer = curriculum_catalogue_response(squery, subject)
        if catalogue_answer is not None:
            _trace_event("curriculum_index", "الإجابة من فهرس المنهج", "success", "تمت الإجابة من بيانات الفهرس دون استدعاء نموذج.")
            if save:
                db_save_message(uid, "user", shown or question, src, chat_id)
                db_save_message(uid, "assistant", catalogue_answer, src, chat_id)
            _META.v = {"kind": "curriculum_index", "q": question, "prov": "curriculum-index",
                       "ck": None, "fk": None, "subject": subject, "hits": []}
            touch_activity(uid, 1)
            return catalogue_answer, []
        _trace_event("curriculum_index", "فهرس المنهج لا يحسم السؤال", "empty", "لا توجد إجابة فهرسية مباشرة؛ نتابع إلى البحث في الكتاب.")
    qtype = question_type(question)
    search_failed = False
    search_started = time.time()
    _trace_event("textbook_search", "البحث في الكتب المدرسية", "running", "يبحث عن مقاطع مرتبطة بالسؤال داخل كتب المادة.")
    try:
        hits = _relevant_hits(search_textbook_chunks(squery[:400], subject, 5, qtype))
    except Exception as e:
        log.warning("textbook search failed: %s", e)
        hits = []
        search_failed = True
    if hits and subject not in SIXTH_SCIENTIFIC_SUBJECTS:
        matched_subjects = {
            str(hit.get("subject") or "")
            for hit in hits
            if hit.get("subject") in SIXTH_SCIENTIFIC_SUBJECTS
        }
        if len(matched_subjects) == 1:
            subject = next(iter(matched_subjects))
            _trace_event(
                "subject_from_evidence", "تحديد المادة من نتيجة الكتاب", "success",
                "تم تحديد المادة من كتاب طالب اجتاز البحث وفلتر الصلة.",
                meta={"subject": subject, "source_count": len(hits)},
            )
    search_ms = int((time.time() - search_started) * 1000)
    indexed_year = 0
    if subject and not search_failed:
        try:
            indexed_year = latest_student_book_year(subject)
        except Exception:
            log.warning("could not inspect textbook index for %s", subject, exc_info=True)
    source_titles = [str(h.get("title") or h.get("book") or h.get("source") or "مصدر")[:100] for h in hits[:8]]
    if hits:
        search_detail = "تم العثور على " + str(len(hits)) + " مقطعاً: " + ", ".join(source_titles)
    elif search_failed:
        search_detail = "تعذّر الوصول إلى فهرس الكتب؛ ستُجرّب إجابة عامة مع توضيح غياب الدليل."
    elif not subject:
        search_detail = "لم تتحدد المادة؛ لم يُجرَ بحث عشوائي في كتب مواد أخرى."
    elif not indexed_year:
        search_detail = "لا توجد طبعة كتاب طالب مكتملة ومفهرسة لهذه المادة على السيرفر."
    else:
        search_detail = f"كتاب المادة مفهرس للطبعة {indexed_year}، لكن لا يوجد مقطع مطابق كافٍ."
    _trace_event("textbook_search", "نتيجة البحث في الكتب", "error" if search_failed else ("success" if hits else "empty"),
                 search_detail, search_ms,
                 {"source_count": len(hits), "source_titles": source_titles,
                  "subject": subject, "indexed_year": indexed_year})
    if hits:
        evidence = []
        for i, hit in enumerate(hits[:5], 1):
            title = str(hit.get("title") or hit.get("book") or hit.get("source") or "مصدر")[:100]
            page = str(hit.get("page") or "")
            excerpt = str(hit.get("raw") or hit.get("text") or "")[:420]
            evidence.append(f"[{i}] {title}" + (f" · صفحة {page}" if page else "") + ("\n" + excerpt if excerpt else ""))
        _trace_event("source_evidence", "الأدلة النصية المسترجعة", "success", "\n\n".join(evidence),
                     meta={"source_count": len(hits), "source_titles": source_titles})
    fallback_note = textbook_source_note(subject, search_failed, indexed_year) if not hits else ""
    if not hits and not from_image:
        _trace_event(
            "textbook_fallback", "متابعة الإجابة دون مقطع كتابي", "partial",
            fallback_note, meta={"subject": subject, "indexed_year": indexed_year,
                                 "search_failed": bool(search_failed)}
        )
        _trace_event(
            "answer_generation", "متابعة توليد الجواب", "running",
            "لا يوجد دليل كتابي مطابق؛ سيُستدعى النموذج للإجابة من المعرفة العلمية مع توضيح المصدر."
        )
    generic = ck is not None and bool(hits) and not db_student_summary(uid)
    context_started = time.time()
    _trace_event("context_build", "تجهيز سياق الإجابة", "running", "يجمع تعليمات المنهج والمادة والمقاطع المسترجعة.")
    system = build_system(uid, subject, channel, name, group, generic=generic)
    # لا نمرّر محادثة الموضوع السابق إلى سؤال دراسي مستقل؛ السياق السابق للمتابعات الصريحة فقط.
    history = []
    if intent == "follow" and not generic and (not nocache or history_before_id is not None):
        history = (db_history_before(uid, chat_id, history_before_id, MAX_HISTORY, source=chat_source)
                   if history_before_id is not None else db_history(uid, chat_id, MAX_HISTORY, source=chat_source))
    label = "سؤال/أسئلة الطالب (نص مقروء من صورة أرسلها، حلّها أو اشرحها بترتيب واضح): " if from_image else "سؤال الطالب: "
    user_msg = refs_block(hits) + label + question
    if intent == "follow": user_msg += "\n(رسالة متابعة قصيرة: يقصد بها آخر موضوع في المحادثة)"
    if kind in ANS_SHAPES: user_msg += f"\n(شكل الجواب: {ANS_SHAPES[kind]})"
    if from_image and is_math_image_question(question):
        user_msg += "\n" + MATH_IMAGE_ANSWER_POLICY
    if hits:
        user_msg += "\n(المقاطع أعلاه من الكتاب المدرسي فقط: اعتمدها مرجعاً حاكماً، والتزم بطريقة الكتاب وقوانينه ومصطلحاته. لا تستبدل الحل بطريقة أخرى ولا تضف معلومة من خارج هذه المقاطع. ضع إحالة [رقم المقطع] بعد كل معلومة يثبتها المقطع.)"
    elif from_image:
        user_msg += (
            "\n[السؤال مستخرج من صورة الطالب ولم تُسترجع مقاطع كتابية. اعتمد فقط على نص المسألة الظاهر "
            "في الصورة/تفريغها؛ لا تنسب أي معلومة إلى الكتاب إذا لم تكن ظاهرة، وإذا كانت المعطيات غير مقروءة فاطلب صورة أوضح.]"
        )
    else:
        user_msg += (
            "\n[لم يُعثر على مقطع مطابق من كتاب الطالب. أجب من المعرفة العلمية الموثوقة وبطريقة واضحة. "
            "لا تدّعِ أن الجواب من الكتاب، ولا تختلق إحالة أو رقم صفحة. لا تستنتج أن السؤال خارج المنهج "
            "أو غير مقرر لمجرد أن البحث لم يعثر على مقطع؛ غياب النتيجة لا يثبت غياب الموضوع. إذا كانت المعلومة "
            "تعتمد على تفاصيل طبعة المنهج الحالية وغير متأكد منها، صرّح بذلك بدلاً من التخمين.]"
        )
    if multi: user_msg += f"\n(هذا السؤال رقم {multi[0]} من {multi[1]} أسئلة أرسلها الطالب؛ جاوب عليه وحده وباختصار منظم)"
    _trace_event("context_build", "اكتمال تجهيز السياق", "ok",
                 f"تم تجهيز السؤال مع {len(hits)} مقطعاً مرجعياً.", int((time.time() - context_started) * 1000),
                 {"source_count": len(hits), "subject": subject})
    t0 = time.time()
    _trace_event("answer_generation", "إرسال السؤال إلى الذكاء الاصطناعي", "running",
                 "تبدأ تجربة المزوّدين بالتتابع، ويتوقف المسار عند أول جواب صالح.")
    try:
        # احتفظ بمسودة النموذج داخلياً حتى نفحص أي ادعاء غير موثق حول نطاق المنهج.
        ans = llm(system, history, user_msg, max_tokens=max_tokens, order=answer_order(), on_delta=None,
                  think="low" if kind == "problem" else "none", budget=IMAGE_ANSWER_BUDGET if from_image else None)
        if has_unverified_curriculum_scope_claim(ans):
            _trace_event(
                "scope_claim_guard", "منع حكم غير موثق على نطاق المنهج", "warning",
                "أنتج النموذج حكماً بأن السؤال مستبعد دون دليل رسمي؛ أُعيد طلب الإجابة دون هذا الاستنتاج.",
                meta={"subject": subject, "source_count": len(hits)}
            )
            retry_msg = user_msg + (
                "\n\n[تصحيح إلزامي: لا يوجد في السياق مصدر رسمي يثبت أن السؤال مستبعد من المنهج. "
                "عدم العثور على مقطع أو عدم تحديد المادة أو فشل الفهرس لا يثبت أن السؤال خارج المنهج. "
                "أجب عن السؤال نفسه مباشرة من المعرفة العلمية الموثوقة، ولا تصدر حكماً على دخوله أو خروجه من المنهج، "
                "ولا تطلب صفحة لمجرد أن البحث لم يعثر على نتيجة.]"
            )
            try:
                corrected = llm(
                    system, history, retry_msg, max_tokens=max_tokens, order=answer_order(),
                    on_delta=None, think="low" if kind == "problem" else "none",
                    budget=IMAGE_ANSWER_BUDGET if from_image else None
                )
            except Exception as retry_error:
                log.warning("scope-claim correction failed: %s", str(retry_error)[:160])
                corrected = ""
            if corrected and not has_unverified_curriculum_scope_claim(corrected):
                ans = corrected
                _trace_event("scope_claim_guard", "نجح تصحيح حكم نطاق المنهج", "ok",
                             "أُعيد توليد الإجابة دون ادعاء استبعاد غير موثق.")
            else:
                cleaned = remove_unverified_curriculum_scope_claims(corrected or ans)
                ans = cleaned or (
                    "ما أگدر أحكم إن السؤال خارج المنهج من عدم ظهور نتيجة البحث وحده؛ "
                    "هذا يحتاج مصدراً رسمياً يثبت الاستبعاد. أگدر أشرح المعلومة علمياً، "
                    "أو نتحقق من فهرس الكتاب والطبعة حتى نثبت موضعها."
                )
                _trace_event("scope_claim_guard", "حُذف حكم نطاق منهج غير موثق", "warning",
                             "لم ينجح التصحيح؛ أزيلت جمل الاستبعاد غير المدعومة.")
        guarded = guard_unverified_curriculum_claim(ans)
        if guarded != ans:
            _trace_event("curriculum_scope_guard", "منع ادعاء متبقٍ عن نطاق المنهج", "warning",
                         "أزيل ادعاء استبعاد غير مسند من الإجابة النهائية.")
            ans = guarded
        # لا تُرسل أجزاء إجابة قبل اكتمال فحص النطاق.
        if on_delta and stream_on():
            try:
                on_delta(ans)
            except Exception:
                log.debug("final answer stream callback failed", exc_info=True)
    except Exception as e:
        _trace_event("similar_cache_fallback", "محاولة جواب بديل من سؤال مشابه", "running",
                     "فشل مسار المزوّدين: " + str(e)[:220])
        # لا نعيد جواباً علمياً قديماً عند تعثر المزوّد؛ قد يكون مبنياً على مقطع غير ذي صلة.
        sim = None if (not _answer_cache_allowed(subject, nocache, multi, from_image, group, intent)) else cache_similar(question, subject)
        if sim and not textbook_cache_is_safe(sim[1]):
            sim = None
        if not sim:
            _trace_event("similar_cache_fallback", "لا يوجد جواب بديل آمن", "failed", "تعذّر إيجاد جواب مشابه موثّق من كتب المنهج.")
            raise
        log.warning("llm failed, served similar cached answer: %s", str(e)[:120])
        ans, hits = sim; ans = "⏳ الخدمة مزدحمة هسه، وهذا جواب لسؤال مشابه سبق:\n\n" + ans
        guarded = guard_unverified_curriculum_claim(ans)
        if guarded != ans:
            _trace_event("curriculum_scope_guard", "منع حكم غير موثق بخروج السؤال من المنهج", "warning",
                         "أزيل ادعاء غير مسند من جواب مشابه محفوظ.")
            ans = guarded
        _META.v = {"kind": kind, "q": question, "prov": "cache-fallback", "ck": None, "subject": subject}
        _trace_event("similar_cache_fallback", "استخدام جواب مشابه محفوظ", "success", "تم اختيار جواب مشابه بعد فشل المزوّدين.")
        return ans, hits
    guarded = guard_unverified_curriculum_claim(ans)
    if guarded != ans:
        _trace_event("curriculum_scope_guard", "منع حكم غير موثق بخروج السؤال من المنهج", "warning",
                     "أزيل ادعاء غير مسند من جواب النموذج؛ لا يوجد سجل رسمي شامل يثبت الغياب.")
        ans = guarded
    if fallback_note:
        ans = fallback_note + "\n\n" + ans
    prov = getattr(_LAST, "v", ""); dt = time.time() - t0
    _LAT.append((prov.split("/")[0], dt, kind or "-")); log.info("answer %.1fs via %s (%s)", dt, prov, kind or "-")
    if hits:      # أخفِ علامات الإحالة من نص الطالب، واحتفظ بأقوى دليل مسترجع حتى لو نسي النموذج ترقيمه.
        cited = sorted({int(x) for x in re.findall(r"\[(\d{1,2})\]", ans) if 1 <= int(x) <= len(hits)})
        if cited:
            ans = re.sub(r"[ \t]*\[(\d{1,2})\]", lambda mo: "" if 1 <= int(mo.group(1)) <= len(hits) else mo.group(0), ans)
            hits = [hits[i - 1] for i in cited]
        else:
            # كل المقاطع هنا اجتازت بوابة الصلة قبل إرسالها إلى النموذج؛
            # غياب [1] من صياغة النموذج لا يعني أن سجل المصدر يجب أن يصبح صفراً.
            hits = hits[:1]
    if channel == "app": ans = normalize_math(ans)
    _trace_event("answer_validation", "مراجعة ربط الجواب بالمصادر", "ok" if hits else "partial",
                 ("تم ربط سجل السؤال بأقوى مقطع مسترجع اجتاز بوابة الصلة." if hits else "الجواب بلا مقطع مباشر من الكتاب؛ ستظهر ملاحظة المصدر عند الحاجة."),
                 meta={"source_count": len(hits)})
    if generic and ck and hits and len(ans) >= 80: cache_put(ck, subject, question, ans, hits)
    if generic and ck and hits and len(ans) >= 80:
        _trace_event("cache_store", "حفظ جواب موثّق لإعادة الاستخدام", "ok", "تم حفظ الجواب بعد اجتياز شرط المصادر.")
    _META.v = {"kind": kind, "q": question, "prov": prov, "ck": ck, "fk": fk, "subject": subject, "hits": [_hit_ref(h) for h in (hits or [])], "provider_attempts": list(getattr(_LAST, "trace_attempts", []) or [])}
    if save:
        db_save_message(uid, "user", shown or question, src, chat_id)
        db_save_message(uid, "assistant", ans, src, chat_id)
    touch_activity(uid, 1)
    return ans, hits

def parse_quiz_json(text):
    t = re.sub(r"```(?:json)?", "", text or "").strip()
    dec, data = json.JSONDecoder(), None
    for i, m in enumerate(re.finditer(r"[\{\[]", t)):
        if i >= 6: break
        try: data, _ = dec.raw_decode(t, m.start()); break
        except Exception: continue
    if data is None: return []
    qs = data.get("questions") if isinstance(data, dict) else data
    out = []
    for q in qs or []:
        try:
            opts = []
            for o in q["options"]:
                o = str(o).strip()[:200]
                if o and o not in opts: opts.append(o)
            ans = int(q["answer"])
            if 2 <= len(opts) <= 5 and 0 <= ans < len(q["options"]) and str(q["q"]).strip():
                correct = str(q["options"][ans]).strip()[:200]
                if correct not in opts: continue
                out.append({"q": str(q["q"]).strip()[:700], "options": opts, "answer": opts.index(correct),
                            "explain": str(q.get("explain", "")).strip()[:500], "ref": int(q.get("ref", 0) or 0)})
        except Exception: continue
    return out

class NoSource(RuntimeError):
    """لا توجد وزاريات للمادة."""

# ═══════════════════════════════════════════════════════════════════
#        بنك الأسئلة: توليد من مقاطع الكتب + فلترة + نشر بالقناة + أكواد
# ═══════════════════════════════════════════════════════════════════
QB = {"busy": False, "err": "", "made": 0, "rej": 0, "cur": "", "last": 0.0, "why": {}}
QCHAN_WAIT = set()
QB_BAD_Q = ("المؤلف", "مؤلف", "الناشر", "الطبعة", "الغلاف", "الفهرس", "رقم الصفحة", "في أي صفحة", "دار النشر", "حقوق الطبع", "ردمك", "كم صفحة",
            "عنوان الكتاب", "اسم الكتاب", "المقدمة", "صفحة رقم", "الوحدة رقم", "الفصل رقم")
QB_BAD_OPT = ("كل ما سبق", "جميع ما سبق", "لا شيء مما سبق", "كل الاجابات", "جميع الاجابات", "كل الإجابات", "جميع الإجابات")
QB_BAD_CHUNK = ("الفهرس", "المحتويات", "حقوق الطبع", "الطبعة الاولى", "الطبعة الأولى", "ردمك", "isbn", "مطبعة", "جميع الحقوق", "وزارة التربية", "المديرية العامة")
QB_LETTERS = "أبجد"

def qb_init():
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS qbank(id INTEGER PRIMARY KEY AUTOINCREMENT, subject TEXT NOT NULL, source_id INTEGER, page INTEGER, src TEXT DEFAULT '',
            q TEXT NOT NULL, opts TEXT NOT NULL, ans INTEGER NOT NULL, explain TEXT DEFAULT '', h TEXT UNIQUE, ck TEXT DEFAULT '', status TEXT NOT NULL DEFAULT 'pend',
            sure INTEGER DEFAULT 0, reports INTEGER NOT NULL DEFAULT 0, chan INTEGER, msg INTEGER, shown INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS idx_qb_sub ON qbank(subject,status);
        CREATE INDEX IF NOT EXISTS idx_qb_ck ON qbank(ck);
        CREATE TABLE IF NOT EXISTS qseen(user_id INTEGER NOT NULL, qid INTEGER NOT NULL, PRIMARY KEY(user_id,qid));
        CREATE TABLE IF NOT EXISTS qcfg(k TEXT PRIMARY KEY, v TEXT NOT NULL DEFAULT '');
        """)

def qcfg(k, d=""):
    try:
        with db() as con: r = con.execute("SELECT v FROM qcfg WHERE k=?", (k,)).fetchone()
        return r["v"] if r else d
    except Exception: return d

def qcfg_set(k, v):
    with db() as con: con.execute("INSERT INTO qcfg(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, str(v)))

def qb_hash(q):
    t = ar_norm(q); return hashlib.md5(re.sub(r"[^\w]", "", t).encode()).hexdigest()[:12]

def _qb_json(text):
    t = re.sub(r"```(?:json)?", "", text or "").strip(); dec = json.JSONDecoder()
    for i, m in enumerate(re.finditer(r"[\{\[]", t)):
        if i >= 6: break
        try: d, _ = dec.raw_decode(t, m.start()); return d
        except Exception: continue
    return None

def _qb_fix_ar(s): return re.sub(r"\s+", " ", ar_norm(str(s or "")))

def qb_good_chunk(h, subject=""):
    """يفحص مقطعاً تعليمياً من لغة الكتاب؛ العربي للمواد العربية واللاتيني للإنكليزي/الفرنسي."""
    raw = h.get("raw") or ""; n = len(raw)
    if not 350 <= n <= 2000: return False
    body = len(re.sub(r"\s", "", raw))
    if not body: return False
    arabic = len(re.findall(r"[؀-ۿ]", raw))
    latin = len(re.findall(r"[A-Za-z]", raw))
    if subject in ("english", "french"):
        if latin / body < 0.22: return False
    elif arabic / body < 0.55:
        return False
    low = raw.lower()
    return not any(b.lower() in low for b in QB_BAD_CHUNK)

def qb_counts():
    """يعرض فقط الأسئلة المرتبطة بأحدث كتب الطالب المقبولة لكل مادة."""
    with db() as con:
        rows = con.execute(
            "SELECT q.subject,q.status,s.title,s.kind,s.year,s.pages AS source_pages FROM qbank q "
            "JOIN sources s ON s.id=q.source_id WHERE q.q!='—'"
        ).fetchall()
    with db() as con:
        book_sources = [dict(x) for x in con.execute(
            "SELECT title,kind,year,subject,pages FROM sources WHERE kind='book' AND chunks>0"
        ).fetchall()]
    latest_by_subject = {
        sub: _latest_student_book_year(book_sources, sub)
        for sub in SIXTH_SCIENTIFIC_SUBJECTS
    }
    out = {}
    for r in rows:
        meta = {"title": r["title"], "kind": r["kind"], "year": r["year"], "subject": r["subject"], "source_pages": r["source_pages"]}
        if r["subject"] not in SIXTH_SCIENTIFIC_SUBJECTS or not is_latest_student_textbook_source(meta, latest_by_subject.get(r["subject"])):
            continue
        bucket = out.setdefault(r["subject"], {})
        bucket[r["status"]] = bucket.get(r["status"], 0) + 1
    return out

def qb_pick_subject():
    """يختار مادة لديها أحدث كتاب طالب مفهرس، ويحسب أسئلتها من تلك الطبعة حصراً."""
    with db() as con:
        sources = [dict(r) for r in con.execute(
            "SELECT id,subject,title,kind,year FROM sources "
            "WHERE kind='book' AND subject IS NOT NULL AND subject!='general' AND chunks>0"
        ).fetchall()]
    latest_by_subject = {
        sub: _latest_student_book_year(sources, sub)
        for sub in SIXTH_SCIENTIFIC_SUBJECTS
    }
    valid = [
        r for r in sources
        if r["subject"] in SIXTH_SCIENTIFIC_SUBJECTS
        and is_latest_student_textbook_source(r, latest_by_subject.get(r["subject"]))
    ]
    if not valid:
        return None
    ids = [int(r["id"]) for r in valid]
    marks = ",".join("?" for _ in ids)
    with db() as con:
        rows = con.execute(
            f"SELECT subject,COUNT(*) n FROM qbank WHERE q!='—' AND status IN ('live','pend') "
            f"AND source_id IN ({marks}) GROUP BY subject", ids
        ).fetchall()
    counts = {r["subject"]: int(r["n"]) for r in rows}
    tgt = int(qcfg("target", "100") or 100)
    need = sorted((counts.get(sub, 0), sub) for sub in {r["subject"] for r in valid})
    return next((sub for n, sub in need if n < tgt), None)

def qb_dup(subject, q):
    toks = set(t for t in tokens(q) if len(t) >= 3)
    if not toks: return False
    with db() as con: rows = con.execute("SELECT q FROM qbank WHERE subject=? AND status!='off' ORDER BY id DESC LIMIT 500", (subject,)).fetchall()
    for r in rows:
        o = set(t for t in tokens(r["q"]) if len(t) >= 3)
        if o and len(toks & o) / max(1, len(toks | o)) > 0.66: return True
    return False

def qb_gen_prompt(chunk, n, subject=""):
    language_note = ""
    if subject == "english":
        language_note = "المصدر من كتاب الإنكليزي. اكتب السؤال والشرح بالعربية، واختبر القواعد أو المفردات أو الفهم الوارد بالنص، واترك الخيارات بالإنكليزية عندما يكون ذلك أدق. "
    elif subject == "french":
        language_note = "المصدر من كتاب الفرنسي. اكتب السؤال والشرح بالعربية، واختبر القواعد أو المفردات أو الفهم الوارد بالنص، واترك الخيارات بالفرنسية عندما يكون ذلك أدق. "
    return ("اكتب " + str(n) + " أسئلة اختيار من متعدد بالعربية حصراً من المقطع التالي فقط. " + language_note + "ممنوع استخدام أي معلومة من خارج المقطع.\n\n[المقطع]\n" + chunk["raw"][:1800] + "\n[نهاية المقطع]\n\n"
            "القواعد:\n- كل سؤال يختبر فهماً أو معلومة مهمة (تعريف، قانون، سبب، تعليل، حساب، مقارنة، خاصية، قاعدة أو مفردة) وليس تفصيلاً شكلياً.\n"
            "- ممنوع الأسئلة عن المؤلف أو الناشر أو الطبعة أو رقم الصفحة أو الغلاف أو الفهرس أو المقدمة أو أسماء لجان.\n"
            "- السؤال واضح ومستقل (يُفهم بدون المقطع)، جملة أو جملتان.\n- أربعة خيارات قصيرة متقاربة الطول والنوع، جواب واحد صحيح قطعي، وممنوع (كل ما سبق) و(لا شيء مما سبق).\n"
            "- explain: جملة عربية قصيرة تشرح لماذا الجواب صحيح.\n- quote: اقتباس حرفي قصير (من 5 إلى 25 كلمة) منسوخ كما هو من المقطع، ولا تترجمه.\n"
            "- sure: رقم من 1 إلى 5 لمدى تأكدك من صحة الجواب.\n- اكتب المعادلات بصيغة LaTeX داخل $$...$$.\n"
            'أعد JSON فقط: {"questions":[{"q":"...","options":["...","...","...","..."],"answer":0,"explain":"...","quote":"...","sure":5}]}')

def qb_filter(it, chunk, subject):
    """6 طبقات: شكل، ممنوعات، ثقة، تأسيس على المقطع، (التحقق بنموذج ثانٍ بعدها)، عدم تكرار. يرجع (سبب الرفض أو None)."""
    try:
        q = str(it["q"]).strip(); opts = [str(o).strip() for o in it["options"]]; a = int(it["answer"])
    except Exception: return "شكل"
    if len(opts) != 4 or not 0 <= a < 4 or len(set(opts)) != 4 or any(not o or len(o) > 110 for o in opts): return "شكل"
    if not 12 <= len(q) <= 260: return "طول"
    if any(b in q for b in QB_BAD_Q): return "ممنوع"
    if any(b in _qb_fix_ar(o) or b in o for o in opts for b in QB_BAD_OPT): return "كل ما سبق"
    try: sure = int(it.get("sure", 0))
    except Exception: sure = 0
    if sure < 4: return "ثقة"
    quote = _qb_fix_ar(it.get("quote", "")); body = _qb_fix_ar(chunk["raw"])
    if len(quote) < 12 or quote not in body: return "تأسيس"
    if qb_dup(subject, q): return "تكرار"
    return None

def qb_verify(items, chunk):
    """نموذج ثانٍ يحلّ الأسئلة (بدون ما يشوف الجواب) ولا نقبل إلا المطابق."""
    if not items: return []
    shuf = []
    for it in items:
        o = list(it["options"]); c = o[int(it["answer"])]; random.shuffle(o); shuf.append((o, o.index(c)))
    lines = [f"{i + 1}) {it['q']}\n" + "\n".join(f"   {j}: {x}" for j, x in enumerate(o)) for i, (it, (o, _)) in enumerate(zip(items, shuf))]
    p = ("[المقطع]\n" + chunk["raw"][:1800] + "\n[نهاية المقطع]\n\nحلّ الأسئلة التالية اعتماداً على معرفتك العلمية والمقطع. لكل سؤال أعد رقم الخيار الصحيح (0 إلى 3) فقط إذا كنت متأكداً، وإلا أعد -1. "
         "أعد JSON فقط: مصفوفة أرقام بنفس الترتيب.\n\n" + "\n\n".join(lines))
    d = _qb_json(llm("أنت مدقّق علمي دقيق يحلّ الأسئلة بلا تخمين.", [], p, max_tokens=300, temperature=0.0))
    if isinstance(d, dict): d = next(iter(d.values()), [])
    keep = []
    for it, (o, ci), a in zip(items, shuf, d if isinstance(d, list) else []):
        try:
            if int(a) == ci: keep.append(it)
        except Exception: pass
    return keep

def qb_row_text(r, with_del=True):
    o = json.loads(r["opts"]); L = QB_LETTERS
    t = (f"🧠 <b>سؤال Q{r['id']}</b> · {esc(subj_name(r['subject']))}\n" + (f"📖 {esc(r['src'])}\n" if r["src"] else "") + f"\n{esc(r['q'])}\n\n"
         + "\n".join(f"{L[i]}) {esc(x)}" for i, x in enumerate(o)) + f"\n\n✅ الجواب: <tg-spoiler>{L[r['ans']]}) {esc(o[r['ans']])}</tg-spoiler>")
    if r["explain"]: t += f"\n💡 <tg-spoiler>{esc(r['explain'])}</tg-spoiler>"
    if with_del: t += f"\n\n🗑 للحذف: <code>/delq {r['id']}</code>"
    return t[:4000]

def qb_publish(qid):
    """ينشر سؤالاً بقناة المراجعة (إن وُجدت) ثم يفعّله. يرجع True عند النجاح."""
    chan = qcfg("chan")
    with db() as con: r = con.execute("SELECT * FROM qbank WHERE id=?", (qid,)).fetchone()
    if not r or r["status"] == "off": return True
    if not chan:
        with db() as con: con.execute("UPDATE qbank SET status='live' WHERE id=? AND status='pend'", (qid,))
        return True
    for attempt in range(2):
        try:
            m = bot.send_message(int(chan), qb_row_text(dict(r)), parse_mode="HTML", disable_web_page_preview=True)
            with db() as con: con.execute("UPDATE qbank SET status='live', chan=?, msg=? WHERE id=?", (int(chan), m.message_id, qid))
            return True
        except Exception as e:
            s = str(e); mm = re.search(r"retry after (\d+)", s)
            if mm and attempt == 0: time.sleep(min(60, int(mm.group(1)) + 1)); continue
            QB["err"] = "نشر القناة: " + s[:160]; log.warning("qb publish: %s", s[:200]); return False
    return False

def qb_flush_pending(limit=6):
    with db() as con: ids = [r["id"] for r in con.execute("SELECT id FROM qbank WHERE status='pend' ORDER BY id LIMIT ?", (limit,))]
    done = 0
    for i in ids:
        if not qb_publish(i): return -1
        done += 1; time.sleep(3.2)
    return done

def qb_cycle():
    """دورة واحدة: ينشر المعلّق، ثم يولّد دفعة من مقطع واحد. يرجع عدد الأسئلة المضافة (-1 = ما كو شغل)."""
    if qcfg("chan"):
        f = qb_flush_pending()
        if f < 0: qcfg_set("on", "0"); QB["cur"] = "توقف: تعذّر النشر بالقناة"; _qb_notify("⚠️ توقف توليد الأسئلة: ما كدرت أنشر بالقناة.\n" + esc(QB["err"]) + "\nتأكد أن البوت أدمن بالقناة وعنده صلاحية النشر، ثم شغّل التوليد من لوحة الأسئلة."); return -1
    sub = qb_pick_subject()
    if not sub: QB["cur"] = "اكتمل الهدف لكل المواد ✅"; return -1
    QB["cur"] = "أولّد: " + subj_name(sub)
    chunk = None
    latest_year = latest_student_book_year(sub)
    eligible_chunks = [
        h for h in random_chunks(sub, kinds=("book",), n=100)
        if h.get("subject") == sub and is_latest_student_textbook_source(h, latest_year)
    ]
    for h in eligible_chunks:
        with db() as con: used = con.execute("SELECT 1 FROM qbank WHERE ck=? LIMIT 1", (hashlib.md5((h["raw"][:200]).encode()).hexdigest()[:12],)).fetchone()
        if not used and qb_good_chunk(h, sub): chunk = h; break
    if not chunk: QB["cur"] = "ما لقيت مقاطع صالحة لـ " + subj_name(sub); QB["why"]["مقاطع"] = QB["why"].get("مقاطع", 0) + 1; return 0
    ck = hashlib.md5((chunk["raw"][:200]).encode()).hexdigest()[:12]
    data = _qb_json(llm("أنت مدرّس عراقي خبير تكتب أسئلة امتحانية دقيقة. أعد JSON صالحاً فقط.", [], qb_gen_prompt(chunk, 3, sub), max_tokens=2200, temperature=0.35))
    items = (data.get("questions") if isinstance(data, dict) else data) or []
    good = []
    for it in items:
        if not isinstance(it, dict): continue
        why = qb_filter(it, chunk, sub)
        if why: QB["rej"] += 1; QB["why"][why] = QB["why"].get(why, 0) + 1; continue
        good.append(it)
    ver = qb_verify(good, chunk) if good else []
    QB["rej"] += len(good) - len(ver)
    if len(good) != len(ver): QB["why"]["تحقق"] = QB["why"].get("تحقق", 0) + len(good) - len(ver)
    added = 0; src = src_label(chunk)
    for it in ver:
        o = [str(x).strip() for x in it["options"]]; c = o[int(it["answer"])]; random.shuffle(o)
        try:
            with db() as con:
                cur = con.execute("INSERT INTO qbank(subject,source_id,page,src,q,opts,ans,explain,h,ck,status,sure,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                                  (sub, chunk.get("sid"), chunk.get("page"), src, str(it["q"]).strip(), json.dumps(o, ensure_ascii=False), o.index(c), str(it.get("explain", "")).strip()[:400],
                                   qb_hash(it["q"]), ck, "pend", int(it.get("sure", 4)), now_iso()))
                qid = cur.lastrowid
        except sqlite3.IntegrityError: continue
        added += 1; QB["made"] += 1
        if not qb_publish(qid) and qcfg("chan"): break
        if qcfg("chan"): time.sleep(3.2)
    if added == 0:
        with db() as con:   # نعلّم المقطع كمستخدم حتى ما نكرره
            con.execute("INSERT OR IGNORE INTO qbank(subject,source_id,page,src,q,opts,ans,h,ck,status,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                        (sub, chunk.get("sid"), chunk.get("page"), "", "—", "[]", 0, "skip" + ck, ck, "off", now_iso()))
    return added

def _qb_notify(text):
    for oid in OWNER_IDS:
        try: say(oid, text)
        except Exception: pass

def qb_worker():
    while True:
        try:
            if qcfg("on", "0") != "1": QB["cur"] = "متوقف"; time.sleep(12); continue
            QB["busy"] = True
            try: n = qb_cycle()
            finally: QB["busy"] = False
            QB["last"] = time.time(); QB["err"] = "" if n >= 0 and not QB["err"].startswith("نشر") else QB["err"]
            time.sleep(max(5, int(qcfg("gap", "20") or 20)) if n >= 0 else 30)
        except Exception as e:
            QB["err"] = str(e)[:200]; log.warning("qb worker: %s", str(e)[:200]); time.sleep(40)

def qb_pick(subject, topic, count, uid=None, source_id=None, strict_topic=False):
    """يسحب أسئلة جاهزة ومتحققاً منها لم يرها الطالب."""
    sub = subject if subject in SUBJECTS and subject != "general" else ""
    sql = ("SELECT q.*,s.title AS book_title,s.kind AS source_kind,s.year AS source_year,s.pages AS source_pages "
           "FROM qbank q JOIN sources s ON s.id=q.source_id "
           "WHERE q.status='live' AND q.q!='—'"); p = []
    if sub: sql += " AND q.subject=?"; p.append(sub)
    if source_id: sql += " AND q.source_id=?"; p.append(int(source_id))
    if uid: sql += " AND q.id NOT IN (SELECT qid FROM qseen WHERE user_id=?)"; p.append(int(uid))
    sql += " ORDER BY random() LIMIT 500"
    with db() as con: rows = [dict(r) for r in con.execute(sql, p)]
    latest_by_subject = {
        sub: latest_student_book_year(sub)
        for sub in {r["subject"] for r in rows if r["subject"] in SIXTH_SCIENTIFIC_SUBJECTS}
    }
    rows = [
        r for r in rows
        if r["subject"] in SIXTH_SCIENTIFIC_SUBJECTS
        and is_latest_student_textbook_source(
            {"title": r["book_title"], "kind": r["source_kind"], "year": r["source_year"], "subject": r["subject"], "source_pages": r["source_pages"]},
            latest_by_subject.get(r["subject"])
        )
    ]
    toks = [t for t in tokens(topic or "") if len(t) >= 3][:8]
    if toks:
        pref = [r for r in rows if any(t in ar_norm(r["q"] + " " + r["explain"]) for t in toks)]
        if strict_topic:
            rows = pref
        else:
            rest = [r for r in rows if r not in pref]; rows = pref + rest
    elif strict_topic:
        rows = []
    rows = rows[:count]
    out = []
    for r in rows:
        o = json.loads(r["opts"]); ex = (r["explain"] or "").strip()
        out.append({"q": r["q"], "options": o, "answer": r["ans"], "explain": (ex + "\n" if ex else "") + f"🔖 رمز السؤال: Q{r['id']}", "src": r["src"], "tag": "", "qid": r["id"]})
    if rows:
        with db() as con:
            con.executemany("UPDATE qbank SET shown=shown+1 WHERE id=?", [(r["id"],) for r in rows])
            if uid: con.executemany("INSERT OR IGNORE INTO qseen(user_id,qid) VALUES(?,?)", [(int(uid), r["id"]) for r in rows])
    return out

def qb_delete(codes):
    n = 0
    for c in codes:
        m = re.search(r"(\d+)", str(c))
        if not m: continue
        qid = int(m.group(1))
        with db() as con:
            r = con.execute("SELECT chan,msg,status FROM qbank WHERE id=?", (qid,)).fetchone()
            if not r or r["status"] == "off": continue
            con.execute("UPDATE qbank SET status='off' WHERE id=?", (qid,))
        if r["chan"] and r["msg"]:
            try: bot.delete_message(r["chan"], r["msg"])
            except Exception: pass
        n += 1
    return n

def qb_panel_text():
    c = qb_counts(); on = qcfg("on", "0") == "1"; tgt = int(qcfg("target", "100") or 100); chan = qcfg("chan")
    chname = "غير مربوطة"
    if chan:
        try: chname = esc(bot.get_chat(int(chan)).title or chan)
        except Exception: chname = str(chan)
    lines = []
    for s, v in sorted(c.items(), key=lambda x: -x[1].get("live", 0)):
        lines.append(f"• {esc(subj_name(s))}: ✅ {v.get('live', 0)}" + (f" · ⏳ {v['pend']}" if v.get("pend") else "") + (f" · 🚫 {v['off'] - 0}" if v.get("off") and s != "x" else ""))
    why = "، ".join(f"{k} {v}" for k, v in sorted(QB["why"].items(), key=lambda x: -x[1])[:5])
    return ("🧠 <b>بنك الأسئلة</b>\n━━━━━━━━━━━━━━━━\n"
            f"الحالة: {'🟢 يشتغل' if on else '⏸ متوقف'}\n{esc(QB['cur'])}\n"
            f"القناة: {chname}\nالهدف لكل مادة: {tgt} · الفاصل: {qcfg('gap', '20')} ث\n"
            f"ولّدت منذ التشغيل: {QB['made']} · رفضت: {QB['rej']}" + (f"\nأسباب الرفض: {esc(why)}" if why else "") + (f"\n⚠️ {esc(QB['err'])}" if QB["err"] else "") +
            "\n\n" + ("\n".join(lines) if lines else "ما كو أسئلة بعد.") + "\n\n<i>الحذف: /delq كود · العرض: /qget كود</i>")

def qb_kb():
    B = types.InlineKeyboardButton; on = qcfg("on", "0") == "1"
    return types.InlineKeyboardMarkup([
        [B("⏸ إيقاف" if on else "▶️ تشغيل", callback_data="qb:toggle"), B("⚡ دفعة الآن", callback_data="qb:gen")],
        [B("📢 ربط قناة", callback_data="qb:chan"), B("🔌 فصل القناة", callback_data="qb:nochan")],
        [B("🎯 الهدف −100", callback_data="qb:tgt:-100"), B("🎯 الهدف +100", callback_data="qb:tgt:100")],
        [B("🐢 20 ث", callback_data="qb:gap:20"), B("⏱ 45 ث", callback_data="qb:gap:45"), B("🕐 90 ث", callback_data="qb:gap:90")],
        [B("📑 فهرس الأسئلة", callback_data="qb:idx"), B("📤 نشر القديم بالقناة", callback_data="qb:pubold")],
        [B("🔄 تحديث", callback_data="qb:home"), B("⬅️ لوحة المالك", callback_data="admin:stats")]])

def qb_index_view(sub, page, per=12):
    with db() as con:
        if sub == "all":
            tot = con.execute("SELECT COUNT(*) n FROM qbank WHERE status IN ('live','pend')").fetchone()["n"]
            rows = con.execute("SELECT id,subject,q,status FROM qbank WHERE status IN ('live','pend') ORDER BY id DESC LIMIT ? OFFSET ?", (per, page * per)).fetchall()
        else:
            tot = con.execute("SELECT COUNT(*) n FROM qbank WHERE subject=? AND status IN ('live','pend')", (sub,)).fetchone()["n"]
            rows = con.execute("SELECT id,subject,q,status FROM qbank WHERE subject=? AND status IN ('live','pend') ORDER BY id DESC LIMIT ? OFFSET ?", (sub, per, page * per)).fetchall()
    pages = max(1, (tot + per - 1) // per)
    t = f"📑 <b>فهرس الأسئلة — {'الكل' if sub == 'all' else esc(subj_name(sub))}</b> ({tot})\nصفحة {page + 1}/{pages}\n━━━━━━━━━━━━━━━━\n"
    t += "\n".join(f"<b>Q{r['id']}</b>{'' if r['status'] == 'live' else ' ⏳'} · {esc(r['q'][:70])}{'…' if len(r['q']) > 70 else ''}" for r in rows) or "فارغ."
    t += "\n\n<i>للحذف: /delq كود · للعرض: /qget كود</i>"
    B = types.InlineKeyboardButton; nav = []
    if page > 0: nav.append(B("◀️ السابق", callback_data=f"qb:idx:{sub}:{page - 1}"))
    if page + 1 < pages: nav.append(B("التالي ▶️", callback_data=f"qb:idx:{sub}:{page + 1}"))
    kb = types.InlineKeyboardMarkup([nav] if nav else [])
    subs = [("all", "الكل")] + [(k, v["name"]) for k, v in SUBJECTS.items() if k != "general"]
    for i in range(0, len(subs), 3): kb.row(*[B(n, callback_data=f"qb:idx:{k}:0") for k, n in subs[i:i + 3]])
    kb.row(B("⬅️ بنك الأسئلة", callback_data="qb:home"))
    return t[:4000], kb

def qb_callback(c, d, ed, chat_id, uid):
    p = d.split(":"); a = p[1] if len(p) > 1 else "home"
    if a == "toggle": qcfg_set("on", "0" if qcfg("on", "0") == "1" else "1"); QB["err"] = ""
    elif a == "gen":
        qcfg_set("on", "1"); QB["err"] = ""
        threading.Thread(target=lambda: qb_cycle() if not QB["busy"] else None, daemon=True).start()
    elif a == "chan":
        QCHAN_WAIT.add(uid)
        return ed("📢 <b>ربط قناة الأسئلة</b>\n\n1) أضف البوت أدمن بالقناة (صلاحية نشر الرسائل).\n2) حوّل لي أي رسالة من القناة، أو أرسل معرّفها <code>@username</code> أو <code>-100…</code>.\n\nللإلغاء: /cancel",
                  types.InlineKeyboardMarkup([[types.InlineKeyboardButton("⬅️ رجوع", callback_data="qb:home")]]))
    elif a == "nochan": qcfg_set("chan", "")
    elif a == "tgt": qcfg_set("target", max(50, min(20000, int(qcfg("target", "100") or 100) + int(p[2]))))
    elif a == "gap": qcfg_set("gap", p[2])
    elif a == "idx":
        t, kb = qb_index_view(p[2] if len(p) > 2 else "all", int(p[3]) if len(p) > 3 else 0); return ed(t, kb)
    elif a == "pubold":
        def job():
            with db() as con: ids = [r["id"] for r in con.execute("SELECT id FROM qbank WHERE status='live' AND msg IS NULL ORDER BY id")]
            chan = qcfg("chan")
            if not chan: return say(chat_id, "اربط قناة أول.")
            n = 0
            for i in ids:
                with db() as con: r = con.execute("SELECT * FROM qbank WHERE id=?", (i,)).fetchone()
                try:
                    m = bot.send_message(int(chan), qb_row_text(dict(r)), parse_mode="HTML"); n += 1
                    with db() as con: con.execute("UPDATE qbank SET chan=?, msg=? WHERE id=?", (int(chan), m.message_id, i))
                except Exception as e:
                    mm = re.search(r"retry after (\d+)", str(e))
                    if mm: time.sleep(min(60, int(mm.group(1)) + 1))
                    else: say(chat_id, "توقف النشر: " + esc(str(e)[:150])); return
                time.sleep(3.2)
            say(chat_id, f"✅ نشرت {n} سؤال بالقناة.")
        threading.Thread(target=job, daemon=True).start(); say(chat_id, "جاري نشر الأسئلة القديمة بالقناة…")
    ed(qb_panel_text(), qb_kb())


def make_quiz(subject, topic, count=5, qtype="mixed", wazari=False, source_id=None, topics=None, uid=None):
    """يرجع (questions, info). في وضع الوزاري كل سؤال مربوط بمقطع حقيقي (سنة الوزاري من القاعدة لا من النموذج)."""
    count = max(1, min(10, int(count)))
    wazari = False; source_id = None      # الوزاريات شُطبت حالياً (الأسئلة العامة متوقفة أيضاً)
    if not wazari and not source_id:     # ميزة الأسئلة العامة متوقفة حالياً
        raise RuntimeError("ميزة الأسئلة متوقفة حالياً، اسأل الأستاذ عن أي درس وأجاوبك من الكتب 📚")
    sub = subject if subject in SUBJECTS and subject != "general" else ""
    name = subj_name(sub) if sub else "أي مادة"
    hits, kind = [], "general"
    if source_id:
        hits = random_chunks("", None, 8, source_id=source_id); kind = "wazari"
        if not hits: raise NoSource("هذا الوزاري غير موجود.")
    elif wazari:
        hits = search_chunks(topic, sub, 8, kinds=("wazari",)) if topic else []
        hits = hits or random_chunks(sub, ("wazari",), 8)
        if not hits: raise NoSource("ما عندي وزاريات لهذه المادة بعد.")
        kind = "wazari"
    elif topic or sub:
        if topics and len(topics) > 1:                      # عدة مواضيع: نبحث في كل موضوع ونجمع
            seen, hits = set(), []
            for tp in topics[:6]:
                for h in search_chunks(tp, sub, 3):
                    if h["raw"] not in seen: seen.add(h["raw"]); hits.append(h)
            hits = hits[:9]
        else:
            hits = search_chunks(topic or name, sub, 6)
        if not hits and sub and not topic: hits = random_chunks(sub, ("book",), 6)
        kind = "book" if hits else "general"
    tkind = {"mcq": "اختيار من متعدد (4 خيارات)", "tf": "صح أو خطأ (الخياران: صح، خطأ)"}.get(qtype, "مزيج من الاختيار المتعدد وصح/خطأ")
    rules = ("حوّل الأسئلة الوزارية الواردة في المقاطع أعلاه فقط إلى أسئلة اختبار، ولا تخترع سؤالاً غير موجود فيها، وكل سؤال يحمل ref صحيحاً (رقم المقطع)." if kind == "wazari"
             else ("اعتمد على المقاطع أعلاه، و ref = رقم المقطع الذي بُني عليه السؤال أو 0." if hits else "التزم بمنهج السادس الإعدادي العراقي، و ref = 0."))
    prompt = (refs_block(hits) + f"أنشئ اختباراً من {count} أسئلة في مادة {name}" + (f" عن الموضوع: {topic}" if topic else " عن منهج المادة عموماً") + f".\nالنوع: {tkind}.\n"
              'أعد JSON فقط وبلا أي نص آخر بهذا الشكل:\n{"questions":[{"q":"نص السؤال","options":["...","...","...","..."],"answer":0,"explain":"شرح مختصر للجواب","ref":1}]}\n'
              "اجعل نص كل سؤال قصيراً (سطر أو سطران) بمستوى طالب السادس الإعدادي، والخيارات قصيرة، والشرح جملة أو جملتان. " + ("وزّع الأسئلة على المواضيع بالتساوي. " if topics and len(topics) > 1 else "") +
              "answer = رقم الخيار الصحيح ويبدأ من 0. لا تكرر الأسئلة ونوّع موضع الجواب الصحيح. اكتب أي معادلة بصيغة LaTeX داخل $$...$$. "
              "ممنوع منعاً باتاً الأسئلة السطحية: لا تسأل عن اسم المؤلف أو الناشر أو الطبعة أو الغلاف أو المقدمة أو الفهرس أو أرقام الصفحات أو السنوات والأسماء الجانبية. اسأل فقط عن مضمون الدرس: مفهوم، قانون، تعليل، مقارنة، تطبيق أو حل مسألة، بمستوى يقيس الفهم لا الحفظ الأعمى. " + rules)
    system = "أنت مدرّس عراقي تُعدّ أسئلة اختبار دقيقة باللغة العربية. أعد JSON صالحاً فقط."
    qs = []
    for _ in range(2):
        qs = parse_quiz_json(llm(system, [], prompt, max_tokens=3000, temperature=0.4))
        if qs: break
    out = []
    _junk = ("المؤلف", "مؤلف الكتاب", "الناشر", "الطبعة", "الغلاف", "الفهرس", "رقم الصفحة", "دار النشر", "حقوق الطبع")
    qs = [q for q in qs if not any(j in str(q.get("q", "")) for j in _junk)]
    for q in qs:
        ref = q.pop("ref", 0)
        h = hits[ref - 1] if 1 <= ref <= len(hits) else None
        if kind == "wazari" and not h: continue
        if h: q["src"] = src_label(h); q["tag"] = src_tag(h)
        if len(q["options"]) > 2 and not {"صح", "خطأ"} >= set(q["options"]):
            correct = q["options"][q["answer"]]; random.shuffle(q["options"]); q["answer"] = q["options"].index(correct)
        out.append(q)
    return out[:count], {"kind": kind, "grounded": bool(hits)}


# ═══════════════════════════════════════════════════════════════════
#                  حالة المستخدم، الحدود، وطوابير العمل
# ═══════════════════════════════════════════════════════════════════

USER_LAST, USER_MODE, USER_SUBJECT, USER_QTYPE, OWNER_STATE = {}, {}, {}, {}, {}
STATS = {"started": datetime.now(), "requests": 0, "photos": 0, "docs": 0, "voices": 0, "quizzes": 0, "errors": 0, "webapp_visits": 0}

def is_owner(uid):
    return uid in OWNER_IDS

def check_rate(uid):
    if is_owner(uid):
        USER_LAST[uid] = time.time(); return True, 0
    now = time.time(); last = USER_LAST.get(uid, 0)
    if now - last < RATE_LIMIT: return False, int(RATE_LIMIT - (now - last)) + 1
    USER_LAST[uid] = now
    return True, 0

_LIM = {}

def daily_limit_for(uid):
    """80 للجميع، ويزيد 1 لكل 4 نقاط (استخدام + مساهمات + تركيز) حتى 200. المالك بلا حد، والمشرف 200."""
    if is_owner(uid): return 10**6
    if is_admin(uid): return DAILY_MAX
    ov = _ul_map().get(int(uid))
    if ov is not None: return ov
    c = _LIM.get(uid)
    if c and time.time() - c[1] < 60: return c[0]
    try: pts = activity_totals(uid)["total_points"]
    except Exception: pts = 0
    lim = min(max(DAILY_MAX, base_limit()), base_limit() + pts // 4); _LIM[uid] = (lim, time.time())
    return lim

def check_daily(uid):
    limit = daily_limit_for(uid)
    day = today_key()
    with db() as con:
        row = con.execute("SELECT requests FROM daily_usage WHERE user_id=? AND day=?", (int(uid), day)).fetchone()
        cnt = int(row["requests"]) if row else 0
        if cnt >= limit: return False, cnt
        con.execute("INSERT INTO daily_usage(user_id,day,requests) VALUES(?,?,1) ON CONFLICT(user_id,day) DO UPDATE SET requests=requests+1", (int(uid), day))
    return True, cnt + 1

def refund_daily(uid):
    try:
        with db() as con:
            con.execute("UPDATE daily_usage SET requests=MAX(0,requests-1) WHERE user_id=? AND day=?", (int(uid), today_key()))
    except Exception: pass

# ── طابور الأعمال الثقيلة: لا يجمّد الاستقبال مهما كثر الطلب ──
JOBS = ThreadPoolExecutor(max_workers=JOB_WORKERS, thread_name_prefix="job")
_JL = threading.Lock()
INFLIGHT = set()
_SEQ = itertools.count()

def claim(uid, tag="chat"):
    """(0,key) تم الحجز | (1,None) المستخدم عنده طلب جارٍ | (2,None) النظام ممتلئ."""
    with _JL:
        if len(INFLIGHT) >= JOB_QUEUE_MAX: return 2, None
        key = (uid, tag, next(_SEQ)) if is_owner(uid) else (uid, tag)
        if key in INFLIGHT: return 1, None
        INFLIGHT.add(key); return 0, key

def release(key):
    with _JL: INFLIGHT.discard(key)

@contextmanager
def slot(uid, tag="chat"):
    st, key = claim(uid, tag)
    try: yield st
    finally:
        if st == 0: release(key)

def submit(key, fn):
    def w():
        try: fn()
        except Exception: log.exception("job failed")
        finally: release(key)
    try: JOBS.submit(w)
    except Exception:
        release(key); raise

_CHAT_HITS = defaultdict(deque)
def chat_flooded(cid, limit=30, per=60):
    now = time.time(); dq = _CHAT_HITS[cid]
    while dq and now - dq[0] > per: dq.popleft()
    if len(dq) >= limit: return True
    dq.append(now); return False

# ═══════════════════════════════════════════════════════════════════
#                         أدوات إرسال تيليجرام
# ═══════════════════════════════════════════════════════════════════

bot = telebot.TeleBot(BOT_TOKEN or "0:placeholder", parse_mode=None, threaded=True, num_threads=8)

def esc(t):
    return html.escape(str(t if t is not None else ""), quote=False)

def _plain(t):
    return html.unescape(re.sub(r"</?[a-zA-Z][^>]*>", "", t))

def _flood(e):
    mm = re.search(r"retry after (\d+)", str(e), re.I)
    return min(int(mm.group(1)), 6) if mm else 0

def _tg(fn_html, fn_plain):
    try: return fn_html()
    except Exception as e:
        w = _flood(e)
        if w:
            time.sleep(w)
            try: return fn_html()
            except Exception: pass
        log.info("HTML send failed (%s) → plain", str(e)[:80])
        return fn_plain()

def say(chat_id, text, **kw):
    return _tg(lambda: bot.send_message(chat_id, text, parse_mode="HTML", **kw), lambda: bot.send_message(chat_id, _plain(text), **kw))

def reply(m, text, **kw):
    return _tg(lambda: bot.reply_to(m, text, parse_mode="HTML", **kw), lambda: bot.reply_to(m, _plain(text), **kw))

def edit_msg(chat_id, msg_id, text, kb=None):
    try:
        bot.edit_message_text(text, chat_id, msg_id, parse_mode="HTML", reply_markup=kb)
    except Exception as e:
        if "not modified" in str(e): return
        try: bot.edit_message_text(_plain(text), chat_id, msg_id, reply_markup=kb)
        except Exception as e2:
            if "not modified" not in str(e2): log.warning("edit: %s", e2)

def del_msg(msg):
    try: bot.delete_message(msg.chat.id, msg.message_id)
    except Exception: pass

def err_text(e, uid=0):
    """رسالة خطأ للطالب بلا تفاصيل داخلية؛ المالك يرى التفاصيل."""
    if isinstance(e, (Busy, NoSource)): return str(e)
    if is_owner(uid): return "❌ " + esc(str(e)[:250])
    if isinstance(e, AllFailed):
        if "لم يُضبط أي مفتاح API" in str(e):
            return "خدمة الإجابة غير مهيّأة حالياً؛ أبلغ المشرف ليضيف مفتاحاً لمزوّد الذكاء الاصطناعي."
        return "تعذّرت الإجابة من مزوّدي الذكاء حالياً، وتم تسجيل سبب الفشل للمشرف. جرّب بعد قليل."
    return "❌ تعذّر الرد الآن، جرّب بعد قليل."

def md_to_html(text):
    t = esc(text)
    t = re.sub(r"```(?:\w+)?\n?(.*?)```", lambda m: "<pre>" + m.group(1).strip("\n") + "</pre>", t, flags=re.S)
    t = re.sub(r"^\s{0,3}#{1,6}\s*(.+?)\s*$", r"<b>\1</b>", t, flags=re.M)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t, flags=re.S)
    t = re.sub(r"(?<![\w*])\*(?!\s)([^*\n]+?)(?<!\s)\*(?![\w*])", r"<i>\1</i>", t)
    t = re.sub(r"`([^`\n]+)`", r"<code>\1</code>", t)
    t = re.sub(r"^\s*[-*]\s+", "• ", t, flags=re.M)
    return t

def tg_text(text):
    """تيليجرام لا يعرض LaTeX: نحوّله لرموز مقروءة (x² ، √ ، ÷ ...)."""
    if "$" in text or "\\" in text: return latex_to_unicode(normalize_math(text))
    return text

def split_long(text, limit=MAX_LEN):
    if len(text) <= limit: return [text]
    parts, cur = [], ""
    for para in text.split("\n\n"):
        if len(cur) + len(para) + 2 <= limit: cur += ("\n\n" if cur else "") + para
        else:
            if cur: parts.append(cur)
            cur = para
    if cur: parts.append(cur)
    final = []
    for p in parts:
        if len(p) <= limit: final.append(p)
        else: final += [p[i:i + limit] for i in range(0, len(p), limit)]
    return final or [text[:limit]]

def rich_math_html(text):
    """تحويل Markdown مع صيغ LaTeX إلى Rich HTML يفهمه Telegram Bot API 10.1+."""
    text = normalize_math((text or "").replace("\\[", "$$").replace("\\]", "$$").replace("\\(", "$").replace("\\)", "$"))
    pattern = re.compile(r"\$\$(.+?)\$\$|(?<!\\)\$(?!\$)(.+?)(?<!\\)\$(?!\$)", re.S)
    out, pos = [], 0
    for match in pattern.finditer(text):
        out.append(md_to_html((text or "")[pos:match.start()]))
        formula = repair_latex_formula(next((x for x in match.groups() if x is not None), "").strip())
        display = match.group(1) is not None
        tag = "tg-math-block" if display else "tg-math"
        out.append(f"<{tag}>{esc(formula)}</{tag}>")
        pos = match.end()
    out.append(md_to_html((text or "")[pos:]))
    return "".join(out)


def _rich_keyboard(kb):
    if kb is None: return None
    try: return json.loads(kb.to_json())
    except Exception: return None


RICH_LAST_ERROR = ""

def send_rich_message(chat_id, text, m=None, kb=None, hits=None):
    """إرسال إجابة بمعادلات LaTeX أصلية عبر Telegram Rich Messages؛ يرجع False عند عدم الدعم."""
    global RICH_LAST_ERROR
    RICH_LAST_ERROR = ""
    if not BOT_TOKEN:
        RICH_LAST_ERROR = "BOT_TOKEN غير مضبوط."
        return False
    srcs = fmt_sources(hits or [])
    body = rich_math_html(text)
    if srcs:
        body += "<footer>📖 من المصادر: " + " • ".join(esc(x) for x in srcs) + "</footer>"
    payload = {"chat_id": chat_id, "rich_message": {"html": body, "is_rtl": True}}
    if m is not None:
        payload["reply_parameters"] = {"message_id": m.message_id}
        thread_id = getattr(m, "message_thread_id", None)
        if thread_id: payload["message_thread_id"] = thread_id
    markup = _rich_keyboard(kb)
    if markup is not None: payload["reply_markup"] = markup
    try:
        response = requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendRichMessage",
                                 json=payload, timeout=(5, 20))
        data = response.json()
        if response.status_code == 200 and data.get("ok"): return True
        RICH_LAST_ERROR = f"Telegram API HTTP {response.status_code}: {str(data.get('description') or response.text or 'unknown error')[:240]}"
        log.warning("Telegram Rich Message unavailable: %s", RICH_LAST_ERROR)
    except Exception as e:
        RICH_LAST_ERROR = "Network error: " + str(e)[:180]
        log.warning("Telegram Rich Message request failed: %s", RICH_LAST_ERROR)
    return False


def edit_rich_message(wait, text, kb=None, hits=None):
    """تحديث رسالة الانتظار إلى Rich Message مع الحفاظ على مكانها."""
    if not BOT_TOKEN: return False
    srcs = fmt_sources(hits or [])
    body = rich_math_html(text)
    if srcs:
        body += "<footer>📖 من المصادر: " + " • ".join(esc(x) for x in srcs) + "</footer>"
    payload = {"chat_id": wait.chat.id, "message_id": wait.message_id,
               "rich_message": {"html": body, "is_rtl": True}}
    markup = _rich_keyboard(kb)
    if markup is not None: payload["reply_markup"] = markup
    try:
        response = requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/editMessageText",
                                 json=payload, timeout=(5, 20))
        data = response.json()
        if response.status_code == 200 and data.get("ok"): return True
        log.info("Telegram rich edit unavailable (%s): %s",
                 response.status_code, str(data.get("description", ""))[:180])
    except Exception as e:
        log.info("Telegram rich edit failed: %s", str(e)[:140])
    return False


def send_answer(chat_id, text, m=None, kb=None, hits=None):
    """يرسل الإجابة بصيغ Telegram Rich Math أولاً، ثم يرجع للتنسيق المقروء عند عدم الدعم."""
    parts = split_long(text)
    srcs = fmt_sources(hits or [])
    for i, part in enumerate(parts):
        last = i == len(parts) - 1
        k = kb if last else None
        first = m is not None and i == 0
        if send_rich_message(chat_id, part, m=m if first else None, kb=k,
                             hits=hits if last else None):
            continue
        legacy = tg_text(part)
        foot = ("\n\n📖 <i>من المصادر: " + " • ".join(esc(s) for s in srcs) + "</i>") if last and srcs else ""
        body = md_to_html(legacy) + foot
        plain = legacy + (("\n\n📖 من المصادر: " + " • ".join(srcs)) if last and srcs else "")
        _tg(lambda: (bot.reply_to(m, body, parse_mode="HTML", reply_markup=k) if first else bot.send_message(chat_id, body, parse_mode="HTML", reply_markup=k)),
            lambda: (bot.reply_to(m, plain, reply_markup=k) if first else bot.send_message(chat_id, plain, reply_markup=k)))


def finish_answer(wait, m, ans, hits, kb):
    """يحدّث رسالة الانتظار إلى Rich Math؛ ويستخدم التنسيق المقروء كمسار احتياطي."""
    parts = split_long(ans)
    if len(parts) == 1:
        if edit_rich_message(wait, parts[0], kb=kb, hits=hits): return
        legacy = tg_text(parts[0])
        srcs = fmt_sources(hits or [])
        body = md_to_html(legacy) + (("\n\n📖 <i>من المصادر: " + " • ".join(esc(x) for x in srcs) + "</i>") if srcs else "")
        try:
            bot.edit_message_text(body, wait.chat.id, wait.message_id, parse_mode="HTML", reply_markup=kb); return
        except Exception as e:
            if "not modified" in str(e): return
            log.warning("finish edit: %s", str(e)[:100])
    del_msg(wait)
    send_answer(m.chat.id, ans, m=m, hits=hits, kb=kb)

def make_streamer(wait):
    """يعدّل رسالة الانتظار تدريجياً بنص الجواب أثناء كتابته (نص عادي، ≤ تعديل كل 1.5 ثانية)."""
    st = {"t": 0.0, "n": 0}
    def cb(acc):
        t = re.sub(r"<think>.*?(?:</think>|$)", "", acc, flags=re.S)
        t = re.sub(r"[ \t]*\[\d{1,2}\]", "", t); t = re.sub(r"\*\*|__|`", "", tg_text(t)).strip()
        now = time.time()
        if len(t) < 40 or now - st["t"] < 1.5 or len(t) - st["n"] < 30: return
        st["t"], st["n"] = now, len(t)
        try: bot.edit_message_text(t[:3900] + " ▌", wait.chat.id, wait.message_id)
        except Exception: pass
    return cb

# ═══════════ Telethon: تنزيل الملفات الأكبر من 20MB (MTProto بتوكن البوت نفسه) ═══════════
TL = {"client": None, "loop": None, "ready": False, "msgs": {}, "err": ""}

def tl_start():
    if not (TG_API_ID and TG_API_HASH and BOT_TOKEN): return
    try:
        import asyncio
        from telethon import TelegramClient, events
    except Exception as e:
        TL["err"] = "مكتبة telethon غير مثبتة (pip install telethon)"; log.warning("telethon: %s", e); return
    def run():
        while True:
            try:
                loop = asyncio.new_event_loop(); asyncio.set_event_loop(loop); TL["loop"] = loop
                sess = os.path.join(os.path.dirname(DB_PATH) or ".", "tl_bot")
                cl = TelegramClient(sess, TG_API_ID, TG_API_HASH, loop=loop)
                @cl.on(events.NewMessage(incoming=True, func=lambda e: e.is_private and e.message and e.message.document))
                async def _h(e):
                    d = TL["msgs"]; d[(e.chat_id, e.id)] = e.message
                    while len(d) > 300: d.pop(next(iter(d)))
                loop.run_until_complete(cl.start(bot_token=BOT_TOKEN))
                TL["client"] = cl; TL["ready"] = True; TL["err"] = ""; log.info("✅ Telethon جاهز: تنزيل الملفات الكبيرة مفعّل")
                loop.run_until_complete(cl.run_until_disconnected())
            except Exception as e:
                TL["ready"] = False; TL["err"] = str(e)[:150]; log.warning("telethon crashed: %s", str(e)[:150]); time.sleep(20)
    threading.Thread(target=run, daemon=True, name="telethon").start()

def tl_download(chat_id, msg_id, dest, timeout=1800):
    """ينزّل مرفق رسالة إلى ملف. يرجع المسار أو يرفع RuntimeError."""
    import asyncio
    if not TL["ready"]: raise RuntimeError("تنزيل الملفات الكبيرة غير مفعّل" + (": " + TL["err"] if TL["err"] else " (أضف TG_API_ID و TG_API_HASH بـ env.txt)"))
    msg = None
    for _ in range(20):
        msg = TL["msgs"].get((chat_id, msg_id))
        if msg: break
        time.sleep(0.5)
    if not msg: raise RuntimeError("ما وصلتني الرسالة عبر Telethon، أعد إرسال الملف")
    fut = asyncio.run_coroutine_threadsafe(TL["client"].download_media(msg, file=dest), TL["loop"])
    return fut.result(timeout)

def download_doc(m, doc, limit=MAX_FILE):
    """ملف صغير → bytes عبر Bot API. ملف كبير → Path لملف مؤقت عبر Telethon (على المستدعي حذفه)."""
    if not doc.file_size or doc.file_size <= limit: return download(doc.file_id, limit)
    if doc.file_size > MAX_BIG_FILE: raise RuntimeError(f"الملف أكبر من {MAX_BIG_FILE // (1024 * 1024)}MB")
    fd, tmp = tempfile.mkstemp(suffix=Path(doc.file_name or "x.pdf").suffix or ".pdf"); os.close(fd)
    try: tl_download(m.chat.id, m.message_id, tmp)
    except Exception:
        try: os.unlink(tmp)
        except Exception: pass
        raise
    return Path(tmp)

def download(file_id, limit=MAX_FILE):
    info = bot.get_file(file_id)
    if info.file_size and info.file_size > limit:
        raise RuntimeError(f"الملف أكبر من {limit // (1024 * 1024)}MB")
    return bot.download_file(info.file_path)

def download_photo(file_id, limit=MAX_FILE):
    """تنزيل صورة تيليجرام بمهلة شبكة صريحة وحد أقصى للحجم."""
    info = bot.get_file(file_id)
    if info.file_size and info.file_size > limit:
        raise RuntimeError(f"الصورة أكبر من {limit // (1024 * 1024)}MB")
    url = "https://api.telegram.org/file/bot%s/%s" % (BOT_TOKEN, info.file_path)
    response = requests.get(url, stream=True, timeout=(10, 20))
    try:
        response.raise_for_status()
        data = bytearray()
        for chunk in response.iter_content(65536):
            if not chunk:
                continue
            data.extend(chunk)
            if len(data) > limit:
                raise RuntimeError(f"الصورة أكبر من {limit // (1024 * 1024)}MB")
        if not data:
            raise RuntimeError("وصل ملف الصورة فارغاً من تيليجرام")
        return bytes(data)
    finally:
        response.close()

def is_group(m):
    return m.chat.type in ("group", "supergroup")

def display_name(user):
    return (getattr(user, "first_name", "") or "").strip() or "طالب"

def stale(m):
    if time.time() - (getattr(m, "date", None) or time.time()) > STALE_SECS: return True
    u = getattr(m, "from_user", None)
    if u and maint_block(u.id, (lambda t: say(m.chat.id, t)) if getattr(m.chat, "type", "") == "private" else None): return True
    if u and getattr(m.chat, "type", "") == "private" and fsub_block(u.id, m.chat.id): return True
    return False

# ═══════════════════════════════════════════════════════════════════
#   شبكة الأمان: تنبيهات المالك + حاكم الذاكرة + حماية التحديث/الانهيار
# ═══════════════════════════════════════════════════════════════════
import traceback as _tb
_NOTIFY = {}
def notify_owner(key, text, cooldown=1800):
    """يرسل تنبيهاً لكل مالك مرة كل cooldown ثانية لنفس المفتاح (حتى لا يغرقك بالرسائل)."""
    now = time.time()
    if now - _NOTIFY.get(key, 0) < cooldown: return False
    _NOTIFY[key] = now
    if len(_NOTIFY) > 300:
        for k in [k for k, t in _NOTIFY.items() if now - t > 7200]: _NOTIFY.pop(k, None)
    for uid in list(OWNER_IDS):
        try: say(uid, text[:3500])
        except Exception as e: log.warning("notify_owner: %s", str(e)[:80])
    return True

# ── حاكم الذاكرة ────────────────────────────────────────────────
def _detect_mem_limit_mb():
    """استخدم حد الحاوية الفعلي من cgroup؛ لا تفترض 512MB إذا كانت الاستضافة أصغر."""
    configured = os.environ.get("MEM_LIMIT_MB", "").strip()
    if configured:
        try:
            value = float(configured)
            if value > 0: return value
        except (TypeError, ValueError):
            log.warning("MEM_LIMIT_MB غير صالح؛ سأكتشف حد الذاكرة من النظام.")
    for path in (
        "/sys/fs/cgroup/memory.max",
        "/sys/fs/cgroup/memory/memory.limit_in_bytes",
    ):
        try:
            raw = open(path, encoding="ascii").read().strip()
            if raw.isdigit():
                value = int(raw)
                if 96 * 1024 * 1024 <= value < (1 << 60):
                    return value / 1048576
        except Exception:
            pass
    return 512.0


MEM_LIMIT_MB = _detect_mem_limit_mb()
GOV = {"mb": 0.0, "state": "ok", "peak": 0.0}

def _read_txt(p):
    try:
        with open(p) as f: return f.read().strip()
    except Exception: return None

def _cg_stat(p, key):
    try:
        with open(p) as f:
            for ln in f:
                k, _, v = ln.partition(" ")
                if k == key: return int(v)
    except Exception: pass
    return 0

def mem_used_mb():
    """الذاكرة الفعلية للحاوية (من cgroup بدون كاش الملفات)، وإلا ذاكرة العملية نفسها."""
    mx = _read_txt("/sys/fs/cgroup/memory.max"); cur = _read_txt("/sys/fs/cgroup/memory.current")
    if cur and cur.isdigit() and mx and mx.isdigit():
        return max(0, int(cur) - _cg_stat("/sys/fs/cgroup/memory.stat", "inactive_file")) / 1048576
    mx = _read_txt("/sys/fs/cgroup/memory/memory.limit_in_bytes"); cur = _read_txt("/sys/fs/cgroup/memory/memory.usage_in_bytes")
    if cur and cur.isdigit() and mx and mx.isdigit() and int(mx) < (1 << 50):
        return max(0, int(cur) - _cg_stat("/sys/fs/cgroup/memory/memory.stat", "total_inactive_file")) / 1048576
    try:
        with open("/proc/self/status") as f:
            for ln in f:
                if ln.startswith("VmRSS:"): return int(ln.split()[1]) / 1024
    except Exception: pass
    return 0.0

def _gov_update():
    mb = mem_used_mb(); GOV["mb"] = mb; GOV["peak"] = max(GOV["peak"], mb)
    soft, hard, back = MEM_LIMIT_MB * 0.84, MEM_LIMIT_MB * 0.92, MEM_LIMIT_MB * 0.78
    st = GOV["state"]
    if mb >= hard: st = "hard"
    elif mb >= soft and st != "hard": st = "soft"
    elif mb < back: st = "ok"
    elif st == "hard" and mb < soft: st = "soft"
    if st != GOV["state"]:
        log.warning("🧮 الذاكرة %.0fMB من %.0f → %s", mb, MEM_LIMIT_MB, st)
        if st == "hard":
            try: notify_owner("mem_hard", "🧮 <b>الذاكرة حرجة</b>: %d من %d MB. أوقفت المعالجة الثقيلة مؤقتاً وتنظّف الذاكرة، وتكمل تلقائياً عند الانخفاض." % (mb, MEM_LIMIT_MB), 3600)
            except Exception: pass
    GOV["state"] = st
    return st

def gov_loop():
    while True:
        try:
            if _gov_update() != "ok": gc.collect()
        except Exception: log.exception("gov")
        time.sleep(15)

def gov_checkpoint(label=""):
    """تُستدعى بين دفعات المعالجة الثقيلة: تبطّئ عند الاقتراب من الحد وتوقف مؤقتاً عند الحرج (حدّ أقصى 10 دقائق)."""
    t0 = time.time()
    while _gov_update() != "ok" and time.time() - t0 < 600:
        gc.collect(); time.sleep(4 if GOV["state"] == "soft" else 15)

def gov_line():
    st = {"ok": "", "soft": " ⚠️ بطيء", "hard": " 🛑 متوقف مؤقتاً"}.get(GOV["state"], "")
    return "الذاكرة: <b>%d/%d MB</b> (ذروة %d)%s" % (GOV["mb"], MEM_LIMIT_MB, GOV["peak"], st)

def gov_start():
    _gov_update(); threading.Thread(target=gov_loop, daemon=True, name="gov").start()

def _wait_idle(maxwait=1800):
    """لا نعيد تشغيل البوت بالتحديث وسط معالجة كتاب (كانت تضيّع شغل ساعات)."""
    t0 = time.time()
    while time.time() - t0 < maxwait:
        if _INGEST_LOCK.acquire(blocking=False):
            _INGEST_LOCK.release(); return True
        time.sleep(15)
    return False

# ── حماية التحديث: رجوع تلقائي للنسخة السابقة إذا انهار البوت بعد تحديث ──
BOOT_FILE = os.path.join(APP_DIR, "boot_state.json")
def _boot_load():
    try:
        with open(BOOT_FILE) as f: return json.load(f)
    except Exception: return {}
def _boot_save(st):
    try:
        with open(BOOT_FILE + ".tmp", "w") as f: json.dump(st, f)
        os.replace(BOOT_FILE + ".tmp", BOOT_FILE)
    except OSError: pass
def _bad_hashes():
    return set(_boot_load().get("bad", []))
def _sha_file(p):
    with open(p, "rb") as f: return hashlib.sha256(f.read()).hexdigest()

def boot_guard(me=None):
    """عند كل تشغيل: إن فشل التشغيل السابق لنفس النسخة (ما وصل للاستقرار) مرتين ورا بعض وكانت النسخة محدّثة حديثاً، نرجع bot.py.bak."""
    me = me or os.path.abspath(__file__)
    try:
        ver = _sha_file(me); st = _boot_load()
        if st.get("ver") == ver and not st.get("ok"): st["n"] = int(st.get("n", 0)) + 1
        else: st["n"] = 0
        st["ver"] = ver; st["ok"] = False
        bak = me + ".bak"
        recent = time.time() - os.path.getmtime(me) < 7200
        if st["n"] >= 2 and recent and os.path.exists(bak) and _sha_file(bak) != ver:
            data = open(bak, "rb").read(); compile(data.decode("utf-8"), "bak", "exec")
            bad = list(set(st.get("bad", [])) | {ver})[-8:]
            try: open(me + ".bad", "wb").write(open(me, "rb").read())
            except OSError: pass
            with open(me + ".tmp", "wb") as f: f.write(data)
            os.replace(me + ".tmp", me)
            st.update(bad=bad, n=0, ok=False, ver="", rolled=ver[:12])
            _boot_save(st)
            log.error("⛔ انهيار متكرر بعد تحديث — رجعنا للنسخة السابقة")
            os.execv(sys.executable, [sys.executable] + sys.argv)
        _boot_save(st)
    except Exception: log.exception("boot_guard")

def _ocr_cache_gc(days=45):
    try:
        import shutil
        root = os.path.join(APP_DIR, "ocr_cache", "pg")
        for d in os.listdir(root):
            p = os.path.join(root, d)
            if time.time() - os.path.getmtime(p) > days * 86400: shutil.rmtree(p, ignore_errors=True)
    except OSError: pass

def boot_ok_later(delay=120):
    """بعد delay ثانية من العمل المستقر نعلّم النسخة سليمة ونبلّغ المالك مرة لكل نسخة جديدة."""
    time.sleep(delay)
    try:
        st = _boot_load(); ver = st.get("ver", "")
        st["ok"] = True; st["n"] = 0
        msg = None
        if st.get("rolled"):
            msg = "⚠️ <b>رجوع تلقائي</b>: النسخة <code>%s</code> انهارت بعد التحديث فرجعت للنسخة السابقة. المعطوبة محفوظة باسم <code>bot.py.bad</code> ولن تُطبّق ثانية من GitHub." % st.pop("rolled")
        elif st.get("notified") != ver:
            msg = "🟢 البوت اشتغل بثبات — نسخة <code>%s</code> · %s" % (ver[:8], gov_line())
        st["notified"] = ver; _boot_save(st)
        if msg: notify_owner("boot:" + ver, msg, 60)
        _ocr_cache_gc()
    except Exception: log.exception("boot_ok")

def boot_ok_start(): threading.Thread(target=boot_ok_later, daemon=True, name="bootok").start()

def _ocr_filekey(path):
    try:
        sz = os.path.getsize(path); h = hashlib.sha1(str(sz).encode())
        with open(path, "rb") as f:
            h.update(f.read(262144))
            if sz > 524288: f.seek(sz - 262144); h.update(f.read(262144))
        return h.hexdigest()[:20]
    except Exception: return ""

def safe(fn):
    @functools.wraps(fn)
    def w(*a, **k):
        try: return fn(*a, **k)
        except Exception as e:
            log.exception("handler %s", fn.__name__)
            try:
                fr = _tb.extract_tb(e.__traceback__)[-1]
                notify_owner("exc:%s:%s" % (fn.__name__, type(e).__name__),
                             "⚠️ <b>خطأ برمجي</b>\nالدالة: <code>%s</code>\n<code>%s: %s</code>\n<code>%s:%d</code>" % (fn.__name__, type(e).__name__, esc(str(e)[:300]), os.path.basename(fr.filename), fr.lineno), 1800)
            except Exception: pass
    return w

def gate(m, group, count=True):
    """حظر + معدّل + حدّ يومي لكل طالب على حدة. في المجموعات يتجاهل بصمت لتفادي الإزعاج."""
    uid = m.from_user.id
    if db_is_banned(uid):
        if not group: reply(m, "🚫 تم تقييد وصولك إلى البوت.")
        return False
    ok, wait = check_rate(uid)
    if not ok:
        if not group: reply(m, f"⏳ انتظر {wait} ثانية يا {esc(display_name(m.from_user))}.")
        return False
    if count:
        ok, _ = check_daily(uid)
        if not ok:
            if not group: reply(m, f"⚠️ وصلت حدّك اليومي ({daily_limit_for(uid)} طلب). ساهم بملزمة أو ملخص واستخدم البوت أكثر ليزيد حدّك حتى {DAILY_MAX}. نكمل باجر.")
            return False
    return True

def run_heavy(m, fn, group=False, count=True, tag="chat"):
    """يمرّ بالبوّابة ثم يحجز مكاناً في الطابور؛ الاستقبال لا يتجمّد أبداً."""
    uid = m.from_user.id
    if group and chat_flooded(m.chat.id): return False
    if not gate(m, group, count): return False
    st, key = claim(uid, tag)
    if st:
        if count: refund_daily(uid)
        if not group: reply(m, "⏳ لسا أجاوب على سؤالك السابق، انتظر لحظة." if st == 1 else "🚦 الضغط عالٍ حالياً، حاول بعد لحظات.")
        return False
    submit(key, fn)
    return True

def run_owner_job(chat_id, uid, fn):
    st, key = claim(uid, "ingest")
    if st: say(chat_id, "⏳ النظام مشغول، أعد المحاولة بعد قليل."); return False
    submit(key, fn); return True


# ═══════════════════════════════════════════════════════════════════
#                           لوحات المفاتيح
# ═══════════════════════════════════════════════════════════════════

def webapp_btn(text="🎨 افتح التطبيق"):
    if not WEB["url"]: return None
    try: return types.InlineKeyboardButton(text, web_app=types.WebAppInfo(url=WEB["url"]))
    except Exception as e:
        log.warning("webapp_btn: %s", e); return None

def kb_home():
    return types.InlineKeyboardMarkup([[types.InlineKeyboardButton("🏠 الرئيسية", callback_data="menu:home")]])

MENU_DEFAULTS = [   # (الاسم, النوع, القيمة, صف كامل)
    ("🎨 افتح التطبيق المصغّر", "webapp", "", 1),
    ("📚 اسأل الأستاذ", "cb", "menu:ask", 0),
    ("🎯 اختر مادة", "cb", "menu:subjects", 0),
    ("📄 ملزمة من القناة", "cb", "menu:handout", 0),
    ("📸 ملف / صورة", "cb", "menu:files", 0), ("🎤 سؤال صوتي", "cb", "menu:voice", 0),
    ("📤 أضف ملزمة / ملخص", "cb", "menu:contrib", 0), ("💡 نصائح الدراسة", "cb", "menu:tips", 0),
    ("📊 إحصائياتي", "cb", "menu:stats", 0), ("ℹ️ مساعدة", "cb", "menu:help", 0)]
_MENU = {"rows": None}
_STYLE_EMO = {"primary": "🔵", "success": "🟢", "danger": "🔴"}

def menu_load(force=False):
    """يرجع أزرار القائمة الرئيسية من القاعدة (وينشئها بالقيم الافتراضية أول مرة)."""
    if _MENU["rows"] is not None and not force: return _MENU["rows"]
    with db() as con:
        con.execute("CREATE TABLE IF NOT EXISTS menu_btns(id INTEGER PRIMARY KEY AUTOINCREMENT, label TEXT NOT NULL, kind TEXT NOT NULL DEFAULT 'cb', value TEXT NOT NULL DEFAULT '', style TEXT NOT NULL DEFAULT '', pos INTEGER NOT NULL DEFAULT 0, active INTEGER NOT NULL DEFAULT 1, full INTEGER NOT NULL DEFAULT 0, clicks INTEGER NOT NULL DEFAULT 0)")
        if not con.execute("SELECT 1 FROM menu_btns LIMIT 1").fetchone():
            for i, (lb, kd, vl, fl) in enumerate(MENU_DEFAULTS):
                con.execute("INSERT INTO menu_btns(label,kind,value,pos,full) VALUES(?,?,?,?,?)", (lb, kd, vl, i, fl))
        con.execute("DELETE FROM menu_btns WHERE value IN ('menu:quiz','menu:teacher','menu:wazari')")
        rows = [dict(r) for r in con.execute("SELECT * FROM menu_btns ORDER BY pos,id")]
    _MENU["rows"] = rows
    return rows

def _mkbtn(label, style, **kw):
    B = types.InlineKeyboardButton
    if style in _STYLE_EMO:
        try: return B(label, style=style, **kw)
        except TypeError: label = _STYLE_EMO[style] + " " + label
    return B(label, **kw)

def _menu_button(r):
    k = r["kind"]
    try:
        if k == "webapp":
            if not WEB["url"]: return None
            return _mkbtn(r["label"], r["style"], web_app=types.WebAppInfo(url=WEB["url"]))
        if k == "url": return _mkbtn(r["label"], r["style"], url=r["value"])
        if k == "text": return _mkbtn(r["label"], r["style"], callback_data=f"cbtn:{r['id']}")
        return _mkbtn(r["label"], r["style"], callback_data=r["value"])
    except Exception as e:
        log.warning("menu_button %s: %s", r.get("id"), e); return None

def kb_main():
    k = types.InlineKeyboardMarkup(row_width=2)
    try: rows = [r for r in menu_load() if r["active"]]
    except Exception as e:
        log.warning("menu_load: %s", e); rows = [dict(id=0, label=lb, kind=kd, value=vl, style="", full=fl, active=1) for lb, kd, vl, fl in MENU_DEFAULTS]
    pend = []
    for r in rows:
        b = _menu_button(r)
        if not b: continue
        if r["full"]:
            if pend: k.row(*pend); pend = []
            k.row(b)
        else:
            pend.append(b)
            if len(pend) == 2: k.row(*pend); pend = []
    if pend: k.row(*pend)
    return k

def menu_click(d):
    try:
        with db() as con: con.execute("UPDATE menu_btns SET clicks=clicks+1 WHERE kind='cb' AND value=?", (d,))
    except Exception: pass

def menu_text_click(c, d):
    try: bid = int(d[5:])
    except ValueError: return
    with db() as con:
        r = con.execute("SELECT value FROM menu_btns WHERE id=? AND kind='text' AND active=1", (bid,)).fetchone()
        if r: con.execute("UPDATE menu_btns SET clicks=clicks+1 WHERE id=?", (bid,))
    if r: edit_msg(c.message.chat.id, c.message.message_id, r["value"], kb_home())

def kb_subjects(prefix="subj", back=True):
    k = types.InlineKeyboardMarkup(row_width=2)
    items = list(SUBJECTS.items())
    for i in range(0, len(items), 2):
        k.row(*[types.InlineKeyboardButton(f"{s['emoji']} {s['name']}", callback_data=f"{prefix}:{key}") for key, s in items[i:i + 2]])
    if back: k.row(types.InlineKeyboardButton("🏠 الرئيسية", callback_data="menu:home"))
    return k

def kb_subject(subj):
    B = types.InlineKeyboardButton
    return types.InlineKeyboardMarkup([
        [B("📖 اشرح موضوع", callback_data=f"subj_ask:{subj}")],
        [B("⬅️ المواد", callback_data="menu:subjects"), B("🏠 الرئيسية", callback_data="menu:home")]])

def kb_quiz_types(subj=""):
    p = f"qtype:{subj}:"; B = types.InlineKeyboardButton
    return types.InlineKeyboardMarkup([[B("✅ اختيار متعدد", callback_data=p + "mcq"), B("❓ صح وخطأ", callback_data=p + "tf")],
                                       [B("🔀 مختلط", callback_data=p + "mixed")], [B("🏠 الرئيسية", callback_data="menu:home")]])

def kb_tips():
    rows = [("🗓 جدول مراجعة", "schedule"), ("🧠 طرق الحفظ", "memory"), ("✍️ حل الوزاري", "past_exams"),
            ("😰 قلق الامتحان", "stress"), ("⏰ تنظيم الوقت", "time"), ("🍎 تغذية ورياضة", "health")]
    k = types.InlineKeyboardMarkup(row_width=2)
    k.add(*[types.InlineKeyboardButton(t, callback_data=f"tip:{c}") for t, c in rows])
    k.row(types.InlineKeyboardButton("🏠 الرئيسية", callback_data="menu:home"))
    return k

def kb_admin():
    B = types.InlineKeyboardButton
    return types.InlineKeyboardMarkup([
        [B("📊 إحصائيات", callback_data="admin:stats"), B("👥 المستخدمون", callback_data="admin:users")],
        [B("➕ إضافة كتاب", callback_data="admin:addbook"), B("📖 الكتب", callback_data="admin:books")],
        [B("📢 القنوات", callback_data="admin:channels")],
        [B("📚 الملازم", callback_data="admin:materials"), B("🌐 رابط التطبيق", callback_data="admin:webapp")],
        [B("🧪 اختبار AI", callback_data="admin:test"), B("🧰 دليل الأوامر", callback_data="admin:help")],
        [B("🎛 أزرار القائمة", callback_data="btn:home")]])


# ═══════════════════════════════════════════════════════════════════
#                              النصوص
# ═══════════════════════════════════════════════════════════════════

def home_text(name="طالب"):
    cu = qcfg("welcome", "")
    if cu.strip():
        cu = re.sub(r"&(?:amp;)*lt;(/?(?:b|i|u|s|code|pre))&(?:amp;)*gt;", r"<\1>", cu)      # نص قديم انحفظ والوسوم مهرّبة
        return cu.replace("{name}", esc(name))
    return (f"🎓 <b>هلا بيك يا {esc(name)}!</b> 🌟\n\n"
            "أنا <b>الأستاذ</b> 👨‍🏫 مدرّسك الذكي للسادس الإعدادي.\n"
            "أشرح لك من كتب المنهج وأجاوبك مع ذكر المصدر ✅\n\n"
            "📚 <b>شنو أكدر أسوي لك؟</b>\n"
            "• 💡 شرح أي درس وحل المسائل خطوة بخطوة\n"
            "• 📄 ملازم وملخصات جاهزة من القناة\n"
            "• 📸 قراءة صور الأسئلة\n"
            "• 🎤 فهم الرسائل الصوتية\n"
            "• 📤 تكدر تضيف ملزمة أو ملخص وتاخذ نقاط ⭐\n\n"
            "👇 <b>اختر من القائمة وابدأ:</b>")

def help_text():
    return ("ℹ️ <b>دليل الاستخدام</b>\n━━━━━━━━━━━━━━━━\n\n"
            "📚 <b>اسأل</b> — اكتب سؤالك مباشرة\n📸 <b>صورة</b> — صوّر السؤال وأنا أقرأه وأحلّه\n🎤 <b>صوت</b> — تكلم وأنا أفهم\n"
            "📄 <b>ملزمة</b> — «ملزمة فيزياء» أو «رأيك بملزمة الأستاذ فلان كيمياء»\n"
            "🎬 <b>مدرّس</b> — «رأيك بمدرّس يوتيوب للرياضيات»\n"
            "📝 <b>اختبار</b> — أسئلة تفاعلية من الكتاب\n🎨 <b>التطبيق</b> — واجهة كاملة داخل تيليجرام\n📤 <b>ساهم</b> — أضف ملزمة أو ملخصاً، تكسب نقاطاً تزيد حدّك اليومي حتى 200\n/contrib — إضافة ملزمة/ملخص\n\n"
            "👥 <b>في المجموعات:</b> ابدأ رسالتك بكلمة <b>استاذ</b> مثل: «استاذ شنو الميتوكوندريا؟»\n\n"
            "━━━━━━━━━━━━━━━━\n⌨️ <b>الأوامر:</b>\n/start — البداية\n/help — المساعدة\n/stats — إحصائياتي\n"
            "/clear — مسح ذاكرتي\n/webapp — التطبيق\n/materials — آخر الملازم\n/id — معرّفي\n\n"
            "⚠️ الإجابات من الذكاء الاصطناعي — راجع كتابك دائماً.")

def owner_help_text():
    return ("🛠 <b>أوامر المالك</b>\n━━━━━━━━━━━━━━━━\n"
            "/admin — لوحة الإدارة\n/maint on|off — وضع الصيانة · /limit ID رقم — حد يومي لطالب (/limit all رقم للجميع)\n/qs — بنك الأسئلة (تشغيل التوليد، القناة، الفهرس)\n/delq كود — حذف سؤال · /qget كود — عرضه\n/btns — تعديل أزرار القائمة\n/addadmin ID — إضافة مشرف (للمالك فقط)\n/pending — إضافات الطلاب بانتظار الموافقة\n/deladmin ID\n/admins\n"
            "<b>الكتب</b>\n/addbook — إضافة كتب لمادة\n"
            "/done — إنهاء وضع الإضافة\n/books — المصادر المخزّنة\n/delbook ID — حذف مصدر\n"
            "<b>الفصول</b>\n/chapter مادة | عنوان الفصل | ترتيب(اختياري)\n/autochapters مادة — يستخرجها من فهرس الكتاب\n/chapters [مادة]\n/delchapter ID\n"
            "<b>الملازم (روابط فقط)</b>\n/setchannel @القناة أو -100…\n/channels\n/material عنوان | المادة | رابط تيليجرام\n/editmat ID | العنوان | المادة\n/delmaterial ID\n/materials\n"
            "<b>مدرّسو اليوتيوب</b>\n/teacher الاسم | المادة | رابط القناة | ملاحظات\n/teachers\n/delteacher ID\n"
            "<b>القنوات (ثلاثة أنواع منفصلة)</b>\n/setchannel — قناة الملازم · /fsub @قناة [هدف] — اشتراك إجباري بهدف أعضاء · /setbooks @قناة — قناة الكتب · /channels — الكل\n<b>التحكم بالأستاذ</b>\n/ai — حالة الأستاذ، وتحكّم بالكلام العادي (/ai help)\n/ai test سؤال — جرّب جواباً بدون ما يتسجل\n/fb — تقييمات الطلبة للأجوبة\n"
            "<b>أخرى</b>\n/saveqa السؤال | الجواب\n/users\n/ban ID\n/unban ID\n/broadcast نص\n/setwebapp https://…\n\n"
            "💡 <b>الملازم:</b> أضف البوت مشرفاً في قناتك فيلتقط أي ملف جديد (روابط فقط، لا يقرأ محتواه). للقديمة: حوّلها (Forward) من القناة إلى البوت.")


# ═══════════════════════════════════════════════════════════════════
#                          أوامر الطلاب
# ═══════════════════════════════════════════════════════════════════

@bot.message_handler(commands=["start"])
@safe
def cmd_start(m):
    uid = m.from_user.id
    if m.chat.type != "private":
        return reply(m, "👋 افتح محادثتي الخاصة واضغط /start لتفعيل حسابك. وهنا في المجموعة ابدأ رسالتك بكلمة <b>استاذ</b>.")
    db_upsert_user(m.from_user, "telegram_start")
    if db_is_banned(uid): return say(m.chat.id, "🚫 تم تقييد وصولك إلى البوت.")
    if maint_block(uid, lambda t: say(m.chat.id, t)): return
    if fsub_block(uid, m.chat.id): return
    payload = (m.text or "").partition(" ")[2].strip()
    if payload == "contrib": return contrib_begin(uid, m.from_user, m.chat.id)
    if payload.startswith("login_"): return login_begin_bot(uid, m.from_user, payload[6:], m.chat.id)
    if payload.startswith("mat_") and payload[4:].isdigit(): return send_material_files(uid, int(payload[4:]))
    USER_MODE[uid] = "general"
    if WEB["url"]:
        try: bot.set_chat_menu_button(chat_id=uid, menu_button=types.MenuButtonWebApp(text="🎨 التطبيق", web_app=types.WebAppInfo(url=WEB["url"])))
        except Exception as e: log.warning("menu button: %s", e)
    say(uid, home_text(display_name(m.from_user)), reply_markup=kb_main())

@(bot.my_chat_member_handler() if hasattr(bot, "my_chat_member_handler") else (lambda f: f))
def on_my_chat_member(u):
    """يوصل إشعار للمالك لما طالب يحظر البوت أو يرجع يفعّله."""
    try:
        if u.chat.type != "private": return
        st = u.new_chat_member.status; uid = u.chat.id
        if st not in ("kicked", "left", "member"): return
        with db() as con:
            r = con.execute("SELECT first_name,username,blocked FROM users WHERE user_id=?", (uid,)).fetchone()
            if not r: return
            was = r["blocked"]; now_b = 1 if st in ("kicked", "left") else 0
            if was == now_b: return
            con.execute("UPDATE users SET blocked=? WHERE user_id=?", (now_b, uid))
            nb = con.execute("SELECT COUNT(*) n FROM users WHERE blocked=1").fetchone()["n"]; tot = con.execute("SELECT COUNT(*) n FROM users").fetchone()["n"]
        who = f"{esc(r['first_name'] or '—')} (@{esc(r['username'] or 'بدون')}) <code>{uid}</code>"
        txt = (f"🚫 <b>طالب حظر البوت</b>\n{who}\nإجمالي اللي حظروه: {nb} من {tot}" if now_b else f"✅ <b>طالب رجع وفعّل البوت</b>\n{who}")
        for oid in OWNER_IDS:
            try: bot.send_message(oid, txt, parse_mode="HTML")
            except Exception: pass
    except Exception: log.exception("my_chat_member")

@bot.message_handler(commands=["ping", "version"])
@safe
def cmd_ping(m): reply(m, "✅ المدرّس الذكي <b>v3</b> يعمل")

@bot.message_handler(commands=["id"])
@safe
def cmd_id(m): reply(m, f"معرّفك: <code>{m.from_user.id}</code>")

@bot.message_handler(commands=["help"])
@safe
def cmd_help(m): say(m.chat.id, help_text(), reply_markup=kb_home())

@bot.message_handler(commands=["stats"])
@safe
def cmd_stats(m):
    uid = m.from_user.id
    say(m.chat.id, stats_text(uid), reply_markup=kb_home())

def stats_text(uid):
    perf = db_student_summary(uid); a = activity_totals(uid)
    return ("📊 <b>إحصائياتك</b>\n━━━━━━━━━━━━━━━━\n"
            f"📅 طلبات اليوم: {db_usage_today(uid)} / {daily_limit_for(uid)}\n🔥 أيام متتالية: {streak_of(uid)}\n⭐ نقاط الأسبوع: {a['week_points']}\n"
            f"⏱ دقائق التركيز: {a['focus_total']}\n💬 رسائل محفوظة: {len(db_history(uid, 0, 400))}\n" + (f"🎯 اختباراتك: {esc(perf)}\n" if perf else ""))

@bot.message_handler(commands=["clear"])
@safe
def cmd_clear(m):
    db_clear_history(m.from_user.id, 0 if m.chat.type == "private" else m.chat.id)
    db_event(m.from_user.id, "history_cleared")
    reply(m, "🧹 تم مسح ذاكرة محادثتك أنت فقط.")

@bot.message_handler(commands=["webapp"])
@safe
def cmd_webapp(m):
    if not WEB["url"]: return reply(m, "⚠️ التطبيق غير مهيّأ بعد.")
    k = types.InlineKeyboardMarkup(); wb = webapp_btn("🎨 افتح التطبيق")
    if wb: k.row(wb)
    say(m.from_user.id, "🎨 <b>التطبيق المصغّر</b>", reply_markup=k)

@bot.message_handler(commands=["materials"])
@safe
def cmd_materials(m):
    with db() as con: rows = con.execute("SELECT id,title,subject,telegram_url,description,norm,mkind,teacher,part,batch,mtype FROM materials WHERE active=1 ORDER BY id DESC LIMIT 15").fetchall()
    if not rows: return reply(m, "📭 المكتبة فارغة حالياً.")
    say(m.chat.id, materials_text([dict(r) for r in rows], "📚 <b>آخر الملازم</b>"), disable_web_page_preview=True)


# ═══════════════════════════════════════════════════════════════════
#                          أوامر المالك
# ═══════════════════════════════════════════════════════════════════

def admin_only(fn):
    @functools.wraps(fn)
    def w(m, *a, **k):
        if not is_admin(m.from_user.id): return
        return fn(m, *a, **k)
    return w

def owner_only(fn):
    @functools.wraps(fn)
    def w(m, *a, **k):
        if not is_owner(m.from_user.id): return
        return fn(m, *a, **k)
    return w

def _arg(m): return (m.text or "").partition(" ")[2].strip()
def _parts(m, n): return [x.strip() for x in _arg(m).split("|", n - 1)]

@bot.message_handler(commands=["ownerhelp"])
@admin_only
@safe
def cmd_ownerhelp(m): say(m.chat.id, owner_help_text())

@bot.message_handler(commands=["mathtest"])
@safe
def cmd_mathtest(m):
    if not is_owner(m.from_user.id): return
    sample = (
        "اختبار وضوح المعادلات في تيليغرام\n\n"
        "$$\\left(\\frac{1+i}{\\sqrt{2}}\\right)^{-200}$$\n\n"
        "كسر متداخل: $$\\frac{\\frac{a}{b}+\\frac{c}{d}}{\\sqrt{x^2+1}}$$\n\n"
        "أسس وجذور: $x_1=\\frac{-b\\pm\\sqrt{b^2-4ac}}{2a}$\n\n"
        "خطوات متراصة للهاتف: $\\begin{aligned} x &= \\frac{-b}{2a} \\\\ &= \\frac{-b\\pm\\sqrt{b^2-4ac}}{2a} \\end{aligned}$"
    )
    if send_rich_message(m.chat.id, sample, m=m):
        return say(m.chat.id, "✅ تيليغرام قبل رسالة المعادلات الغنية. افحص الرسالة السابقة وتأكد من وضوح الكسور والأسس.")
    return say(m.chat.id, "❌ إرسال المعادلات الغنية لم ينجح.\nالسبب: " + esc(RICH_LAST_ERROR or "غير معروف") + "\nتم الإبقاء على مسار التنسيق الاحتياطي.")


@bot.message_handler(commands=["update"])
@safe
def cmd_update(m):
    if not is_owner(m.from_user.id): return
    if not GH_REPO: return say(m.chat.id, "ما مربوط GitHub. ضيف GITHUB_REPO=owner/repo بملف الإعدادات.")
    try: ch = selfupdate()
    except Exception as e:
        send_update_report([], error=e, trigger="manual")
        return say(m.chat.id, "❌ فشل التحديث: " + esc(_safe_update_error(e)[:300]))
    st = []
    for n in ("world.js", "atlas.png", "atlas.json"):
        p = os.path.join(STATIC_DIR, n)
        st.append(("✅ " if os.path.isfile(p) else "❌ ") + n + (f" ({os.path.getsize(p) // 1024}KB)" if os.path.isfile(p) else " ناقص"))
    try: nw = "fielddirt" in open(os.path.join(STATIC_DIR, "atlas.json"), encoding="utf-8").read()
    except OSError: nw = False
    st.append("الرسم الجديد: " + ("✅" if nw else "❌ ارفع atlas.json و atlas.png الجديدين"))
    stl = "\n" + "\n".join(st)
    if not ch: return say(m.chat.id, "✅ أنت على آخر نسخة." + stl)
    send_update_report(ch, trigger="manual")
    say(m.chat.id, "✅ تحدّث: " + ", ".join(ch) + stl + "\n📄 أرسلت تقرير HTML للمالك.\nجاري إعادة التشغيل…"); threading.Thread(target=_restart, daemon=True).start()

@bot.message_handler(commands=["admin"])
@admin_only
@safe
def cmd_admin(m): say(m.chat.id, admin_summary(), reply_markup=kb_admin())

def admin_summary():
    with db() as con:
        users = con.execute("SELECT COUNT(*) n FROM users").fetchone()["n"]
        b = con.execute("SELECT COUNT(*) n, COALESCE(SUM(chunks),0) c FROM sources WHERE kind='book'").fetchone()
        mats = con.execute("SELECT COUNT(*) n FROM materials WHERE active=1").fetchone()["n"]
        ch = con.execute("SELECT COUNT(*) n FROM chapters").fetchone()["n"]
        tc = con.execute("SELECT COUNT(*) n FROM teachers WHERE active=1").fetchone()["n"]
    up = int((datetime.now() - STATS["started"]).total_seconds())
    return ("🛠 <b>لوحة المالك</b>\n━━━━━━━━━━━━━━━━\n"
            f"⏱️ التشغيل: {up // 60} دقيقة\n👥 المستخدمون: {users}\n📖 الكتب: {b['n']} ({b['c']} مقطع)\n"
            f"📚 الملازم: {mats}\n🗂 الفصول: {ch}\n🎬 المدرّسون: {tc}\n"
            f"💬 طلبات الجلسة: {STATS['requests']}  |  ❌ أخطاء: {STATS['errors']}\n⚙️ أعمال جارية: {len(INFLIGHT)}/{JOB_QUEUE_MAX}\n"
            f"🌐 التطبيق: <code>{esc(WEB['url'] or 'غير مهيّأ')}</code>")

@bot.message_handler(commands=["users"])
@owner_only
@safe
def cmd_users(m):
    with db() as con:
        total = con.execute("SELECT COUNT(*) n FROM users").fetchone()["n"]
        banned = con.execute("SELECT COUNT(*) n FROM users WHERE banned=1").fetchone()["n"]
        day = con.execute("SELECT COUNT(*) n FROM users WHERE last_seen>=?", ((datetime.utcnow() - timedelta(days=1)).isoformat(),)).fetchone()["n"]
    say(m.chat.id, f"👥 المستخدمون: {total}\n🟢 نشطون خلال 24 ساعة: {day}\n🚫 المحظورون: {banned}")

@bot.message_handler(commands=["ban", "unban"])
@owner_only
@safe
def cmd_ban(m):
    parts = (m.text or "").split(maxsplit=1)
    if len(parts) != 2 or not parts[1].strip().isdigit(): return reply(m, "الاستخدام: /ban ID أو /unban ID")
    target = int(parts[1]); flag = 1 if m.text.startswith("/ban") else 0
    if flag and target in OWNER_IDS: return reply(m, "⚠️ لا يمكن حظر مالك البوت.")
    with db() as con:
        con.execute("INSERT INTO users(user_id,joined_at,last_seen,banned) VALUES(?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET banned=excluded.banned", (target, now_iso(), now_iso(), flag))
    _BAN.pop(target, None)
    db_event(target, "banned" if flag else "unbanned", m.from_user.id)
    reply(m, f"{'🚫 تم الحظر' if flag else '✅ تم رفع الحظر'}: <code>{target}</code>")

@bot.message_handler(commands=["broadcast"])
@owner_only
@safe
def cmd_broadcast(m):
    msg = _arg(m)
    if not msg: return reply(m, "الاستخدام: /broadcast نص الإعلان")
    with db() as con: ids = [r["user_id"] for r in con.execute("SELECT user_id FROM users WHERE banned=0 AND private_started=1")]
    def job():
        ok = fail = 0
        for t in ids:
            try: bot.send_message(t, msg); ok += 1
            except Exception as e:
                fail += 1
                w = _flood(e)
                if w: time.sleep(w)
            time.sleep(0.05)
        say(m.chat.id, f"📣 نجح: {ok} — فشل: {fail}")
    if run_owner_job(m.chat.id, m.from_user.id, job): reply(m, f"📣 بدأ الإرسال إلى {len(ids)} مستخدم…")

@bot.message_handler(commands=["setwebapp"])
@owner_only
@safe
def cmd_setwebapp(m):
    parts = m.text.split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip().startswith("https://"): return reply(m, "الاستخدام:\n<code>/setwebapp https://example.com</code>")
    WEB["url"] = parts[1].strip().rstrip("/")
    try: bot.set_chat_menu_button(menu_button=types.MenuButtonWebApp(text="🎨 التطبيق", web_app=types.WebAppInfo(url=WEB["url"])))
    except Exception as e: log.warning("menu button: %s", e)
    reply(m, f"✅ تم تعيين الرابط:\n<code>{esc(WEB['url'])}</code>")

# ── إدارة المشرفين (للمالك) ──
@bot.message_handler(commands=["addadmin", "deladmin", "admins"])
@owner_only
@safe
def cmd_admins(m):
    cmd = (m.text or "").split()[0].lstrip("/").split("@")[0]; p = _arg(m)
    if cmd == "admins":
        rows = admin_list()
        return reply(m, "المشرفون:\n" + ("\n".join(f"<code>{r['id']}</code> {esc(r['name'])}" for r in rows) if rows else "لا يوجد مشرفون غير المالك."))
    if not p.isdigit(): return reply(m, f"الاستخدام: /{cmd} ID")
    t = int(p)
    if cmd == "addadmin":
        if t in OWNER_IDS: return reply(m, "هذا مالك أصلاً.")
        admin_add(t, m.from_user.id); db_event(t, "admin_added", m.from_user.id)
        try: say(t, "تمت إضافتك مشرفاً في المدرّس الذكي. افتح التطبيق من حسابي ثم لوحة الإدارة.")
        except Exception: pass
        reply(m, f"تمت إضافة المشرف <code>{t}</code>.")
    else:
        reply(m, "تم الحذف." if admin_del(t) else "هذا المعرّف ليس مشرفاً.")

# ── الكتب ──
def start_addsource(chat_id, uid, kind="book"):
    OWNER_STATE.pop(uid, None)
    say(chat_id, "📖 <b>إضافة الكتب</b>\nاختر المادة، ثم أرسل الملفات (PDF / DOCX / TXT) واحداً واحداً:", reply_markup=kb_subjects("ab", back=False))

@bot.message_handler(commands=["addbook"])
@admin_only
@safe
def cmd_addbook(m): start_addsource(m.chat.id, m.from_user.id, "book")

@bot.message_handler(commands=["done"])
@admin_only
@safe
def cmd_done(m):
    st = OWNER_STATE.pop(m.from_user.id, None)
    reply(m, "✅ انتهى وضع الإضافة." if st else "لا يوجد وضع إضافة نشط.")

def books_text():
    # تقرير المكتبة مخصص لفحص الكتب الفعلية، ولا يخلط إجابات QA معها.
    rows = sources_list(("book",))
    if not rows: return "📖 لا توجد كتب مدرجة حالياً. استخدم /addbook لإضافة كتاب الطالب."
    lines = ["📖 <b>فهرس الكتب المسجّلة</b>", "تُستخدم أحدث سنة طبعة مسجلة لكل مادة؛ اختلاف السنوات بين المواد طبيعي. «مرشح» لا يعني أن المصدر الرسمي دُقّق خارجياً."]
    latest_by_subject = {
        sub: _latest_student_book_year(rows, sub)
        for sub in SIXTH_SCIENTIFIC_SUBJECTS
    }
    cur = None
    for r in rows:
        if r["subject"] != cur:
            cur = r["subject"]
            lines.append(f"\n{SUBJECTS.get(cur, {}).get('emoji', '📚')} <b>{esc(subj_name(cur))}</b>")
        eligible = is_student_textbook_source(r)
        edition_year = book_edition_year(r)
        if eligible and edition_year == latest_by_subject.get(r["subject"]):
            status = "✅ أحدث طبعة مسجلة؛ مرشحة للإجابات"
        elif eligible:
            status = "⏸️ طبعة أقدم؛ لا تُستخدم لوجود طبعة أحدث (" + str(latest_by_subject.get(r["subject"])) + ")"
        elif not is_student_book_title(r):
            status = "⚠️ مستبعد تلقائياً (دليل/متميزين/ملزمة/مصدر غير طلابي)"
        else:
            status = "⚠️ غير مفعّل: سنة الطبعة غير مثبتة"
        year = f" · السنة المسجّلة: {r['year']}" if r.get("year") else " · السنة المسجّلة: غير محددة"
        lines.append(
            f"  <code>{r['id']}</code> · {esc(r['title'])} ({r['pages']} ص، {r['chunks']} مقطع){esc(year)}\n  {status}"
        )
    lines.append("\nللحذف: /delbook ID")
    return "\n".join(lines)

@bot.message_handler(commands=["books"])
@admin_only
@safe
def cmd_books(m):
    for part in split_long(books_text()): say(m.chat.id, part)

@bot.message_handler(commands=["delbook"])
@admin_only
@safe
def cmd_delbook(m):
    p = _arg(m)
    if not p.isdigit(): return reply(m, "الاستخدام: /delbook ID")
    reply(m, "🗑 تم الحذف." if source_delete(int(p)) else "لم أجد هذا المعرّف.")

@bot.message_handler(commands=["saveqa"])
@admin_only
@safe
def cmd_saveqa(m):
    parts = _arg(m).split("|", 1)
    if len(parts) != 2 or not all(x.strip() for x in parts): return reply(m, "الاستخدام: /saveqa السؤال | الجواب")
    q, a = parts[0].strip(), parts[1].strip()
    res = source_add("إجابة: " + q[:60], guess_subject(q) or "general", "qa", [(0, f"{q}\n{a}")], m.from_user.id)
    reply(m, f"✅ حُفظ الجواب. ({res['chunks']} مقطع)")

# ── الفصول ──
@bot.message_handler(commands=["chapter"])
@admin_only
@safe
def cmd_chapter(m):
    p = _parts(m, 3)
    if len(p) < 2 or not p[1]: return reply(m, "الاستخدام: /chapter مادة | عنوان الفصل | ترتيب(اختياري)")
    s = subject_key(p[0])
    if s == "general": return reply(m, "اكتب اسم مادة صحيح (مثل: كيمياء).")
    order = int(p[2]) if len(p) > 2 and p[2].isdigit() else len(chapters_of(s)) + 1
    with db() as con:
        con.execute("INSERT INTO chapters(subject,title,ord) VALUES(?,?,?) ON CONFLICT(subject,title) DO UPDATE SET ord=excluded.ord", (s, p[1][:120], order))
    reply(m, f"✅ أضيف الفصل في {esc(subj_name(s))}: {esc(p[1])}")

@bot.message_handler(commands=["chapters"])
@admin_only
@safe
def cmd_chapters(m):
    a = _arg(m); subs = [subject_key(a)] if a else [k for k in SUBJECTS if k != "general"]
    lines = []
    for s in subs:
        cs = chapters_of(s)
        if cs: lines.append(f"\n{SUBJECTS[s]['emoji']} <b>{esc(subj_name(s))}</b>\n" + "\n".join(f"  <code>{c['id']}</code> · {esc(c['title'])}" for c in cs))
    say(m.chat.id, ("🗂 <b>الفصول</b>" + "".join(lines) + "\n\nللحذف: /delchapter ID") if lines else "لا توجد فصول. استخدم /chapter أو /autochapters مادة")

@bot.message_handler(commands=["delchapter"])
@admin_only
@safe
def cmd_delchapter(m):
    p = _arg(m)
    if not p.isdigit(): return reply(m, "الاستخدام: /delchapter ID")
    with db() as con: n = con.execute("DELETE FROM chapters WHERE id=?", (int(p),)).rowcount
    reply(m, "🗑 تم الحذف." if n else "لم أجد هذا المعرّف.")

def autochapters(subject):
    with db() as con:
        src = con.execute("SELECT id FROM sources WHERE kind='book' AND subject=? ORDER BY id LIMIT 1", (subject,)).fetchone()
        if not src: raise RuntimeError("ما عندي كتاب لهذه المادة. أضفه بـ /addbook أولاً.")
        rows = con.execute("SELECT raw FROM chunks WHERE source_id=? ORDER BY CAST(page AS INTEGER), rowid LIMIT 14", (src["id"],)).fetchall()
    text = "\n".join(r["raw"] for r in rows)[:7000]
    out = llm("أنت تستخرج فهارس الكتب. أعد JSON فقط: مصفوفة نصوص.", [],
              "هذا نص من بداية كتاب (غالباً الفهرس). استخرج عناوين الفصول الرئيسية بالترتيب بلا أرقام الصفحات، كمصفوفة JSON من النصوص فقط.\n\n" + text, max_tokens=800, temperature=0.1)
    mm = re.search(r"\[.*\]", out, re.S)
    arr = json.loads(mm.group(0)) if mm else []
    titles = [str(t).strip()[:100] for t in arr if 3 <= len(str(t).strip()) <= 100][:25]
    if not titles: raise RuntimeError("ما قدرت أستخرج الفصول. أضفها يدوياً بـ /chapter")
    with db() as con:
        for i, t in enumerate(titles, 1):
            con.execute("INSERT INTO chapters(subject,title,ord) VALUES(?,?,?) ON CONFLICT(subject,title) DO UPDATE SET ord=excluded.ord", (subject, t, i))
    return titles

@bot.message_handler(commands=["autochapters"])
@admin_only
@safe
def cmd_autochapters(m):
    s = subject_key(_arg(m))
    if s == "general": return reply(m, "الاستخدام: /autochapters كيمياء")
    def job():
        try:
            t = autochapters(s)
            say(m.chat.id, f"✅ أضفت {len(t)} فصلاً في {esc(subj_name(s))}:\n" + "\n".join(f"• {esc(x)}" for x in t) + "\n\nراجعها بـ /chapters وعدّل بـ /chapter أو /delchapter")
        except Exception as e: say(m.chat.id, f"❌ {esc(str(e)[:250])}")
    if run_owner_job(m.chat.id, m.from_user.id, job): reply(m, "🗂 أستخرج الفصول من فهرس الكتاب…")

# ── المدرّسون ──
@bot.message_handler(commands=["teacher"])
@admin_only
@safe
def cmd_teacher(m):
    p = _parts(m, 4)
    if len(p) < 2 or not p[0]: return reply(m, "الاستخدام: /teacher الاسم | المادة | رابط القناة | ملاحظات")
    url = p[2] if len(p) > 2 else ""
    if url and not url.startswith("https://"): return reply(m, "الرابط يجب أن يبدأ بـ https://")
    with db() as con:
        tid = con.execute("INSERT INTO teachers(name,subject,youtube_url,notes,created_at) VALUES(?,?,?,?,?)",
                          (p[0][:80], subject_key(p[1]), url, (p[3] if len(p) > 3 else "")[:400], now_iso())).lastrowid
    reply(m, f"✅ أضيف المدرّس. ID: {tid}")

@bot.message_handler(commands=["teachers"])
@admin_only
@safe
def cmd_teachers(m):
    rows = teachers_of()
    if not rows: return reply(m, "لا يوجد مدرّسون. استخدم /teacher")
    say(m.chat.id, "🎬 <b>المدرّسون</b>\n" + "\n".join(f"<code>{r['id']}</code> · {esc(r['name'])} — {esc(subj_name(subject_key(r['subject'])))}" for r in rows) + "\n\nللحذف: /delteacher ID")

@bot.message_handler(commands=["delteacher"])
@admin_only
@safe
def cmd_delteacher(m):
    p = _arg(m)
    if not p.isdigit(): return reply(m, "الاستخدام: /delteacher ID")
    with db() as con: n = con.execute("UPDATE teachers SET active=0 WHERE id=?", (int(p),)).rowcount
    reply(m, "🗑 تم الحذف." if n else "لم أجد هذا المعرّف.")

# ── الملازم والقنوات (روابط فقط، بلا قراءة الملف) ──
@bot.message_handler(commands=["material"])
@admin_only
@safe
def cmd_material(m):
    p = _parts(m, 3)
    if len(p) < 3: return reply(m, "الاستخدام: /material عنوان | المادة | https://t.me/...")
    title, subject, url = p
    if not url.startswith(("https://t.me/", "https://telegram.me/")): return reply(m, "الرابط يجب أن يكون رابط تيليجرام https://t.me/...")
    reply(m, f"✅ أضيفت الملزمة. ID: {material_add(title[:120], subject_key(subject), url, by=m.from_user.id)}")

@bot.message_handler(commands=["editmat"])
@admin_only
@safe
def cmd_editmat(m):
    p = _parts(m, 3)
    if not p or not p[0].isdigit(): return reply(m, "الاستخدام: /editmat ID | العنوان | المادة (اترك خانة فارغة لإبقائها)")
    with db() as con:
        r = con.execute("SELECT title,subject,description FROM materials WHERE id=?", (int(p[0]),)).fetchone()
        if not r: return reply(m, "لم أجد هذا المعرّف.")
        title = (p[1] if len(p) > 1 and p[1] else r["title"])[:120]
        subj = subject_key(p[2]) if len(p) > 2 and p[2] else r["subject"]
        con.execute("UPDATE materials SET title=?, subject=?, norm=? WHERE id=?", (title, subj, mat_norm(title, r["description"]), int(p[0])))
    reply(m, f"✅ تم التعديل: {esc(title)} — {esc(subj_name(subject_key(subj)))}")

@bot.message_handler(commands=["delmaterial"])
@admin_only
@safe
def cmd_delmaterial(m):
    p = _arg(m)
    if not p.isdigit(): return reply(m, "الاستخدام: /delmaterial ID")
    with db() as con: n = con.execute("UPDATE materials SET active=0 WHERE id=?", (int(p),)).rowcount
    reply(m, "🗑 تم حذفها من المكتبة." if n else "لم أجد هذا المعرّف.")

def _env_channel_ids():
    return {int(c) for c in CHANNEL_ENV if re.fullmatch(r"-?\d+", c)}

def channel_allowed(chat):
    if chat.id in _env_channel_ids(): return True
    if chat.username and f"@{chat.username}".lower() in {c.lower() for c in CHANNEL_ENV}: return True
    with db() as con: r = con.execute("SELECT approved FROM channels WHERE chat_id=?", (chat.id,)).fetchone()
    return bool(r and r["approved"])

def channel_register(chat, approved):
    with db() as con:
        con.execute("INSERT INTO channels(chat_id,title,username,approved,added_at) VALUES(?,?,?,?,?) "
                    "ON CONFLICT(chat_id) DO UPDATE SET title=excluded.title, username=excluded.username, approved=excluded.approved",
                    (chat.id, getattr(chat, "title", "") or "", getattr(chat, "username", None), 1 if approved else 0, now_iso()))

@bot.message_handler(commands=["setchannel"])
@admin_only
@safe
def cmd_setchannel(m):
    ref = _arg(m)
    if not ref: return reply(m, "الاستخدام: /setchannel @اسم_القناة\nتأكد أن البوت مشرف في القناة.")
    try: chat = bot.get_chat(int(ref) if re.fullmatch(r"-?\d+", ref) else ref)
    except Exception as e: return reply(m, f"❌ ما كدرت أوصل للقناة: {esc(str(e)[:120])}\nأضف البوت مشرفاً فيها أولاً.")
    r = role_of_id(chat.id)
    if r in ("books", "fsub"): return reply(m, f"⚠️ هذي القناة معرّفة عندي كـ<b>{ROLE_NAMES[r]}</b>، ما أخلطها بقناة الملازم. استعمل قناة ثانية.")
    channel_register(chat, True)
    reply(m, f"✅ اعتمدت القناة: <b>{esc(chat.title)}</b>\nأي ملف جديد تنشره فيها يُضاف للمكتبة كرابط.")

@bot.message_handler(commands=["channels"])
@admin_only
@safe
def cmd_channels(m): say(m.chat.id, channels_text())

def material_link(chat, message_id):
    if getattr(chat, "username", None): return f"https://t.me/{chat.username}/{message_id}"
    cid = str(chat.id)
    return f"https://t.me/c/{cid[4:] if cid.startswith('-100') else cid.lstrip('-')}/{message_id}"

def register_channel_doc(chat, message_id, doc, caption, by=0):
    """يسجّل ملف القناة كرابط في المكتبة (لا يقرأ محتوى الملزمة). يرجع نص ملخّص أو None إن كانت مسجّلة."""
    with db() as con:
        if con.execute("SELECT 1 FROM materials WHERE channel_id=? AND message_id=?", (chat.id, message_id)).fetchone(): return None
    fname = doc.file_name or "ملزمة"
    cap = (caption or "").strip()
    title = (cap.splitlines()[0].strip() if cap else Path(fname).stem.replace("_", " ").replace("-", " ")).strip()[:120]
    subject = guess_subject(f"{cap} {fname}") or "general"
    mid = material_add(title, subject, material_link(chat, message_id), f"{cap} {Path(fname).stem}", "channel", by, chat.id, message_id)
    db_event(by, "material_from_channel", f"{mid}:{title}")
    return (f"📥 ملزمة جديدة <code>{mid}</code>: <b>{esc(title)}</b> — {esc(subj_name(subject))}"
            + ("\n⚠️ ما عرفت المادة — صحّحها بـ <code>/editmat " + str(mid) + " | | كيمياء</code>" if subject == "general" else ""))

# ═══════════════════════════════════════════════════════════════════
#   أدوار القنوات: ملازم / اشتراك إجباري / كتب — كل نوع منفصل ولا يختلط بغيره
# ═══════════════════════════════════════════════════════════════════
BOOKS_SECRET = _env("BOOKS_SECRET")          # سرّ مشترك مع بوت الكتب (بـ env.txt فقط)
BOOKS_MAX_BYTES = 8 * 1024 * 1024
BOOKS_MAX_PAGES = 1500
_BOOKS_LOCK = threading.Lock()
ROLE_NAMES = {"books": "قناة الكتب", "fsub": "قناة اشتراك إجباري", "materials": "قناة الملازم"}

def books_channel_id():
    v = _xcache("books_channel", lambda: qcfg("books_channel", ""), 15)
    return int(v) if v and re.fullmatch(r"-?\d+", str(v)) else 0

def role_of_id(cid):
    """نوع القناة من معرّفها: books / fsub / materials / None (غير معرّفة)."""
    if cid and cid == books_channel_id(): return "books"
    if any(c.get("id") == cid for c in fsub_list()): return "fsub"
    if cid in _env_channel_ids(): return "materials"
    with db() as con: r = con.execute("SELECT approved FROM channels WHERE chat_id=?", (cid,)).fetchone()
    return "materials" if (r and r["approved"]) else None

def channel_role(chat):
    return role_of_id(chat.id) or ("materials" if channel_allowed(chat) else None)

def _books_notify(txt):
    for oid in OWNER_IDS:
        try: say(oid, txt, disable_web_page_preview=True)
        except Exception: pass

# روابط ملفات الكتب المنشورة للطبعة 2026–2027. الروابط من مرآة تعليمية عامة
# تصف الملفات بأنها كتب وزارة التربية؛ لذلك نتحقق من PDF وعدد الصفحات قبل الفهرسة.
# لا تُستخدم روابط الملازم أو الأدلة أو كتب المتميزين.
SIXTH_SCIENTIFIC_BOOKS = (
    {"drive_id": "1I778TNPzBKkKQmvfN_0kHZNSlJRT6wYU", "subject": "physics",
     "year": 2027, "title": "كتاب الفيزياء السادس العلمي 2027", "pages": 284,
     "source_page": "https://eduiiq.com/book/a588/",
     "catalog_secondary_page": "https://iraqedu.net/السادس-العلمي/كتب-السادس-العلمي/", "catalog_checked_on": "2026-11-30"},
    {"drive_id": "1uHT6yM_3ZI3i2nFXUuSSEM194ujJyC1l", "subject": "chemistry",
     "year": 2027, "title": "كتاب الكيمياء السادس العلمي 2027", "pages": 288,
     "source_page": "https://eduiiq.com/book/a67/",
     "catalog_secondary_page": "https://manahijuna.net/كتاب-الكيمياء-للصف-السادس-العلمي/", "catalog_checked_on": "2026-11-30"},
    {"drive_id": "1DWLdZIoJukoendimE29dyw_5dPe2hMq6", "subject": "biology",
     "year": 2027, "title": "كتاب الاحياء السادس العلمي 2027", "pages": 228,
     "source_page": "https://eduiiq.com/book/a69/",
     "catalog_secondary_page": "https://manahijuna.net/كتاب-الاحياء-للصف-السادس-العلمي/", "catalog_checked_on": "2026-11-30"},
    {"drive_id": "19aMsXq2s1fgskmGidRvxkFl6XRIh9GnY", "subject": "islamic",
     "year": 2027, "title": "كتاب الاسلامية السادس العلمي 2027", "pages": 164,
     "source_page": "https://eduiiq.com/book/a61/",
     "catalog_secondary_page": "https://manahijuna.net/كتاب-الاسلامية-للصف-السادس-العلمي/", "catalog_checked_on": "2026-11-30"},
    {"drive_id": "1tkZ6vNzskd8QT9kQvjQ6ghEI-X0oulwV", "subject": "english",
     "year": 2027, "title": "كتاب الانكليزي الطالب السادس العلمي 2027", "pages": 143,
     "source_page": "https://eduiiq.com/book/a64/",
     "catalog_secondary_page": "https://manahijuna.net/كتاب-الانكليزي-للصف-السادس-العلمي/", "catalog_checked_on": "2026-11-30"},
    {"drive_id": "1JWEnPE_WCfPeI9gL7mm6f8u9WOxAZ97-", "subject": "arabic",
     "year": 2027, "title": "كتاب العربي الجزء الاول السادس العلمي 2027", "pages": 164,
     "source_page": "https://eduiiq.com/book/a62/",
     "catalog_secondary_page": "https://manahijuna.net/كتاب-العربي-1-للصف-السادس-العلمي/", "catalog_checked_on": "2026-11-30"},
    {"drive_id": "1i5o4pMiNtT3DC3H0AjMXKpsEcgB5jBET", "subject": "arabic",
     "year": 2027, "title": "كتاب العربي الجزء الثاني السادس العلمي 2027", "pages": 112,
     "source_page": "https://eduiiq.com/book/a62/",
     "catalog_secondary_page": "https://manahijuna.net/كتاب-العربي-2-للصف-السادس-العلمي/", "catalog_checked_on": "2026-11-30"},
)

# كتب طالب ظهرت لها صفحات مصدر، لكن ملف PDF لم يُتحقق من تنزيله بعد.
# لا تُدرج هذه المرشحات في قاعدة إجابات الطلاب قبل جلب PDF وفحص الغلاف وعدد الصفحات.
SIXTH_SCIENTIFIC_BOOKS_PENDING = (
    {
        "subject": "math", "title": "كتاب الرياضيات السادس العلمي 2026-2027",
        "year": 2027, "pages": 140,
        "replaces_drive_id": "16Px8WWe99-eRQZ4ZKs2F7KePT7j4RxQy",
        "source_page": "https://iraqedu.net/كتاب-الرياضيات-للصف-السادس-العلمي/",
        "external_download_page": "https://teraboxlink.com/s/1pCXqo5FvVzrSr8I2PGO7jQ",
        "reason": "أحدث سجل متاح يذكر 140 صفحة (18.3MB) وتحديث 04/10/2026، بينما مرشح Drive القديم كان مسجلاً 240 صفحة. رابط الملف الحالي عبر Telegram/TeraBox وليس PDF مباشراً يمكن التحقق منه."
    },
    {
        "subject": "english", "title": "كتاب نشاط الانكليزي السادس العلمي 2027",
        "year": 2027, "pages": 195, "candidate_page_counts": [188, 191, 195],
        "source_page": "https://manahijuna.net/كتاب-نشاط-الانكليزي-للسادس-علمي/",
        "alternate_source_page": "https://edutawjeeh.com/?id=106",
        "reason": "عدد الصفحات متضارب بين المصادر (188 و191 و195)، والروابط المتاحة لا تعطي PDF مباشراً يمكن التحقق منه."
    },
    {
        "subject": "english", "title": "كتاب ادب الانكليزي السادس الاعدادي 2027",
        "year": 2027, "pages": 29,
        "source_page": "https://www.stadiraq.com/كتاب-ادب-الانكليزي-السادس-الاعدادي/",
        "alternate_source_page": "https://manahijuna.net/كتاب-ادب-الانكليزي-السادس-الاعدادي/",
        "external_download_page": "https://teraboxlink.com/s/1j1ZSMUomfxKEg_1T0xezJw",
        "reason": "بيانات الكتاب متطابقة على 29 صفحة، لكن التنزيل المتاح عبر TeraBox/Telegram وليس رابط PDF مباشر موثوق للمزامن الحالي."
    },
    {
        "subject": "english", "title": "كتاب نشاط ادب الانكليزي السادس الاعدادي 2027",
        "year": 2027, "pages": 24,
        "source_page": "https://www.stadiraq.com/كتاب-نشاط-ادب-الانكليزي/",
        "external_download_page": "https://teraboxlink.com/s/1QdW9X3rxonhXjAMvFa4woQ",
        "reason": "مصدران يعرضان 24 صفحة، لكن التنزيل المتاح عبر TeraBox/Telegram ولم يمكن التحقق من ملف PDF."
    },
    {
        "subject": "french", "title": "كتاب الفرنسي المنهج الجديد السادس العلمي 2025",
        "year": 2025, "pages": 173,
        "replaces_drive_id": "1VTF5zrF_vhqnLmlVO0ThtIirGSjy1k9v",
        "source_page": "https://www.stadiraq.com/كتاب-الفرنسي-منهج-جديد-للصف-سادس-علمي/",
        "alternate_source_page": "https://manahijuna.net/كتاب-الفرنسي-منهج-جديد-للصف-سادس-علمي/",
        "external_download_page": "https://teraboxlink.com/s/1POxNyzMsoZ2VD6OUvlzMiQ",
        "reason": "ملف 80 صفحة المسجل سابقاً موصوف صراحة بأنه المنهج القديم؛ المنهج الجديد موصوف بـ173 صفحة لكن تنزيله الحالي عبر TeraBox/Telegram فقط."
    },
)

_OFFICIAL_BOOK_MAX_BYTES = 160 * 1024 * 1024
_OFFICIAL_BOOK_MIN_BYTES = 100 * 1024


def _allowed_drive_host(host):
    host = (host or "").lower().rstrip(".")
    return host in ("drive.google.com", "drive.usercontent.google.com",
                    "docs.google.com") or host.endswith(".googleusercontent.com")


def _drive_download_url(file_id, confirm=None):
    url = "https://drive.google.com/uc?export=download&id=" + quote(str(file_id))
    if confirm:
        url += "&confirm=" + quote(str(confirm))
    return url


def _download_official_book_to_temp(book):
    """جلب PDF من Google Drive بالتدفق إلى القرص حتى لا نخزن الكتب الكبيرة بالذاكرة."""
    file_id = str(book.get("drive_id") or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{15,80}", file_id):
        raise RuntimeError("معرّف Google Drive غير صالح.")
    session = requests.Session()
    session.headers.update({"User-Agent": "Mozilla/5.0 UstazCurriculumSync/1.0"})
    response = None
    temp_path = None
    try:
        url = _drive_download_url(file_id)
        for attempt in range(2):
            response = session.get(url, stream=True, allow_redirects=True, timeout=(20, 120))
            host = (urlparse(response.url).hostname or "").lower()
            if not _allowed_drive_host(host):
                raise RuntimeError("تحويل التنزيل خرج إلى نطاق غير مسموح.")
            response.raise_for_status()
            length = response.headers.get("Content-Length")
            if length and length.isdigit() and int(length) > _OFFICIAL_BOOK_MAX_BYTES:
                raise RuntimeError("حجم الملف أكبر من الحد الآمن 160MB.")
            iterator = response.iter_content(chunk_size=1024 * 1024)
            first = next(iterator, b"")
            if not first.startswith(b"%PDF-"):
                # Google Drive قد يعرض صفحة تأكيد فحص الفيروسات للملفات الكبيرة.
                html_parts = [first]
                html_size = len(first)
                for part in iterator:
                    html_parts.append(part)
                    html_size += len(part)
                    if html_size >= 3 * 1024 * 1024:
                        break
                html_text = b"".join(html_parts).decode("utf-8", errors="ignore")
                token = ""
                for cookie in session.cookies:
                    if cookie.name.startswith("download_warning"):
                        token = cookie.value
                        break
                if not token:
                    match = re.search(r"""name=["']confirm["']\s+value=["']([^"']+)""", html_text)
                    if not match:
                        match = re.search(r"[?&]confirm=([A-Za-z0-9_-]+)", html_text)
                    if match:
                        token = match.group(1)
                response.close()
                response = None
                if not token or attempt:
                    raise RuntimeError("Google Drive لم يعِد PDF مباشراً ولم يوفر رمز تأكيد تنزيل صالحاً.")
                url = _drive_download_url(file_id, token)
                continue

            with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf", dir=APP_DIR) as output:
                temp_path = Path(output.name)
                size = 0
                size = len(first)
                if size > _OFFICIAL_BOOK_MAX_BYTES:
                    raise RuntimeError("حجم الملف أكبر من الحد الآمن 160MB.")
                output.write(first)
                for part in iterator:
                    if not part:
                        continue
                    size += len(part)
                    if size > _OFFICIAL_BOOK_MAX_BYTES:
                        raise RuntimeError("حجم الملف أكبر من الحد الآمن 160MB.")
                    output.write(part)
            response.close()
            response = None
            if size < _OFFICIAL_BOOK_MIN_BYTES:
                raise RuntimeError("حجم الملف أصغر من المتوقع لكتاب مدرسي.")
            with open(temp_path, "rb") as check:
                if check.read(5) != b"%PDF-":
                    raise RuntimeError("الملف الذي تم تنزيله ليس PDF صالحاً.")
            return temp_path
        raise RuntimeError("تعذر تنزيل الملف من Google Drive.")
    except Exception:
        if temp_path:
            try: temp_path.unlink(missing_ok=True)
            except Exception: pass
        raise
    finally:
        if response is not None:
            try: response.close()
            except Exception: pass
        session.close()


_BOOK_REJECT_MARKERS = (
    "دليل المدرس", "دليل المعلم", "دليل مدرس", "دليل معلم",
    "المتميزين", "للمتميزين", "متميزين",
)

_BOOK_MARKERS = {
    "math": ("رياضيات", "mathematics", "math"),
    "physics": ("فيزياء", "physics"),
    "chemistry": ("كيمياء", "chemistry"),
    "biology": ("احياء", "biology"),
    "islamic": ("اسلاميه", "islamic", "تربيه اسلاميه"),
    "english": ("english", "انكليزي", "اللغة الانكليزية"),
    "arabic": ("عربي", "arabic", "اللغة العربية"),
    "french": ("فرنسي", "francais", "français"),
}


def _validate_official_book_pdf(path, book):
    """يرفض ملفاً بصفحات مختلفة أو غلاف نصي لا يطابق المادة قبل إدخاله."""
    if fitz is None:
        raise RuntimeError("التحقق من عدد صفحات PDF يحتاج PyMuPDF.")
    try:
        doc = fitz.open(str(path))
    except Exception as e:
        raise RuntimeError("PDF تالف أو غير قابل للفتح: " + str(e)[:100])
    try:
        actual = len(doc)
        expected = int(book["pages"])
        if abs(actual - expected) > 2:
            raise RuntimeError(f"عدد الصفحات لا يطابق بيانات الطبعة: المتوقع {expected}، الملف {actual}.")
        sample = " ".join(doc[i].get_text("text") or "" for i in range(min(5, actual)))
        normal = ar_norm(sample)
        if normal.strip() and any(ar_norm(x) in normal for x in _BOOK_REJECT_MARKERS):
            raise RuntimeError("الملف دليل مدرس أو نسخة المتميزين، وليس كتاب الطالب.")
        markers = _BOOK_MARKERS.get(book["subject"], ())
        if normal.strip() and markers and not any(ar_norm(x) in normal for x in markers):
            raise RuntimeError("نص الصفحات الأولى لا يطابق مادة الكتاب المسجلة.")
        # When the cover explicitly prints an academic-year pair, reject a stale
        # edition even if its subject and physical page count happen to match.
        expected_year = int(book.get("year") or 0)
        year_text = sample.translate(str.maketrans(
            "٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789"
        ))
        printed_pairs = re.findall(
            r"(?<!\d)(20\d{2})\s*[-–—/]\s*(20\d{2})(?!\d)", year_text
        )
        if expected_year and printed_pairs and not any(
            int(end) == expected_year for _start, end in printed_pairs
        ):
            years = ", ".join(start + "-" + end for start, end in printed_pairs)
            raise RuntimeError(
                f"سنة الطبعة على الغلاف ({years}) لا تطابق الطبعة المسجلة ({expected_year})."
            )
        return actual, bool(normal.strip())
    finally:
        doc.close()


_SYNC_BOOKS_LOCK = threading.Lock()
_SYNC_BOOKS_STOP = threading.Event()
_SYNC_BOOK_PAUSE_SEC = _int("SYNC_BOOK_PAUSE_SEC", 6, 2, 30)


_OFFICIAL_BOOK_SYNC_LOCK = threading.Lock()
_BOOK_SYNC_STOP = threading.Event()
_BOOK_SYNC_BATCH_PAGES = BOOK_SYNC_BATCH_PAGES
_BOOK_SYNC_PAUSE_SECONDS = 1.0


def _book_sync_checkpoint():
    """لا تبدأ دفعة جديدة إذا اقتربت الذاكرة من حد الاستضافة؛ انتظر الانخفاض أو أوقف الاستيراد بأمان."""
    started = time.time()
    while True:
        if _BOOK_SYNC_STOP.is_set():
            raise InterruptedError("أوقف المالك المزامنة بأمان.")
        state = _gov_update()
        if state == "ok":
            return
        gc.collect()
        if time.time() - started > 900:
            raise RuntimeError("ضغط الذاكرة مستمر؛ أوقفت المزامنة عند آخر صفحة محفوظة حتى لا يتوقف البوت.")
        time.sleep(8 if state == "soft" else 15)


def _book_sync_job(item):
    drive_id = str(item["drive_id"])
    with db() as con:
        return con.execute("SELECT * FROM book_sync_jobs WHERE drive_id=?", (drive_id,)).fetchone()



def _existing_book_index_issues(source_id, expected_pages, con):
    """يفحص فهرس كتاب مكتمل على اتصال المزامنة الحالي لتجنب إعادة أخذ قفل قاعدة البيانات."""
    rows = con.execute(
        "SELECT page,raw FROM chunks WHERE source_id=? ORDER BY CAST(page AS INTEGER),rowid",
        (int(source_id),)
    ).fetchall()
    indexed_pages = set()
    suspect_pages = set()
    for row in rows:
        try:
            page_number = int(row["page"])
        except (TypeError, ValueError):
            continue
        indexed_pages.add(page_number)
        if page_corrupt(row["raw"] or ""):
            suspect_pages.add(page_number)
    expected = max(0, int(expected_pages or 0))
    missing_pages = sorted(set(range(1, expected + 1)) - indexed_pages) if expected else []
    # Missing pages are not evidence of intentional blanks. Until the importer
    # records explicitly verified blank pages, every unaccounted page must be
    # rechecked; otherwise even one omitted content page can leave a stale index.
    suspect_pages.update(missing_pages)
    return {
        "indexed_pages": len(indexed_pages),
        "missing_pages": missing_pages,
        "suspect_pages": sorted(suspect_pages),
    }

def _book_sync_prepare(item):
    """ينشئ مصدراً مؤقتاً غير قابل للاسترجاع للطلاب، أو يعيد استخدام نقطة التوقف."""
    drive_id = str(item["drive_id"])
    title = clean_title(item["title"])
    with db() as con:
        expected_year = book_edition_year(item)
        ready = con.execute(
            "SELECT id,pages,chunks,year FROM sources WHERE title=? AND subject=? AND kind='book' AND year=? ORDER BY id DESC LIMIT 1",
            (title, item["subject"], expected_year)
        ).fetchone()
        if ready:
            expected_pages = int(item["pages"])
            indexed_pages = int(ready["pages"] or 0)
            quality = _existing_book_index_issues(int(ready["id"]), expected_pages, con)
            if (
                expected_year
                and int(ready["chunks"] or 0) > 0
                and indexed_pages >= max(20, int(expected_pages * 0.80))
                and not quality["suspect_pages"]
            ):
                return {"done": True, "source_id": int(ready["id"]), "next_page": expected_pages + 1, "indexed_pages": indexed_pages}
            if quality["suspect_pages"]:
                log.warning(
                    "book index requires quality re-import title=%s suspect_pages=%s",
                    title, quality["suspect_pages"][:30]
                )
            # Keep the old searchable source while a new hidden book_sync copy is rebuilt.

        job = con.execute("SELECT * FROM book_sync_jobs WHERE drive_id=?", (drive_id,)).fetchone()
        source_id = int(job["source_id"]) if job and job["source_id"] else 0
        next_page = int(job["next_page"] or 1) if job else 1
        source = con.execute("SELECT id,kind FROM sources WHERE id=?", (source_id,)).fetchone() if source_id else None
        if not source or source["kind"] != "book_sync":
            source_id = 0
            next_page = 1
        if not source_id:
            orphan = con.execute(
                "SELECT id FROM sources WHERE title=? AND subject=? AND kind='book_sync'",
                (title, item["subject"])
            ).fetchone()
            if orphan:
                con.execute("DELETE FROM chunks WHERE source_id=?", (int(orphan["id"]),))
                con.execute("DELETE FROM sources WHERE id=?", (int(orphan["id"]),))
            edition_year = book_edition_year(item)
            if not edition_year:
                raise RuntimeError("بيانات سنة الطبعة غير واضحة؛ أوقفت الاستيراد قبل إنشاء المصدر.")
            cur = con.execute(
                "INSERT INTO sources(title,subject,kind,pages,chars,chunks,added_by,created_at,year) VALUES(?,?, 'book_sync',0,0,0,0,?,?)",
                (title, item["subject"], now_iso(), edition_year)
            )
            source_id = int(cur.lastrowid)
            next_page = 1
        con.execute(
            "INSERT INTO book_sync_jobs(drive_id,title,subject,expected_pages,source_id,next_page,status,last_error,updated_at) "
            "VALUES(?,?,?,?,?,?, 'downloading','',?) "
            "ON CONFLICT(drive_id) DO UPDATE SET title=excluded.title,subject=excluded.subject,"
            "expected_pages=excluded.expected_pages,source_id=excluded.source_id,next_page=excluded.next_page,"
            "status='downloading',last_error='',updated_at=excluded.updated_at",
            (drive_id, title, item["subject"], int(item["pages"]), source_id, next_page, now_iso())
        )
    return {"done": False, "source_id": source_id, "next_page": next_page}


def _book_sync_reconcile(source_id, next_page):
    """يحذف فقط الصفحات التي ربما أُضيفت قبل انقطاع مفاجئ وقبل حفظ نقطة التقدم."""
    with db() as con:
        stale = con.execute(
            "SELECT rowid FROM chunks WHERE source_id=? AND CAST(page AS INTEGER)>=?",
            (int(source_id), int(next_page))
        ).fetchall()
        if stale and _CM.get("ok"):
            con.executemany("DELETE FROM chunk_meta WHERE rid=?", [(int(x["rowid"]),) for x in stale])
        con.execute(
            "DELETE FROM chunks WHERE source_id=? AND CAST(page AS INTEGER)>=?",
            (int(source_id), int(next_page))
        )
        stats = con.execute(
            "SELECT COUNT(DISTINCT page) pages,COUNT(*) chunks,COALESCE(SUM(length(raw)),0) chars "
            "FROM chunks WHERE source_id=?",
            (int(source_id),)
        ).fetchone()
        con.execute(
            "UPDATE sources SET pages=?,chunks=?,chars=? WHERE id=?",
            (int(stats["pages"] or 0), int(stats["chunks"] or 0), int(stats["chars"] or 0), int(source_id))
        )


def _read_official_book_batch(path, start_page, end_page):
    """يقرأ دفعة صفحات ويعيد الصفحات غير القابلة للتحقق؛ لا يحوّل النص الوهمي إلى محتوى كتاب."""
    if fitz is None:
        raise RuntimeError("PyMuPDF غير مثبت؛ لا أبدأ فهرسة كتاب كامل على الذاكرة.")
    pages = []
    weak = []
    visual_by_page = {}
    with fitz.open(str(path)) as doc:
        for zero_index in range(int(start_page) - 1, int(end_page)):
            page_number = zero_index + 1
            page = doc[zero_index]
            try:
                txt = unicodedata.normalize("NFKC", page.get_text("text") or "")
            except Exception:
                txt = ""
            try:
                has_visual = bool(page.get_images(full=True)) or bool(page.get_drawings())
            except Exception:
                has_visual = not bool(txt.strip())
            visual_by_page[page_number] = has_visual
            # A truly blank page with no text, images or vector drawings is not a failed OCR page.
            if not txt.strip() and not has_visual:
                continue
            pages.append((page_number, txt))
            if len(txt.strip()) < 120 or page_corrupt(txt):
                weak.append(zero_index)

    ocr_available = bool(GEMINI_KEYS or MISTRAL_KEYS or OPENROUTER_KEYS or OCR_KEY)
    fixed = {}
    if weak and ocr_available:
        got, _total = ocr_pdf_pages(
            str(path), only=weak, batch_size=1, max_workers=1, dpi=100,
            checkpoint=_book_sync_checkpoint
        )
        fixed = {
            int(page): text for page, text in got
            if text and len(text.strip()) >= 20
        }

    cleaned = []
    unresolved = []
    weak_pages = {index + 1 for index in weak}
    for page_number, original in pages:
        candidate = fixed.get(page_number, original)
        candidate, _flipped = _fix_reversed(candidate)
        flags = set(page_quality_flags(candidate))
        enough_text = len((candidate or "").strip()) >= 25
        if flags.intersection({
            "extractor_placeholder", "private_use_font_glyphs",
            "replacement_characters", "control_characters", "repeated_line_noise",
        }):
            unresolved.append(page_number)
            continue
        if not enough_text:
            if visual_by_page.get(page_number) or page_number in weak_pages:
                unresolved.append(page_number)
            continue
        if page_number in weak_pages and visual_by_page.get(page_number) and page_number not in fixed:
            unresolved.append(page_number)
            continue
        cleaned.append((page_number, candidate))

    return cleaned, len(weak), sorted(set(unresolved))

def _book_sync_index_one(item, path, chat_id):
    actual, _has_text = _validate_official_book_pdf(path, item)
    state = _book_sync_prepare(item)
    if state["done"]:
        return {"done": True, "pages": actual, "chunks": 0, "source_id": state["source_id"]}
    source_id = int(state["source_id"])
    next_page = int(state["next_page"])
    if next_page < 1 or next_page > actual + 1:
        next_page = 1
    _book_sync_reconcile(source_id, next_page)
    with db() as con:
        con.execute(
            "UPDATE book_sync_jobs SET status='processing',expected_pages=?,next_page=?,updated_at=? WHERE drive_id=?",
            (actual, next_page, now_iso(), str(item["drive_id"]))
        )

    total_weak = indexed_batches = 0
    while next_page <= actual:
        _book_sync_checkpoint()
        end_page = min(actual, next_page + _BOOK_SYNC_BATCH_PAGES - 1)
        batch_pages, weak_count, unresolved_pages = _read_official_book_batch(path, next_page, end_page)
        total_weak += weak_count
        if unresolved_pages:
            page_list = ", ".join(str(page) for page in unresolved_pages[:20])
            message = (
                f"تحتاج الصفحات {page_list} إلى OCR صالح أو مراجعة؛ "
                "لم أعتبرها مقاطع مفهرسة ولم أُكمل اعتماد الكتاب."
            )
            with db() as con:
                con.execute(
                    "UPDATE book_sync_jobs SET status='needs_ocr',next_page=?,last_error=?,updated_at=? WHERE drive_id=?",
                    (next_page, message, now_iso(), str(item["drive_id"]))
                )
            raise RuntimeError(message)
        if batch_pages:
            # Add raw chunks without re-classifying the entire growing book after every small batch.
            _source_add_raw(
                clean_title(item["title"]), item["subject"], "book_sync",
                batch_pages, 0, year=book_edition_year(item), append_to=source_id
            )
        next_page = end_page + 1
        with db() as con:
            con.execute(
                "UPDATE book_sync_jobs SET next_page=?,status='processing',last_error='',updated_at=? WHERE drive_id=?",
                (next_page, now_iso(), str(item["drive_id"]))
            )
        indexed_batches += 1
        if indexed_batches % 5 == 0 or next_page > actual:
            with db() as con:
                count = con.execute("SELECT COUNT(DISTINCT page) n FROM chunks WHERE source_id=?", (source_id,)).fetchone()["n"]
            say(chat_id, f"📚 {esc(item['title'])}: فهرست {min(actual, next_page - 1)}/{actual} صفحة، والمفهرس فعلياً {count} صفحة. المزامنة تعمل بدفعات خفيفة.")
        del batch_pages
        gc.collect()
        time.sleep(_BOOK_SYNC_PAUSE_SECONDS)

    with db() as con:
        coverage = con.execute(
            "SELECT COUNT(DISTINCT page) n,COUNT(*) chunks FROM chunks WHERE source_id=?",
            (source_id,)
        ).fetchone()
        indexed_pages, chunk_count = int(coverage["n"] or 0), int(coverage["chunks"] or 0)
    if chunk_count <= 0 or indexed_pages < max(20, int(actual * 0.80)):
        source_delete(source_id)
        with db() as con:
            con.execute(
                "UPDATE book_sync_jobs SET source_id=NULL,next_page=1,status='needs_retry',last_error=?,updated_at=? WHERE drive_id=?",
                (f"استخراج {indexed_pages} صفحة فقط من أصل {actual}؛ لم أعرض الكتاب على الأستاذ.", now_iso(), str(item["drive_id"]))
            )
        raise RuntimeError(f"استخراج النص غير مكتمل ({indexed_pages}/{actual} صفحة). حُذفت النسخة الجزئية ولن تُستخدم في الإجابات.")

    # تصنيف المقاطع مرة واحدة بعد اكتمال الكتاب، بدلاً من مسح المكتبة بعد كل دفعة.
    try:
        meta_fill(source_id, batch=100)
    except Exception as e:
        log.warning("book sync meta_fill %s: %s", item["title"], str(e)[:120])
    with db() as con:
        # Atomically promote the new source and remove only an older copy of the same
        # title/subject/edition. The old searchable source remains available until here.
        edition_year = book_edition_year(item)
        old_rows = con.execute(
            "SELECT id FROM sources WHERE title=? AND subject=? AND kind='book' AND year=? AND id<>?",
            (clean_title(item["title"]), item["subject"], edition_year, source_id)
        ).fetchall()
        old_ids = [int(row["id"]) for row in old_rows]
        if old_ids:
            placeholders = ",".join("?" for _ in old_ids)
            try:
                con.execute(f"DELETE FROM chunk_meta WHERE sid IN ({placeholders})", old_ids)
            except sqlite3.OperationalError:
                pass
            con.execute(f"DELETE FROM chunks WHERE source_id IN ({placeholders})", old_ids)
            con.execute(f"DELETE FROM sources WHERE id IN ({placeholders})", old_ids)
        con.execute("UPDATE sources SET kind='book',year=? WHERE id=?", (edition_year, source_id))
        con.execute(
            "UPDATE book_sync_jobs SET status='complete',source_id=?,next_page=?,last_error='',updated_at=? WHERE drive_id=?",
            (source_id, actual + 1, now_iso(), str(item["drive_id"]))
        )
    ocr_missing = bool(total_weak and not (GEMINI_KEYS or MISTRAL_KEYS or OPENROUTER_KEYS or OCR_KEY))
    return {"done": False, "pages": indexed_pages, "chunks": chunk_count, "source_id": source_id,
            "weak_pages": total_weak, "ocr_missing": ocr_missing}


def official_book_sync_status():
    with db() as con:
        rows = [dict(r) for r in con.execute(
            "SELECT title,expected_pages,next_page,status,last_error FROM book_sync_jobs ORDER BY rowid"
        ).fetchall()]
    if not rows:
        return "ماكو عملية استيراد مسجلة حالياً. الكتب ما زالت بانتظار بدء المزامنة."
    labels = {
        "downloading": "ينزّل الملف",
        "processing": "يفهرس الصفحات",
        "paused": "متوقف مؤقتاً وقابل للاستكمال",
        "error": "تعذّر، ويمكن إعادة المحاولة",
        "needs_retry": "استخراج غير مكتمل؛ يحتاج إعادة المحاولة",
        "needs_ocr": "صفحات تحتاج OCR صالحاً قبل إكمال الكتاب",
        "complete": "مكتمل",
        "pending": "بانتظار المعالجة",
    }
    out = ["📚 <b>حالة مزامنة الكتب</b>"]
    for row in rows:
        expected = int(row["expected_pages"] or 0)
        processed = min(expected, max(0, int(row["next_page"] or 1) - 1))
        out.append(
            f"• <b>{esc(row['title'])}</b>: {esc(labels.get(row['status'], row['status']))} "
            f"({processed}/{expected})"
            + (f"\n  {esc(row['last_error'][:180])}" if row.get("last_error") else "")
        )
    return "\n".join(out)


def official_books_for_subject(subject=""):
    """يرجع الكتب القابلة للتنزيل لمادة واحدة أو جميع المواد عند ترك الاختيار فارغاً."""
    return tuple(item for item in SIXTH_SCIENTIFIC_BOOKS if not subject or item.get("subject") == subject)

def sync_official_sixth_books(chat_id, import_books=False, only_subject=""):
    """يعرض الكتب أو يستوردها بدفعات صغيرة قابلة للاستكمال، مع حارس ذاكرة ومنع التوازي."""
    books_to_sync = official_books_for_subject(only_subject)
    if only_subject and not books_to_sync:
        return say(chat_id, "ما عندي كتاب مباشر قابل للاستيراد لهذه المادة حالياً.")
    if not import_books:
        lines = ["📚 <b>أحدث كتب السادس العلمي المتاحة بروابط تنزيل مباشرة</b>", "سنة الطبعة تُحدد لكل مادة على حدة بعد التحقق من الملف وعدد صفحاته."]
        lines += [f"✅ {esc(x['title'])} · {x['pages']} صفحة" for x in books_to_sync]
        lines.append("")
        lines.append("⏸ <b>كتب إضافية بانتظار ملف PDF قابل للتحقق</b>")
        lines += [
            f"• {esc(x['title'])} · {x['pages']} صفحة — {esc(x['reason'])}"
            + (f' · <a href="{esc(x["source_page"])}">صفحة المصدر</a>' if x.get("source_page") else "")
            + (f' · <a href="{esc(x["alternate_source_page"])}">مصدر إضافي</a>' if x.get("alternate_source_page") else "")
            + (f' · <a href="{esc(x["external_download_page"])}">تنزيل خارجي (TeraBox)</a>' if x.get("external_download_page") else "")
            for x in SIXTH_SCIENTIFIC_BOOKS_PENDING
        ]
        lines.append("")
        lines.append("تُستورد الكتب بالتدريج، وتُحفظ نقطة التوقف بعد كل دفعة صفحات.")
        return say(chat_id, "\n".join(lines), disable_web_page_preview=True)

    if not _OFFICIAL_BOOK_SYNC_LOCK.acquire(blocking=False):
        return say(chat_id, "⏳ توجد مزامنة كتب تعمل حالياً. ما راح أشغّل نسخة ثانية حتى لا نستهلك الذاكرة.")
    _BOOK_SYNC_STOP.clear()
    results = []
    stopped = False
    qb_was_on = qcfg("on", "0") == "1"
    if qb_was_on:
        qcfg_set("on", "0")
    try:
        if qb_was_on:
            say(chat_id, "⏸️ أوقفت توليد بنك الأسئلة مؤقتاً حتى لا ينافس فهرسة الكتب على المعالج والذاكرة.")
        say(chat_id, "📚 بدأت المزامنة منخفضة الذاكرة: كتاب واحد بالتتابع، صفحتين بالدفعة، وقراءة الصور بعامل واحد. التقدم محفوظ ويمكن استكماله بعد إعادة التشغيل.")
        for index, item in enumerate(books_to_sync, 1):
            if _BOOK_SYNC_STOP.is_set():
                stopped = True
                break
            path = None
            try:
                state = _book_sync_prepare(item)
                if state["done"]:
                    results.append("↩️ موجود ومفهرس: " + item["title"])
                    continue
                say(chat_id, f"⬇️ ({index}/{len(books_to_sync)}) تنزيل {esc(item['title'])}…")
                path = _download_official_book_to_temp(item)
                result = _book_sync_index_one(item, path, chat_id)
                if result.get("done"):
                    pages_done = int(result.get("indexed_pages") or result.get("pages") or 0)
                    results.append(f"↩️ موجود ومفهرس: {item['title']} · {pages_done}/{item['pages']} صفحة")
                else:
                    status = f"✅ {item['title']} · {result['pages']}/{item['pages']} صفحة مفهرسة · {result['chunks']} مقطع"
                    if result.get("ocr_missing"):
                        status += f" · تنبيه: {result['weak_pages']} صفحة ضعيفة النص لم تتوفر لها خدمة OCR"
                    results.append(status)
                gc.collect()
                time.sleep(2)
            except InterruptedError as e:
                stopped = True
                with db() as con:
                    con.execute(
                        "UPDATE book_sync_jobs SET status='paused',last_error=?,updated_at=? WHERE drive_id=?",
                        (str(e)[:250], now_iso(), str(item["drive_id"]))
                    )
                results.append("⏸️ أُوقفت بأمان عند آخر دفعة محفوظة: " + item["title"])
                break
            except Exception as e:
                msg = str(e)[:180]
                log.exception("official book sync %s", item["title"])
                with db() as con:
                    con.execute(
                        "UPDATE book_sync_jobs SET status='error',last_error=?,updated_at=? WHERE drive_id=? AND status NOT IN ('complete','needs_ocr')",
                        (msg, now_iso(), str(item["drive_id"]))
                    )
                results.append("⚠️ " + item["title"] + ": " + msg)
                if "الذاكرة" in msg or "MEMORY" in msg.upper():
                    stopped = True
                    break
            finally:
                if path:
                    try: path.unlink(missing_ok=True)
                    except Exception: pass
                gc.collect()
        with db() as con:
            ready = int(con.execute("SELECT COUNT(*) n FROM sources WHERE kind='book' AND chunks>0").fetchone()["n"])
        out = ["📚 <b>تقرير مزامنة كتب السادس العلمي</b>"] + results
        out.append(f"\nالكتب المفهرسة والمعتمدة حالياً: {ready}")
        out.append("لم أشغّل توليد الاختبارات أو بنك الأسئلة تلقائياً؛ نتركها متوقفة حتى تستقر فهرسة الكتب.")
        if qb_was_on:
            out.append("⏸️ كان بنك الأسئلة يعمل قبل المزامنة؛ بقي متوقفاً لحماية موارد الاستضافة. يمكن إعادته يدوياً بعد انتهاء الفهرسة.")
        out.append("حالة الصفحات ونقاط الاستكمال: <code>/syncbooks status</code>")
        if stopped: out.append("يمكن متابعة الدفعات لاحقاً بالأمر <code>/syncbooks import</code> دون إعادة الصفحات المحفوظة.")
        out.append("راجع الكتب المكتملة فقط بالأمر <code>/books</code>.")
        say(chat_id, "\n".join(out), disable_web_page_preview=True)
    finally:
        _OFFICIAL_BOOK_SYNC_LOCK.release()
@bot.message_handler(commands=["syncbooks"])
@owner_only
@safe
def cmd_syncbooks(m):
    parts = (_arg(m) or "").strip().lower().split()
    mode = parts[0] if parts else ""
    only_subject = subject_key(parts[1]) if len(parts) > 1 else ""
    if len(parts) > 2 or (only_subject and only_subject not in SIXTH_SCIENTIFIC_SUBJECTS):
        return reply(m, "اسم المادة غير معروف. مثال: <code>/syncbooks import physics</code>")
    if mode in ("status", "stop") and only_subject:
        return reply(m, "هذا الخيار لا يحتاج تحديد مادة.")
    if mode == "stop":
        _BOOK_SYNC_STOP.set()
        return reply(m, "⏸ طلبت إيقاف المزامنة. ستنتهي الدفعة الحالية ثم تحفظ نقطة الاستكمال.")
    if mode == "status":
        return say(m.chat.id, official_book_sync_status())
    if mode in ("", "list"):
        reply(m, "أجهّز قائمة الكتب القابلة للتنزيل والكتب التي تحتاج رابطاً مباشراً...")
        threading.Thread(target=sync_official_sixth_books, args=(m.chat.id, False, only_subject), daemon=True).start()
        return
    if mode in ("import", "resume"):
        reply(m, "⏳ سأبدأ/أستكمل المزامنة بالدفعات الصغيرة. لن أعيد الصفحات التي حُفظت سابقاً.")
        threading.Thread(target=sync_official_sixth_books, args=(m.chat.id, True, only_subject), daemon=True).start()
        return
    reply(m, "الاستخدام: <code>/syncbooks</code> للعرض · <code>/syncbooks import physics</code> لاستيراد الفيزياء فقط · <code>/syncbooks import</code> لاستيراد كل الكتب · <code>/syncbooks status</code> للحالة · <code>/syncbooks stop</code> للإيقاف الآمن")

_BOOK_ID_RE = re.compile(r"^[A-Za-z0-9_\-]{6,64}$")
def books_validate(d):
    """يتحقق من JSON الكتاب. يرجع (clean, "") أو (None, سبب الرفض)."""
    if not isinstance(d, dict) or d.get("v") != 1: return None, "صيغة غير مدعومة (الحقل v لازم يكون 1)"
    title = re.sub(r"\s+", " ", str(d.get("title") or "")).strip()
    if not 2 <= len(title) <= 120: return None, "العنوان مفقود أو طوله غير مقبول"
    year = book_edition_year({"year": d.get("year"), "title": title})
    if not year:
        return None, "لا توجد سنة طبعة واضحة بين 2000 و2035؛ أضف سنة الطبعة إلى الحقل year أو عنوان الكتاب"
    subject = subject_key(str(d.get("subject") or ""))
    if subject == "general": return None, "المادة غير معروفة: " + str(d.get("subject") or "")[:40]
    bid = str(d.get("book_id") or "")
    if not _BOOK_ID_RE.match(bid): return None, "book_id غير صالح (6-64 حرف إنكليزي/أرقام/_/-)"
    try: part = int(d.get("part") or 1); parts = int(d.get("parts") or 1)
    except (TypeError, ValueError): return None, "part/parts غير صالحة"
    if not (1 <= part <= parts <= 50): return None, "ترقيم الأجزاء غير صالح"
    pg = d.get("pages")
    if not isinstance(pg, list) or not pg: return None, "لا توجد صفحات"
    if len(pg) > BOOKS_MAX_PAGES: return None, f"عدد الصفحات أكبر من {BOOKS_MAX_PAGES} (قسّم الكتاب لأجزاء)"
    pages, skipped = [], 0
    for x in pg:
        if not isinstance(x, dict): skipped += 1; continue
        try: p = int(x.get("p"))
        except (TypeError, ValueError): skipped += 1; continue
        t = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(x.get("t") or "")).strip()[:20000]
        if not 1 <= p <= 5000 or len(t) < 20: skipped += 1; continue
        pages.append((p, t))
    if not pages: return None, "كل الصفحات فارغة أو غير صالحة"
    return {"title": title, "subject": subject, "book_id": bid, "part": part, "parts": parts, "pages": pages, "skipped": skipped, "replace": bool(d.get("replace")), "year": year}, ""

def books_process(m):
    """يستقبل ملف JSON موقّعاً من قناة الكتب: توقيع ← تحقق ← عدم تكرار ← فهرسة ← تقرير للمالك."""
    with _BOOKS_LOCK:
        doc = m.document; name = (doc.file_name or "?")[:60]
        def rej(why): _books_notify(f"❌ <b>رُفض ملف بقناة الكتب</b>\n<code>{esc(name)}</code>\nالسبب: {esc(why)}")
        try:
            if not BOOKS_SECRET: return rej("BOOKS_SECRET غير مضبوط عندي بـ env.txt")
            if (doc.file_size or 0) > BOOKS_MAX_BYTES: return rej(f"الملف أكبر من {BOOKS_MAX_BYTES // (1024 * 1024)}MB، قسّمه لأجزاء")
            sig = ((m.caption or "").strip().split() or [""])[-1].lower()
            if not re.fullmatch(r"[0-9a-f]{64}", sig): return rej("ما اكو توقيع بتعليق الملف")
            raw = bot.download_file(bot.get_file(doc.file_id).file_path)
            if not hmac.compare_digest(hmac.new(BOOKS_SECRET.encode("utf-8"), raw, hashlib.sha256).hexdigest(), sig): return rej("التوقيع غير صحيح")
            try: data = json.loads(raw.decode("utf-8"))
            except Exception: return rej("JSON غير صالح")
            del raw
            c, why = books_validate(data); del data
            if not c: return rej(why)
            bid, part, title, subject = c["book_id"], c["part"], c["title"], c["subject"]
            if c["replace"] and part == 1:
                with db() as con: con.execute("DELETE FROM book_imports WHERE book_id=?", (bid,))
            with db() as con:
                dup = con.execute("SELECT 1 FROM book_imports WHERE book_id=? AND part=?", (bid, part)).fetchone()
                first = con.execute("SELECT source_id FROM book_imports WHERE book_id=? AND part=1", (bid,)).fetchone()
                same = con.execute("SELECT id FROM sources WHERE title=? AND subject=? AND kind='book'", (title, subject)).fetchone()
            if dup: return rej(f"مكرر: «{title}» الجزء {part} مستورد سابقاً")
            if part == 1:
                if same and not c["replace"]: return rej(f"يوجد كتاب بنفس العنوان والمادة (رقم {same['id']}). أعد الإرسال مع replace=true للاستبدال")
                res = source_add(title, subject, "book", c["pages"], 0, year=c["year"])
            else:
                if not first: return rej(f"الجزء {part} وصل قبل الجزء 1 (أرسل الأجزاء بالترتيب)")
                res = source_add(title, subject, "book", c["pages"], 0, year=c["year"], append_to=first["source_id"])
            with db() as con:
                con.execute("INSERT INTO book_imports(book_id,part,source_id,pages,chunks,at) VALUES(?,?,?,?,?,?)", (bid, part, res["id"], res["pages"], res["chunks"], now_iso()))
            db_event(0, "book_imported", f"{res['id']}:{title}:{part}/{c['parts']}")
            gc.collect()
            _books_notify(f"✅ <b>{esc(title)}</b>\n📚 {esc(subj_name(subject))} · الجزء {part}/{c['parts']} · {res['pages']} صفحة · {res['chunks']} مقطع · رقم <code>{res['id']}</code>"
                          + (f"\n⚠️ {c['skipped']} صفحة تُركت (فارغة/غير صالحة)" if c["skipped"] else "")
                          + (f"\n⏳ بانتظار باقي الأجزاء ({c['parts'] - part})" if part < c["parts"] else ""))
        except Exception as e:
            log.exception("books_process"); rej("خطأ داخلي: " + str(e)[:120])

@bot.channel_post_handler(content_types=["document"])
@safe
def on_channel_doc(m):
    chat = m.chat; role = channel_role(chat)
    if role == "books":
        if (m.document.file_name or "").lower().endswith(".json"): threading.Thread(target=books_process, args=(m,), daemon=True).start()
        return
    if role != "materials": return        # اشتراك إجباري أو قناة غير معرّفة: لا يُقرأ منها شي
    info = register_channel_doc(chat, m.message_id, m.document, m.caption)
    if info:
        for oid in OWNER_IDS:
            try: say(oid, info, disable_web_page_preview=True)
            except Exception: pass

@bot.message_handler(commands=["setbooks"])
@owner_only
@safe
def cmd_setbooks(m):
    ref = _arg(m); cur = books_channel_id()
    if not ref:
        return reply(m, "📚 <b>قناة الكتب</b>\n" + (f"الحالية: <code>{cur}</code>" if cur else "غير محددة") + ("" if BOOKS_SECRET else "\n⚠️ <b>BOOKS_SECRET</b> غير مضبوط بـ env.txt، ما أقبل أي كتاب بدونه.")
                    + "\n\n<code>/setbooks @القناة</code> أو معرّفها (لازم البوت مشرف فيها)\n<code>/setbooks off</code> إيقاف\n\nهذي القناة تستقبل ملفات JSON موقّعة من بوت الكتب فقط، وما تختلط بقناة الملازم ولا بقنوات الاشتراك.")
    if ref.lower() in ("off", "ايقاف", "clear"):
        cfg_set("books_channel", "", m.from_user.id); return reply(m, "✅ أوقفت قناة الكتب.")
    try: chat = bot.get_chat(int(ref) if re.fullmatch(r"-?\d+", ref) else ref)
    except Exception as e: return reply(m, f"❌ ما كدرت أوصل للقناة: {esc(str(e)[:120])}")
    r = role_of_id(chat.id)
    if r in ("fsub", "materials"): return reply(m, f"⚠️ هذي القناة معرّفة عندي كـ<b>{ROLE_NAMES[r]}</b>، ما أخلطها بقناة الكتب. استعمل قناة ثانية.")
    try: adm = bot.get_chat_member(chat.id, bot.get_me().id).status in ("administrator", "creator")
    except Exception: adm = False
    if not adm: return reply(m, "⚠️ أضف البوت <b>مشرفاً</b> بالقناة أولاً، وبعدها أعد الأمر.")
    cfg_set("books_channel", str(chat.id), m.from_user.id)
    reply(m, f"✅ قناة الكتب: <b>{esc(chat.title or '')}</b>\nما أقبل منها إلا ملفات JSON موقّعة بـ BOOKS_SECRET، وأرسل لك تقرير عن كل ملف (مقبول/مرفوض)."
            + ("" if BOOKS_SECRET else "\n⚠️ لا تنسى تضبط <b>BOOKS_SECRET</b> بـ env.txt وتعيد تشغيل البوت."))

def channels_text():
    with db() as con: rows = con.execute("SELECT * FROM channels WHERE approved=1 ORDER BY added_at DESC").fetchall()
    out = ["📢 <b>القنوات</b> (ثلاثة أنواع منفصلة)\n", "📄 <b>قناة الملازم</b> — يلتقط منها الملفات الجديدة كروابط"]
    out += [f"• {esc(r['title'] or r['chat_id'])} <code>{r['chat_id']}</code>" for r in rows] + [f"• (من الإعدادات) <code>{esc(c)}</code>" for c in CHANNEL_ENV]
    if not rows and not CHANNEL_ENV: out.append("• لا توجد — /setchannel @القناة")
    out.append("\n🔒 <b>الاشتراك الإجباري</b> — يتحقق من العضوية فقط، ولا يقرأ منها شي")
    L = fsub_list()
    out += [f"• {esc(c.get('name') or c['id'])}" + fsub_goal_text(c) for c in L] or ["• مطفي — /fsub @القناة [هدف]"]
    out.append("\n📚 <b>قناة الكتب</b> — تستقبل ملفات JSON موقّعة من بوت الكتب")
    b = books_channel_id()
    out.append((f"• <code>{b}</code>" + ("" if BOOKS_SECRET else " ⚠️ BOOKS_SECRET غير مضبوط")) if b else "• غير محددة — /setbooks @القناة")
    return "\n".join(out)



# ═══════════════════════════════════════════════════════════════════
#                              الأزرار
# ═══════════════════════════════════════════════════════════════════

TIP_PROMPTS = {
    "schedule": "أنشئ جدول مراجعة يومي لطالب سادس إعدادي عراقي على 30 يوم قبل الامتحانات.",
    "memory": "أعطني 8 تقنيات علمية فعّالة للحفظ والفهم. اشرح كل واحدة بمثال.",
    "past_exams": "اشرح طريقة الاستفادة القصوى من الأسئلة الوزارية. خطة أسبوعية.",
    "stress": "أعطني 8 نصائح لقلق الامتحان + تقنية تنفّس خطوة بخطوة.",
    "time": "استراتيجيات إدارة الوقت: بومودورو، التوازن، تجنّب التسويف.",
    "health": "نصائح غذائية: أطعمة للذاكرة، ساعات النوم، رياضة خفيفة.",
}

MODE_PROMPTS = {
    "ask": ("general", "📚 <b>اسأل الأستاذ</b>\n\nاكتب أي سؤال أو موضوع وسأشرحه من كتبك.\n\n<b>أمثلة:</b>\n• اشرح جهاز كولجي\n• شنو قانون أوم؟\n• وضّح التمثيل الضوئي\n\nأو أرسل صورة / رسالة صوتية."),
    "handout": ("handout", "📄 <b>ملزمة من القناة</b>\n\nاكتب المادة أو اسم الملزمة/المدرّس وأرسل لك الروابط المناسبة.\nوإذا تريد رأيي الصريح بيها اكتب «رأيك»:\n\n<b>أمثلة:</b>\n• ملزمة فيزياء\n• رأيك بملزمة الأستاذ فلان كيمياء"),
    "teacher": ("teacher", "🎬 <b>مدرّسو اليوتيوب</b>\n\nاكتب المادة أو اسم المدرّس وأعطيك رأيي الصريح مما يُقال عنه بالسوشيال ميديا.\n\n<b>أمثلة:</b>\n• أفضل مدرّس رياضيات يوتيوب\n• رأيك بالمدرّس فلان فيزياء"),
}

@bot.callback_query_handler(func=lambda c: True)
@safe
def on_callback(c):
    try: bot.answer_callback_query(c.id)
    except Exception: pass
    if c.message is None: return
    d = c.data or ""; uid = c.from_user.id
    if db_is_banned(uid): return
    chat_id = c.message.chat.id; msg_id = c.message.message_id
    if maint_block(uid, lambda t: say(chat_id, t)): return
    if d == "fs:ok":
        _FS_OK.pop(uid, None); miss = fsub_missing(uid)
        if miss: _FS_SENT.pop(uid, None); return fsub_block(uid, chat_id)
        return say(chat_id, "✅ تم التحقق. اضغط /start للبدء.")
    if fsub_block(uid, chat_id): return
    if d.startswith("x:"): return x_callback(c, d, chat_id, uid)
    if d.startswith("ky:") and is_owner(uid): return keys_callback(c, d, chat_id)
    if d.startswith("fbk:") and is_owner(uid): return fbk_callback(c, d, chat_id)
    if d.startswith("ai:") and is_owner(uid): return ai_callback(c, d, chat_id)
    ed = lambda text, kb=None: edit_msg(chat_id, msg_id, text, kb)
    if d.startswith("cbtn:"): return menu_text_click(c, d)
    if d.startswith("qb:") and is_admin(uid): return qb_callback(c, d, ed, chat_id, uid)
    if d.startswith("btn:") and is_owner(uid): return btn_callback(c, d, ed, chat_id, uid)
    if d.startswith("menu:"): menu_click(d)

    if d == "menu:home":
        USER_MODE[uid] = "general"; ed(home_text(display_name(c.from_user)), kb_main())
    elif d.startswith("menu:") and d[5:] in MODE_PROMPTS:
        mode, txt = MODE_PROMPTS[d[5:]]; USER_MODE[uid] = mode; ed(txt, kb_home())
    elif d == "menu:contrib": contrib_begin(uid, c.from_user, chat_id)
    elif d in ("cfinish", "ccancel") or d.startswith(("ck:", "cb:", "ct:", "cskip:")): contrib_cb(c, d)
    elif d.startswith(("apv:", "rej:")) and is_admin(uid): contrib_decide(c, d)
    elif d.startswith("view:") and is_admin(uid): send_material_files(uid, int(d[5:]) if d[5:].isdigit() else 0, True)
    elif d.startswith("delmat:") and is_admin(uid):
        mid = int(d.split(":")[1]) if d.split(":")[1].isdigit() else 0
        with db() as con:
            r = con.execute("SELECT channel_id,msg_ids FROM materials WHERE id=?", (mid,)).fetchone()
            con.execute("UPDATE materials SET active=0 WHERE id=?", (mid,))
        try:
            for x in json.loads((r["msg_ids"] if r else "") or "[]"):
                try: bot.delete_message(r["channel_id"], x)
                except Exception: pass
        except Exception: pass
        ed("🗑 تم حذف الإضافة من المكتبة والقناة.")
    elif d == "menu:quiz":
        USER_MODE[uid] = "quiz"; ed("🧠 <b>أسئلة</b>\n\nاختر النوع:", kb_quiz_types(USER_SUBJECT.get(uid, "")))
    elif d == "menu:subjects": ed("🎯 <b>اختر المادة:</b>", kb_subjects())
    elif d == "menu:files": ed("📸 <b>ملف أو صورة</b>\n\nأرسل صورة سؤال وأحلّه لك مباشرة، أو PDF / DOCX / TXT.\n🔹 بدون تعليق: شرح كامل\n🔹 <code>اختبرني</code>: اختبار من المحتوى\n🔹 <code>لخّص</code>: ملخص قصير", kb_home())
    elif d == "menu:voice": ed("🎤 <b>سؤال صوتي</b>\n\nأرسل رسالة صوتية وسأحوّلها إلى نص وأجيبك.", kb_home())
    elif d == "menu:tips": ed("💡 <b>نصائح الدراسة</b>\n\nاختر:", kb_tips())
    elif d == "menu:stats": ed(stats_text(uid), kb_home())
    elif d == "menu:help": ed(help_text(), kb_home())
    elif d.startswith("subj:"):
        s = d.split(":")[1]; USER_SUBJECT[uid] = s; USER_MODE[uid] = "subject"
        ed(f"{SUBJECTS.get(s, {}).get('emoji', '')} <b>{esc(subj_name(s))}</b>\n\nأنا مدرّسك في {esc(subj_name(s))}. اكتب سؤالك أو اختر:", kb_subject(s))
    elif d.startswith("subj_ask:"):
        s = d.split(":")[1]; USER_SUBJECT[uid] = s; USER_MODE[uid] = "subject"
        ed(f"{SUBJECTS.get(s, {}).get('emoji', '')} <b>{esc(subj_name(s))}</b>\n\nاكتب الموضوع اللي تريد شرحه:", kb_home())
    elif d.startswith("subj_quiz:"):
        s = d.split(":")[1]; USER_SUBJECT[uid] = s; USER_MODE[uid] = "quiz"
        ed(f"🧠 <b>أسئلة {esc(subj_name(s))}</b>\n\nاختر النوع:", kb_quiz_types(s))
    elif d.startswith("qtype:"):
        p = d.split(":"); s = p[1] if len(p) > 1 else ""; t = p[2] if len(p) > 2 else "mixed"
        USER_MODE[uid] = "quiz"; USER_SUBJECT[uid] = s; USER_QTYPE[uid] = t
        names = {"mcq": "اختيار متعدد", "tf": "صح وخطأ", "mixed": "مختلط"}
        ed(f"✅ <b>النوع:</b> {names.get(t, 'مختلط')}\n📚 <b>المادة:</b> {esc(subj_name(s)) if s else 'أي مادة'}\n\nاكتب الموضوع وعدد الأسئلة.\n<b>مثال:</b> جهاز كولجي، 5 أسئلة\n(سأرسلها كاختبار تفاعلي تضغط فيه على الجواب)", kb_home())
    elif d.startswith("tip:"):
        ed("⏳ جاري التحضير...")
        ok, _ = check_daily(uid)
        if not ok: return ed(f"⚠️ وصلت حدّك اليومي ({daily_limit_for(uid)}).", kb_home())
        st, key = claim(uid)
        if st:
            refund_daily(uid); return ed("⏳ لسا أجاوب على طلبك السابق، حاول بعد لحظة.", kb_home())
        def job():
            try: send_answer(chat_id, llm(SYSTEM_TIPS, [], TIP_PROMPTS.get(d.split(":")[1], "نصيحة دراسية."), max_tokens=1800), kb=kb_home())
            except Exception as e:
                STATS["errors"] += 1; refund_daily(uid); ed(err_text(e, uid), kb_home())
        submit(key, job)

    # ── المالك ──
    elif d.startswith("ab:") and is_admin(uid):
        s = d.split(":")[1]; kind = "book"
        OWNER_STATE[uid] = {"subject": s, "kind": kind}
        ed(f"📖 <b>وضع إضافة كتب — {esc(subj_name(s))}</b>\n\nأرسل الملفات الآن (PDF / DOCX / TXT) <b>واحداً واحداً</b>. "
           "العنوان = اسم الملف (أو تعليق الرسالة)." +
           "\nعند الانتهاء أرسل /done\n\nℹ️ الملفات الأكبر من 20MB تنزل عبر Telethon إذا كان مفعّلاً. الملفات الممسوحة ضوئياً تُقرأ بالرؤية الذكية (حتى " + str(OCR_MAX_PAGES) + " صفحة).")
    elif d.startswith("chan:") and is_admin(uid):
        _, act, cid = d.split(":"); cid = int(cid)
        try: chat = bot.get_chat(cid)
        except Exception: chat = types.Chat(cid, "channel")
        if act == "ok": channel_register(chat, True); ed(f"✅ اعتمدت القناة <b>{esc(getattr(chat, 'title', cid))}</b>. حوّل لي آخر ملف منها لأسجّله.")
        else:
            with db() as con: con.execute("DELETE FROM channels WHERE chat_id=?", (cid,))
            ed("❌ رُفضت القناة.")
    elif d.startswith("admin:") and is_admin(uid):
        sub = d.split(":")[1]
        if sub == "stats": ed(admin_summary(), kb_admin())
        elif sub == "users":
            with db() as con:
                total = con.execute("SELECT COUNT(*) n FROM users").fetchone()["n"]
                banned = con.execute("SELECT COUNT(*) n FROM users WHERE banned=1").fetchone()["n"]
                day = con.execute("SELECT COUNT(*) n FROM users WHERE last_seen>=?", ((datetime.utcnow() - timedelta(days=1)).isoformat(),)).fetchone()["n"]
            ed(f"👥 <b>المستخدمون</b>\nالإجمالي: {total}\nنشطون خلال 24 ساعة: {day}\nالمحظورون: {banned}", kb_admin())
        elif sub == "books":
            for part in split_long(books_text()): say(chat_id, part)
        elif sub == "addbook": start_addsource(chat_id, uid, "book")
        elif sub == "channels": ed(channels_text(), kb_admin())
        elif sub == "materials":
            with db() as con: rows = [dict(r) for r in con.execute("SELECT id,title,subject,telegram_url,description,norm,mkind,teacher,part,batch,mtype FROM materials WHERE active=1 ORDER BY id DESC LIMIT 10")]
            ed((materials_text(rows, "📚 <b>آخر الملازم</b>") if rows else "المكتبة فارغة.")[:3900], kb_admin())
        elif sub == "help": ed(owner_help_text(), kb_admin())
        elif sub == "webapp": ed(f"🌐 <b>رابط التطبيق</b>\n<code>{esc(WEB['url'] or 'غير مهيّأ')}</code>\n\nلتغييره: <code>/setwebapp https://…</code>", kb_admin())
        elif sub == "test":
            ed("🧪 جاري الاختبار...")
            def mask(k): return (k[:4] + "…" + k[-4:]) if k else "غير موجود"
            diag = f"\n\n🔑 Groq: <code>{esc(', '.join(mask(k) for k in GROQ_KEYS) or 'غير موجود')}</code>\n🔑 Gemini: <code>{esc(', '.join(mask(k) for k in GEMINI_KEYS) or 'غير موجود')}</code>"
            def job():
                try: ed(f"✅ الذكاء الاصطناعي يعمل:\n{esc(llm('أجب بكلمة واحدة.', [], 'قل: تم', max_tokens=20))}" + diag, kb_admin())
                except Exception as e: ed(f"❌ {esc(str(e)[:700])}" + diag, kb_admin())
            run_owner_job(chat_id, uid, job)


# ═══════════════════════════════════════════════════════════════════
#          مساهمات الطلاب: إضافة ملزمة / ملخص (تُنشر بالقناة)
# ═══════════════════════════════════════════════════════════════════

CONTRIB = {}
CONTRIB_TTL = 40 * 60
CONTRIB_POINTS = {"mulzama": 25, "summary": 20}
CONTRIB_PUBLISH_BONUS = 10
CONTRIB_DAILY_MAX = 5
CONTRIB_MAX_FILES = 10
CONTRIB_EXTS = {".pdf", ".doc", ".docx", ".ppt", ".pptx", ".txt", ".zip", ".rar", ".jpg", ".jpeg", ".png", ".webp"}
MTYPES = {"wazari": "وزاريات", "manhaj": "منهج", "other": "أخرى"}
_PUB = {"id": None, "t": 0.0}

def _contrib_state(uid):
    st = CONTRIB.get(uid)
    if st and time.time() - st["t"] > CONTRIB_TTL:
        CONTRIB.pop(uid, None); return None
    return st

def kb_contrib(skip=None, rows=None):
    B = types.InlineKeyboardButton; k = types.InlineKeyboardMarkup()
    for r in rows or []: k.row(*[B(t, callback_data=d) for t, d in r])
    if skip: k.row(B("تخطي", callback_data=f"cskip:{skip}"))
    k.row(B("إلغاء", callback_data="ccancel"))
    return k

def contrib_ask(chat_id, uid):
    st = CONTRIB[uid]; step = st["step"]; B = types.InlineKeyboardButton
    if step == "kind":
        say(chat_id, "📤 <b>إضافة للمكتبة</b>\nشنو تريد تضيف؟", reply_markup=kb_contrib(rows=[[("📘 ملزمة", "ck:mulzama"), ("📝 ملخص", "ck:summary")]]))
    elif step == "subject":
        k = kb_subjects("cb", back=False); k.row(B("إلغاء", callback_data="ccancel")); say(chat_id, "اختر المادة:", reply_markup=k)
    elif step == "teacher": say(chat_id, "شسم المدرس صاحب الملزمة؟ (اكتب الاسم)", reply_markup=kb_contrib())
    elif step == "part": say(chat_id, "يا جزء؟ مثال: الأول، الثاني، كامل", reply_markup=kb_contrib(skip="part"))
    elif step == "batch": say(chat_id, "يا دفعة؟ مثال: 2025", reply_markup=kb_contrib(skip="batch"))
    elif step == "mtype": say(chat_id, "شنو نوع الملزمة؟", reply_markup=kb_contrib(rows=[[("منهج", "ct:manhaj"), ("أخرى", "ct:other")]]))
    elif step == "desc":
        if st["kind"] == "mulzama": say(chat_id, "اكتب وصفاً قصيراً للملزمة (شنو تحتوي؟ لأي فصول؟) وينزل مع المنشور، أو اضغط تخطي.", reply_markup=kb_contrib(skip="desc"))
        else: say(chat_id, "اكتب وصف الملخص بسطر أو سطرين (شنو يحتوي؟ لأي فصل؟)", reply_markup=kb_contrib())
    elif step == "files":
        what = "ملف الملزمة (PDF أو Word أو PowerPoint)" if st["kind"] == "mulzama" else "ملف الملخص أو صوره (تكدر ترسل أكثر من صورة)"
        say(chat_id, f"أرسل الآن {what}. بعد ما تخلص اضغط «انتهيت ونشر».", reply_markup=kb_contrib())

def contrib_begin(uid, user, chat_id):
    if db_is_banned(uid): return say(chat_id, "🚫 تم تقييد وصولك إلى البوت.")
    CONTRIB[uid] = {"step": "kind", "files": [], "t": time.time()}
    contrib_ask(chat_id, uid)

def contrib_cb(c, d):
    uid = c.from_user.id; chat_id = c.message.chat.id
    if d == "ccancel":
        CONTRIB.pop(uid, None); return say(chat_id, "تم الإلغاء.", reply_markup=kb_home())
    st = _contrib_state(uid)
    if not st: return say(chat_id, "انتهت جلسة الإضافة. ابدأ من جديد من القائمة.", reply_markup=kb_home())
    st["t"] = time.time()
    if d.startswith("ck:"): st["kind"] = d[3:] if d[3:] in ("mulzama", "summary") else "mulzama"; st["step"] = "subject"
    elif d.startswith("cb:"): st["subject"] = d[3:] if d[3:] in SUBJECTS else "general"; st["step"] = "teacher" if st.get("kind") == "mulzama" else "desc"
    elif d.startswith("ct:"): st["mtype"] = MTYPES.get(d[3:], "أخرى"); st["step"] = "desc"
    elif d.startswith("cskip:"):
        f = d[6:]
        if f == "part": st["part"] = ""; st["step"] = "batch"
        elif f == "batch": st["batch"] = ""; st["step"] = "mtype"
        elif f == "desc": st["desc"] = ""; st["step"] = "files"
    elif d == "cfinish": return contrib_finish(chat_id, c.from_user)
    contrib_ask(chat_id, uid)

@bot.message_handler(commands=["contrib", "add"])
@safe
def cmd_contrib(m):
    if m.chat.type != "private": return reply(m, "افتح محادثتي الخاصة لإضافة ملزمة أو ملخص.")
    contrib_begin(m.from_user.id, m.from_user, m.chat.id)

@bot.message_handler(commands=["cancel"])
@safe
def cmd_cancel(m):
    CONTRIB.pop(m.from_user.id, None); OWNER_STATE.pop(m.from_user.id, None); BTN_STATE.pop(m.from_user.id, None); QCHAN_WAIT.discard(m.from_user.id); KEY_WAIT.pop(m.from_user.id, None); FB_WAIT.pop(m.from_user.id, None); FIX_WAIT.pop(m.from_user.id, None); reply(m, "تم الإلغاء.")

# ═══════════ إدارة أزرار القائمة من داخل البوت (للمالك) ═══════════
BTN_STATE = {}
BT_FUNCS = [("menu:ask", "اسأل الأستاذ"), ("menu:subjects", "اختر مادة"), ("menu:handout", "ملزمة من القناة"),
            ("menu:files", "ملف / صورة"), ("menu:voice", "سؤال صوتي"), ("menu:contrib", "أضف ملزمة"), ("menu:tips", "نصائح"),
            ("menu:stats", "إحصائياتي"), ("menu:help", "مساعدة")]
_ST_NEXT = {"": "primary", "primary": "success", "success": "danger", "danger": ""}
_ST_NAME = {"": "⚪ بدون لون", "primary": "🔵 أزرق", "success": "🟢 أخضر", "danger": "🔴 أحمر"}
_KIND_NAME = {"cb": "وظيفة داخلية", "url": "رابط", "text": "نص يرد به البوت", "webapp": "فتح التطبيق"}

def _btn_get(bid):
    for r in menu_load(True):
        if r["id"] == bid: return r
    return None

def btn_home_view():
    B = types.InlineKeyboardButton; rows = menu_load(True)
    kb = types.InlineKeyboardMarkup()
    for r in rows: kb.row(B(("" if r["active"] else "🚫 ") + r["label"][:40], callback_data=f"btn:e:{r['id']}"))
    kb.row(B("➕ زر جديد", callback_data="btn:new"), B("♻️ الافتراضي", callback_data="btn:reset"))
    kb.row(B("✏️ تعديل المقدمة (الرسالة فوق الأزرار)", callback_data="btn:wl"))
    kb.row(B("⬅️ لوحة المالك", callback_data="admin:stats"))
    return "🎛 <b>أزرار القائمة الرئيسية</b>\nاضغط أي زر لتعدّل اسمه ومحتواه ولونه، أو لتحذفه وترتّبه. الأزرار بنفس ترتيب ظهورها للطلاب.", kb

def btn_edit_view(bid):
    r = _btn_get(bid)
    if not r: return btn_home_view()
    B = types.InlineKeyboardButton
    val = {"cb": dict(BT_FUNCS).get(r["value"], r["value"]), "url": r["value"], "text": (r["value"] or "")[:200], "webapp": "التطبيق المصغّر"}.get(r["kind"], "")
    t = (f"🎛 <b>{esc(r['label'])}</b>\n━━━━━━━━━━━━━━━━\nالنوع: {_KIND_NAME.get(r['kind'], r['kind'])}\nالمحتوى: {esc(val)}\nاللون: {_ST_NAME.get(r['style'], '⚪')}\n"
         f"العرض: {'صف كامل' if r['full'] else 'نصف صف'}\nالحالة: {'ظاهر ✅' if r['active'] else 'مخفي 🚫'}\nضغطات: {r.get('clicks', 0)}")
    kb = types.InlineKeyboardMarkup([
        [B("✏️ الاسم", callback_data=f"btn:nm:{bid}"), B("📝 المحتوى", callback_data=f"btn:vl:{bid}")],
        [B("🎨 اللون", callback_data=f"btn:st:{bid}"), B("📐 العرض", callback_data=f"btn:fl:{bid}")],
        [B("👁 إخفاء/إظهار", callback_data=f"btn:ac:{bid}")],
        [B("⬆️", callback_data=f"btn:mv:{bid}:-1"), B("⬇️", callback_data=f"btn:mv:{bid}:1"), B("🗑 حذف", callback_data=f"btn:dl:{bid}")],
        [B("⬅️ الأزرار", callback_data="btn:home")]])
    return t, kb

def _btn_funcs_kb(prefix):
    B = types.InlineKeyboardButton; kb = types.InlineKeyboardMarkup()
    for i in range(0, len(BT_FUNCS), 2): kb.row(*[B(n, callback_data=f"{prefix}:{k[5:]}") for k, n in BT_FUNCS[i:i + 2]])
    return kb

def _btn_set(bid, **kw):
    with db() as con:
        for k, v in kw.items(): con.execute(f"UPDATE menu_btns SET {k}=? WHERE id=?", (v, bid))
    menu_load(True)

def btn_callback(c, d, ed, chat_id, uid):
    p = d.split(":"); a = p[1] if len(p) > 1 else "home"; bid = int(p[2]) if len(p) > 2 and p[2].lstrip("-").isdigit() else 0
    if a not in ("k", "nf"): BTN_STATE.pop(uid, None)
    if a == "home": return ed(*btn_home_view())
    if a == "e": return ed(*btn_edit_view(bid))
    if a == "st":
        r = _btn_get(bid)
        if r: _btn_set(bid, style=_ST_NEXT.get(r["style"], ""))
        t, kb = btn_edit_view(bid)
        if not _styles_supported(): t += "\n\nℹ️ نسخة مكتبة تيليجرام عندك ما تدعم لون الزر الأصلي، فيظهر كدائرة ملوّنة قبل الاسم."
        return ed(t, kb)
    if a == "fl":
        r = _btn_get(bid)
        if r: _btn_set(bid, full=0 if r["full"] else 1)
        return ed(*btn_edit_view(bid))
    if a == "ac":
        r = _btn_get(bid)
        if r: _btn_set(bid, active=0 if r["active"] else 1)
        return ed(*btn_edit_view(bid))
    if a == "mv":
        rows = menu_load(True); ids = [r["id"] for r in rows]; dd = -1 if int(p[3]) < 0 else 1
        if bid in ids:
            i = ids.index(bid); j = i + dd
            if 0 <= j < len(ids):
                ids[i], ids[j] = ids[j], ids[i]
                with db() as con:
                    for pos, x in enumerate(ids): con.execute("UPDATE menu_btns SET pos=? WHERE id=?", (pos, x))
                menu_load(True)
        return ed(*btn_edit_view(bid))
    if a == "dl":
        B = types.InlineKeyboardButton
        return ed("🗑 تحذف هذا الزر نهائياً؟", types.InlineKeyboardMarkup([[B("نعم، احذف", callback_data=f"btn:dly:{bid}"), B("لا", callback_data=f"btn:e:{bid}")]]))
    if a == "dly":
        with db() as con: con.execute("DELETE FROM menu_btns WHERE id=?", (bid,))
        menu_load(True); return ed(*btn_home_view())
    if a == "reset":
        B = types.InlineKeyboardButton
        if len(p) > 2 and p[2] == "y":
            with db() as con: con.execute("DELETE FROM menu_btns")
            menu_load(True); return ed(*btn_home_view())
        return ed("♻️ ترجّع كل الأزرار للافتراضي؟ (تنحذف تعديلاتك)", types.InlineKeyboardMarkup([[B("نعم", callback_data="btn:reset:y"), B("لا", callback_data="btn:home")]]))
    if a == "wl":
        BTN_STATE[uid] = {"step": "welcome"}; B = types.InlineKeyboardButton
        return ed("✏️ <b>المقدمة الحالية:</b>\n━━━━━━━━\n" + home_text("{name}") + "\n━━━━━━━━\nأرسل النص الجديد (تكدر تستخدم خط غليظ وإيموجي)، واكتب <code>{name}</code> مكان اسم الطالب. للإلغاء /cancel",
                  types.InlineKeyboardMarkup([[B("♻️ المقدمة الافتراضية", callback_data="btn:wr")], [B("⬅️ رجوع", callback_data="btn:home")]]))
    if a == "wr":
        qcfg_set("welcome", ""); return ed("✅ رجعت المقدمة الافتراضية.", types.InlineKeyboardMarkup([[types.InlineKeyboardButton("⬅️ الأزرار", callback_data="btn:home")]]))
    if a == "nm":
        BTN_STATE[uid] = {"step": "name", "id": bid}
        return ed("✏️ أرسل الاسم الجديد للزر (تكدر تضيف إيموجي). للإلغاء /cancel", types.InlineKeyboardMarkup([[types.InlineKeyboardButton("⬅️ رجوع", callback_data=f"btn:e:{bid}")]]))
    if a == "vl":
        r = _btn_get(bid)
        if not r: return ed(*btn_home_view())
        if r["kind"] == "cb": return ed("اختر وظيفة الزر:", _btn_funcs_kb(f"btn:fn:{bid}"))
        if r["kind"] == "webapp": return ed("هذا الزر يفتح التطبيق المصغّر، ما له محتوى يتغيّر.", types.InlineKeyboardMarkup([[types.InlineKeyboardButton("⬅️ رجوع", callback_data=f"btn:e:{bid}")]]))
        BTN_STATE[uid] = {"step": "value", "id": bid}
        return ed("📝 أرسل " + ("الرابط (يبدأ بـ https://)" if r["kind"] == "url" else "النص اللي يرد به البوت عند الضغط") + ". للإلغاء /cancel", types.InlineKeyboardMarkup([[types.InlineKeyboardButton("⬅️ رجوع", callback_data=f"btn:e:{bid}")]]))
    if a == "fn":
        _btn_set(bid, value="menu:" + p[3]); return ed(*btn_edit_view(bid))
    if a == "new":
        BTN_STATE[uid] = {"step": "newname"}
        return ed("➕ أرسل اسم الزر الجديد (تكدر تضيف إيموجي). للإلغاء /cancel", types.InlineKeyboardMarkup([[types.InlineKeyboardButton("⬅️ رجوع", callback_data="btn:home")]]))
    if a == "k":     # اختيار نوع زر جديد
        st = BTN_STATE.get(uid) or {}; st.setdefault("step", "kind"); kind = p[2]
        label = st.get("label")
        if not label: return ed(*btn_home_view())
        if kind == "webapp": return _btn_create(chat_id, uid, label, "webapp", "", ed)
        if kind == "cb": BTN_STATE[uid] = {"step": "newfn", "label": label}; return ed("اختر وظيفة الزر:", _btn_funcs_kb("btn:nf"))
        BTN_STATE[uid] = {"step": "newval", "label": label, "kind": kind}
        return ed("📝 أرسل " + ("الرابط (https://…)" if kind == "url" else "النص اللي يرد به البوت") + ":")
    if a == "nf":
        st = BTN_STATE.get(uid) or {}
        if not st.get("label"): return ed(*btn_home_view())
        return _btn_create(chat_id, uid, st["label"], "cb", "menu:" + p[2], ed)

def _btn_create(chat_id, uid, label, kind, value, ed=None):
    BTN_STATE.pop(uid, None)
    with db() as con:
        if con.execute("SELECT COUNT(*) n FROM menu_btns").fetchone()["n"] >= 40: return say(chat_id, "وصلت الحد الأقصى (40 زر).")
        pos = con.execute("SELECT COALESCE(MAX(pos),0)+1 p FROM menu_btns").fetchone()["p"]
        cur = con.execute("INSERT INTO menu_btns(label,kind,value,pos,active,full) VALUES(?,?,?,?,1,0)", (label[:40], kind, value, pos))
        bid = cur.lastrowid
    menu_load(True)
    t, kb = btn_edit_view(bid)
    if ed: return ed("✅ انضاف الزر.\n\n" + t, kb)
    say(chat_id, "✅ انضاف الزر.\n\n" + t, reply_markup=kb)

@bot.message_handler(content_types=["text"], func=lambda m: m.chat.type == "private" and m.from_user.id in BTN_STATE and not (m.text or "").startswith("/"))
@safe
def on_btn_text(m):
    uid = m.from_user.id; st = BTN_STATE.get(uid) or {}; t = (m.text or "").strip(); step = st.get("step")
    if not is_owner(uid): BTN_STATE.pop(uid, None); return
    if step == "welcome":
        h = t if (re.search(r"</?(b|i|u|s|code|pre|a)\b", t) and not getattr(m, "entities", None)) else (getattr(m, "html_text", None) or t)
        h = h[:3500]
        if not t: return reply(m, "اكتب النص.")
        qcfg_set("welcome", h); BTN_STATE.pop(uid, None)
        say(m.chat.id, "✅ تغيّرت المقدمة. هذي المعاينة:"); return say(m.chat.id, home_text(display_name(m.from_user)), reply_markup=kb_main())
    if step == "name":
        if not t: return reply(m, "اكتب اسماً.")
        _btn_set(st["id"], label=t[:40]); BTN_STATE.pop(uid, None)
        tt, kb = btn_edit_view(st["id"]); return say(m.chat.id, "✅ تغيّر الاسم.\n\n" + tt, reply_markup=kb)
    if step == "value":
        r = _btn_get(st["id"])
        if not r: BTN_STATE.pop(uid, None); return
        if r["kind"] == "url" and not re.match(r"^(https?://|tg://)", t): return reply(m, "الرابط لازم يبدأ بـ https://")
        _btn_set(st["id"], value=t[:1500 if r["kind"] == "text" else 300]); BTN_STATE.pop(uid, None)
        tt, kb = btn_edit_view(st["id"]); return say(m.chat.id, "✅ تغيّر المحتوى.\n\n" + tt, reply_markup=kb)
    if step == "newname":
        if not t: return reply(m, "اكتب اسماً.")
        BTN_STATE[uid] = {"step": "kind", "label": t[:40]}; B = types.InlineKeyboardButton
        return say(m.chat.id, f"الزر: <b>{esc(t[:40])}</b>\nاختر نوعه:", reply_markup=types.InlineKeyboardMarkup([
            [B("🔗 رابط", callback_data="btn:k:url"), B("💬 نص يرد به البوت", callback_data="btn:k:text")],
            [B("⚙️ وظيفة داخلية", callback_data="btn:k:cb"), B("🎨 فتح التطبيق", callback_data="btn:k:webapp")]]))
    if step == "newval":
        if st.get("kind") == "url" and not re.match(r"^(https?://|tg://)", t): return reply(m, "الرابط لازم يبدأ بـ https://")
        return _btn_create(m.chat.id, uid, st["label"], st["kind"], t[:1500 if st["kind"] == "text" else 300])

@bot.message_handler(commands=["delq"])
@safe
def cmd_delq(m):
    if not is_admin(m.from_user.id): return
    codes = re.findall(r"\d+", (m.text or "").partition(" ")[2])
    if not codes: return reply(m, "اكتب كود السؤال: <code>/delq 123</code> (تكدر تكتب عدة أكواد).")
    n = qb_delete(codes); reply(m, f"🗑 حذفت {n} سؤال من البنك والقناة." if n else "ما لقيت سؤال بهذا الكود.")

@bot.message_handler(commands=["qget"])
@safe
def cmd_qget(m):
    if not is_admin(m.from_user.id): return
    ids = re.findall(r"\d+", (m.text or "").partition(" ")[2])
    if not ids: return reply(m, "اكتب الكود: <code>/qget 123</code>")
    with db() as con: r = con.execute("SELECT * FROM qbank WHERE id=?", (int(ids[0]),)).fetchone()
    if not r: return reply(m, "ما لقيته.")
    reply(m, qb_row_text(dict(r)) + ("\n\n🚫 محذوف" if r["status"] == "off" else ""))

def _book_audit_choice(answer_text, options):
    """يرجع فهرس الخيار الذي ذكره الأستاذ بوضوح، أو None إذا كان الرد ملتبساً."""
    answer = _qb_fix_ar(answer_text)
    matches = []
    for i, option in enumerate(options):
        norm = _qb_fix_ar(option)
        if len(norm) >= 4 and norm in answer:
            matches.append((len(norm), i))
    if matches:
        longest = max(n for n, _ in matches)
        winners = {i for n, i in matches if n == longest}
        if len(winners) == 1:
            return next(iter(winners))
    match = re.search(
        r"(?:الاختيار|الخيار|الاجابة|الجواب)\s*(?:الصحيح|الصحيحه)?\s*[:：]\s*([ابجدABCD])",
        answer, re.I
    )
    if match:
        letter = match.group(1).upper()
        return {"ا": 0, "ب": 1, "ج": 2, "د": 3, "A": 0, "B": 1, "C": 2, "D": 3}.get(letter)
    return None


_BOOK_AUDIT_LOCK = threading.Lock()


def _book_audit_worker(chat_id, uid, count=20, subject=""):
    if not _BOOK_AUDIT_LOCK.acquire(blocking=False):
        say(chat_id, "يوجد تدقيق كتب يعمل حالياً؛ ما راح أشغّل نسخة ثانية بالتوازي.")
        return
    try:
        with db() as con:
            sql = (
                "SELECT q.*,s.title AS book_title,s.kind AS source_kind,s.year AS source_year,s.pages AS source_pages "
                "FROM qbank q JOIN sources s ON s.id=q.source_id "
                "WHERE q.status='live' AND q.q!='—'"
            )
            params = []
            if subject:
                sql += " AND q.subject=?"; params.append(subject)
            rows = [dict(r) for r in con.execute(sql, params).fetchall()]
        latest_by_subject = {
            sub: latest_student_book_year(sub)
            for sub in {r["subject"] for r in rows if r["subject"] in SIXTH_SCIENTIFIC_SUBJECTS}
        }
        rows = [
            r for r in rows
            if r["subject"] in SIXTH_SCIENTIFIC_SUBJECTS
            and is_latest_student_textbook_source(
                {"title": r["book_title"], "kind": r["source_kind"], "year": r["source_year"], "subject": r["subject"], "source_pages": r["source_pages"]},
                latest_by_subject.get(r["subject"])
            )
        ]
        random.shuffle(rows)
        rows = rows[:max(1, min(40, int(count)))]
        if not rows:
            say(chat_id, "ماكو أسئلة كتاب جاهزة للتدقيق بعد. خلي استيراد الكتب وتوليد بنك الأسئلة يكتمل، وتابع التقدم بـ /qs.")
            return
        total = len(rows); correct = grounded = same_book = 0
        failures = []
        letters = "أبجد"
        for index, row in enumerate(rows, 1):
            try:
                opts = json.loads(row["opts"])
                if len(opts) != 4 or not 0 <= int(row["ans"]) < 4:
                    failures.append(f"Q{row['id']}: خيارات غير سليمة")
                    continue
                options_text = "\n".join(f"{letters[i]}) {opts[i]}" for i in range(4))
                prompt = (
                    row["q"] + "\nالخيارات:\n" + options_text +
                    "\nاختر إجابة واحدة صحيحة اعتماداً على كتاب الطالب فقط. اكتب: الاختيار الصحيح: (الحرف) نص الخيار. لا تخمّن."
                )
                answer, hits = _ask_one(
                    uid, prompt, row["subject"], chat_id=chat_id, channel="telegram",
                    save=False, max_tokens=260, nocache=True
                )
                chosen = _book_audit_choice(answer, opts)
                is_correct = chosen == int(row["ans"])
                correct += int(is_correct)
                valid_hits = [
                    h for h in (hits or [])
                    if h.get("subject") == row["subject"] and is_latest_student_textbook_source(h, latest_by_subject.get(row["subject"]))
                ]
                grounded += int(bool(valid_hits))
                same_book += int(any(int(h.get("sid") or 0) == int(row["source_id"] or 0) for h in valid_hits))
                if not is_correct:
                    failures.append(f"Q{row['id']}: لم يطابق الجواب")
            except Exception as e:
                failures.append(f"Q{row.get('id', '?')}: {str(e)[:90]}")
            if index % 5 == 0:
                say(chat_id, f"تدقيق كتب الطالب: {index}/{total} · أجوبة مطابقة {correct} · استرجاع من الكتب {grounded}.")
        say(
            chat_id,
            "نتيجة تدقيق الأستاذ من الكتب\n━━━━━━━━━━━━━━━━\n"
            f"الأسئلة المفحوصة: {total}\n"
            f"الإجابة المطابقة لمفتاح السؤال: {correct}/{total}\n"
            f"وصل إلى مقطع من كتاب الطالب للمادة نفسها: {grounded}/{total}\n"
            f"وصل إلى نفس كتاب السؤال: {same_book}/{total}\n"
            + ("\nملاحظات: " + esc("، ".join(failures[:12])) if failures else "\nلا توجد إجابات مخالفة ضمن العينة.")
        )
    finally:
        _BOOK_AUDIT_LOCK.release()


@bot.message_handler(commands=["bookaudit"])
@owner_only
@safe
def cmd_bookaudit(m):
    parts = (_arg(m) or "").split()
    count, sub = 20, ""
    if parts and parts[0].isdigit():
        count = max(1, min(40, int(parts[0])))
        sub = subject_key(" ".join(parts[1:])) if len(parts) > 1 else ""
    elif parts:
        sub = subject_key(" ".join(parts))
    if sub and sub not in SIXTH_SCIENTIFIC_SUBJECTS:
        return reply(m, "اكتب مادة من السادس العلمي أو العدد فقط. مثال: <code>/bookaudit 20</code>")
    reply(m, f"بدأت أفحص {count} سؤال من كتب الطالب، وأقارن جواب الأستاذ بالمفتاح مع التحقق من مصدر الاسترجاع.")
    threading.Thread(target=_book_audit_worker, args=(m.chat.id, m.from_user.id, count, sub), daemon=True).start()


@bot.message_handler(commands=["qs"])
@safe
def cmd_qs(m):
    if is_admin(m.from_user.id): say(m.chat.id, qb_panel_text(), reply_markup=qb_kb())

@bot.message_handler(commands=["btns"])
@safe
def cmd_btns(m):
    if is_owner(m.from_user.id): t, kb = btn_home_view(); say(m.chat.id, t, reply_markup=kb)

@bot.message_handler(content_types=["text", "photo", "document", "video", "audio", "voice", "sticker", "animation"], func=lambda m: m.chat.type == "private" and m.from_user.id in QCHAN_WAIT)
@safe
def on_qchan(m):
    uid = m.from_user.id
    if (m.text or "").startswith("/"): QCHAN_WAIT.discard(uid); return reply(m, "تم الإلغاء.")
    cid = None
    ch, _mid = forwarded_channel(m)
    if ch is not None: cid = ch.id
    else:
        t = (m.text or "").strip()
        if re.fullmatch(r"-?\d{5,}", t): cid = int(t)
        elif re.fullmatch(r"@?[A-Za-z][A-Za-z0-9_]{4,}", t):
            try: cid = bot.get_chat("@" + t.lstrip("@")).id
            except Exception: return reply(m, "ما لقيت هذي القناة. تأكد من اليوزر.")
    if cid is None: return reply(m, "حوّل لي رسالة من القناة أو أرسل معرّفها.")
    try:
        bot.send_message(cid, "✅ تم ربط هذي القناة كقناة مراجعة أسئلة البوت.")
    except Exception as e:
        return reply(m, "❌ ما كدرت أنشر بالقناة: " + esc(str(e)[:150]) + "\nأضف البوت أدمن بصلاحية نشر الرسائل وحاول مرة ثانية.")
    qcfg_set("chan", cid); QCHAN_WAIT.discard(uid)
    say(m.chat.id, "✅ انربطت القناة. الأسئلة الجديدة تنزل بيها قبل ما توصل للطلاب.\n\n" + qb_panel_text(), reply_markup=qb_kb())


@bot.message_handler(content_types=["text"], func=lambda m: m.chat.type == "private" and m.from_user.id in CONTRIB and not (m.text or "").startswith("/"))
@safe
def on_contrib_text(m):
    uid = m.from_user.id; st = _contrib_state(uid)
    if not st: return say(m.chat.id, "انتهت جلسة الإضافة. ابدأ من جديد من القائمة.", reply_markup=kb_home())
    t = (m.text or "").strip()[:300]; step = st["step"]; st["t"] = time.time()
    if step == "teacher": st["teacher"] = t[:60]; st["step"] = "part"
    elif step == "part": st["part"] = t[:30]; st["step"] = "batch"
    elif step == "batch": st["batch"] = t[:20]; st["step"] = "mtype"
    elif step == "desc": st["desc"] = t; st["step"] = "files"
    else: return reply(m, "استخدم الأزرار الظاهرة أو أرسل الملف المطلوب.")
    contrib_ask(m.chat.id, uid)

def _file_exists(u):
    with db() as con:
        return con.execute("SELECT 1 FROM materials WHERE (active=1 OR status='pending') AND file_ids LIKE ? LIMIT 1", (f'%"u": "{u}"%',)).fetchone() is not None

@bot.message_handler(content_types=["photo", "document"], func=lambda m: m.chat.type == "private" and m.from_user.id in CONTRIB and CONTRIB[m.from_user.id].get("step") == "files")
@safe
def on_contrib_file(m):
    uid = m.from_user.id; st = _contrib_state(uid)
    if not st: return
    if len(st["files"]) >= CONTRIB_MAX_FILES: return reply(m, f"وصلت الحد الأقصى ({CONTRIB_MAX_FILES} ملفات). اضغط «انتهيت ونشر».")
    if m.content_type == "photo":
        p = m.photo[-1]; f = {"t": "photo", "id": p.file_id, "u": p.file_unique_id, "name": "صورة"}
    else:
        d = m.document; ext = Path(d.file_name or "").suffix.lower()
        if ext not in CONTRIB_EXTS: return reply(m, "نوع الملف غير مدعوم. المدعوم: PDF و Word و PowerPoint و ZIP والصور.")
        f = {"t": "document", "id": d.file_id, "u": d.file_unique_id, "name": d.file_name or "ملف"}
    if any(x["u"] == f["u"] for x in st["files"]): return
    if _file_exists(f["u"]): return reply(m, "هذا الملف موجود مسبقاً في المكتبة. شكراً لك!")
    st["files"].append(f); st["t"] = time.time()
    if time.time() - st.get("ack", 0) > 2.5:                 # لا نردّ على كل صورة بألبوم
        st["ack"] = time.time()
        B = types.InlineKeyboardButton
        reply(m, "استلمت. أرسل المزيد أو اضغط انتهيت.", reply_markup=types.InlineKeyboardMarkup([[B("✅ انتهيت ونشر", callback_data="cfinish")], [B("إلغاء", callback_data="ccancel")]]))

def pick_publish_channel():
    if time.time() - _PUB["t"] < 600 and _PUB["id"]: return _PUB["id"]
    cid = None
    try:
        if PUBLISH_CHANNEL: cid = bot.get_chat(int(PUBLISH_CHANNEL) if re.fullmatch(r"-?\d+", PUBLISH_CHANNEL) else PUBLISH_CHANNEL).id
        elif _env_channel_ids(): cid = sorted(_env_channel_ids())[0]
        else:
            named = [c for c in CHANNEL_ENV if not re.fullmatch(r"-?\d+", c)]
            if named: cid = bot.get_chat(named[0]).id
            else:
                with db() as con: r = con.execute("SELECT chat_id FROM channels WHERE approved=1 ORDER BY added_at LIMIT 1").fetchone()
                cid = r["chat_id"] if r else None
    except Exception as e:
        log.warning("publish channel: %s", e)
    _PUB.update(id=cid, t=time.time())
    return cid

def publish_files(chan, files, caption, pm=None):
    ids, first = [], True
    docs = [f for f in files if f["t"] != "photo"]; photos = [f for f in files if f["t"] == "photo"]
    for f in docs:
        ids.append(bot.send_document(chan, f["id"], caption=caption if first else None, parse_mode=pm if first else None).message_id); first = False; time.sleep(0.4)
    for i in range(0, len(photos), 10):
        grp = photos[i:i + 10]
        if len(grp) == 1:
            ids.append(bot.send_photo(chan, grp[0]["id"], caption=caption if first else None, parse_mode=pm).message_id)
        else:
            media = [types.InputMediaPhoto(g["id"], caption=(caption if (first and j == 0) else None), parse_mode=(pm if (first and j == 0) else None)) for j, g in enumerate(grp)]
            ids += [mm.message_id for mm in bot.send_media_group(chan, media)]
        first = False; time.sleep(0.5)
    return ids

def contrib_finish(chat_id, user):
    uid = user.id; st = _contrib_state(uid)
    if not st or not st["files"]: return say(chat_id, "ما أرسلت أي ملف بعد. أرسل الملف أولاً.")
    with db() as con:
        n_today = con.execute("SELECT COUNT(*) n FROM materials WHERE added_by=? AND src='student' AND created_at>=?", (uid, datetime.utcnow().strftime("%Y-%m-%d"))).fetchone()["n"]
    if n_today >= CONTRIB_DAILY_MAX and not is_admin(uid):
        CONTRIB.pop(uid, None); return say(chat_id, f"وصلت حدّ الإضافات اليومي ({CONTRIB_DAILY_MAX}). كمّل باجر.", reply_markup=kb_home())
    code, key = claim(uid, "contrib")
    if code: return say(chat_id, "لسا أنشر إضافتك السابقة، انتظر لحظة.")
    CONTRIB.pop(uid, None)
    submit(key, lambda: _contrib_publish(chat_id, user, st))

def _contrib_texts(st):
    kind = st["kind"]; sname = subj_name(st.get("subject", "general")); descr = (st.get("desc") or "").strip()
    if kind == "mulzama":
        bits = [f"ملزمة {sname}", f"الأستاذ {st.get('teacher', '')}"] + ([f"جزء {st['part']}"] if st.get("part") else []) + ([f"دفعة {st['batch']}"] if st.get("batch") else []) + ([st["mtype"]] if st.get("mtype") else [])
        return " — ".join(bits), descr
    return f"ملخص {sname} — {descr[:60]}", descr

def material_caption(r):
    """وصف منسّق للقناة (HTML) بدون اسم الطالب."""
    summ = (r.get("mkind") == "summary")
    subj = subj_name(r.get("subject") or "general")
    lines = [("📝 " if summ else "📚 ") + f"<b>{'ملخص' if summ else 'ملزمة'} {esc(subj)}</b>", ""]
    if r.get("teacher"): lines.append(f"👨‍🏫 <b>الأستاذ:</b> {esc(r['teacher'])}")
    if r.get("part"): lines.append(f"🔢 <b>الجزء:</b> {esc(r['part'])}")
    if r.get("batch"): lines.append(f"🎓 <b>الدفعة:</b> {esc(r['batch'])}")
    if r.get("mtype"): lines.append(f"🗂 <b>النوع:</b> {esc(r['mtype'])}")
    d = (r.get("description") or "").strip()
    if d and d != r["title"]: lines += ["", f"💡 <b>نبذة:</b> {esc(d[:500])}"]
    lines += ["", "✨ بالتوفيق للجميع 🤍"]
    return "\n".join(lines)[:1000]

def publish_material(mid):
    """ينشر الإضافة بالقناة (بمعرّف الملف دون تنزيل أو ذكاء اصطناعي، فلا حد لحجمه) ثم يفعّلها ويمنح الطالب نقاطه."""
    with db() as con: r = con.execute("SELECT * FROM materials WHERE id=?", (int(mid),)).fetchone()
    if not r: raise RuntimeError("الإضافة غير موجودة")
    r = dict(r)
    try: files = json.loads(r.get("file_ids") or "[]")
    except Exception: files = []
    caption = material_caption(r)
    chan = pick_publish_channel(); msg_ids, url = [], ""
    if chan and files:
        try: msg_ids = publish_files(chan, files, caption, "HTML")
        except Exception as e: log.warning("publish: %s", e); msg_ids = []
        if msg_ids:
            try: url = material_link(bot.get_chat(chan), msg_ids[0])
            except Exception as e: log.warning("link: %s", e)
    with db() as con:
        con.execute("UPDATE materials SET active=1, status='approved', telegram_url=?, channel_id=?, message_id=?, msg_ids=? WHERE id=?",
                    (url, chan if msg_ids else None, msg_ids[0] if msg_ids else None, json.dumps(msg_ids), int(mid)))
    pts = CONTRIB_POINTS.get(r.get("mkind") or "mulzama", 20) + (CONTRIB_PUBLISH_BONUS if msg_ids else 0)
    touch_activity(r["added_by"], pts); _LIM.pop(r["added_by"], None); db_event(r["added_by"], "contrib_published", f"{mid}")
    return {"url": url, "pts": pts, "published": bool(msg_ids), "title": r["title"], "by": r["added_by"]}

def notify_admins_pending(mid, user, title, descr, files):
    B = types.InlineKeyboardButton
    cap = (f"إضافة جديدة بانتظار موافقتك\n{title}" + (f"\n{descr}" if descr else "") + f"\nمن: {display_name(user)} ({user.id})")[:1000]
    kb = types.InlineKeyboardMarkup([[B("✅ نشر", callback_data=f"apv:{mid}"), B("❌ رفض", callback_data=f"rej:{mid}")]])
    for oid in set(OWNER_IDS) | set(admins_cached()):
        try:
            try: publish_files(oid, files[:3], cap)                  # معاينة للمشرف
            except Exception as e: log.warning("preview: %s", e)
            say(oid, f"📥 <b>إضافة #{mid} بانتظار الموافقة</b>\n{esc(title)}\nمن: {esc(display_name(user))} (<code>{user.id}</code>)", reply_markup=kb)
        except Exception as e: log.warning("notify admin %s: %s", oid, e)

def _contrib_publish(chat_id, user, st):
    """إضافة العضو تُحفظ بانتظار موافقة الإدارة؛ إضافة المشرف تُنشر مباشرة."""
    uid = user.id; kind = st["kind"]; subj = st.get("subject", "general")
    wait = say(chat_id, "جاري حفظ إضافتك...")
    try:
        title, descr = _contrib_texts(st); direct = is_admin(uid)
        mid = material_add(title[:120], subj, "", descr or title, "student", uid, None, None, mkind=kind, teacher=st.get("teacher", ""), part=st.get("part", ""),
                           batch=st.get("batch", ""), mtype=st.get("mtype", ""), file_ids=json.dumps(st["files"], ensure_ascii=False), msg_ids="", src="student",
                           status="approved" if direct else "pending", active=1 if direct else 0)
        db_event(uid, "contrib_submit", f"{kind}:{mid}")
        if direct:
            res = publish_material(mid)
            edit_msg(wait.chat.id, wait.message_id, f"تم النشر {'بالقناة' if res['published'] else 'بالمكتبة'}.\n<b>{esc(title)}</b>\n+{res['pts']} نقطة.", kb_home())
        else:
            edit_msg(wait.chat.id, wait.message_id, f"تم استلام إضافتك ✅\n<b>{esc(title)}</b>\nهي الآن بانتظار موافقة الإدارة. إذا وافقوا تُنشر بالقناة وتنضاف نقاطك.", kb_home())
            notify_admins_pending(mid, user, title, descr, st["files"])
    except Exception:
        STATS["errors"] += 1; log.exception("contrib submit")
        edit_msg(wait.chat.id, wait.message_id, "❌ تعذّر حفظ الإضافة، جرّب مرة ثانية.")

def contrib_decide(c, d):
    act, sid = d.split(":", 1); mid = int(sid) if sid.isdigit() else 0
    chat_id, msg_id = c.message.chat.id, c.message.message_id
    with db() as con:
        r = con.execute("SELECT title,added_by,status FROM materials WHERE id=? AND src='student'", (mid,)).fetchone()
        if not r: return edit_msg(chat_id, msg_id, "هذه الإضافة غير موجودة.")
        won = con.execute("UPDATE materials SET status='processing' WHERE id=? AND status='pending'", (mid,)).rowcount     # أول مشرف يضغط يحسمها
    if not won:
        st = {"approved": "نُشرت", "rejected": "رُفضت"}.get(r["status"], "قيد المعالجة")
        return edit_msg(chat_id, msg_id, f"تم البتّ بهذه الإضافة مسبقاً ({st}).")
    title = r["title"]
    if act == "apv":
        edit_msg(chat_id, msg_id, "جاري النشر...")
        try:
            res = publish_material(mid)
        except Exception as e:
            with db() as con: con.execute("UPDATE materials SET status='pending' WHERE id=?", (mid,))
            log.exception("approve"); return edit_msg(chat_id, msg_id, "❌ فشل النشر، جرّب مرة ثانية: " + esc(str(e)[:150]))
        edit_msg(chat_id, msg_id, f"✅ نُشرت: <b>{esc(title)}</b>" + (f"\n{esc(res['url'])}" if res["url"] else "\n(حُفظت بالمكتبة؛ لم أجد قناة للنشر. اعتمد قناة بأمر /setchannel)"))
        try: say(r["added_by"], f"وافقت الإدارة على إضافتك ونُشرت.\n<b>{esc(title)}</b>\n+{res['pts']} نقطة. شكراً لمساهمتك!")
        except Exception: pass
    else:
        with db() as con: con.execute("UPDATE materials SET status='rejected', active=0 WHERE id=?", (mid,))
        edit_msg(chat_id, msg_id, f"❌ رُفضت: <b>{esc(title)}</b>")
        try: say(r["added_by"], f"نعتذر، لم تتم الموافقة على إضافتك «{esc(title)}». تأكد من وضوح الملف ومطابقة المادة وجرّب مرة ثانية.")
        except Exception: pass

@bot.message_handler(commands=["pending"])
@admin_only
@safe
def cmd_pending(m):
    with db() as con:
        rows = con.execute("SELECT id,title,added_by FROM materials WHERE src='student' AND status='pending' ORDER BY id LIMIT 10").fetchall()
    if not rows: return reply(m, "لا توجد إضافات بانتظار الموافقة.")
    B = types.InlineKeyboardButton
    for r in rows:
        say(m.chat.id, f"📥 <b>#{r['id']}</b> {esc(r['title'])}\nمن: <code>{r['added_by']}</code>",
            reply_markup=types.InlineKeyboardMarkup([[B("✅ نشر", callback_data=f"apv:{r['id']}"), B("❌ رفض", callback_data=f"rej:{r['id']}")], [B("👁 عرض الملفات", callback_data=f"view:{r['id']}")]]))

def send_material_files(uid, mid, any_status=False):
    ok, _ = check_rate(uid)
    if not ok: return
    with db() as con: r = con.execute("SELECT * FROM materials WHERE id=?" + ("" if any_status else " AND active=1"), (int(mid),)).fetchone()
    if not r: return say(uid, "هذه الملزمة غير موجودة أو حُذفت.")
    r = dict(r)
    try: files = json.loads(r.get("file_ids") or "[]")
    except Exception: files = []
    say(uid, f"<b>{esc(r['title'])}</b>\n<i>{esc(mat_meta(r))}</i>" + (f"\n{esc(r['telegram_url'])}" if r.get("telegram_url") else ""), disable_web_page_preview=True)
    for f in files[:12]:
        try:
            (bot.send_photo if f.get("t") == "photo" else bot.send_document)(uid, f["id"]); time.sleep(0.3)
        except Exception as e: log.warning("send material: %s", e)


# ── تأكيد دخول التطبيق عبر البوت (رمز من 4 أرقام يمنع سرقة الحساب برابط مفخّخ) ──
LOGIN_WAIT = {}

def login_begin_bot(uid, user, tok, chat_id):
    r = _login_row(tok)
    if not r or r["status"] != "pending": return say(chat_id, "انتهت صلاحية طلب الدخول أو استُخدم مسبقاً. افتح التطبيق واطلب رمزاً جديداً.")
    LOGIN_WAIT[uid] = {"token": tok, "tries": 0, "t": time.time()}
    say(chat_id, f"🔐 <b>طلب تسجيل دخول للتطبيق</b>\nالجهاز: {esc(device_name(r['ua']))}\n\nاكتب هنا <b>الرمز المكوّن من 4 أرقام</b> الظاهر على شاشة التطبيق لتأكيد أنك أنت من طلب الدخول.\nإذا ما طلبت هذا الدخول فتجاهل الرسالة.")

@bot.message_handler(content_types=["text"], func=lambda m: m.chat.type == "private" and m.from_user.id in LOGIN_WAIT and re.fullmatch(r"\s*[0-9\u0660-\u0669]{4}\s*", m.text or "") is not None)
@safe
def on_login_code(m):
    uid = m.from_user.id; w = LOGIN_WAIT.get(uid)
    if not w or time.time() - w["t"] > LOGIN_TTL:
        LOGIN_WAIT.pop(uid, None); return reply(m, "انتهت صلاحية الطلب. افتح التطبيق واطلب رمزاً جديداً.")
    r = _login_row(w["token"])
    if not r:
        LOGIN_WAIT.pop(uid, None); return reply(m, "انتهت صلاحية الطلب. افتح التطبيق واطلب رمزاً جديداً.")
    code = (m.text or "").strip().translate(_AR_DIGITS)
    if not hmac.compare_digest(code, r["code"]):
        w["tries"] += 1
        if w["tries"] >= 3:
            LOGIN_WAIT.pop(uid, None)
            with db() as con: con.execute("DELETE FROM login_tokens WHERE token=?", (w["token"],))
            return reply(m, "الرمز غلط 3 مرات، أُلغي الطلب. افتح التطبيق واطلب رمزاً جديداً.")
        return reply(m, f"الرمز غير صحيح. باقي لك {3 - w['tries']} محاولة.")
    with db() as con: con.execute("UPDATE login_tokens SET status='approved', user_id=? WHERE token=?", (uid, w["token"]))
    LOGIN_WAIT.pop(uid, None); db_upsert_user(m.from_user, "telegram_message"); db_event(uid, "app_login", device_name(r["ua"]))
    reply(m, "✅ تم تسجيل دخولك للتطبيق. ارجع له الآن.")


# ═══════════════════════════════════════════════════════════════════
#                       الرسائل النصية وتوجيه النية
# ═══════════════════════════════════════════════════════════════════

MATERIAL_WORDS = tuple(ar_norm(w) for w in ("ملزمة", "ملازم", "ملخص", "ملخصات"))
OPINION_RE = re.compile(r"رايك|رايكم|تنصح|ترشح|تستاهل|يستاهل|احسن|افضل|شلون|مفيد|تقييم|قيم|زينه|حلوه")
TEACHER_RE = re.compile(r"مدرس|يوتيوب|يوتيوبر")

def _terms(text):
    return [t for t in dict.fromkeys(tokens(text)) if not _gen(t)]

def send_quiz_polls(chat_id, qs):
    for i, q in enumerate(qs, 1):
        head = f"{i}. " + (f"🏛 {q['tag']}\n" if q.get("tag") else "")
        question = (head + latex_to_unicode(q["q"]))[:300]
        opts = [latex_to_unicode(o)[:100] for o in q["options"]]
        expl = latex_to_unicode(q.get("explain") or "")
        if q.get("src") and q["src"] not in expl: expl = (expl[:120] + "\n📖 " + q["src"]) if expl else "📖 " + q["src"]
        try:
            bot.send_poll(chat_id, question, opts, is_anonymous=False, type="quiz", correct_option_id=q["answer"], explanation=expl[:195] or None)
            time.sleep(0.4)
        except Exception as e:
            log.warning("poll failed: %s", e)
            say(chat_id, f"{i}. {esc(q['q'])}\n" + "\n".join(f"  {chr(0x61 + j)}) {esc(o)}" for j, o in enumerate(q["options"])) + f"\n✔ الجواب: {esc(q['options'][q['answer']])}")

def parse_quiz_request(text):
    n = 5
    mm = re.search(r"(\d+)\s*(?:سؤال|اسئلة|أسئلة|اسئله)?", ar_norm(text))
    if mm: n = max(1, min(10, int(mm.group(1))))
    topic = re.sub(r"[\d٠-٩]+\s*(?:سؤال|أسئلة|اسئلة|اسئله)?", "", text).strip(" ،,.-")
    return topic, n

def opinion_job(m, key, subj, target, extra, head):
    uid = m.from_user.id
    def job():
        wait = reply(m, "🔎 أدوّر شنو يگولون عنها بالسوشيال ميديا...")
        try:
            txt = web_opinion(key, subj or "general", target, extra)
            del_msg(wait)
            send_answer(m.chat.id, head + txt, m=m)
        except Exception as e:
            STATS["errors"] += 1; refund_daily(uid); log.warning("opinion: %s", e)
            edit_msg(wait.chat.id, wait.message_id, err_text(e, uid))
    return job

def ai_rank_job(m, text, cands, op=None):
    uid = m.from_user.id
    def job():
        wait = reply(m, "ثواني، أرتّب لك الأنسب...")
        try:
            rows = ai_rank_materials(text, cands)
            del_msg(wait)
            show_mat_choices(m, rows, f"📚 أنسب {len(rows)} حسب طلبك:")
        except Exception as e:
            STATS["errors"] += 1; refund_daily(uid); log.warning("rank: %s", e)
            return edit_msg(wait.chat.id, wait.message_id, err_text(e, uid))
        if op:
            try: opinion_job(m, *op)()
            except Exception: log.exception("opinion after rank")
    return job

def handle_handout(m, text, group):
    """يبحث عن الملزمة بالمكتبة؛ عند كثرة النتائج يفرزها الذكاء الاصطناعي ويقدّم الأنسب، ثم رأي صريح إن طُلب."""
    if not gate(m, group, count=False): return
    cands = search_materials(text, 30); rows = cands[:5]
    subj = guess_subject(text); terms = _terms(text)
    wants_opinion = bool(OPINION_RE.search(ar_norm(text)))
    op = None
    if wants_opinion and terms:
        op = ("h:" + " ".join(sorted(terms))[:90] + ":" + (subj or ""), subj, f"ملزمة/ملخص (كما كتبها الطالب): {text[:200]}", "", "🗣 **رأيي الصريح:**\n\n")
    if len(cands) > 5:
        run_heavy(m, ai_rank_job(m, text, cands, op), group=group); return
    if rows:
        show_mat_choices(m, rows, f"📚 لقيت لك {len(rows)} بالمكتبة:")
    else:
        with db() as con: total = con.execute("SELECT COUNT(*) n FROM materials WHERE active=1").fetchone()["n"]
        if not total: reply(m, "📭 المكتبة فارغة حالياً — ما انضافت ملازم بعد. تكدر تضيف أنت من زر «أضف ملزمة / ملخص».")
        elif not subj and not terms: return reply(m, "اكتب اسم المادة أو الملزمة/المدرّس، مثلاً: «ملزمة فيزياء» أو «ملزمة الأستاذ فلان كيمياء».")
        else: reply(m, "🔎 ما لقيت ملزمة بهذا الاسم بالمكتبة." + (" بس أكدر أعطيك رأيي بيها 👇" if op else ""))
    if wants_opinion:
        if not op: return reply(m, "حتى أعطيك رأيي الصريح، اكتب اسم الملزمة أو المدرّس، مثلاً: «رأيك بملزمة ... كيمياء».")
        run_heavy(m, opinion_job(m, *op), group=group)

def handle_teacher(m, text, group):
    if not gate(m, group, count=False): return
    subj = guess_subject(text) or (USER_SUBJECT.get(m.from_user.id, "") if not group else "") or None
    terms = _terms(text)
    rows = teachers_of(subj) if subj else teachers_of()
    if terms:
        rows = [r for r in rows if all(any(x.startswith(t) or t.startswith(x) for x in tokens(r["name"])) for t in terms)]
    if rows:
        lines = ["🎬 <b>مدرّسون عندي:</b>"]
        for i, r in enumerate(rows[:5], 1):
            lines.append(f"{i}. <b>{esc(r['name'])}</b> — {esc(subj_name(subject_key(r['subject'])))}" + (f"\n{esc(r['notes'])}" if r["notes"] else "") + (f"\n{esc(r['youtube_url'])}" if r["youtube_url"] else ""))
        reply(m, "\n\n".join(lines), disable_web_page_preview=True)
    if terms:
        extra = "؛ ".join(f"{r['name']}: {r['notes']}" for r in rows[:2] if r["notes"])
        key = "t:" + " ".join(sorted(terms))[:90] + ":" + (subj or "")
        run_heavy(m, opinion_job(m, key, subj, f"مدرّس يوتيوب (كما كتبه الطالب): {text[:200]}", extra, "🗣 **رأيي الصريح:**\n\n"), group=group)
    elif subj:
        names = "، ".join(r["name"] for r in rows[:8])
        key = "y:" + subj
        run_heavy(m, opinion_job(m, key, subj, f"أفضل مدرّسي يوتيوب لمادة {subj_name(subj)} للسادس الإعدادي في العراق وكيف يختار الطالب بينهم",
                                 f"مدرّسون مسجّلون عندنا: {names}" if names else "", "🎬 **نصيحتي لمدرّسي اليوتيوب:**\n\n"), group=group)
    elif not rows:
        reply(m, "اكتب المادة، مثلاً: «أفضل مدرّس رياضيات يوتيوب» أو «رأيك بالمدرّس فلان».")

# ═══════════════════════════════════════════════════════════════════
#   إضافات: صيانة، حد يومي لكل طالب، امتحانات، خطة، تذكير، بطاقات، أسبوع
# ═══════════════════════════════════════════════════════════════════
def _x_init():
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS ulimit(user_id INTEGER PRIMARY KEY, lim INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS exam_dates(user_id INTEGER NOT NULL, subject TEXT NOT NULL, day TEXT NOT NULL, PRIMARY KEY(user_id,subject));
        CREATE TABLE IF NOT EXISTS countdowns(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, name TEXT NOT NULL, subj TEXT DEFAULT '', at INTEGER NOT NULL, created_at TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS idx_cd_u ON countdowns(user_id,at);
        CREATE TABLE IF NOT EXISTS remind(user_id INTEGER PRIMARY KEY, hour INTEGER NOT NULL, last TEXT DEFAULT '');
        CREATE TABLE IF NOT EXISTS cards(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, subject TEXT DEFAULT '', q TEXT, a TEXT, created_at TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS idx_cards_u ON cards(user_id,id);""")

def bg_now(): return baghdad_now()
_XC = {}
def _xcache(k, fn, ttl=5):
    v = _XC.get(k)
    if v and time.time() - v[1] < ttl: return v[0]
    try: r = fn()
    except Exception: r = v[0] if v else None
    _XC[k] = (r, time.time()); return r

# ── وضع الصيانة ──
def maint_on(): return _xcache("maint", lambda: qcfg("maint", "") == "1") is True
def maint_msg(): return _xcache("maint_msg", lambda: qcfg("maint_msg", "")) or "🛠 <b>البوت بوضع الصيانة حالياً</b>\nنحسّن لك الخدمة ونرجع بأقرب وقت إن شاء الله 🤍"
_MT_SEEN = {}
def maint_block(uid, send=None):
    if not maint_on() or is_admin(uid): return False
    if send and time.time() - _MT_SEEN.get(uid, 0) > 60:
        _MT_SEEN[uid] = time.time()
        try: send(maint_msg())
        except Exception: pass
    return True
def maint_set(on, msg=None):
    qcfg_set("maint", "1" if on else "")
    if msg is not None: qcfg_set("maint_msg", msg)
    _XC.pop("maint", None); _XC.pop("maint_msg", None)

# ── اشتراك إجباري بقنوات ──
def fsub_list():
    def f():
        try: return json.loads(qcfg("fsub", "[]") or "[]")
        except Exception: return []
    return _xcache("fsub", f, 30) or []
def fsub_save(L):
    qcfg_set("fsub", json.dumps(L, ensure_ascii=False)); _XC.pop("fsub", None); _FS_OK.clear()
_FS_OK = {}; _FS_SENT = {}
def fsub_missing(uid):
    L = fsub_list()
    if not L or is_admin(uid): return []
    global _FS_GOAL_T
    if time.time() - _FS_GOAL_T > 600 and any(x.get("goal") for x in L):
        _FS_GOAL_T = time.time(); threading.Thread(target=fsub_goals_check, daemon=True).start()
    c = _FS_OK.get(uid)
    if c and time.time() - c[0] < (600 if not c[1] else 12): return c[1]
    miss = []
    for ch in L:
        try:
            st = bot.get_chat_member(ch["id"], uid).status
            if st in ("left", "kicked"): miss.append(ch)
        except Exception as e:                  # فشل التحقق (البوت مو مشرف مثلاً) → لا نقفل على الطلاب
            log.warning("fsub check %s: %s", ch.get("id"), str(e)[:80])
    _FS_OK[uid] = (time.time(), miss)
    return miss
def fsub_markup(miss):
    rows = [[types.InlineKeyboardButton("اشترك بـ " + (c.get("name") or "القناة"), url=c["url"])] for c in miss if c.get("url")]
    rows.append([types.InlineKeyboardButton("اشتركت، تحقّق", callback_data="fs:ok")])
    return types.InlineKeyboardMarkup(rows)
def fsub_block(uid, chat_id=None):
    miss = fsub_missing(uid)
    if not miss: return False
    if chat_id and time.time() - _FS_SENT.get(uid, 0) > 20:
        _FS_SENT[uid] = time.time()
        try: say(chat_id, "🔒 <b>للاستمرار اشترك بقناتنا أولاً</b>\nبعد الاشتراك اضغط «اشتركت، تحقّق».", reply_markup=fsub_markup(miss))
        except Exception: pass
    return True

# ── حد يومي لكل طالب ──
def _ul_map():
    def f():
        with db() as con: return {r["user_id"]: r["lim"] for r in con.execute("SELECT user_id,lim FROM ulimit")}
    return _xcache("ul", f, 20) or {}
def ulimit_set(uid, lim):
    with db() as con:
        if lim is None: con.execute("DELETE FROM ulimit WHERE user_id=?", (int(uid),))
        else: con.execute("INSERT INTO ulimit(user_id,lim) VALUES(?,?) ON CONFLICT(user_id) DO UPDATE SET lim=excluded.lim", (int(uid), int(lim)))
    _XC.pop("ul", None); _LIM.pop(int(uid), None)
def base_limit():
    v = _xcache("base", lambda: qcfg("base_limit", ""), 20)
    return int(v) if v and str(v).isdigit() else DAILY_LIMIT

# ── تواريخ الامتحانات ──
_AD = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
def parse_day(t):
    t = (t or "").translate(_AD).strip(); today = bg_now().date()
    m = re.fullmatch(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", t)
    try:
        if m: return date(int(m[1]), int(m[2]), int(m[3]))
        m = re.fullmatch(r"(\d{1,2})[-/.\s](\d{1,2})(?:[-/.\s](\d{4}))?", t)
        if m:
            d, mo = int(m[1]), int(m[2])
            if m[3]: return date(int(m[3]), mo, d)
            x = date(today.year, mo, d)
            return x if x >= today else date(today.year + 1, mo, d)
    except ValueError: return None
    return None

def parse_when(t):
    """تاريخ ووقت اختياري (بتوقيت بغداد) → epoch. أمثلة: 15/6 | 15/6 9:30 | 2027-06-15 08:00"""
    t = (t or "").translate(_AD).strip(); hh, mm = 8, 0
    m = re.search(r"(?:^|\s)(\d{1,2})[:.](\d{2})\s*(ص|م)?\s*$", t)
    if m:
        hh, mm = int(m[1]), int(m[2]); ap = m[3]
        if ap == "م" and hh < 12: hh += 12
        if ap == "ص" and hh == 12: hh = 0
        t = t[:m.start()].strip()
    d = parse_day(t)
    if not d or hh > 23 or mm > 59: return None
    return int((datetime(d.year, d.month, d.day, hh, mm) - BAGHDAD - datetime(1970, 1, 1)).total_seconds())

def cd_list(uid):
    with db() as con: rows = [dict(r) for r in con.execute("SELECT id,name,subj,at FROM countdowns WHERE user_id=? ORDER BY at", (int(uid),))]
    return rows

def cd_add(uid, name, at, subj=""):
    name = (name or "").strip()[:40]
    if not name: return None, "اكتب اسم الموعد"
    if at <= time.time(): return None, "الموعد لازم يكون بالمستقبل"
    with db() as con:
        if con.execute("SELECT COUNT(*) n FROM countdowns WHERE user_id=?", (int(uid),)).fetchone()["n"] >= 12: return None, "الحد الأقصى 12 موعد، احذف واحد أولاً"
        cur = con.execute("INSERT INTO countdowns(user_id,name,subj,at,created_at) VALUES(?,?,?,?,?)", (int(uid), name, (subj or "").strip()[:30], int(at), now_iso()))
    return cur.lastrowid, ""

def cd_del(uid, cid):
    with db() as con: con.execute("DELETE FROM countdowns WHERE id=? AND user_id=?", (int(cid), int(uid)))

def left_text(sec):
    sec = max(0, int(sec)); d, r = divmod(sec, 86400); h, r = divmod(r, 3600); m = r // 60
    return (f"{d} يوم " if d else "") + (f"{h} ساعة " if (d or h) else "") + f"{m} دقيقة"

def exams_of(uid):
    """المواعيد المربوطة بمادة معروفة (يكتبها الطالب بحقل نصي)، الأقرب لكل مادة."""
    now = time.time(); today = bg_now().date(); best = {}
    for r in cd_list(uid):
        key = guess_subject((r["subj"] or "").strip()) if r["subj"] else ""
        if not key or key not in SUBJECTS or key == "general": continue
        dl = (date.fromtimestamp(r["at"] + 10800) - today).days if False else (datetime.utcfromtimestamp(r["at"] + 10800).date() - today).days
        if r["at"] < now - 86400: continue
        e = {"subject": key, "name": subj_name(key), "emoji": SUBJECTS.get(key, {}).get("emoji", ""), "day": datetime.utcfromtimestamp(r["at"] + 10800).strftime("%Y-%m-%d"), "days_left": dl, "label": r["name"]}
        if key not in best or dl < best[key]["days_left"]: best[key] = e
    return sorted(best.values(), key=lambda e: e["days_left"])

def plan_of(uid, total_min=150):
    """خطة اليوم: وقت أكثر للمادة الأقرب امتحاناً والأضعف أداءً."""
    ex = [e for e in exams_of(uid) if e["days_left"] >= 0]
    if not ex: return []
    weak = {}
    try:
        with db() as con:
            for r in con.execute("SELECT subject,score,total FROM quiz_results WHERE user_id=? ORDER BY id DESC LIMIT 20", (int(uid),)):
                a = weak.setdefault(r["subject"], [0, 0]); a[0] += r["score"]; a[1] += r["total"]
    except Exception: pass
    sc = []
    for e in ex:
        w = 1.0 / (e["days_left"] + 2)
        a = weak.get(e["subject"])
        if a and a[1]: w *= 1 + (1 - a[0] / a[1])
        sc.append(w)
    s = sum(sc) or 1; items = []
    for e, w in sorted(zip(ex, sc), key=lambda z: -z[1])[:4]:
        mins = max(20, int(round(total_min * w / s / 5.0)) * 5)
        items.append({"subject": e["subject"], "name": e["name"], "emoji": e["emoji"], "days_left": e["days_left"], "min": mins})
    return items

def plan_text(uid):
    ex = exams_of(uid)
    if not [e for e in ex if e["days_left"] >= 0]:
        return "ما عندي مواعيد مربوطة بمواد لأرتّب لك خطة.\nاكتب /exam وأضف موعد وحدد مادته (مثل: فيزياء) وأرتّب لك خطة يومية."
    lines = ["<b>خطة اليوم المقترحة</b>", "━━━━━━━━━━━━━━━━"]
    for i, p in enumerate(plan_of(uid), 1):
        lines.append(f"{i}. <b>{esc(p['name'])}</b> — {p['min']} دقيقة\n    باقي {p['days_left']} يوم للموعد")
    lines.append("\nابدأ بالأقرب موعداً، واستعمل مؤقّت التركيز بالتطبيق لكل جلسة.")
    return "\n".join(lines)

def exams_text(uid):
    cds = cd_list(uid); now = time.time()
    if not cds: return "<b>مواعيدك</b>\nما أضفت أي موعد بعد (امتحان شهري، وزاري، نصف السنة...). اضغط «موعد جديد»."
    lines = ["<b>مواعيدك</b>", "━━━━━━━━━━━━━━━━"]
    for i, r in enumerate(cds, 1):
        left = r["at"] - now
        lines.append(f"{i}. <b>{esc(r['name'])}</b>" + (f" — {esc(r['subj'])}" if r["subj"] else "") + f"\n    {'انتهى' if left <= 0 else 'باقي ' + left_text(left)}")
    return "\n".join(lines)

def kb_exams(uid):
    B = types.InlineKeyboardButton; k = types.InlineKeyboardMarkup(row_width=4)
    k.row(B("موعد جديد", callback_data="x:cn"), B("خطة اليوم", callback_data="x:plan"))
    cds = cd_list(uid)
    if cds: k.add(*[B(f"حذف {i}", callback_data=f"x:cx:{r['id']}") for i, r in enumerate(cds, 1)])
    return k

XSTATE = {}

# ── تذكير الدراسة ──
def remind_set(uid, hour):
    with db() as con:
        if hour is None: con.execute("DELETE FROM remind WHERE user_id=?", (int(uid),))
        else: con.execute("INSERT INTO remind(user_id,hour,last) VALUES(?,?,'') ON CONFLICT(user_id) DO UPDATE SET hour=excluded.hour,last=''", (int(uid), int(hour)))
def remind_get(uid):
    with db() as con: r = con.execute("SELECT hour FROM remind WHERE user_id=?", (int(uid),)).fetchone()
    return r["hour"] if r else None

REM_LINES = ["وقت الدراسة يا بطل! جلسة تركيز صغيرة وتخلّص.", "يومك يبدأ بخطوة. افتح كتابك 15 دقيقة بس!", "تذكير لطيف: اليوم لسا ما درست. ابدأ هسة وبعدها ارتاح."]
def remind_loop():
    while True:
        time.sleep(60)
        try:
            if maint_on(): continue
            now = bg_now(); day = now.strftime("%Y-%m-%d")
            with db() as con:
                rows = [dict(r) for r in con.execute("SELECT user_id,hour FROM remind WHERE hour=? AND last!=?", (now.hour, day))]
            for r in rows:
                uid = r["user_id"]
                with db() as con:
                    con.execute("UPDATE remind SET last=? WHERE user_id=?", (day, uid))
                    a = con.execute("SELECT points,focus_min FROM activity WHERE user_id=? AND day=?", (uid, today_key())).fetchone()
                if a and (a["points"] or a["focus_min"]): continue
                st = streak_of(uid); ex = [e for e in exams_of(uid) if e["days_left"] >= 0][:1]
                t = REM_LINES[hash(day + str(uid)) % len(REM_LINES)]
                if st: t += f"\nعندك {st} يوم متتالي، لا تكسرها!"
                if ex: t += f"\n{esc(ex[0]['name'])}: باقي {ex[0]['days_left']} يوم"
                try: say(uid, t)
                except Exception: pass
                time.sleep(0.1)
        except Exception: log.exception("remind")

# ── بطاقات المراجعة ──
def card_add(uid, q, a, subject=""):
    try:
        s = llm("لخّص هذا الجواب بسطرين واضحين كبطاقة مراجعة للطالب بالعربية، بدون مقدمات.", [], f"السؤال: {q[:400]}\n\nالجواب:\n{a[:2500]}", max_tokens=200, temperature=0.2).strip()
    except Exception:
        s = re.sub(r"\s+", " ", re.sub(r"[*#`_>]", "", a))[:220]
    with db() as con:
        n = con.execute("SELECT COUNT(*) n FROM cards WHERE user_id=?", (int(uid),)).fetchone()["n"]
        if n >= 300: con.execute("DELETE FROM cards WHERE id=(SELECT MIN(id) FROM cards WHERE user_id=?)", (int(uid),))
        cur = con.execute("INSERT INTO cards(user_id,subject,q,a,created_at) VALUES(?,?,?,?,?)", (int(uid), subject or guess_subject(q) or "", q[:300], s[:600], now_iso()))
    return cur.lastrowid, s

def cards_of(uid, limit=30):
    with db() as con: return [dict(r) for r in con.execute("SELECT id,subject,q,a,created_at FROM cards WHERE user_id=? ORDER BY id DESC LIMIT ?", (int(uid), limit))]

def cards_view(uid):
    rows = cards_of(uid, 8); B = types.InlineKeyboardButton
    if not rows: return "🗂 <b>بطاقات المراجعة</b>\nما عندك بطاقات بعد. اضغط «💾 احفظ للمراجعة» تحت أي جواب.", None
    t = ["🗂 <b>بطاقات المراجعة</b> (آخر " + str(len(rows)) + ")", "━━━━━━━━━━━━━━━━"]
    for i, r in enumerate(rows, 1): t.append(f"<b>{i}. {esc(r['q'][:70])}</b>\n{esc(r['a'][:260])}")
    k = types.InlineKeyboardMarkup(row_width=4)
    k.add(*[B(f"🗑 {i}", callback_data=f"x:cd:{r['id']}") for i, r in enumerate(rows, 1)])
    return "\n\n".join(t), k

def kb_answer(aid=None, kind=None, rated=0):
    B = types.InlineKeyboardButton
    if not aid: return types.InlineKeyboardMarkup([[B("💾 احفظ للمراجعة", callback_data="x:sv"), B("🔁 اشرحها بطريقة ثانية", callback_data="x:rx")]])
    rows = [[B("🔍 وضّح أكثر", callback_data=f"x:mo:{aid}"), B("📖 مثال من الكتاب", callback_data=f"x:ex:{aid}")]]
    if kind == "problem": rows.append([B("🧮 خطوات الحل", callback_data=f"x:st:{aid}")])
    rows.append([B("💾 احفظ للمراجعة", callback_data="x:sv"), B("🔁 طريقة ثانية", callback_data="x:rx")])
    rows.append([B("شكراً لتقييمك ✅", callback_data="x:noop")] if rated else [B("👍 مفيد", callback_data=f"x:up:{aid}"), B("👎 ما أفادني", callback_data=f"x:dn:{aid}")])
    return types.InlineKeyboardMarkup(rows)

def week_stats(uid):
    d0 = (baghdad_now() - timedelta(days=6)).strftime("%Y-%m-%d")
    with db() as con:
        a = con.execute("SELECT COALESCE(SUM(points),0) p, COALESCE(SUM(focus_min),0) f, COUNT(*) d FROM activity WHERE user_id=? AND day>=? AND (points>0 OR focus_min>0)", (int(uid), d0)).fetchone()
        msgs = [r["content"] for r in con.execute("SELECT content FROM messages WHERE user_id=? AND role='user' AND created_at>=? ORDER BY id DESC LIMIT 300", (int(uid), (datetime.utcnow() - timedelta(days=7)).isoformat(timespec="seconds")))]
    cnt = defaultdict(int)
    for c in msgs:
        s = guess_subject(c)
        if s: cnt[s] += 1
    top = sorted(cnt.items(), key=lambda z: -z[1])[:3]
    return {"focus_min": a["f"], "points": a["p"], "days": a["d"], "questions": len(msgs), "streak": streak_of(uid),
            "top": [{"name": subj_name(k), "n": n} for k, n in top], "perf": db_student_summary(uid)}

def week_text(uid):
    w = week_stats(uid)
    t = ["📊 <b>إحصائيات أسبوعك</b>", "━━━━━━━━━━━━━━━━",
         f"⏱ تركيز: <b>{w['focus_min']}</b> دقيقة", f"📅 أيام نشطة: <b>{w['days']}</b> من 7", f"💬 أسئلة سألتها: <b>{w['questions']}</b>", f"🔥 أيام متتالية: <b>{w['streak']}</b>", f"⭐ نقاط: <b>{w['points']}</b>"]
    if w["top"]: t.append("\n📚 أكثر موادك: " + "، ".join(f"{x['name']} ({x['n']})" for x in w["top"]))
    if w["perf"]: t.append("📝 أداؤك: " + esc(w["perf"]))
    t.append("\n" + ("💪 ممتاز، كمّل!" if w["days"] >= 5 else "🌱 حاول تدرس كل يوم ولو شوية، والاستمرار أهم من الكثرة."))
    return "\n".join(t)

# ── أوامر ──
@bot.message_handler(commands=["maint"])
@owner_only
@safe
def cmd_maint(m):
    p = (m.text or "").split(maxsplit=2); a = p[1].lower() if len(p) > 1 else ""
    if a in ("off", "اطفاء", "ايقاف"): maint_set(False); return reply(m, "✅ طفيت وضع الصيانة. البوت شغّال للجميع.")
    if a in ("on", "تشغيل"):
        maint_set(True, p[2] if len(p) > 2 else None); return reply(m, "🛠 وضع الصيانة <b>شغّال</b>. الطلاب ما يقدرون يستخدمون البوت ولا التطبيق، وانت والمشرفين تكدرون.\nلإيقافه: <code>/maint off</code>\nلتغيير الرسالة: <code>/maint on نص الرسالة</code>")
    reply(m, f"وضع الصيانة الآن: <b>{'شغّال 🛠' if maint_on() else 'مطفي ✅'}</b>\n<code>/maint on [رسالة]</code> للتشغيل\n<code>/maint off</code> للإيقاف")

# ── هدف الأعضاء لقنوات الاشتراك: يتوقف الاشتراك عن القناة لما تزيد بالعدد المحدد ──
_FS_GOAL_T = 0
def fsub_goal_text(c):
    if not c.get("goal"): return ""
    return f" — الهدف +{c['goal']} (الحالي +{max(0, c.get('gain') or 0)}، بقي {max(0, c['goal'] - (c.get('gain') or 0))})"

def _members_count(chat_id):
    f = getattr(bot, "get_chat_member_count", None) or getattr(bot, "get_chat_members_count", None)
    try: return int(f(chat_id)) if f else None
    except Exception as e:
        log.warning("members count %s: %s", chat_id, str(e)[:80]); return None

def fsub_goals_check():
    """يحدّث تقدّم كل قناة لها هدف، ويوقف الاشتراك عن التي بلغت هدفها ويخبر المالك. يرجع قائمة الموقوفة."""
    L = fsub_list(); done = []; touched = False
    for c in L:
        if not c.get("goal") or c.get("base") is None: continue
        cur = _members_count(c["id"])
        if cur is None: continue
        c["cur"] = cur; c["gain"] = cur - c["base"]; touched = True
        if c["gain"] >= c["goal"]: done.append(c)
    if touched: fsub_save([c for c in L if c not in done])
    for c in done:
        _books_notify(f"🎯 <b>{esc(c.get('name') or c['id'])}</b> وصلت هدفها (+{c['gain']} عضو من أصل +{c['goal']}).\nأوقفت الاشتراك الإجباري عنها.")
    return done

@bot.message_handler(commands=["fsub"])
@owner_only
@safe
def cmd_fsub(m):
    arg = _arg(m); L = fsub_list(); parts = arg.split()
    if arg.lower() in ("off", "clear", "ايقاف"):
        fsub_save([]); return reply(m, "✅ ألغيت الاشتراك الإجباري.")
    if arg.lower().startswith("remove "):
        ref = arg.split(None, 1)[1].strip().lstrip("@").lower()
        L2 = [c for c in L if str(c["id"]).lstrip("@").lower() != ref and str(c.get("name") or "").lower() != ref]; fsub_save(L2)
        return reply(m, "✅ انحذفت." if len(L2) != len(L) else "ما لقيتها بالقائمة.")
    if not arg:
        fsub_goals_check(); L = fsub_list()
        t = "🔒 <b>الاشتراك الإجباري</b>\n" + ("\n".join(f"• {esc(c.get('name') or c['id'])} (<code>{esc(str(c['id']))}</code>)" + fsub_goal_text(c) for c in L) if L else "مطفي")
        return reply(m, t + "\n\n<code>/fsub @channel</code> إضافة قناة (لازم البوت مشرف فيها)\n<code>/fsub @channel 500</code> إضافة مع هدف: يتوقف الاشتراك لما تزيد 500 عضو\n<code>/fsub goal @channel 500</code> تغيير الهدف (0 يلغيه)\n<code>/fsub remove @channel</code> حذف\n<code>/fsub off</code> إيقاف الكل\n\nهذي القنوات للتحقق من العضوية فقط، ما يقرأ البوت منها أي منشور.")
    goal_only = parts[0].lower() in ("goal", "هدف")
    toks = parts[1:] if goal_only else parts
    if not toks: return reply(m, "اكتب القناة، مثال: /fsub @channel 500")
    ref = toks[0]; goal = None
    if len(toks) > 1:
        if not toks[1].isdigit(): return reply(m, "الهدف لازم يكون رقم، مثال: /fsub @channel 500")
        goal = int(toks[1])
    if ref.lstrip("-").isdigit(): ref = int(ref)
    elif not ref.startswith("@"): ref = "@" + ref
    try: ch = bot.get_chat(ref)
    except Exception as e: return reply(m, f"❌ ما لقيت القناة: {esc(str(e)[:120])}")
    if goal_only:
        cur_c = next((c for c in L if c["id"] == ch.id), None)
        if not cur_c: return reply(m, "هذي القناة مو ضمن الاشتراك الإجباري، أضفها أولاً: /fsub @channel 500")
        if goal is None: return reply(m, "اكتب الهدف: /fsub goal @channel 500")
        cnt = _members_count(ch.id)
        if goal == 0: cur_c.pop("goal", None); cur_c.pop("base", None); cur_c.pop("gain", None)
        else:
            if cnt is None: return reply(m, "ما كدرت أقرأ عدد أعضاء القناة، تأكد أن البوت مشرف فيها.")
            cur_c.update(goal=goal, base=cnt, gain=0, cur=cnt)
        fsub_save(L); return reply(m, "✅ ألغيت الهدف." if goal == 0 else f"✅ الهدف: +{goal} عضو (العدد الحالي {cnt}).")
    r = role_of_id(ch.id)
    if r in ("books", "materials"): return reply(m, f"⚠️ هذي القناة معرّفة عندي كـ<b>{ROLE_NAMES[r]}</b>، ما أخلطها بالاشتراك الإجباري. استعمل قناة ثانية.")
    try: me = bot.get_me(); adm = bot.get_chat_member(ch.id, me.id).status in ("administrator", "creator")
    except Exception: adm = False
    if not adm: return reply(m, "⚠️ أضف البوت <b>مشرف</b> بالقناة أولاً (صلاحية بسيطة تكفي)، وبعدها أعد الأمر.")
    url = f"https://t.me/{ch.username}" if getattr(ch, "username", None) else ""
    if not url:
        try: url = bot.export_chat_invite_link(ch.id)
        except Exception: url = getattr(ch, "invite_link", "") or ""
    if not isinstance(url, str): url = ""
    item = {"id": ch.id, "name": ch.title or str(ch.id), "url": url}
    cnt = _members_count(ch.id)
    if goal:
        if cnt is None: return reply(m, "ما كدرت أقرأ عدد أعضاء القناة لأحسب الهدف، تأكد أن البوت مشرف فيها.")
        item.update(goal=goal, base=cnt, gain=0, cur=cnt)
    L = [c for c in L if c["id"] != ch.id]; L.append(item); fsub_save(L)
    reply(m, f"✅ صارت قناة <b>{esc(ch.title or '')}</b> اشتراك إجباري." + (f"\n🎯 الهدف: +{goal} عضو (الحالي {cnt})، ولما يتحقق أوقف الاشتراك عنها وأخبرك." if goal else "")
            + "\nالمشرفون والمالك مستثنون. ما يقرأ البوت منها أي منشور.")

@bot.message_handler(commands=["limit"])
@owner_only
@safe
def cmd_limit(m):
    p = (m.text or "").split()
    if len(p) == 1:
        return reply(m, f"🎚 <b>الحد اليومي</b>\nالأساسي الحالي: <b>{base_limit()}</b>\nمخصّصين: <b>{len(_ul_map())}</b>\n\n<code>/limit ID 150</code> حد لطالب\n<code>/limit ID off</code> يرجّعه للعادي\n<code>/limit all 100</code> الحد الأساسي للجميع\n<code>/limit ID</code> يعرض حد واستخدام الطالب")
    if p[1] == "all" and len(p) > 2 and p[2].isdigit():
        qcfg_set("base_limit", p[2]); _XC.pop("base", None); _LIM.clear(); return reply(m, f"✅ الحد الأساسي صار {p[2]} طلب باليوم.")
    if not p[1].isdigit(): return reply(m, "اكتب ID الطالب بعد /limit")
    t = int(p[1])
    if len(p) == 2: return reply(m, f"الطالب {t}: حدّه <b>{daily_limit_for(t)}</b> واستخدم اليوم <b>{db_usage_today(t)}</b>" + (" (مخصّص)" if t in _ul_map() else ""))
    if p[2].lower() in ("off", "reset", "حذف"): ulimit_set(t, None); return reply(m, f"✅ رجّعت حد {t} للعادي ({daily_limit_for(t)}).")
    if p[2].isdigit(): ulimit_set(t, int(p[2])); return reply(m, f"✅ حد الطالب {t} صار <b>{p[2]}</b> طلب باليوم.")
    reply(m, "الاستخدام: /limit ID رقم")

@bot.message_handler(commands=["exam"])
@safe
def cmd_exam(m):
    if m.chat.type != "private" or stale(m): return
    XSTATE.pop(m.from_user.id, None); db_upsert_user(m.from_user, "telegram_message")
    say(m.chat.id, exams_text(m.from_user.id), reply_markup=kb_exams(m.from_user.id))

@bot.message_handler(commands=["plan"])
@safe
def cmd_plan(m):
    if m.chat.type != "private" or stale(m): return
    say(m.chat.id, plan_text(m.from_user.id), reply_markup=kb_exams(m.from_user.id))

@bot.message_handler(commands=["week"])
@safe
def cmd_week(m):
    if m.chat.type != "private" or stale(m): return
    say(m.chat.id, week_text(m.from_user.id))

@bot.message_handler(commands=["cards"])
@safe
def cmd_cards(m):
    if m.chat.type != "private" or stale(m): return
    t, k = cards_view(m.from_user.id); say(m.chat.id, t, reply_markup=k)

@bot.message_handler(commands=["remind"])
@safe
def cmd_remind(m):
    if m.chat.type != "private" or stale(m): return
    uid = m.from_user.id; p = (m.text or "").split(maxsplit=1); a = (p[1].translate(_AD).strip() if len(p) > 1 else "")
    if a in ("off", "ايقاف", "إيقاف"): remind_set(uid, None); return reply(m, "✅ ألغيت التذكير اليومي.")
    mm = re.match(r"(\d{1,2})", a)
    if mm and 0 <= int(mm[1]) <= 23:
        h = int(mm[1]); remind_set(uid, h); return reply(m, f"⏰ تمام! أذكّرك كل يوم الساعة <b>{h}:00</b> بتوقيت بغداد إذا ما درست. لإلغائه: <code>/remind off</code>")
    cur = remind_get(uid)
    reply(m, "⏰ <b>تذكير الدراسة</b>\n" + (f"التذكير الحالي: كل يوم الساعة {cur}:00\n" if cur is not None else "ما عندك تذكير.\n") + "اكتب الساعة (0-23) بتوقيت بغداد، مثلاً:\n<code>/remind 17</code>\nوللإلغاء: <code>/remind off</code>")

@bot.message_handler(content_types=["text"], func=lambda m: m.chat.type == "private" and m.from_user.id in XSTATE and not (m.text or "").startswith("/"))
@safe
def on_exam_text(m):
    uid = m.from_user.id; st = XSTATE.get(uid) or {}; t = (m.text or "").strip(); step = st.get("step")
    if t in ("الغاء", "إلغاء", "cancel"): XSTATE.pop(uid, None); return reply(m, "تم الإلغاء.")
    if step == "cname":
        if len(t) < 2: return reply(m, "اكتب اسم الموعد (مثل: امتحان شهري، وزاري، نصف السنة).")
        st.update(step="cat", name=t[:40]); return reply(m, "ممتاز. هسه اكتب التاريخ والوقت بتوقيت بغداد، مثلاً:\n<code>15/6 9:30</code> أو <code>2027-06-15 08:00</code>\n(بدون وقت يعتبره الساعة 8 صباحاً)")
    if step == "cat":
        at = parse_when(t)
        if not at or at <= time.time(): return reply(m, "ما فهمت التاريخ أو هو بالماضي. اكتبه مثل: <code>15/6 9:30</code>")
        st.update(step="csub", at=at); return reply(m, "اكتب المادة (اختياري) مثل: فيزياء، حتى أرتّب لك خطة بيها. أو اكتب «لا».")
    if step == "csub":
        subj = "" if t in ("لا", "لا شكرا", "-", "بدون") else t[:30]
        cid, e = cd_add(uid, st["name"], st["at"], subj); XSTATE.pop(uid, None)
        if not cid: return reply(m, e)
        return say(m.chat.id, "انحفظ الموعد.\n\n" + exams_text(uid), reply_markup=kb_exams(uid))
    XSTATE.pop(uid, None)

def x_callback(c, d, chat_id, uid):
    p = d.split(":"); a = p[1] if len(p) > 1 else ""
    B = types.InlineKeyboardButton
    if a == "noop": return
    if a in ("up", "dn") and len(p) > 2 and p[2].isdigit(): return ans_feedback(c, chat_id, uid, int(p[2]), 1 if a == "up" else -1)
    if a in ("mo", "ex", "st") and len(p) > 2 and p[2].isdigit(): return ans_more(c, chat_id, uid, int(p[2]), a)
    if a == "cn":
        XSTATE[uid] = {"step": "cname"}
        return say(chat_id, "اكتب اسم الموعد، مثلاً: <b>امتحان شهري</b> أو <b>وزاري</b> أو <b>نصف السنة</b>\n(للإلغاء اكتب «الغاء»)")
    if a == "cx" and len(p) > 2 and p[2].isdigit():
        cd_del(uid, int(p[2])); return edit_msg(chat_id, c.message.message_id, exams_text(uid), kb_exams(uid))
    if a == "plan": return say(chat_id, plan_text(uid), reply_markup=kb_exams(uid))
    if a == "cd" and len(p) > 2 and p[2].isdigit():
        with db() as con: con.execute("DELETE FROM cards WHERE id=? AND user_id=?", (int(p[2]), uid))
        t, k = cards_view(uid); return edit_msg(chat_id, c.message.message_id, t, k)
    if a == "sv":
        h = db_history(uid, 0, 2)
        if len(h) < 2 or h[-1].get("role") != "assistant": return say(chat_id, "ما لقيت جواب أحفظه 🤔")
        q = next((x["content"] for x in reversed(h) if x["role"] == "user"), ""); ans = h[-1]["content"]
        def job():
            try:
                _, s = card_add(uid, q, ans)
                say(chat_id, "💾 انحفظت بطاقة المراجعة ✅\n\n" + f"<i>{esc(s[:300])}</i>\n\nشوفها بأي وقت: /cards")
            except Exception: log.exception("card"); say(chat_id, "❌ ما كدرت أحفظها، جرّب مرة ثانية.")
        code, key = claim(uid, "card")
        if code: return
        return submit(key, job)
    if a == "rx":
        ok, _ = check_daily(uid)
        if not ok: return say(chat_id, f"⚠️ وصلت حدّك اليومي ({daily_limit_for(uid)} طلب).")
        h = db_history(uid, 0, 4)
        if len(h) < 2: return say(chat_id, "اسأل سؤالاً أولاً 🙂")
        code, key = claim(uid, "chat")
        if code: refund_daily(uid); return say(chat_id, "⏳ لسا أجاوب على سؤالك السابق، انتظر لحظة.")
        def job():
            try:
                system = build_system(uid, "", "telegram", "", False)
                ans = llm(system, h[:-1] if h[-1]["role"] == "user" else h, "اشرح نفس الفكرة السابقة بطريقة ثانية مختلفة وأبسط وبخطوات قصيرة، ومن أمثلة المنهج العراقي فقط (لا أمثلة من الحياة اليومية).", max_tokens=1000)
                db_save_message(uid, "user", "[اشرحها بطريقة ثانية]", "telegram", 0); db_save_message(uid, "assistant", ans, "telegram", 0)
                send_answer(chat_id, ans, kb=kb_for(uid, "[اشرحها بطريقة ثانية]", ans))
            except Exception as e:
                STATS["errors"] += 1; refund_daily(uid); log.warning("rx: %s", e); say(chat_id, err_text(e, uid))
        return submit(key, job)

def split_questions(text):
    """يفصل الرسالة لأسئلة مستقلة: ترقيم (1. 2) س1:) أو علامات استفهام متعددة. يرجع [] إن كانت سؤالاً واحداً."""
    t = (text or "").strip()
    if len(t) < 30: return []
    pat = re.compile(r"(?m)^\s*(?:\(?\d{1,2}\s*[\.\)\-–:]|س\s*\d*\s*[:\.\)\-]|السؤال\s*\d*\s*[:\.\)\-]?)\s*")
    ms = list(pat.finditer(t)); parts = []
    if len(ms) >= 2:
        for i, mm in enumerate(ms):
            seg = t[mm.end(): ms[i + 1].start() if i + 1 < len(ms) else len(t)].strip()
            if len(seg) >= 6: parts.append(seg)
    else:
        segs = re.findall(r"[^؟?]+[؟?]", t)
        rest = re.sub(r"[^؟?]+[؟?]", "", t, count=0).strip()
        if len(segs) >= 2 and all(len(s.strip()) >= 12 for s in segs):
            parts = [s.strip() for s in segs]
            if rest: parts[-1] += " " + rest
    return parts[:6] if len(parts) >= 2 else []

def ask_multi(uid, question, subject, chat_id, channel, name, group, **kw):
    """كل سؤال يُفكَّر به ويُجاب وحده من المنهج، ثم تُجمع الأجوبة."""
    qs = split_questions(question)
    if not qs:
        _trace_event("question_split", "فحص تعدد الأسئلة", "skipped", "السؤال لا يحتاج إلى تقسيم.")
        return None
    _trace_event("question_split", "تقسيم الرسالة إلى أسئلة مستقلة", "ok", f"تم اكتشاف {len(qs)} أسئلة؛ سيُعالج كل واحد بمساره.")
    answers, allhits, seen, all_attempts = [], [], set(), []
    per = 900 if len(qs) <= 3 else 700
    for i, q in enumerate(qs, 1):
        _trace_part(i, len(qs))
        _trace_event("subquestion_start", f"بدء السؤال {i} من {len(qs)}", "running", q[:260], meta={"part": i, "total": len(qs)})
        a, h = _ask_one(uid, q, subject or guess_subject(q) or "", chat_id, channel, name, group, False, per, None,
                        kw.get("from_image", False), (i, len(qs)), nocache=kw.get("nocache", False),
                        history_before_id=kw.get("history_before_id"))
        _trace_event("subquestion_done", f"اكتمل السؤال {i} من {len(qs)}", "ok", "تم إنتاج جواب لهذا الجزء.", meta={"part": i, "total": len(qs)})
        for attempt in (getattr(_META, "v", {}) or {}).get("provider_attempts", []) or []:
            if isinstance(attempt, dict): all_attempts.append({**attempt, "part": i})
        answers.append(f"**❓ السؤال {i}:** {q[:140]}\n\n{a}")
        for x in h:
            if x["raw"] not in seen: seen.add(x["raw"]); allhits.append(x)
    _trace_part(None, None)
    _trace_event("multi_combine", "دمج إجابات الأسئلة", "ok", f"تم جمع إجابات {len(qs)} أجزاء في رد واحد.")
    ans = "\n\n━━━━━━━━━━\n\n".join(answers)
    if kw.get("save", True):
        src = "miniapp" if channel == "app" else "telegram"
        db_save_message(uid, "user", kw.get("shown") or question, src, chat_id); db_save_message(uid, "assistant", ans, src, chat_id)
    touch_activity(uid, 1)
    _META.v = {"kind": None, "q": question, "prov": getattr(_LAST, "v", ""), "subject": subject,
               "provider_attempts": all_attempts, "hits": [_hit_ref(h) for h in allhits[:6]]}
    return ans, allhits[:6]

def show_mat_choices(m, rows, head):
    """نتيجة وحدة: الرابط مباشرة. عدة نتائج: قائمة مرقّمة، والطالب يرسل الرقم فيجيه الرابط."""
    if len(rows) == 1: return reply(m, materials_text(rows, head), disable_web_page_preview=True)
    lines = [head + "\n<i>أرسل رقم الملزمة اللي تريدها 👇</i>\n"]
    for i, r in enumerate(rows, 1):
        lines.append(f"<b>{i}.</b> {esc(subj_name(subject_key(r['subject'])))} — {esc(mat_meta(r))}")
    PICK[m.from_user.id] = {"ids": [r["id"] for r in rows], "t": time.time()}
    reply(m, "\n".join(lines))

PICK = {}
@bot.message_handler(content_types=["text"], func=lambda m: m.chat.type == "private" and m.from_user.id in PICK and (m.text or "").translate(_AD).strip().isdigit())
@safe
def on_pick(m):
    uid = m.from_user.id; st = PICK.get(uid); n = int((m.text or "").translate(_AD).strip())
    if not st or time.time() - st["t"] > 900: PICK.pop(uid, None); return on_text(m)
    if not (1 <= n <= len(st["ids"])): return reply(m, f"اختر رقم من 1 إلى {len(st['ids'])}.")
    with db() as con: r = con.execute("SELECT id,title,subject,telegram_url,description,mkind,teacher,part,batch,mtype FROM materials WHERE id=? AND active=1", (st["ids"][n - 1],)).fetchone()
    if not r: return reply(m, "هذي الملزمة ما عادت موجودة.")
    reply(m, materials_text([dict(r)], "📎 تفضل الملزمة اللي اخترتها:"), disable_web_page_preview=True)


# ── تحكم المالك بأسعار المتجر (تُعدَّل القواميس مباشرة فتنطبق على كل شيء) ──
_BASE_PRICES = {}
def _pmult(k):
    try: return max(0, int((_price_ovr().get("misc:" + k)) if ("misc:" + k) in _price_ovr() else 100))
    except Exception: return 100
def _price_ovr():
    def f():
        try: return json.loads(qcfg("prices", "") or "{}")
        except Exception: return {}
    return _xcache("prices", f, 5) or {}
def prices_apply():
    ov = _price_ovr()
    if not _BASE_PRICES:
        for k, v in THEME_SHOP.items(): _BASE_PRICES["theme:" + k] = v[1]
        for k, v in STICKER_SHOP.items(): _BASE_PRICES["sticker:" + k] = v[1]
        for k, v in WORLD_ITEMS.items(): _BASE_PRICES["world:" + k] = v[4]
    for k, v in list(THEME_SHOP.items()):
        THEME_SHOP[k] = (v[0], int(ov.get("theme:" + k, _BASE_PRICES.get("theme:" + k, v[1]))))
    for k, v in list(STICKER_SHOP.items()):
        STICKER_SHOP[k] = (v[0], int(ov.get("sticker:" + k, _BASE_PRICES.get("sticker:" + k, v[1]))))
    for k, v in list(WORLD_ITEMS.items()):
        WORLD_ITEMS[k] = v[:4] + (int(ov.get("world:" + k, _BASE_PRICES.get("world:" + k, v[4]))),) + v[5:]
def prices_list():
    prices_apply(); ov = _price_ovr(); out = []
    for k, v in THEME_SHOP.items(): out.append({"id": "theme:" + k, "group": "الثيمات", "name": v[0], "price": v[1], "base": _BASE_PRICES["theme:" + k], "custom": ("theme:" + k) in ov})
    for k, v in STICKER_SHOP.items(): out.append({"id": "sticker:" + k, "group": "الملصقات", "name": v[0], "price": v[1], "base": _BASE_PRICES["sticker:" + k], "custom": ("sticker:" + k) in ov})
    cats = dict(WORLD_CATS)
    for k, v in WORLD_ITEMS.items(): out.append({"id": "world:" + k, "group": "العالم: " + cats.get(v[1], v[1]), "name": v[0], "price": v[4], "base": _BASE_PRICES["world:" + k], "custom": ("world:" + k) in ov})
    for k, n in (("land", "فتح أرض بالعالم"), ("plot", "فتح حقل بالمزرعة")):
        out.append({"id": "misc:" + k, "group": "نسب عامة (٪ من السعر الأصلي)", "name": n, "price": _pmult(k), "base": 100, "custom": ("misc:" + k) in ov})
    return out
def api_admin_prices(uid, user, body):
    if not is_owner(uid): return err("للمالك فقط", 403)
    if body.get("id"):
        ov = dict(_price_ovr()); i = str(body["id"])
        if body.get("reset"): ov.pop(i, None)
        else:
            try: p = int(body.get("price"))
            except (TypeError, ValueError): return err("سعر غير صالح")
            if not 0 <= p <= 1000000: return err("سعر غير صالح")
            ov[i] = p
        qcfg_set("prices", json.dumps(ov, ensure_ascii=False)); _XC.pop("prices", None); prices_apply()
    return {"items": prices_list()}

# ── واجهة التطبيق ──
def api_exams(uid, user, body):
    return {"events": [{"id": r["id"], "name": r["name"], "subj": r["subj"], "at": r["at"]} for r in cd_list(uid)], "exams": exams_of(uid), "plan": plan_of(uid), "remind": remind_get(uid), "now": time.time()}
def api_cd_set(uid, user, body):
    at = body.get("at")
    try: at = int(at)
    except (TypeError, ValueError): at = parse_when(str(body.get("when") or ""))
    if not at: return err("تاريخ غير صالح")
    if not _rate(("cd", uid), 30, 60): return err("بطّئ شوي", 429)
    cid, e = cd_add(uid, str(body.get("name") or ""), at, str(body.get("subj") or ""))
    if not cid: return err(e)
    return api_exams(uid, user, {})
def api_cd_del(uid, user, body):
    cd_del(uid, int(body.get("id") or 0)); return api_exams(uid, user, {})
def api_remind_set(uid, user, body):
    h = body.get("hour")
    if h in (None, ""): remind_set(uid, None)
    else:
        try: h = int(h)
        except (TypeError, ValueError): return err("ساعة غير صالحة")
        if not 0 <= h <= 23: return err("ساعة غير صالحة")
        remind_set(uid, h)
    return {"remind": remind_get(uid)}
def api_cards(uid, user, body): return {"cards": cards_of(uid, 60)}
def api_card_add(uid, user, body):
    q = str(body.get("q") or "").strip()[:300]; a = str(body.get("a") or "").strip()[:4000]
    if not q or not a: return err("بيانات ناقصة")
    if not _rate(("card", uid), 20, 60): return err("بطّئ شوي", 429)
    cid, s = card_add(uid, q, a); return {"id": cid, "a": s}
def api_card_del(uid, user, body):
    with db() as con: con.execute("DELETE FROM cards WHERE id=? AND user_id=?", (int(body.get("id") or 0), uid))
    return {"ok": True}
def api_week(uid, user, body): return week_stats(uid)
def api_maint_pub(uid, user, body): return {"on": maint_on()}
def api_admin_maint(uid, user, body):
    if not is_owner(uid): return err("للمالك فقط", 403)
    if "on" in body: maint_set(bool(body.get("on")), str(body.get("msg") or "")[:500] if body.get("msg") is not None else None)
    return {"on": maint_on(), "msg": qcfg("maint_msg", "")}
def api_admin_limit(uid, user, body):
    if not is_owner(uid): return err("للمالك فقط", 403)
    if "base" in body and str(body["base"]).isdigit(): qcfg_set("base_limit", str(int(body["base"]))); _XC.pop("base", None); _LIM.clear()
    t = body.get("user_id")
    if t is not None and str(t).lstrip("-").isdigit():
        t = int(t)
        if "lim" in body:
            if body.get("lim") in (None, "", "off"): ulimit_set(t, None)
            elif str(body["lim"]).isdigit(): ulimit_set(t, int(body["lim"]))
        return {"user_id": t, "limit": daily_limit_for(t), "used": db_usage_today(t), "custom": t in _ul_map(), "base": base_limit()}
    return {"base": base_limit(), "custom": [{"user_id": k, "lim": v} for k, v in _ul_map().items()]}


# ═══════════════════════════════════════════════════════════════════
#   أزرار الجواب (وضّح أكثر / مثال / خطوات / تقييم) + التحكم بالأستاذ من داخل البوت
# ═══════════════════════════════════════════════════════════════════
from collections import OrderedDict
ANS_MAP = OrderedDict(); _AML = threading.Lock(); _AID = itertools.count(1)

def ans_register(uid, question, ans):
    meta = dict(getattr(_META, "v", None) or {}); aid = next(_AID)
    with _AML:
        ANS_MAP[aid] = {**meta, "uid": uid, "q": (question or "")[:400], "a": (ans or "")[:3000], "t": time.time()}
        while len(ANS_MAP) > 300: ANS_MAP.popitem(last=False)
    return aid

def kb_for(uid, q, ans, group=False):
    meta = getattr(_META, "v", None) or {}
    if group or meta.get("kind") == "chat": return kb_answer()
    return kb_answer(ans_register(uid, q, ans), meta.get("kind"))

def ans_feedback(c, chat_id, uid, aid, rating):
    with _AML: meta = ANS_MAP.get(aid)
    if not meta or meta.get("uid") != uid: return say(chat_id, "هذا الجواب قديم، اسأل سؤالك من جديد 🙏")
    if not meta.get("rated"):
        meta["rated"] = rating
        try:
            with db() as con:
                con.execute("INSERT INTO answer_fb(user_id,subject,q,a,rating,prov,created_at) VALUES(?,?,?,?,?,?,?)",
                            (uid, meta.get("subject") or "", meta.get("q") or "", meta.get("a") or "", rating, meta.get("prov") or "", int(time.time())))
                if rating < 0 and meta.get("ck"): con.execute("DELETE FROM ans_cache WHERE h=?", (meta["ck"],))
        except Exception: log.exception("fb")
        if rating < 0:
            try: fbk_report(uid, meta)
            except Exception: log.exception("fbk")
    try: bot.edit_message_reply_markup(chat_id, c.message.message_id, reply_markup=kb_answer(aid, meta.get("kind"), meta.get("rated")))
    except Exception: pass

_MORE = {
    "mo": ("وضّح أكثر", "وضّح الجواب السابق بتفصيل أكبر (حتى 18 سطراً) وبنفس الترتيب والعناوين وبكلمات أبسط، من المنهج فقط ومن غير أمثلة خارجه، ولا تكرر الجواب حرفياً."),
    "st": ("خطوات الحل", "اكتب حل هذه المسألة بخطوات مرقّمة مفصّلة: كل خطوة فيها ماذا نفعل ولماذا ثم المعادلة بعد التعويض، ثم الناتج النهائي بوحدته. راجع الحساب."),
    "ex": ("مثال من الكتاب", "أعطني مثالاً محلولاً أو تطبيقاً على نفس الفكرة من «مقاطع الكتب» أعلاه فقط، وأشر لرقم المقطع. إن لم يوجد مثال فيها فقل «ما لقيت مثال بالكتب اللي عندي» ولا تخترع مثالاً."),
}
def ans_more(c, chat_id, uid, aid, mode):
    with _AML: meta = ANS_MAP.get(aid)
    if not meta or meta.get("uid") != uid: return say(chat_id, "هذا الجواب قديم، اسأل سؤالك من جديد 🙏")
    title, instr = _MORE[mode]
    subject = meta.get("subject") or ""
    ex_hits = []
    if mode == "ex":
        try: ex_hits = _relevant_hits(search_chunks((meta.get("q") or "")[:400], subject, 4, only_ct=("example",)))
        except Exception as e: log.warning("ex search: %s", e)
        if not ex_hits: return say(chat_id, "📖 ما لقيت مثالاً محلولاً بالكتب اللي عندي لهذا الموضوع.")
    ok, _ = check_daily(uid)
    if not ok: return say(chat_id, f"⚠️ وصلت حدّك اليومي ({daily_limit_for(uid)} طلب).")
    code, key = claim(uid, "chat")
    if code: refund_daily(uid); return say(chat_id, "⏳ لسا أجاوب على طلبك السابق، انتظر لحظة.")
    def job():
        try:
            system = build_system(uid, subject, "telegram", "", False, generic=True)
            hist = [{"role": "user", "content": meta.get("q") or ""}, {"role": "assistant", "content": meta.get("a") or ""}]
            ans = llm(system, hist, refs_block(ex_hits) + instr, max_tokens=1600, order=answer_order())
            _META.v = {"kind": meta.get("kind"), "q": meta.get("q") or "", "prov": getattr(_LAST, "v", ""), "subject": subject, "hits": [_hit_ref(h) for h in ex_hits]}
            db_save_message(uid, "user", f"[{title}]", "telegram", 0); db_save_message(uid, "assistant", ans, "telegram", 0)
            send_answer(chat_id, ans, hits=ex_hits if mode == "ex" else None, kb=kb_answer(ans_register(uid, meta.get("q") or "", ans), meta.get("kind")))
        except Exception as e:
            STATS["errors"] += 1; refund_daily(uid); log.warning("more: %s", e); say(chat_id, err_text(e, uid))
    return submit(key, job)


# ── تقييمات الطلبة ──
@bot.message_handler(commands=["fb"])
@owner_only
@safe
def cmd_fb(m):
    arg = _arg(m)
    if arg == "clear":
        with db() as con: con.execute("DELETE FROM answer_fb")
        return reply(m, "🧹 مسحت كل التقييمات.")
    since = int(time.time()) - 7 * 86400
    with db() as con:
        up = con.execute("SELECT COUNT(*) n FROM answer_fb WHERE rating>0 AND created_at>=?", (since,)).fetchone()["n"]
        dn = con.execute("SELECT COUNT(*) n FROM answer_fb WHERE rating<0 AND created_at>=?", (since,)).fetchone()["n"]
        rows = con.execute("SELECT subject,q,prov FROM answer_fb WHERE rating<0 ORDER BY id DESC LIMIT 10").fetchall()
    t = [f"📝 <b>تقييمات الأجوبة (آخر 7 أيام)</b>\n👍 {up}   👎 {dn}"]
    if rows:
        t.append("\n<b>آخر الأجوبة اللي ما عجبت الطلبة:</b>")
        for r in rows: t.append(f"• {esc(r['q'][:90])} <i>({esc(subj_name(r['subject']) if r['subject'] else '—')} · {esc(r['prov'] or '؟')})</i>")
        t.append("\nجرّب السؤال بـ <code>/ai test السؤال</code> بعد ما تعدّل التعليمات.")
    else: t.append("\nما اكو تقييمات سلبية لحد الآن 👌")
    reply(m, "\n".join(t))


# ═══════════════════════════════════════════════════════════════════
#   مدير مفاتيح الذكاء من داخل البوت  +  تبليغات الطلبة  +  مجموعة الاختبار
# ═══════════════════════════════════════════════════════════════════
KP = OrderedDict()
KP["groq"] = {"name": "Groq", "keys": GROQ_KEYS, "models": GROQ_MODELS, "kind": "oai", "base": GROQ_BASE, "get": "console.groq.com/keys",
              "note": "حصة مجانية لكل حساب، وهو أسرع مزوّد عندك."}
KP["gemini"] = {"name": "Gemini", "keys": GEMINI_KEYS, "models": None, "kind": "gemini", "get": "aistudio.google.com/apikey",
                "note": "الحصة على مستوى المشروع: مفاتيح نفس المشروع تشترك بنفس الحصة، فاجعل كل مفتاح من مشروع مختلف (Create API key in new project)."}
KP["mistral"] = {"name": "Mistral", "keys": MISTRAL_KEYS, "models": MISTRAL_MODELS, "kind": "oai", "base": MISTRAL_BASE, "get": "console.mistral.ai/api-keys",
                 "note": "فعّل خطة Experiment وتحقّق من رقم الهاتف وإلا المفتاح لا يعمل."}
KP["openrouter"] = {"name": "OpenRouter", "keys": OPENROUTER_KEYS, "models": OPENROUTER_MODELS, "kind": "openrouter", "base": OPENROUTER_BASE, "get": "openrouter.ai/keys",
                    "note": "موديلات :free فقط، وحدودها اليومية منخفضة."}
KP["qwen"] = {"name": "Qwen (Alibaba)", "keys": QWEN_KEYS, "models": QWEN_MODELS, "kind": "oai", "base": QWEN_BASE, "get": "modelstudio.console.alibabacloud.com",
              "note": "الرصيد المجاني ينتهي بعد 90 يوماً. فعّل خيار Free quota only حتى لا يُسحب منك مال."}
KP["cerebras"] = {"name": "Cerebras", "keys": CEREBRAS_KEYS, "models": CEREBRAS_MODELS, "kind": "oai", "base": CEREBRAS_BASE, "get": "cloud.cerebras.ai",
                  "note": "أسماء الموديلات المجانية تتغير، غيّرها بـ /keys models cerebras اسم1,اسم2"}
KEY_WAIT = {}; FB_WAIT = {}; _CARD_T = []; _QA = {"ok": False}

def qa_init():
    if _QA["ok"]: return
    try:
        with db() as con:
            con.execute("CREATE TABLE IF NOT EXISTS api_keys(id INTEGER PRIMARY KEY AUTOINCREMENT, prov TEXT NOT NULL, key TEXT NOT NULL UNIQUE, added_by INTEGER, added_at TEXT, active INTEGER NOT NULL DEFAULT 1)")
            con.execute("CREATE TABLE IF NOT EXISTS fixed_answers(fk TEXT PRIMARY KEY, subject TEXT DEFAULT '', q TEXT DEFAULT '', ans TEXT NOT NULL, created INTEGER NOT NULL)")
            con.execute("CREATE TABLE IF NOT EXISTS qa_cases(id INTEGER PRIMARY KEY AUTOINCREMENT, uid INTEGER, subject TEXT DEFAULT '', q TEXT NOT NULL, a TEXT NOT NULL DEFAULT '', prov TEXT DEFAULT '', hits TEXT NOT NULL DEFAULT '[]', ck TEXT DEFAULT '', fk TEXT DEFAULT '', label TEXT DEFAULT '', exp TEXT NOT NULL DEFAULT '[]', fixed TEXT DEFAULT '', created INTEGER NOT NULL, decided INTEGER NOT NULL DEFAULT 0)")
        _QA["ok"] = True
    except Exception: log.exception("qa_init")

def _hit_ref(h):
    return {
        "sid": h.get("sid"), "page": h.get("page"),
        # SQLite rowid identifies the exact retrieved chunk within this database snapshot.
        "chunk_rowid": h.get("chunk_rowid", h.get("rid")),
        "title": (h.get("title") or "")[:60], "kind": h.get("kind"),
        "raw": str(h.get("raw") or h.get("text") or "")[:700],
        "cov": h.get("cov"), "qn": h.get("qn"),
        "topic_score": h.get("topic_score"),
    }

def fixed_get(fk):
    if not fk: return None
    try:
        with db() as con: r = con.execute("SELECT ans FROM fixed_answers WHERE fk=?", (fk,)).fetchone()
        return r["ans"] if r else None
    except Exception: return None

def keys_load():
    qa_init()
    n = 0
    try:
        with db() as con: rows = con.execute("SELECT prov,key FROM api_keys WHERE active=1 ORDER BY id").fetchall()
        for r in rows:
            p = KP.get(r["prov"])
            if p and r["key"] not in p["keys"]: p["keys"].append(r["key"]); n += 1
        for name, p in KP.items():
            if p["models"] is not None:
                ov = qcfg("models_" + name, "")
                if ov: p["models"][:] = [x.strip() for x in ov.split(",") if x.strip()]
        globals()["GROQ_KEY"] = GROQ_KEYS[0] if GROQ_KEYS else ""
    except Exception: log.exception("keys_load")
    if n: log.info("🔑 حمّلت %d مفتاحاً محفوظاً من قاعدة البيانات", n)

def _mask(k): return (k[:4] + "…" + k[-4:]) if len(k) > 10 else "…"

def key_check(prov, key):
    """فحص المفتاح بطلب خفيف لا يصرف من الحصة. يرجع (ok|limited|invalid|error|net, رسالة)."""
    p = KP[prov]
    try:
        if p["kind"] == "gemini":
            r = requests.get("https://generativelanguage.googleapis.com/v1beta/models?pageSize=1", headers={"x-goog-api-key": key}, timeout=15)
        elif p["kind"] == "openrouter":
            r = requests.get(p["base"] + "/auth/key", headers={"Authorization": "Bearer " + key}, timeout=15)
        else:
            r = requests.get(p["base"] + "/models", headers={"Authorization": "Bearer " + key}, timeout=15)
            if r.status_code in (404, 405) and p["models"]:        # بعض المزوّدين بلا قائمة موديلات: نجرّب طلب ردّ بتوكن واحد
                r = requests.post(p["base"] + "/chat/completions", headers={"Authorization": "Bearer " + key},
                                  json={"model": p["models"][0], "messages": [{"role": "user", "content": "hi"}], "max_tokens": 1}, timeout=20)
    except Exception as e:
        return "net", (type(e).__name__ + ": " + str(e))[:300]
    if r.status_code == 200: return "ok", ""
    body = (r.text or "")[:200].replace("\n", " ")
    if r.status_code in (401, 403): return "invalid", "HTTP %d %s" % (r.status_code, body)
    if r.status_code == 429: return "limited", "HTTP 429"
    return "error", "HTTP %d %s" % (r.status_code, body)

def _brk_clear(name):
    for k in [k for k in list(_BRK) if k.startswith(name + ":") or (name == "gemini" and k.startswith("gem"))]: _BRK.pop(k, None)

def keys_add(uid, prov, text):
    p = KP[prov]; toks = list(dict.fromkeys(re.findall(r"[A-Za-z0-9_\-\.]{16,}", text or "")))[:25]
    if not toks: return ["⚠️ ما لقيت مفتاحاً بالرسالة."]
    out = []; todo = []
    for kk in toks:
        if kk in p["keys"]: out.append("⏭ <code>%s</code> موجود مسبقاً" % _mask(kk))
        else: todo.append(kk)
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=5) as ex: res = list(ex.map(lambda kk: key_check(prov, kk), todo))
    added = 0
    for kk, (st, msg) in zip(todo, res):
        if st in ("ok", "limited"):
            try:
                with db() as con: con.execute("INSERT OR IGNORE INTO api_keys(prov,key,added_by,added_at) VALUES(?,?,?,?)", (prov, kk, int(uid), now_iso()))
            except Exception: log.exception("key save"); out.append("⚠️ <code>%s</code> ما انحفظ بقاعدة البيانات" % _mask(kk)); continue
            p["keys"].append(kk); added += 1
            out.append("✅ <code>%s</code> أُضيف%s" % (_mask(kk), " (صالح، لكن حصته ممتلئة الآن)" if st == "limited" else ""))
        elif st == "invalid": out.append("❌ <code>%s</code> مرفوض: <code>%s</code>" % (_mask(kk), esc(msg)))
        elif st == "net": out.append("🌐 <code>%s</code> ما قدرت أصل للمزوّد: <code>%s</code>" % (_mask(kk), esc(msg)))
        else: out.append("⚠️ <code>%s</code> ما تأكدت منه: <code>%s</code>" % (_mask(kk), esc(msg)))
    if prov == "groq": globals()["GROQ_KEY"] = GROQ_KEYS[0] if GROQ_KEYS else ""
    if added: _brk_clear(prov)
    return ["🔑 <b>النتيجة:</b> أُضيف %d من %d" % (added, len(toks))] + out

def keys_home():
    B = types.InlineKeyboardButton; k = types.InlineKeyboardMarkup(row_width=2)
    t = ["🔑 <b>مفاتيح الذكاء</b>", "━━━━━━━━━━━━━━━━"] + ["• %s: <b>%d</b> مفتاح" % (p["name"], len(p["keys"])) for p in KP.values()]
    t.append("\nاختر المزوّد لإضافة مفتاح أو فحصه أو حذفه. تنطبق التغييرات فوراً بدون إعادة تشغيل.")
    k.add(*[B(p["name"], callback_data="ky:p:" + n) for n, p in KP.items()])
    return "\n".join(t), k

def _key_rows(name):
    with db() as con: return {r["key"]: r["id"] for r in con.execute("SELECT id,key FROM api_keys WHERE prov=? AND active=1", (name,))}

def keys_prov(name):
    p = KP[name]; B = types.InlineKeyboardButton; rows = _key_rows(name)
    t = ["🔑 <b>%s</b> — %d مفتاح" % (esc(p["name"]), len(p["keys"])), "━━━━━━━━━━━━━━━━"]
    for i, kk in enumerate(p["keys"], 1): t.append("%d. <code>%s</code> %s" % (i, _mask(kk), "(من البوت)" if kk in rows else "(من env)"))
    if not p["keys"]: t.append("لا مفاتيح بعد.")
    if p["models"]: t.append("\nالموديلات: <code>%s</code>" % esc(",".join(p["models"])))
    t.append("\n💡 " + esc(p["note"])); t.append("المفتاح من: " + p["get"])
    k = types.InlineKeyboardMarkup(row_width=2)
    k.add(B("➕ إضافة مفاتيح", callback_data="ky:a:" + name), B("🧪 فحص الكل", callback_data="ky:t:" + name))
    dels = [B("🗑 %d" % i, callback_data="ky:d:%d" % rows[kk]) for i, kk in enumerate(p["keys"], 1) if kk in rows]
    for i in range(0, len(dels), 4): k.row(*dels[i:i + 4])
    k.add(B("⬅️ رجوع", callback_data="ky:h"))
    return "\n".join(t), k

def keys_callback(c, d, chat_id):
    p = d.split(":"); a = p[1] if len(p) > 1 else ""; mid = c.message.message_id; uid = c.from_user.id; B = types.InlineKeyboardButton
    ed = lambda text, kb=None: edit_msg(chat_id, mid, text, kb)
    back = lambda n: types.InlineKeyboardMarkup([[B("⬅️ رجوع", callback_data="ky:p:" + n)]])
    if a == "h": KEY_WAIT.pop(uid, None); return ed(*keys_home())
    name = p[2] if len(p) > 2 else ""
    if a == "p" and name in KP: KEY_WAIT.pop(uid, None); return ed(*keys_prov(name))
    if a == "a" and name in KP:
        KEY_WAIT[uid] = {"prov": name, "t": time.time()}
        return ed("➕ <b>إضافة مفاتيح %s</b>\nأرسل المفتاح الآن (أو عدة مفاتيح، كل واحد بسطر). أفحصه أولاً، وأحذف رسالتك بعدها حتى ما يبقى المفتاح بالمحادثة.\nللإلغاء اكتب /cancel" % esc(KP[name]["name"]), back(name))
    if a == "t" and name in KP:
        ed("🧪 أفحص مفاتيح %s…" % esc(KP[name]["name"]))
        ks = list(KP[name]["keys"])
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=5) as ex: res = list(ex.map(lambda kk: key_check(name, kk), ks))
        ico = {"ok": "✅", "limited": "⏳", "invalid": "❌", "error": "⚠️", "net": "🌐"}
        t = ["🧪 <b>فحص %s</b>" % esc(KP[name]["name"]), "━━━━━━━━━━━━━━━━"]
        for i, (kk, (st, msg)) in enumerate(zip(ks, res), 1): t.append("%d. <code>%s</code> %s %s" % (i, _mask(kk), ico.get(st, "?"), esc(msg[:160]) if msg else ""))
        if not ks: t.append("لا مفاتيح.")
        t.append("\n✅ يعمل · ⏳ صالح والحصة ممتلئة · ❌ مرفوض · 🌐 مشكلة اتصال بالمزوّد")
        return ed("\n".join(t), back(name))
    if a in ("d", "dy") and len(p) > 2 and p[2].isdigit():
        with db() as con: r = con.execute("SELECT id,prov,key FROM api_keys WHERE id=?", (int(p[2]),)).fetchone()
        if not r or r["prov"] not in KP: return ed(*keys_home())
        pn = r["prov"]
        if a == "d":
            return ed("🗑 تحذف المفتاح <code>%s</code> من %s؟" % (_mask(r["key"]), esc(KP[pn]["name"])),
                      types.InlineKeyboardMarkup([[B("✅ نعم احذف", callback_data="ky:dy:%d" % r["id"]), B("إلغاء", callback_data="ky:p:" + pn)]]))
        with db() as con: con.execute("DELETE FROM api_keys WHERE id=?", (r["id"],))
        try: KP[pn]["keys"].remove(r["key"])
        except ValueError: pass
        if pn == "groq": globals()["GROQ_KEY"] = GROQ_KEYS[0] if GROQ_KEYS else ""
        _brk_clear(pn)
        return ed(*keys_prov(pn))

@bot.message_handler(commands=["keys"])
@owner_only
@safe
def cmd_keys(m):
    arg = _arg(m)
    if arg.startswith("models"):
        parts = arg.split(None, 2)
        if len(parts) < 3 or parts[1] not in KP or KP[parts[1]]["models"] is None:
            return reply(m, "الصيغة: <code>/keys models qwen qwen-plus,qwen-turbo</code>\nالمزوّدات: " + ", ".join(n for n, p in KP.items() if p["models"] is not None))
        ms = [x.strip() for x in parts[2].split(",") if x.strip()]
        if not ms: return reply(m, "اكتب اسم موديل واحد على الأقل.")
        KP[parts[1]]["models"][:] = ms; qcfg_set("models_" + parts[1], ",".join(ms))
        for x in list(DEAD_MODELS):
            if x[0] == parts[1]: DEAD_MODELS.discard(x)
        _brk_clear(parts[1])
        return reply(m, "✅ موديلات %s الآن: <code>%s</code>" % (esc(KP[parts[1]]["name"]), esc(",".join(ms))))
    t, k = keys_home(); reply(m, t, reply_markup=k)

@bot.message_handler(content_types=["text"], func=lambda m: m.chat.type == "private" and m.from_user.id in KEY_WAIT and not (m.text or "").startswith("/"))
@safe
def key_text(m):
    uid = m.from_user.id; st = KEY_WAIT.pop(uid, None)
    if not st or not is_owner(uid): return
    try: bot.delete_message(m.chat.id, m.message_id)
    except Exception: pass
    if time.time() - st["t"] > 900: return say(m.chat.id, "انتهت المهلة، افتح /keys من جديد.")
    lines = keys_add(uid, st["prov"], m.text or "")
    t, k = keys_prov(st["prov"])
    say(m.chat.id, "\n".join(lines) + "\n\n" + t, reply_markup=k)

# ── تبليغات الطلبة 👎 → كارت للمالك → مجموعة اختبار ──
FB_LABELS = {"good": "✅ الجواب صحيح", "bad_retrieval": "🔎 البحث جاب صفحة غلط", "bad_model": "🤖 الموديل أخطأ", "ocr_error": "📷 خطأ OCR/نص الكتاب",
             "out_of_scope": "🚫 خارج المنهج", "fixed": "✍️ جواب مصحّح ومثبّت", "ignore": "🗑 تُجوهل"}

def fbk_card(cid):
    with db() as con: r = con.execute("SELECT * FROM qa_cases WHERE id=?", (cid,)).fetchone()
    if not r: return "الحالة غير موجودة.", None
    B = types.InlineKeyboardButton; hits = json.loads(r["hits"] or "[]")
    t = ["👎 <b>تبليغ طالب #%d</b>" % cid,
         "المادة: %s · المزوّد: <code>%s</code>" % (esc(subj_name(r["subject"]) if r["subject"] else "—"), esc(r["prov"] or "؟")),
         "", "❓ <b>السؤال</b>", esc(r["q"][:300]), "", "💬 <b>الجواب</b>", esc(r["a"][:700]) + ("…" if len(r["a"]) > 700 else ""), "", "📚 <b>المقاطع المستخدمة</b>"]
    if hits:
        for h in hits[:6]: t.append("• %s — ص%s" % (esc(h.get("title") or "؟"), h.get("page") or "؟"))
    else: t.append("(لا مقاطع: الجواب من معرفة الموديل)")
    if r["label"]: t.append("\n🏷 <b>الحكم:</b> " + FB_LABELS.get(r["label"], r["label"]))
    k = types.InlineKeyboardMarkup(row_width=2)
    if not r["decided"]:
        k.add(B("✅ الجواب صحيح", callback_data="fbk:%d:ok" % cid), B("🔎 بحث غلط", callback_data="fbk:%d:rt" % cid))
        k.add(B("🤖 الموديل غلط", callback_data="fbk:%d:md" % cid), B("📷 خطأ OCR", callback_data="fbk:%d:ocr" % cid))
        k.add(B("🚫 خارج المنهج", callback_data="fbk:%d:out" % cid), B("✍️ صحّح الجواب", callback_data="fbk:%d:fix" % cid))
        k.add(B("🗑 تجاهل", callback_data="fbk:%d:ig" % cid))
    return "\n".join(t)[:3900], k

def fbk_report(uid, meta):
    qa_init()
    with db() as con:
        cur = con.execute("INSERT INTO qa_cases(uid,subject,q,a,prov,hits,ck,fk,created) VALUES(?,?,?,?,?,?,?,?,?)",
                          (int(uid), meta.get("subject") or "", (meta.get("q") or "")[:400], (meta.get("a") or "")[:3000], meta.get("prov") or "",
                           json.dumps(meta.get("hits") or [], ensure_ascii=False), meta.get("ck") or "", meta.get("fk") or "", int(time.time())))
        cid = cur.lastrowid
    now = time.time(); _CARD_T[:] = [x for x in _CARD_T if now - x < 600]
    if len(_CARD_T) >= 6:
        notify_owner("fbk_flood", "📥 تبليغات الطلبة كثيرة الآن. حفظتها كلها بدون كروت، شوفها بـ /cases", 1800); return cid
    _CARD_T.append(now)
    t, k = fbk_card(cid)
    for o in list(OWNER_IDS):
        try: say(o, t, reply_markup=k)
        except Exception: pass
    return cid

def fbk_callback(c, d, chat_id):
    p = d.split(":")
    if len(p) < 3 or not p[1].isdigit(): return
    cid = int(p[1]); act = p[2]; uid = c.from_user.id; mid = c.message.message_id; qa_init()
    with db() as con: r = con.execute("SELECT * FROM qa_cases WHERE id=?", (cid,)).fetchone()
    if not r: return say(chat_id, "الحالة غير موجودة.")
    if act == "open": t, k = fbk_card(cid); return say(chat_id, t, reply_markup=k)
    if r["decided"] and act != "fix": return
    labs = {"ok": "good", "rt": "bad_retrieval", "md": "bad_model", "ocr": "ocr_error", "out": "out_of_scope", "ig": "ignore"}
    if act in labs:
        lab = labs[act]; exp = r["hits"] if lab == "good" else r["exp"]
        with db() as con: con.execute("UPDATE qa_cases SET label=?, exp=?, decided=1 WHERE id=?", (lab, exp, cid))
        if act == "rt":
            FB_WAIT[uid] = {"case": cid, "step": "page", "t": time.time()}
            say(chat_id, "🔎 اكتب رقم الصفحة الصحيحة <b>بنفس الكتاب</b> (مثلاً 45) حتى أقيس البحث عليها لاحقاً، أو 0 للتخطي.")
        if act == "ig":
            try: return bot.delete_message(chat_id, mid)
            except Exception: pass
        t, k = fbk_card(cid); return edit_msg(chat_id, mid, t, k)
    if act == "fix":
        if not r["fk"]: return say(chat_id, "هذا النوع من الأسئلة (متابعة أو صورة أو دردشة) ما يتثبّت له جواب.")
        FB_WAIT[uid] = {"case": cid, "step": "fix", "t": time.time()}
        return say(chat_id, "✍️ أرسل الجواب الصحيح كنص. راح يُعطى للطلبة مباشرة عند نفس السؤال (بنفس الصياغة تقريباً)، ويتقدم على الموديل.")

@bot.message_handler(content_types=["text"], func=lambda m: m.chat.type == "private" and m.from_user.id in FB_WAIT and not (m.text or "").startswith("/"))
@safe
def fb_text(m):
    uid = m.from_user.id; st = FB_WAIT.pop(uid, None)
    if not st or not is_owner(uid) or time.time() - st["t"] > 900: return
    cid = st["case"]
    with db() as con: r = con.execute("SELECT * FROM qa_cases WHERE id=?", (cid,)).fetchone()
    if not r: return
    txt = (m.text or "").translate(_AD).strip()
    if st["step"] == "page":
        if not txt.isdigit() or int(txt) <= 0: return reply(m, "تمام، تخطّيت رقم الصفحة.")
        sid = next((h.get("sid") for h in json.loads(r["hits"] or "[]") if h.get("sid") is not None), None)
        if sid is None: return reply(m, "ما استُخدم كتاب بهذا الجواب فما أقدر أربط الصفحة بمصدر.")
        with db() as con: con.execute("UPDATE qa_cases SET exp=? WHERE id=?", (json.dumps([{"sid": sid, "page": int(txt)}]), cid))
        return reply(m, "✅ سجّلت: الصفحة الصحيحة %s. تدخل بقياس /eval." % txt)
    if st["step"] == "fix":
        if len(txt) < 5: return reply(m, "الجواب قصير جداً، أعد المحاولة من الكارت.")
        with db() as con:
            con.execute("UPDATE qa_cases SET fixed=?, label='fixed', decided=1 WHERE id=?", (txt[:3500], cid))
            con.execute("INSERT OR REPLACE INTO fixed_answers(fk,subject,q,ans,created) VALUES(?,?,?,?,?)", (r["fk"], r["subject"] or "", r["q"][:300], txt[:3500], int(time.time())))
            if r["ck"]: con.execute("DELETE FROM ans_cache WHERE h=?", (r["ck"],))
        return reply(m, "✅ ثبّتُّ الجواب. أي طالب يسأل نفس السؤال راح ياخذه مباشرة.")

@bot.message_handler(commands=["cases"])
@owner_only
@safe
def cmd_cases(m):
    qa_init(); B = types.InlineKeyboardButton
    with db() as con:
        cnt = con.execute("SELECT COALESCE(NULLIF(label,''),'جديد') l, COUNT(*) n FROM qa_cases GROUP BY l").fetchall()
        rows = con.execute("SELECT id,q FROM qa_cases WHERE decided=0 ORDER BY id DESC LIMIT 8").fetchall()
    t = ["📥 <b>تبليغات الطلبة</b>", "━━━━━━━━━━━━━━━━"]
    t += ["• %s: <b>%d</b>" % (FB_LABELS.get(r["l"], r["l"]), r["n"]) for r in cnt] or ["ما اكو حالات بعد 👌"]
    k = types.InlineKeyboardMarkup(row_width=1)
    if rows:
        t.append("\n<b>بانتظار حكمك:</b>")
        for r in rows: k.add(B("#%d · %s" % (r["id"], r["q"][:40]), callback_data="fbk:%d:open" % r["id"]))
    reply(m, "\n".join(t), reply_markup=k)

def eval_run():
    qa_init()
    with db() as con: rows = con.execute("SELECT * FROM qa_cases WHERE label IN ('good','bad_retrieval') AND exp!='[]' ORDER BY id DESC LIMIT 300").fetchall()
    tot = ok = 0; fails = []
    for r in rows:
        try: exp = {(int(e["sid"]), int(e["page"])) for e in json.loads(r["exp"] or "[]") if e.get("sid") is not None and e.get("page") is not None}
        except Exception: exp = set()
        if not exp: continue
        tot += 1
        try: got = search_chunks(r["q"][:400], r["subject"] or "", 5)
        except Exception: got = []
        keys = set()
        for h in got:
            try: keys.add((int(h.get("sid")), int(h.get("page"))))
            except (TypeError, ValueError): pass
        if keys & exp: ok += 1
        else: fails.append(r)
    return tot, ok, fails

@bot.message_handler(commands=["eval"])
@owner_only
@safe
def cmd_eval(m):
    tot, ok, fails = eval_run()
    if not tot: return reply(m, "📏 ما عندي حالات فيها صفحة صحيحة بعد. بكارت التبليغ اضغط «✅ الجواب صحيح» (تُسجَّل مقاطعه كصحيحة) أو «🔎 بحث غلط» ثم اكتب الصفحة الصحيحة.")
    pct = 100.0 * ok / tot; prev = qcfg("eval_last", "")
    t = ["📏 <b>قياس جودة البحث</b>", "━━━━━━━━━━━━━━━━", "نجح البحث بإيجاد الصفحة الصحيحة ضمن أول 5 نتائج: <b>%d من %d</b> (%.0f%%)" % (ok, tot, pct)]
    try:
        po, pt = [int(x) for x in prev.split("/")]
        if pt: t.append("السابق: %d من %d (%.0f%%) → %s" % (po, pt, 100.0 * po / pt, "تحسّن 📈" if pct > 100.0 * po / pt + 0.5 else ("تراجع 📉" if pct < 100.0 * po / pt - 0.5 else "ثابت")))
    except Exception: pass
    qcfg_set("eval_last", "%d/%d" % (ok, tot))
    if fails:
        t.append("\n<b>حالات فشل البحث:</b>")
        for r in fails[:8]: t.append("• #%d %s" % (r["id"], esc(r["q"][:70])))
    reply(m, "\n".join(t))

# ── أوامر العقل للمالك: /fixbook و /brain ──
@bot.message_handler(commands=["fixbook"])
@owner_only
@safe
def cmd_fixbook(m):
    arg = _arg(m)
    with db() as con: rows = con.execute("SELECT id,title,chunks FROM sources ORDER BY id").fetchall()
    if not arg.isdigit() or int(arg) not in {r["id"] for r in rows}:
        return reply(m, "🔧 <b>إصلاح كتاب موجود</b>\nالصيغة: <code>/fixbook رقم_المصدر</code> ثم أرسل <b>ملف القاموس (.txt)</b> (الأفضل، حجمه صغير) أو الـ PDF الأصلي.\n\n" + "\n".join("• <code>%d</code> %s (%d مقطع)" % (r["id"], esc(r["title"][:40]), r["chunks"]) for r in rows))
    FIX_WAIT[m.from_user.id] = int(arg)
    reply(m, "📎 أرسل الآن ملف قاموس الكتاب (.txt) الذي طلّعه make_vocab.py، أو الـ PDF الأصلي. أصلح مقاطعه الموجودة بدون حذف ولا OCR ولا استهلاك مفاتيح. للإلغاء: /cancel")

@bot.message_handler(commands=["brain"])
@owner_only
@safe
def cmd_brain(m):
    meta_init(); meta_fill()
    with db() as con: rows = con.execute("SELECT id,title,subject,chunks,pages FROM sources ORDER BY id").fetchall()
    t = ["🧠 <b>حالة المعرفة</b>", "━━━━━━━━━━━━━━━━"]
    for r in rows: t.append("• <b>%s</b> (<code>%d</code>) — %d صفحة · %d مقطع\n   %s" % (esc(r["title"][:34]), r["id"], r["pages"] or 0, r["chunks"] or 0, ctype_summary(r["id"]) or "بلا وسوم بعد"))
    have = {r["subject"] for r in rows}
    miss = [subj_name(k) for k in SUBJECTS if k != "general" and k not in have]
    if miss: t.append("\n⚠️ مواد بلا كتب: " + "، ".join(miss))
    t.append("\n/fixbook إصلاح كتاب موجود · /eval قياس جودة البحث")
    reply(m, "\n".join(t))

# ── التحكم بالأستاذ من داخل البوت (للمالك فقط) ──
CFG_NAMES = {"ans_mode": "وضع الإجابة", "show_src": "إظهار المصادر", "stream_on": "البثّ التدريجي", "sys_rules": "قواعد الأستاذ", "len_mode": "طول الجواب", "base_limit": "الحد اليومي", "cache_on": "كاش الأسئلة", "llm_order": "ترتيب المزوّدين", "sys_base": "البرومبت الأساسي"}
PENDING_AI = {}
AI_HELP = ("🧠 <b>التحكم بالأستاذ</b>\n━━━━━━━━━━━━━━━━\n"
           "اكتب <code>/ai</code> وبعدها طلبك بالكلام العادي، مثلاً:\n"
           "• <code>/ai خلي الأجوبة أقصر</code>\n• <code>/ai أضف قاعدة: لا تستعمل كلمة (ببساطة)</code>\n• <code>/ai الحد اليومي 100</code>\n\n"
           "راح أفهمه وأعرضه عليك، وما ينطبق إلا بعد زر ✅.\n\n"
           "<b>أوامر مباشرة (تنطبق فوراً):</b>\n"
           "/ai status — الحالة ومنو أجاب\n/ai rules — القواعد الحالية\n/ai rule نص — أضف قاعدة\n/ai unrule رقم — احذف قاعدة\n"
           "/ai len short|normal|detailed — طول الجواب\n/ai order gemini,groq,mistral,openrouter — ترتيب المزوّدين\n/ai cache on|off — كاش الأسئلة\n"
           "/ai mode flex|strict — الكتب أولوية، وعند عدم وجود مقطع يجيب الأستاذ من المعرفة الموثوقة مع توضيح ذلك\n/ai sources on|off — إظهار سطر المصادر\n/ai stream on|off — البثّ التدريجي للجواب\n"
           "/ai test سؤال — جرّب جواباً بدون ما يتسجل\n/ai getprompt — اعرض البرومبت الأساسي\n/ai setprompt نص — بدّل البرومبت كله\n/ai resetprompt — رجّع الأصلي\n"
           "/ai undo — تراجع عن آخر تغيير\n\n/keys — إدارة مفاتيح الذكاء (إضافة/فحص/حذف)\n/cases — تبليغات الطلبة 👎\n/eval — قياس جودة البحث على حالاتك\n/brain — حالة المعرفة (الكتب وأنواع مقاطعها)\n/fixbook — إصلاح كتاب موجود بقاموس من ملفه الأصلي")

def cfg_set(k, v, uid=0):
    old = qcfg(k, "")
    with db() as con: con.execute("INSERT INTO cfg_hist(k,old,new,at,by) VALUES(?,?,?,?,?)", (k, old, str(v), int(time.time()), int(uid)))
    qcfg_set(k, v); _XC.pop(k, None); _XC.pop("base", None); _LIM.clear()

def cfg_undo():
    with db() as con:
        r = con.execute("SELECT id,k,old FROM cfg_hist WHERE undone=0 ORDER BY id DESC LIMIT 1").fetchone()
        if not r: return None
        con.execute("UPDATE cfg_hist SET undone=1 WHERE id=?", (r["id"],))
    qcfg_set(r["k"], r["old"]); _XC.clear(); _LIM.clear()
    return r["k"]

def _tobool(x):
    if isinstance(x, str): return x.strip().lower() in ("true", "1", "on", "yes", "نعم", "تشغيل", "شغل")
    return bool(x)

def ai_valid(a):
    if not isinstance(a, dict): return None
    op = a.get("op")
    if op == "add_rule":
        t = re.sub(r"\s+", " ", str(a.get("text") or "")).strip(" -•*")[:200]
        return {"op": op, "text": t} if len(t) >= 4 else None
    if op == "remove_rule":
        try: n = int(a.get("n"))
        except (TypeError, ValueError): return None
        return {"op": op, "n": n} if 1 <= n <= 12 else None
    if op in ("clear_rules", "reset_prompt"): return {"op": op}
    if op == "answer_length": return {"op": op, "mode": a.get("mode")} if a.get("mode") in LEN_MODES else None
    if op == "set_limit":
        try: v = int(a.get("value"))
        except (TypeError, ValueError): return None
        return {"op": op, "value": v} if 1 <= v <= 2000 else None
    if op == "maint": return {"op": op, "on": _tobool(a.get("on")), "msg": str(a.get("msg") or "")[:500]}
    if op == "cache": return {"op": op, "on": _tobool(a.get("on"))}
    if op == "answer_mode": return {"op": op, "mode": a.get("mode")} if a.get("mode") in ("flex", "strict") else None
    if op in ("show_sources", "stream"): return {"op": op, "on": _tobool(a.get("on"))}
    if op == "order":
        v = a.get("value")
        if isinstance(v, str): v = v.split(",")
        if not isinstance(v, list) or not [x for x in v if str(x).strip().lower() in _PROV_NAMES]: return None
        return {"op": op, "value": _order_list(",".join(str(x) for x in v), ANS_ORDER_DEF)[:4]}
    return None

def ai_desc(a):
    op = a["op"]
    if op == "add_rule": return "أضيف قاعدة للأستاذ: «" + a["text"] + "»"
    if op == "remove_rule": return f"أحذف القاعدة رقم {a['n']}"
    if op == "clear_rules": return "أمسح كل القواعد الإضافية"
    if op == "reset_prompt": return "أرجّع البرومبت الأساسي للأصلي"
    if op == "answer_length": return "أخلي طول الجواب: " + {"short": "قصير جداً", "normal": "عادي", "detailed": "مفصّل"}[a["mode"]]
    if op == "set_limit": return f"الحد اليومي لكل طالب = {a['value']} طلب"
    if op == "maint": return "أشغّل وضع الصيانة" + (f" برسالة «{a['msg']}»" if a.get("msg") else "") if a["on"] else "أطفّي وضع الصيانة"
    if op == "cache": return "أشغّل كاش الأسئلة المكررة" if a["on"] else "أوقّف كاش الأسئلة المكررة"
    if op == "answer_mode": return "وضع الإجابة: " + ("مرن (الكتب مرجع مساند)" if a["mode"] == "flex" else "صارم (يلتزم بالكتب)")
    if op == "show_sources": return "أظهر سطر المصادر تحت الجواب" if a["on"] else "أخفي سطر المصادر"
    if op == "stream": return "أشغّل البثّ التدريجي للجواب" if a["on"] else "أوقّف البثّ التدريجي للجواب"
    if op == "order": return "ترتيب مزوّدي الذكاء: " + " ← ".join(a["value"])
    return op

def ai_exec(a, uid):
    op = a["op"]
    if op == "add_rule":
        rules = ai_rules()
        if a["text"] in rules: return "ℹ️ القاعدة موجودة من قبل."
        if len(rules) >= 12: return "⚠️ وصلت حد 12 قاعدة. احذف قاعدة أولاً: /ai unrule رقم"
        cfg_set("sys_rules", json.dumps(rules + [a["text"]], ensure_ascii=False), uid); return f"✅ أضفت القاعدة رقم {len(rules) + 1}."
    if op == "remove_rule":
        rules = ai_rules()
        if a["n"] > len(rules): return f"⚠️ ما اكو قاعدة رقم {a['n']}."
        gone = rules.pop(a["n"] - 1); cfg_set("sys_rules", json.dumps(rules, ensure_ascii=False), uid); return f"✅ حذفت: «{gone}»"
    if op == "clear_rules": cfg_set("sys_rules", "[]", uid); return "✅ مسحت القواعد الإضافية."
    if op == "reset_prompt": cfg_set("sys_base", "", uid); return "✅ رجّعت البرومبت الأساسي للأصلي."
    if op == "answer_length": cfg_set("len_mode", "" if a["mode"] == "normal" else a["mode"], uid); return "✅ " + ai_desc(a)
    if op == "set_limit": cfg_set("base_limit", str(a["value"]), uid); return "✅ " + ai_desc(a)
    if op == "maint": maint_set(a["on"], a["msg"] if a.get("msg") else None); return "✅ وضع الصيانة الآن: " + ("شغّال 🛠" if a["on"] else "مطفي")
    if op == "cache": cfg_set("cache_on", "1" if a["on"] else "0", uid); return "✅ " + ai_desc(a)
    if op == "order": cfg_set("llm_order", ",".join(a["value"]), uid); return "✅ " + ai_desc(a)
    if op == "answer_mode": cfg_set("ans_mode", "strict" if a["mode"] == "strict" else "", uid); return "✅ " + ai_desc(a)
    if op == "show_sources": cfg_set("show_src", "1" if a["on"] else "", uid); return "✅ " + ai_desc(a)
    if op == "stream": cfg_set("stream_on", "1" if a["on"] else "0", uid); return "✅ " + ai_desc(a)
    return "⚠️ أمر غير معروف."

def ai_rules_view():
    r = ai_rules(); lm = {"short": "قصير", "normal": "عادي", "detailed": "مفصّل"}[_len_mode() or "normal"]
    body = "\n".join(f"{i}. {esc(x)}" for i, x in enumerate(r, 1)) if r else "ما اكو قواعد إضافية."
    return "📜 <b>قواعد الأستاذ الإضافية</b>\n" + body + "\n\nطول الجواب: <b>" + lm + "</b>"

def ai_status():
    cnt = db_scalar("SELECT COUNT(*) FROM ans_cache"); hit = db_scalar("SELECT COALESCE(SUM(n),0) FROM ans_cache")
    prov = sorted(_PROV.items(), key=lambda kv: -kv[1])[:8]; now = time.time()
    brk = sum(1 for v in _BRK.values() if v > now)
    custom = "مخصّص" if (_xcache("sys_base", lambda: qcfg("sys_base", ""), 15) or "").strip() else "الأصلي"
    order = " ← ".join(answer_order()); cache_s = "شغّال" if cache_on() else "مطفي"
    lat = list(_LAT); lat_s = ""
    if lat:
        ds = sorted(x[1] for x in lat); per = defaultdict(list)
        for p_, d_, _k in lat: per[p_ or "؟"].append(d_)
        lat_s = ("زمن الجواب (آخر " + str(len(lat)) + "): وسيط <b>" + format(ds[len(ds) // 2], ".1f") + "ث</b> · الأبطأ " + format(ds[-1], ".1f") + "ث\n"
                 + " · ".join(esc(k) + " " + format(sum(v) / len(v), ".1f") + "ث (" + str(len(v)) + ")" for k, v in per.items()))
    t = ["🧠 <b>حالة الأستاذ</b>\n━━━━━━━━━━━━━━━━", "ترتيب مزوّدي الإجابات: <b>" + order + "</b>",
         "المراقبة التلقائية: <b>" + ("شغّالة" if AUTO_PROVIDER_ORDER else "متوقفة") + "</b> · إعادة التقييم كل <b>120 ثانية</b> من نتائج الاستخدام الفعلية، بلا طلبات فحص مدفوعة",
         "أداء المزوّدين: <code>" + esc(_provider_health_text()) + "</code>",
         "وضع الإجابة: <b>" + ("مرن" if ans_mode() == "flex" else "صارم") + "</b> · المصادر: <b>" + ("ظاهرة" if src_visible() else "مخفية") + "</b> · البثّ: <b>" + ("شغّال" if stream_on() else "مطفي") + "</b>",
         "كاش الأسئلة: <b>" + cache_s + "</b> (" + str(cnt) + " جواب، استُخدم " + str(hit) + " مرة)",
         "قواعد إضافية: <b>" + str(len(ai_rules())) + "</b> · البرومبت: <b>" + custom + "</b>",
         "قواطع مفتوحة الآن: <b>" + str(brk) + "</b> · " + gov_line(),
         "المفاتيح: Groq <b>" + str(len(GROQ_KEYS)) + "</b> · Gemini <b>" + str(len(GEMINI_KEYS)) + "</b> · Mistral <b>" + str(len(MISTRAL_KEYS)) + "</b> · OpenRouter <b>" + str(len(OPENROUTER_KEYS)) + "</b> · Qwen <b>" + str(len(QWEN_KEYS)) + "</b> · Cerebras <b>" + str(len(CEREBRAS_KEYS)) + "</b>",
         "قراءة الصور: Gemini Vision <b>" + str(len(GEMINI_KEYS)) + "</b> (" + esc(GEMINI_VISION_MODEL) + " · " + str(IMAGE_GEMINI_BUDGET) + "ث) · Mistral Vision <b>" + str(len(MISTRAL_KEYS)) + "</b> (" + esc(MISTRAL_VISION_MODEL) + " · " + str(IMAGE_MISTRAL_VISION_BUDGET) + "ث) · OpenRouter Vision <b>" + str(len(OPENROUTER_KEYS)) + "</b> (" + esc(", ".join(OPENROUTER_VISION_MODELS)) + " · " + str(IMAGE_OPENROUTER_BUDGET) + "ث) · Mistral OCR <b>" + ("مفعّل اختيارياً" if MISTRAL_OCR_ENABLED else "معطّل افتراضياً بسبب HTTP 402") + "</b> · OCR.space <b>" + ("مفعّل" if OCR_KEY else "غير مضبوط") + "</b> · مراجعة المعادلات <b>" + str(IMAGE_MATH_VERIFY_BUDGET) + "ث</b> · المهلة الكلية <b>" + str(IMAGE_READ_BUDGET) + "ث</b>"]
    ocr_cooldown = max(0, int(MISTRAL_OCR_DISABLED_UNTIL - time.time()))
    if ocr_cooldown:
        t.append("Mistral OCR: <b>متوقف مؤقتاً بسبب HTTP 402</b> · المتبقي <b>" + str(ocr_cooldown) + "ث</b>")
    with _VISION_LOCK: vision_last = dict(VISION_LAST)
    if vision_last["at"]:
        age = max(0, int(time.time() - vision_last["at"]))
        t.append("آخر قراءة صورة: <b>" + esc(vision_last["state"]) + "</b> · " + esc(vision_last["provider"]) +
                 " (قبل " + str(age) + "ث)\n<code>" + esc(vision_last["detail"][:220]) + "</code>")
        attempts = vision_last.get("attempts") or []
        if attempts:
            summary = " · ".join(
                esc(a.get("provider", "")) + ": " + esc(a.get("detail", "")[:150])
                for a in attempts
            )
            t.append("تفاصيل محاولات القراءة:\n<code>" + summary[:900] + "</code>")
    if _LAST_ERR["t"]: t.append("آخر فشل كامل (قبل " + str(int((time.time() - _LAST_ERR["t"]) // 60)) + " د):\n<code>" + esc(_LAST_ERR["msg"][:700]) + "</code>")
    empty = [n for n, k in (("Groq", GROQ_KEYS), ("Gemini", GEMINI_KEYS), ("Mistral", MISTRAL_KEYS), ("OpenRouter", OPENROUTER_KEYS)) if not k]
    if empty: t.append("⚠️ ما اكو مفاتيح لـ: " + "، ".join(empty) + " (أضفها بـ env.txt على السيرفر)")
    if lat_s: t.append(lat_s)
    t.append("\n<b>منو أجاب منذ آخر تشغيل:</b>" if prov else "\nما أجاب أحد منذ آخر تشغيل.")
    t += ["• " + esc(k) + ": " + str(v) for k, v in prov]
    t.append("\n/ai help للأوامر")
    return "\n".join(t)

def db_scalar(sql, params=()):
    try:
        with db() as con: r = con.execute(sql, params).fetchone()
        return r[0] if r else 0
    except Exception: return 0

def ai_parse(text):
    rules = ai_rules()
    sysm = ("أنت محوّل أوامر. صاحب بوت تعليمي يكتب بالعربية (لهجة عراقية) ما يريد تغييره. حوّل كلامه إلى JSON فقط، بلا شرح ولا ```، بهذا الشكل:\n"
            '{"actions":[{"op":"..."}],"note":"ملاحظة قصيرة إن لم تفهم أو لم يكن الطلب ممكناً"}\n'
            "العمليات المسموحة فقط:\n"
            '- {"op":"add_rule","text":"قاعدة قصيرة (حتى 200 حرف) تُضاف لتعليمات الأستاذ، تُصاغ كأمر مباشر للأستاذ"}\n'
            '- {"op":"remove_rule","n":رقم}\n- {"op":"clear_rules"}\n'
            '- {"op":"answer_length","mode":"short|normal|detailed"}\n'
            '- {"op":"set_limit","value":رقم من 1 إلى 2000}  (الحد اليومي الأساسي لكل طالب)\n'
            '- {"op":"maint","on":true|false,"msg":"رسالة اختيارية"}\n'
            '- {"op":"cache","on":true|false}\n'
            '- {"op":"answer_mode","mode":"flex|strict"}  (flex: الكتب مرجع مساند والبوت يجاوب بحرية من المنهج؛ strict: يلتزم بالكتب)\n'
            '- {"op":"show_sources","on":true|false}  (سطر المصادر تحت الجواب)\n'
            '- {"op":"stream","on":true|false}  (البثّ التدريجي للجواب)\n'
            '- {"op":"order","value":["gemini","groq","mistral","openrouter"]}  (ترتيب مزوّدي الذكاء لإجابات الطلبة)\n'
            '- {"op":"reset_prompt"}\n'
            "إن طلب شيئاً خارج هذه القائمة (تعديل كود، مفاتيح، حذف بيانات، أسعار...) فأعد actions فارغة واشرح بـ note بجملة قصيرة أنه غير ممكن من هنا.\n"
            "القواعد الحالية المرقّمة:\n" + ("\n".join(f"{i}. {r}" for i, r in enumerate(rules, 1)) if rules else "(لا يوجد)"))
    raw = llm(sysm, [], text[:600], max_tokens=500, temperature=0, order=answer_order())
    d = _qb_json(raw)
    if not isinstance(d, dict): return [], "ما قدرت أفهم الطلب، جرّب صياغة ثانية."
    acts = [x for x in (ai_valid(a) for a in (d.get("actions") or [])[:5]) if x]
    return acts, str(d.get("note") or "")[:200]

def ai_callback(c, d, chat_id):
    p = d.split(":"); act = p[1] if len(p) > 1 else ""; tok = p[2] if len(p) > 2 else ""
    st = PENDING_AI.pop(tok, None); mid = c.message.message_id
    if not st or st["uid"] != c.from_user.id: return edit_msg(chat_id, mid, "انتهت صلاحية الطلب، اكتبه من جديد.")
    if act != "ok": return edit_msg(chat_id, mid, "❌ ألغيت، ما تغيّر شي.")
    res = [ai_exec(a, c.from_user.id) for a in st["acts"]]
    edit_msg(chat_id, mid, "<b>النتيجة:</b>\n" + "\n".join(esc(x) for x in res) + "\n\nللتراجع: <code>/ai undo</code> · للتجربة: <code>/ai test سؤالك</code>")

@bot.message_handler(commands=["ai"])
@owner_only
@safe
def cmd_ai(m):
    uid = m.from_user.id
    if m.chat.type != "private": return
    arg = _arg(m); head, _, rest = arg.partition(" "); head = head.lower(); rest = rest.strip()
    if not arg or head in ("status", "حالة"): return reply(m, ai_status())
    if head in ("help", "مساعدة"): return reply(m, AI_HELP)
    if head in ("rules", "القواعد"): return reply(m, ai_rules_view())
    if head in ("rule", "قاعدة"):
        a = ai_valid({"op": "add_rule", "text": rest})
        return reply(m, ai_exec(a, uid) if a else "اكتب القاعدة بعد الأمر (4 أحرف على الأقل).")
    if head in ("unrule", "احذف"):
        a = ai_valid({"op": "remove_rule", "n": rest})
        return reply(m, ai_exec(a, uid) if a else "اكتب رقم القاعدة: /ai unrule 2")
    if head == "undo":
        k = cfg_undo()
        return reply(m, f"↩️ رجّعت: {esc(CFG_NAMES.get(k, k))}" if k else "ما اكو شي أتراجع عنه.")
    if head == "len":
        a = ai_valid({"op": "answer_length", "mode": rest})
        return reply(m, ai_exec(a, uid) if a else "اختر: short أو normal أو detailed")
    if head == "order":
        a = ai_valid({"op": "order", "value": rest})
        return reply(m, ai_exec(a, uid) if a else "مثال: /ai order gemini,groq,mistral,openrouter")
    if head == "mode":
        a = ai_valid({"op": "answer_mode", "mode": rest.lower()})
        return reply(m, ai_exec(a, uid) if a else "اختر: /ai mode flex (مرن) أو /ai mode strict (صارم)")
    if head == "sources":
        if rest.lower() not in ("on", "off"): return reply(m, "اكتب: /ai sources on أو /ai sources off")
        return reply(m, ai_exec({"op": "show_sources", "on": rest.lower() == "on"}, uid))
    if head == "stream":
        if rest.lower() not in ("on", "off"): return reply(m, "اكتب: /ai stream on أو /ai stream off")
        return reply(m, ai_exec({"op": "stream", "on": rest.lower() == "on"}, uid))
    if head == "cache":
        if rest.lower() not in ("on", "off"): return reply(m, "اكتب: /ai cache on أو /ai cache off")
        return reply(m, ai_exec({"op": "cache", "on": rest.lower() == "on"}, uid))
    if head == "getprompt":
        for part in split_long(_sys_base()): say(m.chat.id, esc(part))
        return
    if head == "resetprompt": return reply(m, ai_exec({"op": "reset_prompt"}, uid))
    if head == "setprompt":
        if not 150 <= len(rest) <= 3500: return reply(m, "البرومبت لازم يكون بين 150 و3500 حرف. اعرض الحالي بـ /ai getprompt وعدّل عليه والصقه بعد /ai setprompt")
        cfg_set("sys_base", rest, uid); return reply(m, "✅ بدّلت البرومبت الأساسي. للتراجع: <code>/ai undo</code> أو <code>/ai resetprompt</code>\nجرّبه: <code>/ai test سؤالك</code>")
    if head == "test":
        if not rest: return reply(m, "اكتب السؤال بعد test، مثلاً: /ai test ما هو قانون نيوتن الثاني")
        code, key = claim(uid, "ai")
        if code: return reply(m, "⏳ لسا أنفّذ طلب سابق.")
        def tjob():
            wait = reply(m, "⏳ أجرّب...")
            try:
                ans, hits = _ask_one(uid, rest, guess_subject(rest) or "", 0, "telegram", "", False, save=False, nocache=True)
                del_msg(wait); send_answer(m.chat.id, ans, m=m, hits=hits)
                say(m.chat.id, f"<i>مزوّد الجواب: {esc(getattr(_LAST, 'v', '؟'))} · نوع السؤال: {esc((getattr(_META, 'v', None) or {}).get('kind') or '—')}</i>")
            except Exception as e:
                log.warning("ai test: %s", e); edit_msg(wait.chat.id, wait.message_id, err_text(e, uid))
        return submit(key, tjob)
    # كلام عادي → يُفهم ويُعرض للتأكيد
    code, key = claim(uid, "ai")
    if code: return reply(m, "⏳ لسا أنفّذ طلب سابق.")
    def job():
        wait = reply(m, "⏳ أفهم طلبك...")
        try:
            acts, note = ai_parse(arg)
            if not acts: return edit_msg(wait.chat.id, wait.message_id, "🤔 " + esc(note or "ما فهمت منه تغيير ممكن.") + "\n\nاكتب <code>/ai help</code> لأشوفك الأوامر.")
            for k in [k for k, v in PENDING_AI.items() if time.time() - v["t"] > 1800]: PENDING_AI.pop(k, None)
            tok = secrets.token_hex(4); PENDING_AI[tok] = {"uid": uid, "acts": acts, "t": time.time()}
            B = types.InlineKeyboardButton
            kb = types.InlineKeyboardMarkup([[B("✅ طبّق", callback_data="ai:ok:" + tok), B("❌ إلغاء", callback_data="ai:no:" + tok)]])
            edit_msg(wait.chat.id, wait.message_id, "🧩 <b>هذا اللي فهمته:</b>\n" + "\n".join("• " + esc(ai_desc(a)) for a in acts) + (f"\n\n<i>{esc(note)}</i>" if note else ""), kb)
        except Exception as e:
            log.warning("ai parse: %s", e); edit_msg(wait.chat.id, wait.message_id, err_text(e, uid))
    return submit(key, job)


@bot.message_handler(content_types=["text"], func=lambda m: not (m.text or "").startswith("/"))
@safe
def on_text(m):
    if stale(m): return
    uid = m.from_user.id; group = is_group(m)
    text = (m.text or "").strip()
    if not text: return
    if group:
        q = strip_call(text)
        if q is None: return
        db_upsert_user(m.from_user, "telegram_group")
        if db_is_banned(uid): return
        if not q: return reply(m, f"نعم يا {esc(display_name(m.from_user))}؟ اكتب سؤالك بعد كلمة «استاذ» 🙂")
        text = q
    else:
        if m.chat.type != "private": return
        db_upsert_user(m.from_user, "telegram_message")
    text = text[:2000]
    low = ar_norm(text)
    mode = USER_MODE.get(uid, "general") if not group else "general"
    if mode != "general" and classify_intent(text) == "chat": mode = "general"      # دردشة داخل وضع مقيّد: لا نفرضها كطلب ملزمة/وزاري

    if mode == "handout" or any(w in low for w in MATERIAL_WORDS): return handle_handout(m, text, group)
    if TEACHER_RE.search(low) and OPINION_RE.search(low): return reply(m, "ما أعطي رأي بمدرّسين 🙏 اسألني عن أي درس أو مسألة وأجاوبك من الكتب والملازم 📚")

    subject = USER_SUBJECT.get(uid, "") if (not group and mode in ("subject", "quiz")) else ""
    cid = m.chat.id if group else 0
    name = display_name(m.from_user)

    def job():
        wait = reply(m, "⏳ لحظة...")
        try:
            if mode == "quiz" and not group:
                topic, n = parse_quiz_request(text)
                qs, info = make_quiz(subject, topic or text, n, USER_QTYPE.get(uid, "mixed"), uid=uid)
                STATS["quizzes"] += 1
                if not qs: raise RuntimeError("ما قدرت أكوّن اختباراً، جرّب موضوعاً أوضح")
                touch_activity(uid, 1); del_msg(wait)
                say(m.chat.id, f"🧠 <b>أسئلة {esc(subj_name(subject)) if subject else ''}</b> — {len(qs)} أسئلة" + (" (من الكتب 📖)" if info["grounded"] else ""))
                return send_quiz_polls(m.chat.id, qs)
            if group:
                ans, hits = ask_teacher(uid, text, subject, cid, "telegram", name, group)
                del_msg(wait); send_answer(m.chat.id, ans, m=m, hits=hits, kb=kb_for(uid, text, ans, group))
            else:
                ans, hits = ask_teacher(uid, text, subject, cid, "telegram", name, group, on_delta=make_streamer(wait))
                finish_answer(wait, m, ans, hits, kb_for(uid, text, ans, group))
        except Exception as e:
            STATS["errors"] += 1; refund_daily(uid); log.warning("text fail: %s", e)
            edit_msg(wait.chat.id, wait.message_id, err_text(e, uid))
    STATS["requests"] += 1
    run_heavy(m, job, group=group)


# ═══════════════════════════════════════════════════════════════════
#                       الصور (OCR → النموذج مباشرة)
# ═══════════════════════════════════════════════════════════════════

def caption_instruction(caption, what):
    c = ar_norm(caption or "")
    if "اختبر" in c or "quiz" in c: return f"أنشئ اختباراً من {what}: 5 اختيار متعدد + 3 صح/خطأ + 2 مقالي. مفتاح الإجابة في النهاية.", SYSTEM_STRICT
    if "لخص" in c: return f"لخّص {what} في 5-7 نقاط.", SYSTEM_STRICT
    if (caption or "").strip(): return f"{caption.strip()}\n(اعتمد على {what} فقط)", SYSTEM_STRICT
    return f"اشرح {what} كاملاً بالتفصيل. في النهاية: خلاصة 3 نقاط.", SYSTEM_STRICT

@bot.message_handler(content_types=["photo"])
@safe
def on_photo(m):
    if stale(m): return
    uid = m.from_user.id; group = is_group(m)
    caption = (m.caption or "").strip()
    if group:
        q = strip_call(caption)
        if q is None: return
        caption = q
    db_upsert_user(m.from_user, "telegram_media")
    cid = m.chat.id if group else 0
    def job():
        wait = reply(m, "🔎 أقرأ الصورة وأحلّها...")
        stage = "download"
        try:
            try: edit_msg(wait.chat.id, wait.message_id, "⬇️ أنزّل الصورة من تيليجرام...")
            except Exception: pass
            image = download_photo(m.photo[-1].file_id)
            stage = "read"
            try: edit_msg(wait.chat.id, wait.message_id, "🔎 وصلت الصورة، أقرأ النص والرسم...")
            except Exception: pass
            text, _ = read_image_for_question(image)
            if not text.strip(): raise RuntimeError("خدمة قراءة الصور لم تُرجع أي نص. أعد المحاولة أو أرسل قصاصة أقرب للسؤال.")
            STATS["photos"] += 1
            q = (caption + "\n" if caption else "") + text[:6000]
            stage = "solve"
            try: edit_msg(wait.chat.id, wait.message_id, "🧠 قريت الصورة، هسه أحل السؤال...")
            except Exception: pass
            ans, hits = ask_teacher(uid, q, guess_subject(q) or "", cid, "telegram", display_name(m.from_user), group, shown=image_history_content(("[صورة] " + caption).strip(), text), from_image=True, max_tokens=1800)
            del_msg(wait)
            send_answer(m.chat.id, ans, m=m, hits=hits, kb=kb_for(uid, q, ans, group))     # النص المقروء لا يُعرض؛ الجواب فقط
        except Exception as e:
            STATS["errors"] += 1; refund_daily(uid); log.warning("photo %s failed: %s", stage, e)
            if stage == "download":
                msg = "❌ تعذّر تنزيل الصورة من تيليجرام. جرّب إرسالها مرة ثانية."
            elif stage == "read" and isinstance(e, Busy):
                msg = "⏳ خدمة قراءة الصور مزدحمة حالياً. أعد إرسال الصورة بعد لحظات."
            elif stage == "read":
                if is_owner(uid):
                    msg = "❌ فشلت خدمات قراءة الصورة؛ هذا مو دليل أن الصورة مو واضحة.\n<code>" + esc(_safe_vision_error(e)) + "</code>"
                else:
                    msg = "⚠️ وصلت الصورة، لكن خدمات قراءة النص تعطّلت مؤقتاً. جرّب بعد دقيقة أو أرسل السؤال كصورة مقصوصة."
            elif isinstance(e, Busy):
                msg = "⏳ قريت الصورة، بس خدمات الحل مزدحمة حالياً. أعد إرسال السؤال بعد لحظات."
            elif isinstance(e, AllFailed):
                msg = "⏳ قريت الصورة، بس مزوّدي الذكاء ما قدروا يحلونها هسه. حاول بعد دقيقة."
            else:
                msg = err_text(e, uid) if is_owner(uid) else "❌ قريت الصورة، لكن صار خطأ أثناء حل السؤال. جرّب بعد قليل."
            edit_msg(wait.chat.id, wait.message_id, msg)
    STATS["requests"] += 1
    run_heavy(m, job, group=group)


# ═══════════════════════════════════════════════════════════════════
#                              الصوت
# ═══════════════════════════════════════════════════════════════════

@bot.message_handler(content_types=["voice", "audio"])
@safe
def on_voice(m):
    if stale(m) or is_group(m): return
    uid = m.from_user.id
    db_upsert_user(m.from_user, "telegram_media")
    voice = m.voice or m.audio
    if not voice: return
    def job():
        wait = reply(m, "🎤 جاري التحويل...")
        try:
            text = ai_whisper(download(voice.file_id, MAX_AUDIO))
            if not text.strip(): raise RuntimeError("ما فهمت شي من الصوت")
            STATS["voices"] += 1
            edit_msg(wait.chat.id, wait.message_id, f"📝 <b>سمعتك تقول:</b>\n{esc(text)}")
            subject = USER_SUBJECT.get(uid, "") if USER_MODE.get(uid) == "subject" else ""
            ans, hits = ask_teacher(uid, text, subject, 0, "telegram", display_name(m.from_user))
            send_answer(m.chat.id, ans, hits=hits)
        except Exception as e:
            STATS["errors"] += 1; refund_daily(uid); log.warning("voice: %s", e)
            edit_msg(wait.chat.id, wait.message_id, err_text(e, uid))
    STATS["requests"] += 1
    run_heavy(m, job)


# ═══════════════════════════════════════════════════════════════════
#                              الملفات
# ═══════════════════════════════════════════════════════════════════

def forwarded_channel(m):
    origin = getattr(m, "forward_origin", None)
    if origin is not None and getattr(origin, "type", "") == "channel": return origin.chat, origin.message_id
    fc = getattr(m, "forward_from_chat", None)
    if fc is not None and getattr(fc, "type", "") == "channel": return fc, getattr(m, "forward_from_message_id", None)
    return None, None

@bot.message_handler(content_types=["document"])
@safe
def on_document(m):
    if stale(m): return
    uid = m.from_user.id; group = is_group(m)
    caption = (m.caption or "").strip(); doc = m.document
    suffix = Path(doc.file_name or "").suffix.lower()
    if group:
        q = strip_call(caption)
        if q is None: return
        caption = q
    db_upsert_user(m.from_user, "telegram_media")

    if is_admin(uid) and not group:
        ch, mid = forwarded_channel(m)
        if ch is not None and mid:                       # ملف محوَّل من القناة → رابط فقط
            channel_register(ch, True)
            try: info = register_channel_doc(ch, mid, doc, m.caption, uid)
            except Exception as e: info = f"❌ فشل: {esc(str(e)[:200])}"
            return reply(m, info or "ℹ️ هذه الملزمة مسجّلة مسبقاً.", disable_web_page_preview=True)
        fxs = FIX_WAIT.pop(uid, None)
        if fxs and suffix in (".pdf", ".txt"):            # بعد /fixbook: قاموس جاهز (.txt) أو الـ PDF نفسه
            def fjob():
                wait = reply(m, "🔧 أصلح مقاطع الكتاب… (قد تطول مع بطء الشبكة)")
                tmpf = None; last_edit = [0.0]
                def prog(got, total):
                    if total and time.time() - last_edit[0] > 6:
                        last_edit[0] = time.time()
                        try: edit_msg(wait.chat.id, wait.message_id, "⬇️ أنزّل الملف… %d%%" % (100 * got // total))
                        except Exception: pass
                try:
                    with _INGEST_LOCK:                      # يمنع إعادة تشغيل البوت بالتحديث أثناء الإصلاح
                        if suffix == ".txt":
                            res = fix_book(fxs, vocab=vocab_from_text(download(doc.file_id, 4 * 1024 * 1024).decode("utf-8", "replace")))
                        else:
                            if doc.file_size and doc.file_size > MAX_FILE:
                                tmpf = str(download_doc(m, doc))
                            else:
                                fd, tmpf = tempfile.mkstemp(suffix=".pdf"); os.close(fd)
                                download_resumable(doc.file_id, tmpf, on_progress=prog)
                            res = fix_book(fxs, tmpf)
                    msg = ("✅ <b>تم إصلاح الكتاب</b>\nمقاطع: %d (تغيّر %d) · كلمات مصلَّحة: %d من %d (%.0f%%)\nقاموس الكتاب: %d كلمة\n🧠 %s"
                           % (res["chunks"], res["changed"], res["fixed"], res["tokens"], 100.0 * res["fixed"] / max(1, res["tokens"]), res["vocab"], esc(ctype_summary(fxs))))
                except Exception as e:
                    STATS["errors"] += 1; msg = "❌ فشل: " + esc(str(e).replace(BOT_TOKEN, "***")[:250])
                finally:
                    if tmpf and os.path.exists(tmpf):
                        try: os.unlink(tmpf)
                        except Exception: pass
                edit_msg(wait.chat.id, wait.message_id, msg)
            run_owner_job(m.chat.id, uid, fjob)
            return
        st = OWNER_STATE.get(uid)
        if st or caption.startswith("/ingest"):          # وضع إضافة كتب
            subject = (st or {}).get("subject", "general"); kind = (st or {}).get("kind", "book")
            title = (caption.partition(" ")[2].strip() if caption.startswith("/ingest") else caption) or Path(doc.file_name or "كتاب").stem.replace("_", " ")
            def job():
                wait = reply(m, f"📖 أقرأ «{esc(title[:80])}»… (قد تستغرق دقائق للكتب الكبيرة أو الممسوحة)")
                try:
                    prog = lambda i, n: edit_msg(wait.chat.id, wait.message_id, f"📷 أقرأ الصفحات الممسوحة… {i}/{n}")
                    raw = download_doc(m, doc)
                    try: res = ingest_bytes(raw, doc.file_name or "x.pdf", title[:120], subject, kind, uid, progress=prog)
                    finally:
                        if isinstance(raw, Path):
                            try: raw.unlink()
                            except Exception: pass
                    db_event(uid, f"{kind}_added", f"{title}:{res['chunks']}")
                    msg = (f"✅ <b>{esc(title[:100])}</b>\n📚 {esc(subj_name(subject))} · {res['pages']} صفحة · {res['chunks']} مقطع"
                           + "".join(f"\n{esc(n)}" for n in res["notes"]) + ("\n\nأرسل الملف التالي أو /done" if st else ""))
                except Exception as e:
                    STATS["errors"] += 1; msg = f"❌ فشل: {esc(str(e)[:250])}"
                edit_msg(wait.chat.id, wait.message_id, msg)
            run_owner_job(m.chat.id, uid, job)
            return

    if suffix not in (".pdf", ".docx", ".txt"):
        if not group: reply(m, "📄 المدعوم: PDF / DOCX / TXT")
        return
    if doc.file_size and doc.file_size > MAX_STUDENT_FILE:
        return reply(m, "📄 الملف كبير (الحد 8MB). أرسل الجزء المطلوب فقط.") if not group else None
    def job():
        wait = reply(m, "📄 جاري التحليل...")
        tmp = None
        try:
            raw = download(doc.file_id, MAX_STUDENT_FILE)
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as f:
                f.write(raw); tmp = f.name
            content = read_doc_text(tmp, suffix, 22000)
            if not content.strip(): raise RuntimeError("ما ظهر نص في الملف")
            instr, system = caption_instruction(caption, "الملف")
            ans = llm(system, [], instr + "\n\nالمحتوى:\n" + content, max_tokens=3200)
            STATS["docs"] += 1; del_msg(wait)
            send_answer(m.chat.id, ans, m=m)
        except Exception as e:
            STATS["errors"] += 1; refund_daily(uid); log.warning("doc: %s", e)
            edit_msg(wait.chat.id, wait.message_id, err_text(e, uid))
        finally:
            if tmp and os.path.exists(tmp): os.unlink(tmp)
    run_heavy(m, job, group=group)


# ═══════════════════════════════════════════════════════════════════
#                       واجهات التطبيق المصغّر (API)
# ═══════════════════════════════════════════════════════════════════

# ═══════════════════════════════════════════════════════════════════
#     تطبيق مستقل (PWA): دخول عبر البوت + أيقونات + تحديث تلقائي
# ═══════════════════════════════════════════════════════════════════

MAIN_HASH = hashlib.sha1(Path(__file__).read_bytes()).hexdigest()[:8]     # يتغيّر مع كل تحديث لملف البوت
LOGIN_TTL = 600
SESSION_DAYS = 90

def login_create(ua):
    tok = secrets.token_urlsafe(12); code = f"{secrets.randbelow(10000):04d}"
    with db() as con:
        con.execute("DELETE FROM login_tokens WHERE created_at < ?", ((datetime.utcnow() - timedelta(seconds=LOGIN_TTL * 2)).isoformat(timespec="seconds"),))
        con.execute("INSERT INTO login_tokens(token,code,status,ua,created_at) VALUES(?,?,?,?,?)", (tok, code, "pending", (ua or "")[:200], now_iso()))
    return tok, code

def _login_row(tok):
    with db() as con: r = con.execute("SELECT * FROM login_tokens WHERE token=?", (tok,)).fetchone()
    if not r: return None
    r = dict(r)
    if datetime.utcnow() - datetime.fromisoformat(r["created_at"]) > timedelta(seconds=LOGIN_TTL): return None
    return r

def device_name(ua):
    ua = ua or ""
    os_ = "Android" if "Android" in ua else "iPhone" if "iPhone" in ua else "iPad" if "iPad" in ua else "Windows" if "Windows" in ua else "Mac" if "Macintosh" in ua else "Linux" if "Linux" in ua else "جهاز"
    br = "Firefox" if "Firefox" in ua else "Edge" if "Edg" in ua else "Chrome" if "Chrome" in ua else "Safari" if "Safari" in ua else "متصفح"
    return f"{br} على {os_}"

def session_make(uid, ua=""):
    raw = secrets.token_urlsafe(32); h = hashlib.sha256(raw.encode()).hexdigest()
    with db() as con:
        con.execute("INSERT INTO sessions(token_hash,user_id,created_at,last_seen,ua) VALUES(?,?,?,?,?)", (h, int(uid), now_iso(), now_iso(), (ua or "")[:200]))
        con.execute("DELETE FROM sessions WHERE user_id=? AND token_hash NOT IN (SELECT token_hash FROM sessions WHERE user_id=? ORDER BY created_at DESC LIMIT 5)", (int(uid), int(uid)))
    # A new login may evict older sessions from the five-session limit.
    # Drop cached identities so an evicted token cannot remain usable for the cache TTL.
    _SESS_CACHE.clear()
    return raw

def login_poll(tok, ua):
    r = _login_row(tok)
    if not r: return {"status": "expired"}
    if r["status"] != "approved" or not r["user_id"]: return {"status": "pending"}
    with db() as con: con.execute("DELETE FROM login_tokens WHERE token=?", (tok,))
    return {"status": "approved", "session": session_make(r["user_id"], ua)}

_SESS_CACHE = {}
def session_user(raw):
    if not raw or len(raw) > 100: return None
    h = hashlib.sha256(raw.encode()).hexdigest(); c = _SESS_CACHE.get(h)
    if c and time.time() - c[1] < 300: return c[0]
    with db() as con:
        r = con.execute("SELECT s.user_id uid, s.last_seen ls, u.first_name fn, u.username un FROM sessions s JOIN users u ON u.user_id=s.user_id WHERE s.token_hash=?", (h,)).fetchone()
        if not r: return None
        age = datetime.utcnow() - datetime.fromisoformat(r["ls"])
        if age > timedelta(days=SESSION_DAYS):
            con.execute("DELETE FROM sessions WHERE token_hash=?", (h,)); return None
        if age > timedelta(hours=6): con.execute("UPDATE sessions SET last_seen=? WHERE token_hash=?", (now_iso(), h))
    user = {"id": r["uid"], "first_name": r["fn"] or "", "username": r["un"] or ""}
    _SESS_CACHE[h] = (user, time.time()); return user

def session_revoke(raw):
    if not raw: return
    h = hashlib.sha256(raw.encode()).hexdigest(); _SESS_CACHE.pop(h, None)
    with db() as con: con.execute("DELETE FROM sessions WHERE token_hash=?", (h,))

def _png(size, rows):
    raw = b"".join(b"\x00" + bytes(r) for r in rows)
    def chunk(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")

def _fill_poly(rows, size, poly, color):
    ys = [p[1] for p in poly]; n = len(poly); col = bytes(color)
    for y in range(max(0, int(min(ys))), min(size - 1, int(max(ys))) + 1):
        yc = y + 0.5; xs = []
        for i in range(n):
            (xa, ya), (xb, yb) = poly[i], poly[(i + 1) % n]
            if (ya <= yc < yb) or (yb <= yc < ya): xs.append(xa + (yc - ya) * (xb - xa) / (yb - ya))
        xs.sort()
        for j in range(0, len(xs) - 1, 2):
            a, b = max(0, int(round(xs[j]))), min(size, int(round(xs[j + 1])))
            if b > a: rows[y][3 * a:3 * b] = col * (b - a)

def make_icon(size, maskable=False):
    """أيقونة التطبيق (قبعة تخرّج) تُرسم برمجياً، فلا حاجة لرفع ملفات صور."""
    top, bot = (124, 92, 255), (84, 58, 224); rows = []
    for y in range(size):
        t = y / (size - 1); rows.append(bytearray(bytes(int(top[i] + (bot[i] - top[i]) * t) for i in range(3)) * size))
    k = (0.62 if maskable else 0.82) * size; cx, cy = size / 2, size / 2 + 0.02 * size
    P = lambda dx, dy: (cx + dx * k, cy + dy * k)
    _fill_poly(rows, size, [P(-0.24, 0.02), P(0, 0.13), P(0.24, 0.02), P(0.24, 0.24), P(0, 0.36), P(-0.24, 0.24)], (226, 220, 255))
    _fill_poly(rows, size, [P(0, -0.30), P(0.42, -0.08), P(0, 0.14), P(-0.42, -0.08)], (255, 255, 255))
    _fill_poly(rows, size, [P(0.395, -0.075), P(0.425, -0.075), P(0.425, 0.20), P(0.395, 0.20)], (244, 182, 61))
    _fill_poly(rows, size, [P(0.38, 0.20), P(0.44, 0.20), P(0.46, 0.27), P(0.36, 0.27)], (244, 182, 61))
    return _png(size, rows)

ICONS = {"/icon-192.png": (192, False), "/icon-512.png": (512, False), "/icon-maskable.png": (512, True)}
_ICON_CACHE = {}
def icon_bytes(path):
    if path not in _ICON_CACHE:
        try:
            with open(os.path.join(STATIC_DIR, "icons", path.lstrip("/")), "rb") as f: _ICON_CACHE[path] = f.read()
        except Exception: _ICON_CACHE[path] = make_icon(*ICONS[path])
    return _ICON_CACHE[path]

def manifest_dict():
    return {"name": "الأستاذ — مدرّسك الذكي", "short_name": "الأستاذ", "description": "مدرّسك الذكي للسادس الإعدادي: شرح وملازم واختبارات", "lang": "ar", "dir": "rtl",
            "id": "/", "start_url": "/", "scope": "/", "display": "standalone", "orientation": "any", "background_color": "#0f1628", "theme_color": "#0f1628",
            "icons": [{"src": "/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"}, {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
                      {"src": "/icon-maskable.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}]}

def sw_js():
    return "const V='" + app_version() + "';\n" + r"""
self.addEventListener('install', e => { self.skipWaiting(); e.waitUntil(caches.open('app-' + V).then(c => c.add('/')).catch(() => {})); });
self.addEventListener('activate', e => e.waitUntil((async () => { for (const k of await caches.keys()) if (k !== 'app-' + V) await caches.delete(k); await self.clients.claim(); })()));
self.addEventListener('fetch', e => {
  const r = e.request; if (r.method !== 'GET') return;
  const u = new URL(r.url); if (u.origin !== location.origin || u.pathname.startsWith('/api/')) return;
  e.respondWith(fetch(r).then(res => { if (res.ok && (r.mode === 'navigate' || u.pathname.startsWith('/static/'))) { const c = res.clone(); caches.open('app-' + V).then(x => x.put(r, c)); } return res; })
    .catch(() => caches.match(r).then(m => m || caches.match('/'))));
});
"""

def validate_init_data(init_data):
    """التحقق من توقيع تيليجرام (HMAC) وعمر الجلسة. يرجع dict المستخدم أو None."""
    if not init_data or len(init_data) > 4096 or not BOT_TOKEN: return None
    try: pairs = dict(parse_qsl(init_data, keep_blank_values=True))
    except Exception: return None
    got = pairs.pop("hash", None)
    if not got: return None
    check = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
    if not hmac.compare_digest(hmac.new(secret, check.encode(), hashlib.sha256).hexdigest(), got): return None
    try:
        now = time.time()
        auth_date = int(pairs.get("auth_date", "0"))
        # Reject timestamps too far in the future as well as expired sessions.
        if auth_date > now + INITDATA_FUTURE_SKEW or now - auth_date > INITDATA_MAX_AGE: return None
        user = json.loads(pairs.get("user", "{}"))
        return user if isinstance(user, dict) and user.get("id") else None
    except Exception:
        return None

_IP_HITS, _API_HITS = defaultdict(deque), defaultdict(deque)

def hit_limited(store, key, limit, per=60):
    now = time.time(); dq = store[key]
    while dq and now - dq[0] > per: dq.popleft()
    if len(dq) >= limit: return True
    dq.append(now); return False

def err(msg, code=400):
    return {"error": msg, "_code": code}

def api_gate(uid, count=True):
    if db_is_banned(uid): return err("🚫 تم تقييد وصولك إلى البوت.", 403)
    ok, wait = check_rate(uid)
    if not ok: return err(f"انتظر {wait} ثانية.", 429)
    if count:
        ok, _ = check_daily(uid)
        if not ok: return err(f"وصلت حدّك اليومي ({daily_limit_for(uid)} طلب). ساهم بملزمة أو ملخص واستخدم البوت أكثر ليزيد حدّك حتى {DAILY_MAX}.", 429)
    return None

API_HEAVY = threading.BoundedSemaphore(max(4, HTTP_WORKERS // 2))

_HEAVY_HTTP = threading.BoundedSemaphore(max(4, HTTP_WORKERS // 2))

def heavy_api(uid, fn, count=True):
    """يشغّل عملاً ثقيلاً (نموذج ذكاء) بعد البوّابة وحجز مكان؛ أي فشل يُرجع رسالة نظيفة ويستردّ الطلب اليومي."""
    if not API_HEAVY.acquire(blocking=False):          # لا نسمح للطلبات الثقيلة بحجز كل خيوط الخادم
        return err("الضغط عالٍ حالياً، جرّب بعد لحظات.", 503)
    try: return _heavy_api(uid, fn, count)
    finally: API_HEAVY.release()

def _heavy_api(uid, fn, count):
    g = api_gate(uid, count)
    if g: return g
    if not _HEAVY_HTTP.acquire(blocking=False):
        if count: refund_daily(uid)
        return err("الضغط عالٍ حالياً على الأسئلة الذكية، جرّب بعد لحظات.", 503)
    try: return _heavy_inner(uid, fn, count)
    finally: _HEAVY_HTTP.release()

def _heavy_inner(uid, fn, count):
    with slot(uid, "api") as st:
        if st:
            if count: refund_daily(uid)
            return err("لسا عندك طلب جارٍ، انتظر لحظة." if st == 1 else "الضغط عالٍ حالياً، جرّب بعد لحظات.", 429 if st == 1 else 503)
        try: return fn()
        except NoSource as e:
            if count: refund_daily(uid)
            return err(str(e), 404)
        except Busy as e:
            if count: refund_daily(uid)
            return err(str(e), 503)
        except Exception as e:
            STATS["errors"] += 1
            if count: refund_daily(uid)
            log.warning("api heavy failed: %s", e)
            return err("تعذّر تنفيذ الطلب الآن، جرّب بعد قليل.", 502)

def _subj(body, allow_general=False):
    s = str(body.get("subject") or "")
    return s if s in SUBJECTS and (allow_general or s != "general") else ""

def _pct(a, b): return round(100 * a / b) if b else None

def api_init(uid, user, body):
    db_upsert_user(user, "miniapp"); STATS["webapp_visits"] += 1
    u = db_get_user(uid); a = activity_totals(uid)
    hist = [{"role": h["role"], "content": h["content"]} for h in db_history(uid, 0, 30)]
    subs = [{"key": k, "name": v["name"], "emoji": v["emoji"]} for k, v in SUBJECTS.items() if k != "general"]
    return {"role": ("owner" if is_owner(uid) else "admin" if is_admin(uid) else "student"), "user": {"id": uid, "name": (user.get("first_name") or "طالب"), "grade": u.get("grade") or "", "preferred_subject": u.get("preferred_subject") or "", "hide_lb": bool(u.get("hide_lb"))},
            "stats": {"used_today": db_usage_today(uid), "daily_limit": daily_limit_for(uid), "unlimited": is_owner(uid), "limit_max": DAILY_MAX, "limit_base": DAILY_LIMIT,
                      "streak": streak_of(uid), "title": rank_of(a["total_points"])["title"], "next_title": rank_of(a["total_points"])["next"],
                      "next_at": rank_of(a["total_points"])["next_at"], "from_at": rank_of(a["total_points"])["from"], "contrib": contrib_counts(uid), **a},
            "bot_username": BOT_USERNAME, "subjects": subs, "resume": get_ctx(uid), "perf": db_student_summary(uid), "history": hist,
            "insta": {"url": IG_URL, "handle": IG_HANDLE} if IG_URL else None}

def api_subject(uid, user, body):
    key = _subj(body)
    if not key: return err("مادة غير معروفة")
    name = subj_name(key); cid = int(body.get("chapter_id") or 0) if str(body.get("chapter_id") or "0").lstrip("-").isdigit() else 0
    stats = chapter_stats(uid, key)
    def info(i, title):
        s = stats.get(i)
        return {"id": i, "title": title, "pct": _pct(s[0], s[1]) if s else None, "expected": round(20 * s[0] / s[1]) if s else None, "tests": s[2] if s else 0}
    chs = chapters_of(key)
    chapters = [info(c["id"], c["title"]) for c in chs] or [info(0, "كل منهج " + name)]
    tot = [sum(v[0] for v in stats.values()), sum(v[1] for v in stats.values())]
    with db() as con:
        mats = [dict(r) for r in con.execute("SELECT id,title,telegram_url url,norm,description,mkind,teacher,part,batch,mtype FROM materials WHERE active=1 AND subject=? ORDER BY id DESC LIMIT 80", (key,))]
    filtered = False
    ch = chapter_get(cid) if cid else None
    if ch and ch["subject"] == key:
        ct = [t for t in tokens(ch["title"]) if not _gen(t)]
        sub = [r for r in mats if any(t in set(r["norm"].split()) or any(x.startswith(t) for x in r["norm"].split()) for t in ct)] if ct else []
        if sub: mats, filtered = sub, True
    mats = [{"id": r["id"], "title": r["title"], "url": mat_url({**r, "telegram_url": r["url"]}), "summary": is_summary(r), "meta": mat_meta(r), "desc": ((r.get("description") or "")[:140] if r.get("mkind") == "summary" else "")} for r in mats]
    src = sources_list(("book",), key)
    return {"subject": key, "name": name, "emoji": SUBJECTS[key]["emoji"], "mastery": _pct(*tot), "chapters": chapters,
            "materials": mats, "filtered": filtered,
            "books": [{"id": s["id"], "title": s["title"], "pages": s["pages"]} for s in src if s["kind"] == "book"],
            "teachers": [{"id": t["id"], "name": t["name"], "youtube": t["youtube_url"], "notes": t["notes"]} for t in teachers_of(key)]}

def api_library(uid, user, body):
    q = str(body.get("q") or "").strip()[:100]
    out = {"materials": [], "books": [], "teachers": [], "chapters": []}
    qt = tokens(q)
    if len(q) < 2 or not qt: return out
    def has(text):
        t = tokens(text)
        return all(any(x.startswith(w) or w.startswith(x) for x in t) for w in qt)
    out["materials"] = [{"id": r["id"], "title": r["title"], "url": mat_url(r), "subject": subj_name(subject_key(r["subject"])), "summary": is_summary(r), "meta": mat_meta(r)} for r in search_materials(q, 12)]
    out["books"] = [{"id": s["id"], "title": s["title"], "kind": s["kind"], "subject": subj_name(s["subject"])} for s in sources_list(("book",)) if has(s["title"] + " " + subj_name(s["subject"]))][:8]
    out["teachers"] = [{"id": t["id"], "name": t["name"], "youtube": t["youtube_url"], "subject": subj_name(subject_key(t["subject"])), "key": subject_key(t["subject"])} for t in teachers_of() if has(t["name"])][:8]
    with db() as con: chs = [dict(r) for r in con.execute("SELECT id,subject,title FROM chapters ORDER BY subject,ord LIMIT 400")]
    out["chapters"] = [{"id": c["id"], "title": c["title"], "subject": c["subject"], "subject_name": subj_name(c["subject"])} for c in chs if has(c["title"])][:8]
    return out

def _app_chat_id(body):
    try:
        value = int(body.get("chat_id") or 0)
    except (TypeError, ValueError):
        return None
    return value if 0 <= value <= 9_007_199_254_740_991 else None


def _chat_search_pattern(value):
    query = " ".join(str(value or "").split())[:120]
    escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return query, ("%" + escaped + "%") if query else ""


def api_chat_list(uid, user, body):
    query, pattern = _chat_search_pattern(body.get("q"))
    with db() as con:
        rows = con.execute(
            "SELECT chat_id,MAX(id) last_id,MAX(created_at) updated_at, "
            "EXISTS(SELECT 1 FROM chat_pins p WHERE p.user_id=messages.user_id "
            "AND p.chat_id=messages.chat_id) pinned "
            "FROM messages WHERE user_id=? AND source='miniapp' "
            "AND (?='' OR content LIKE ? ESCAPE '\\' OR EXISTS("
            "SELECT 1 FROM chat_titles t WHERE t.user_id=messages.user_id "
            "AND t.chat_id=messages.chat_id AND t.title LIKE ? ESCAPE '\\')) "
            "GROUP BY chat_id ORDER BY pinned DESC,last_id DESC LIMIT 80",
            (int(uid), query, pattern, pattern),
        ).fetchall()
        chats = []
        for row in rows:
            first = con.execute(
                "SELECT content FROM messages WHERE user_id=? AND chat_id=? "
                "AND source='miniapp' AND role='user' ORDER BY id ASC LIMIT 1",
                (int(uid), int(row["chat_id"])),
            ).fetchone()
            last = con.execute(
                "SELECT content FROM messages WHERE user_id=? AND chat_id=? "
                "AND source='miniapp' ORDER BY id DESC LIMIT 1",
                (int(uid), int(row["chat_id"])),
            ).fetchone()
            title = (first["content"] if first else (last["content"] if last else "محادثة جديدة"))
            title = " ".join(str(title).replace("[صورة] ", "").split())[:52] or "محادثة جديدة"
            custom = con.execute(
                "SELECT title FROM chat_titles WHERE user_id=? AND chat_id=?",
                (int(uid), int(row["chat_id"])),
            ).fetchone()
            if custom:
                title = custom["title"]
            chats.append({"id": int(row["chat_id"]), "title": title, "updated_at": row["updated_at"], "pinned": bool(row["pinned"])})
    return {"chats": chats}


def api_chat_history(uid, user, body):
    chat_id = _app_chat_id(body)
    if chat_id is None:
        return err("معرّف المحادثة غير صالح.")
    with db() as con:
        rows = con.execute(
            "SELECT id,role,content,created_at FROM ("
            "SELECT id,role,content,created_at FROM messages WHERE user_id=? AND chat_id=? "
            "AND source='miniapp' ORDER BY id DESC LIMIT 120) ORDER BY id ASC",
            (int(uid), chat_id),
        ).fetchall()
    messages = [dict(r) for r in rows]
    for item in messages:
        if item.get("role") == "user":
            item["content"] = display_history_content(item.get("content"))
    return {"chat_id": chat_id, "messages": messages}

def api_chat_delete(uid, user, body):
    chat_id = _app_chat_id(body)
    if chat_id is None:
        return err("معرّف المحادثة غير صالح.")
    with db() as con:
        con.execute(
            "DELETE FROM messages WHERE user_id=? AND chat_id=? AND source='miniapp'",
            (int(uid), chat_id),
        )
        con.execute("DELETE FROM chat_titles WHERE user_id=? AND chat_id=?", (int(uid), chat_id))
        con.execute("DELETE FROM chat_pins WHERE user_id=? AND chat_id=?", (int(uid), chat_id))
    db_event(uid, "chat_deleted", "miniapp")
    return {"ok": True, "chat_id": chat_id}


def api_chat_pin(uid, user, body):
    chat_id = _app_chat_id(body)
    pinned = body.get("pinned")
    if chat_id is None:
        return err("معرّف المحادثة غير صالح.")
    if not isinstance(pinned, bool):
        return err("حالة التثبيت غير صالحة.")
    with db() as con:
        exists = con.execute(
            "SELECT 1 FROM messages WHERE user_id=? AND chat_id=? AND source='miniapp' LIMIT 1",
            (int(uid), chat_id),
        ).fetchone()
        if not exists:
            return err("المحادثة غير موجودة.", 404)
        if pinned:
            con.execute(
                "INSERT INTO chat_pins(user_id,chat_id,pinned_at) VALUES(?,?,?) "
                "ON CONFLICT(user_id,chat_id) DO NOTHING",
                (int(uid), chat_id, now_iso()),
            )
        else:
            con.execute("DELETE FROM chat_pins WHERE user_id=? AND chat_id=?", (int(uid), chat_id))
    db_event(uid, "chat_pinned" if pinned else "chat_unpinned", "miniapp")
    return {"ok": True, "chat_id": chat_id, "pinned": pinned}


def _normalize_chat_title(value):
    if not isinstance(value, str):
        return None
    title = " ".join(value.split())
    return title if 1 <= len(title) <= 52 else None


def api_chat_rename(uid, user, body):
    chat_id = _app_chat_id(body)
    title = _normalize_chat_title(body.get("title"))
    if chat_id is None:
        return err("معرّف المحادثة غير صالح.")
    if title is None:
        return err("العنوان لازم يكون بين 1 و52 حرفاً.")
    with db() as con:
        exists = con.execute(
            "SELECT 1 FROM messages WHERE user_id=? AND chat_id=? AND source='miniapp' LIMIT 1",
            (int(uid), chat_id),
        ).fetchone()
        if not exists:
            return err("المحادثة غير موجودة.", 404)
        con.execute(
            "INSERT INTO chat_titles(user_id,chat_id,title,updated_at) VALUES(?,?,?,?) "
            "ON CONFLICT(user_id,chat_id) DO UPDATE SET title=excluded.title,updated_at=excluded.updated_at",
            (int(uid), chat_id, title, now_iso()),
        )
    db_event(uid, "chat_renamed", "miniapp")
    return {"ok": True, "chat_id": chat_id, "title": title}


def api_chat(uid, user, body):
    msg = str(body.get("message") or "").strip()[:2000]
    if not msg: return err("اكتب سؤالك أولاً")
    chat_id = _app_chat_id(body)
    if chat_id is None: return err("معرّف المحادثة غير صالح.")
    # احفظ سؤال المستخدم قبل استدعاء النموذج حتى لا تضيع المحادثة عند انقطاع الطلب.
    def run():
        message_id = db_save_message(uid, "user", msg, "miniapp", chat_id)
        ans, hits = ask_teacher(
            uid, msg, "", chat_id, "app", (user.get("first_name") or ""),
            save=False, history_before_id=message_id,
        )
        db_save_message(uid, "assistant", ans, "miniapp", chat_id)
        STATS["requests"] += 1
        return {"answer": ans, "sources": fmt_sources(hits), "message_saved": True}
    return heavy_api(uid, run)


def _rerun_last_chat_answer(uid, user, body, edited_message=None):
    chat_id = _app_chat_id(body)
    try:
        message_id = int(body.get("message_id") or 0)
    except (TypeError, ValueError):
        message_id = 0
    if chat_id is None or message_id <= 0:
        return err("بيانات المحادثة غير صالحة.")
    with db() as con:
        target = con.execute(
            "SELECT id FROM messages WHERE id=? AND user_id=? AND chat_id=? "
            "AND source='miniapp' AND role='user'",
            (message_id, int(uid), chat_id),
        ).fetchone()
        if not target:
            return err("الرسالة غير موجودة.", 404)
        latest = con.execute(
            "SELECT id,content FROM messages WHERE user_id=? AND chat_id=? "
            "AND source='miniapp' AND role='user' ORDER BY id DESC LIMIT 1",
            (int(uid), chat_id),
        ).fetchone()
    if not latest:
        return err("ما لكيت الرسالة المطلوبة.", 404)
    if int(latest["id"]) != message_id:
        return err("تگدر تعدّل أو تعيد جواب آخر سؤال فقط. حدّث المحادثة وجرب.", 409)
    question = str(latest["content"] if edited_message is None else edited_message).strip()[:2000]
    if not question:
        return err("اكتب السؤال أولاً.")
    if question.startswith("[صورة]"):
        return err("تعديل أسئلة الصور غير متاح حالياً؛ اكتب السؤال كنص.", 400)

    def run():
        ans, hits = ask_teacher(
            uid, question, "", chat_id, "app", (user.get("first_name") or ""),
            save=False, shown=question, nocache=True, history_before_id=message_id,
        )
        with db() as con:
            current = con.execute(
                "SELECT MAX(id) last_user_id FROM messages WHERE user_id=? AND chat_id=? "
                "AND source='miniapp' AND role='user'",
                (int(uid), chat_id),
            ).fetchone()
            if not current or int(current["last_user_id"] or 0) != message_id:
                return err("وصلت رسالة أحدث أثناء المعالجة؛ ما غيّرت المحادثة.", 409)
            con.execute(
                "UPDATE messages SET content=? WHERE id=? AND user_id=? AND chat_id=? AND source='miniapp' AND role='user'",
                (question, message_id, int(uid), chat_id),
            )
            con.execute(
                "DELETE FROM messages WHERE user_id=? AND chat_id=? AND source='miniapp' AND id>?",
                (int(uid), chat_id, message_id),
            )
            con.execute(
                "INSERT INTO messages(user_id,chat_id,role,content,source,created_at) VALUES(?,?,?,?,?,?)",
                (int(uid), chat_id, "assistant", str(ans)[:12000], "miniapp", now_iso()),
            )
        STATS["requests"] += 1
        return {"answer": ans, "sources": fmt_sources(hits), "edited": edited_message is not None}
    return heavy_api(uid, run)


def api_chat_edit(uid, user, body):
    message = body.get("message")
    if not isinstance(message, str):
        return err("نص الرسالة غير صالح.")
    return _rerun_last_chat_answer(uid, user, body, message)


def api_chat_regenerate(uid, user, body):
    return _rerun_last_chat_answer(uid, user, body)

QUIZ_ATTEMPT_TTL = timedelta(hours=4)


def quiz_attempt_create(uid, subject, chapter_id, kind, questions):
    """Stores the answer key and quiz context server-side; the client receives only an opaque attempt id."""
    if not isinstance(questions, list) or not 1 <= len(questions) <= 10:
        return None
    if kind not in ("normal", "chapter", "review", "challenge"):
        return None
    clean = []
    for item in questions:
        if not isinstance(item, dict):
            return None
        options = item.get("options")
        if not isinstance(options, list) or not 2 <= len(options) <= 5:
            return None
        try:
            answer = int(item.get("answer"))
            mid = int(item.get("mid") or 0)
            qid = int(item.get("qid") or 0)
        except (TypeError, ValueError):
            return None
        if not 0 <= answer < len(options):
            return None
        clean.append({
            "q": str(item.get("q") or "")[:700],
            "options": [str(option)[:200] for option in options],
            "answer": answer,
            "explain": str(item.get("explain") or "")[:500],
            "mid": mid if mid > 0 else 0,
            "qid": qid if qid > 0 else 0,
        })
    attempt_id = secrets.token_urlsafe(24)
    created_at = now_iso()
    clean_subject = subject if subject in SUBJECTS else "general"
    try:
        clean_chapter = max(0, int(chapter_id or 0))
    except (TypeError, ValueError):
        clean_chapter = 0
    with db() as con:
        cutoff = (datetime.utcnow() - QUIZ_ATTEMPT_TTL).isoformat(timespec="seconds")
        con.execute("DELETE FROM quiz_attempts WHERE created_at < ?", (cutoff,))
        if kind == "challenge":
            # Reopening the challenge starts a fresh attempt; otherwise the browser could
            # lose its in-memory progress while the server still has locked answers.
            con.execute(
                "DELETE FROM quiz_attempts WHERE user_id=? AND kind='challenge' AND consumed=0",
                (int(uid),),
            )
        con.execute(
            "INSERT INTO quiz_attempts(id,user_id,subject,chapter_id,kind,questions,selections,created_at,consumed) "
            "VALUES(?,?,?,?,?,?,?, ?,0)",
            (attempt_id, int(uid), clean_subject, clean_chapter, kind,
             json.dumps(clean, ensure_ascii=False), "[]", created_at),
        )
    return attempt_id


def quiz_attempt_pick(uid, attempt_id, question_index, selected, expected_kind="any"):
    """Records one sequential answer and reveals correctness only after that choice is locked."""
    attempt_id = str(attempt_id or "").strip()
    if (not attempt_id or len(attempt_id) > 100
            or not re.fullmatch(r"[A-Za-z0-9_-]+", attempt_id)):
        return None
    if (isinstance(question_index, bool) or not isinstance(question_index, int)
            or isinstance(selected, bool) or not isinstance(selected, int)):
        return None
    with db() as con:
        row = con.execute(
            "SELECT * FROM quiz_attempts WHERE id=? AND user_id=? AND consumed=0",
            (attempt_id, int(uid)),
        ).fetchone()
        if not row:
            return None
        if expected_kind == "challenge" and row["kind"] != "challenge":
            return None
        if expected_kind == "quiz" and row["kind"] == "challenge":
            return None
        try:
            created_at = datetime.fromisoformat(row["created_at"])
            questions = json.loads(row["questions"])
            selections = json.loads(row["selections"] or "[]")
        except (TypeError, ValueError, json.JSONDecodeError):
            return None
        if datetime.utcnow() - created_at > QUIZ_ATTEMPT_TTL:
            con.execute("DELETE FROM quiz_attempts WHERE id=? AND user_id=?", (attempt_id, int(uid)))
            return None
        if not isinstance(questions, list) or not 0 <= question_index < len(questions):
            return None
        question = questions[question_index]
        options = question.get("options") if isinstance(question, dict) else None
        if not isinstance(options, list) or not 0 <= selected < len(options):
            return None
        if question_index < len(selections):
            if selections[question_index] != selected:
                return None
        elif question_index == len(selections):
            selections.append(selected)
            cur = con.execute(
                "UPDATE quiz_attempts SET selections=? WHERE id=? AND user_id=? AND consumed=0",
                (json.dumps(selections), attempt_id, int(uid)),
            )
            if cur.rowcount != 1:
                return None
        else:
            return None
        answer = int(question["answer"])
        return {
            "index": question_index,
            "selected": selected,
            "answer": answer,
            "correct": selected == answer,
            "completed": len(selections) == len(questions),
        }


def quiz_attempt_consume(uid, attempt_id, expected_kind="quiz"):
    """Consumes a completed attempt once and calculates its score from stored answers and selections."""
    attempt_id = str(attempt_id or "").strip()
    if not attempt_id or len(attempt_id) > 100 or not re.fullmatch(r"[A-Za-z0-9_-]+", attempt_id):
        return None
    with db() as con:
        row = con.execute(
            "SELECT * FROM quiz_attempts WHERE id=? AND user_id=? AND consumed=0",
            (attempt_id, int(uid)),
        ).fetchone()
        if not row:
            return None
        if expected_kind == "challenge" and row["kind"] != "challenge":
            return None
        if expected_kind == "quiz" and row["kind"] == "challenge":
            return None
        try:
            created_at = datetime.fromisoformat(row["created_at"])
            questions = json.loads(row["questions"])
            selections = json.loads(row["selections"] or "[]")
        except (TypeError, ValueError, json.JSONDecodeError):
            return None
        if datetime.utcnow() - created_at > QUIZ_ATTEMPT_TTL:
            con.execute("DELETE FROM quiz_attempts WHERE id=? AND user_id=?", (attempt_id, int(uid)))
            return None
        if (not isinstance(questions, list) or not isinstance(selections, list)
                or not questions or len(questions) != len(selections)):
            return None
        for question, selected in zip(questions, selections):
            options = question.get("options") if isinstance(question, dict) else None
            if (isinstance(selected, bool) or not isinstance(selected, int)
                    or not isinstance(options, list) or not 0 <= selected < len(options)):
                return None
        cur = con.execute(
            "UPDATE quiz_attempts SET consumed=1 WHERE id=? AND user_id=? AND consumed=0",
            (attempt_id, int(uid)),
        )
        if cur.rowcount != 1:
            return None
    score = sum(selected == int(question["answer"]) for question, selected in zip(questions, selections))
    wrong = [
        {key: question[key] for key in ("q", "options", "answer", "explain") if key in question}
        for question, selected in zip(questions, selections)
        if selected != int(question["answer"]) and not question.get("mid")
    ]
    fixed = [
        int(question["mid"])
        for question, selected in zip(questions, selections)
        if selected == int(question["answer"]) and question.get("mid")
    ]
    return {
        "score": score, "total": len(questions), "subject": row["subject"],
        "chapter_id": int(row["chapter_id"] or 0), "kind": row["kind"],
        "wrong": wrong, "fixed": fixed,
    }
def quiz_public_questions(questions):
    """Never send the answer key to the browser before a student locks an option."""
    return [
        {key: value for key, value in question.items() if key not in ("answer", "qid", "mid")}
        for question in questions if isinstance(question, dict)
    ]


def api_quiz(uid, user, body):
    """اختبارات من بنك الأسئلة المعتمد فقط؛ تُحفظ مفاتيح الإجابة بجانب الخادم للتحقق من النتيجة."""
    subject = _subj(body)
    if not subject:
        return err("اختر المادة أولاً.")
    if hit_limited(_API_HITS, ("quiz", uid), 20, 3600):
        return err("طلبت اختبارات كثيرة خلال ساعة؛ جرّب بعد قليل.", 429)
    try:
        count = int(body.get("count") or 5)
    except (TypeError, ValueError):
        return err("عدد الأسئلة غير صالح.")
    if not 3 <= count <= 10:
        return err("عدد الأسئلة يجب أن يكون بين 3 و10.")
    raw_ids = body.get("chapter_ids")
    if not isinstance(raw_ids, list):
        raw_ids = [body.get("chapter_id")] if body.get("chapter_id") else []
    chapter_titles, chapter_ids = [], []
    for value in raw_ids[:6]:
        if not str(value).isdigit():
            continue
        chapter = chapter_get(int(value))
        if chapter and chapter["subject"] == subject and chapter["id"] not in chapter_ids:
            chapter_ids.append(chapter["id"])
            chapter_titles.append(chapter["title"])
    custom_topic = str(body.get("topic") or "").strip()[:150]
    topic = "، ".join(chapter_titles + ([custom_topic] if custom_topic else []))
    questions = qb_pick(subject, topic, count, uid=uid, strict_topic=bool(topic))
    if not questions:
        return err(
            "ماكو أسئلة معتمدة متاحة لهذا الاختيار حالياً. جرّب فصلاً آخر أو ارجع لاحقاً بعد تحديث بنك الأسئلة.",
            404,
        )
    chapter_id = chapter_ids[0] if len(chapter_ids) == 1 and not custom_topic else 0
    quiz_kind = "chapter" if chapter_ids else "normal"
    attempt_id = quiz_attempt_create(uid, subject, chapter_id, quiz_kind, questions)
    if not attempt_id:
        return err("تعذّر تجهيز جلسة الاختبار الآمنة. أعد المحاولة.", 503)
    set_ctx(uid, subject, chapter_id, topic or subj_name(subject))
    STATS["quizzes"] += 1
    return {
        "questions": quiz_public_questions(questions), "kind": "book", "grounded": True,
        "chapter_id": chapter_id, "title": topic or subj_name(subject),
        "attempt_id": attempt_id,
    }
def _api_quiz_old(uid, user, body):
    subject = _subj(body)
    try: count = max(1, min(10, int(body.get("count") or 5)))
    except (TypeError, ValueError): count = 5
    qtype = body.get("type") if body.get("type") in ("mcq", "tf", "mixed") else "mixed"
    mode = body.get("mode") if body.get("mode") in ("normal",) else "normal"
    ids = body.get("chapter_ids") if isinstance(body.get("chapter_ids"), list) else ([body.get("chapter_id")] if body.get("chapter_id") else [])
    titles, valid = [], []
    for i in ids[:6]:
        c = chapter_get(i) if str(i).isdigit() and int(i) else None
        if c and c["subject"] == subject and c["id"] not in valid: valid.append(c["id"]); titles.append(c["title"])
    extra = str(body.get("topic") or "").strip()[:150]
    if extra: titles.append(extra)
    topic = "، ".join(titles)
    ch_id = valid[0] if len(valid) == 1 and not extra else 0
    sid = int(body["source_id"]) if str(body.get("source_id") or "").isdigit() else None
    def run():
        if sid: qs, info = make_quiz(subject, "", count, "mixed", source_id=sid)
        else: qs, info = make_quiz(subject, topic, count, qtype, topics=titles, uid=uid)
        if not qs: return err("ما قدرت أكوّن أسئلة، جرّب مرة ثانية.", 502)
        STATS["quizzes"] += 1
        if subject: set_ctx(uid, subject, ch_id, topic)
        return {"questions": qs, "kind": info["kind"], "grounded": info["grounded"], "chapter_id": ch_id, "title": topic}
    return heavy_api(uid, run)

def api_review(uid, user, body):
    subject = _subj(body)
    qs = mistakes_quiz(uid, subject, 5)
    if qs:
        attempt_id = quiz_attempt_create(uid, subject, 0, "review", qs)
        if not attempt_id:
            return err("تعذّر تجهيز جلسة المراجعة الآمنة. أعد المحاولة.", 503)
        return {
            "questions": quiz_public_questions(qs), "kind": "review", "grounded": False,
            "chapter_id": 0, "title": "مراجعة أخطائك", "attempt_id": attempt_id,
        }
    if not body.get("quick"):
        return err("ما عندك أخطاء محفوظة بهذه المادة. أي سؤال تغلط فيه يُحفظ هنا للمراجعة 👌", 404)
    if not subject:
        ctx = get_ctx(uid)
        subject = (ctx or {}).get("subject") or random.choice([k for k in SUBJECTS if k != "general"])
    return api_quiz(uid, user, {"subject": subject, "count": 5, "type": "mixed"})
def api_quiz_pick(uid, user, body):
    attempt = quiz_attempt_pick(
        uid, body.get("attempt_id"), body.get("index"), body.get("selected"), "any"
    )
    if not attempt:
        return err("اختيار غير صالح أو جلسة الاختبار منتهية. أعد فتح الاختبار.", 409)
    return attempt


def api_quiz_result(uid, user, body):
    if hit_limited(_API_HITS, ("qr", uid), 20, 3600):
        return err("حفظت نتائج كثيرة خلال ساعة، حاول لاحقاً.")
    attempt = quiz_attempt_consume(uid, body.get("attempt_id"), "quiz")
    if not attempt:
        return err("جلسة الاختبار غير صالحة أو منتهية أو سبق إرسال نتيجتها. ابدأ اختباراً جديداً.", 409)
    subject, cid = attempt["subject"], attempt["chapter_id"]
    score, total, kind = attempt["score"], attempt["total"], attempt["kind"]
    with db() as con:
        con.execute(
            "INSERT INTO quiz_results(user_id,subject,score,total,created_at,chapter_id,kind) VALUES(?,?,?,?,?,?,?)",
            (uid, subject, score, total, now_iso(), cid or None, kind),
        )
    save_mistakes(uid, subject, cid, attempt["wrong"])
    delete_mistakes(uid, attempt["fixed"])
    touch_activity(uid, score + 2)
    gain = 0
    try:
        gain = game_on_quiz(uid, score, total)
    except Exception as exc:
        log.warning("quiz stars: %s", exc)
    out = {"ok": True, "score": score, "total": total, "stars_gain": gain}
    if gain:
        try:
            out["game"] = game_state(uid)
        except Exception:
            pass
    return out
def _sniff_image(b):
    if b[:3] == b"\xff\xd8\xff": return "image/jpeg"
    if b[:8] == b"\x89PNG\r\n\x1a\n": return "image/png"
    if b[:4] == b"RIFF" and b[8:12] == b"WEBP": return "image/webp"
    return None

def api_ocr(uid, user, body):
    raw = str(body.get("image") or "")
    if raw.startswith("data:"):
        raw = raw.partition(",")[2]
    if len(raw) > 6_500_000:
        return err("الصورة كبيرة. جرّب صورة أصغر.", 413)
    try:
        img = base64.b64decode(raw, validate=True)
    except Exception:
        return err("صورة غير صالحة")
    mime = _sniff_image(img)
    if not mime:
        return err("الصيغة المدعومة: JPG / PNG / WEBP")
    question = str(body.get("question") or "").strip()[:500]
    chat_id = _app_chat_id(body)
    if chat_id is None:
        return err("معرّف المحادثة غير صالح.")

    def run():
        shown = ("[صورة] " + question).strip()
        message_id = db_save_message(uid, "user", shown or "[صورة]", "miniapp", chat_id)
        try:
            text, _ = read_image_for_question(img, mime)
            text = str(text or "").strip()
            if not text:
                raise RuntimeError("خدمات قراءة الصورة لم تستخرج نصاً.")
        except Exception as e:
            log.warning("api ocr: %s", _safe_vision_error(e))
            if is_owner(uid):
                return err("فشلت قراءة الصورة: " + _safe_vision_error(e) + " · راجع /ai status.", 422)
            return err("وصلت الصورة، لكن خدمات قراءة النص تعطّلت مؤقتاً. جرّب بعد دقيقة أو أرسل صورة أقرب للسؤال.", 422)

        STATS["photos"] += 1
        # خزّن النص المستخرج مع رسالة الصورة حتى يفهم الأستاذ المتابعات اللاحقة،
        # بينما تبقى فقاعة المستخدم في التطبيق مختصرة إلى [صورة] وشرحها.
        with db() as con:
            con.execute(
                "UPDATE messages SET content=? WHERE id=? AND user_id=? AND chat_id=? "
                "AND source='miniapp' AND role='user'",
                (image_history_content(shown, text), int(message_id), int(uid), int(chat_id)),
            )

        q = (question + "\n" if question else "") + text[:6000]
        try:
            ans, hits = ask_teacher(
                uid, q, _subj(body) or guess_subject(q) or "", chat_id, "app", user.get("first_name") or "",
                shown=shown, from_image=True, max_tokens=1800, save=False, history_before_id=message_id,
            )
        except Busy:
            return err("قريت الصورة، بس خدمات الحل مزدحمة حالياً. جرّب بعد لحظات.", 503)
        except AllFailed:
            return err("قريت الصورة، بس مزوّدي الذكاء ما قدروا يحلونها هسه. حاول بعد دقيقة.", 502)
        db_save_message(uid, "assistant", ans, "miniapp", chat_id)
        return {"answer": ans, "sources": fmt_sources(hits), "message_saved": True}
    return heavy_api(uid, run)

def api_opinion(uid, user, body):
    kind = body.get("kind"); rid = body.get("id")
    if kind == "teacher" and str(rid).isdigit():
        with db() as con: r = con.execute("SELECT name,subject,notes FROM teachers WHERE id=? AND active=1", (int(rid),)).fetchone()
        if not r: return err("المدرّس غير موجود", 404)
        key, subj, target, extra = f"t:{rid}", subject_key(r["subject"]), f"مدرّس يوتيوب: {r['name']}", r["notes"] or ""
    elif kind == "handout" and str(rid).isdigit():
        with db() as con: r = con.execute("SELECT title,subject FROM materials WHERE id=? AND active=1", (int(rid),)).fetchone()
        if not r: return err("الملزمة غير موجودة", 404)
        key, subj, target, extra = f"m:{rid}", subject_key(r["subject"]), f"ملزمة: {r['title']}", ""
    elif kind == "youtube" and _subj(body):
        subj = _subj(body); names = "، ".join(t["name"] for t in teachers_of(subj)[:8])
        key, target, extra = "y:" + subj, f"أفضل مدرّسي يوتيوب لمادة {subj_name(subj)} للسادس الإعدادي في العراق وكيف يختار الطالب بينهم", (f"مدرّسون مسجّلون عندنا: {names}" if names else "")
    else:
        return err("طلب غير صالح")
    cached = opinion_get(key)
    if cached: return {"text": cached}
    return heavy_api(uid, lambda: {"text": web_opinion(key, subj, target, extra)})

_CH_LOCK = threading.Lock()

def get_daily_challenge():
    """يرجع نفس مجموعة الأسئلة المعتمدة لكل الطلاب خلال اليوم."""
    day = today_key()

    def load():
        with db() as con:
            row = con.execute("SELECT subject,data FROM daily_challenge WHERE day=?", (day,)).fetchone()
        return {"subject": row["subject"], "questions": json.loads(row["data"])} if row else None

    cached = load()
    if cached:
        return cached
    if not _CH_LOCK.acquire(timeout=20):
        raise Busy("جاري تجهيز تحدّي اليوم، جرّب بعد لحظات")
    try:
        cached = load()
        return cached if cached else _gen_challenge(day, load)
    finally:
        _CH_LOCK.release()


def _gen_challenge(day, load):
    """يبني تحدّي اليوم من أسئلة بنك المراجعة المنشورة، لا من أسئلة مولّدة بلا مراجعة."""
    cached = load()
    if cached:
        return cached
    with db() as con:
        candidates = [row["subject"] for row in con.execute(
            "SELECT subject FROM qbank WHERE status='live' AND q!='—' "
            "GROUP BY subject HAVING COUNT(*) >= 5 ORDER BY subject"
        )]
    if not candidates:
        raise NoSource("تحدّي اليوم غير متاح حالياً؛ بنك الأسئلة يحتاج خمسة أسئلة معتمدة على الأقل في مادة واحدة.")
    subject = random.Random(day).choice(candidates)
    questions = qb_pick(subject, "", 5, uid=None)
    if len(questions) < 5:
        raise NoSource("ما متوفر عدد كافٍ من أسئلة التحدّي المعتمدة اليوم.")
    with db() as con:
        con.execute(
            "INSERT OR IGNORE INTO daily_challenge(day,subject,data) VALUES(?,?,?)",
            (day, subject, json.dumps(questions, ensure_ascii=False))
        )
    return load() or {"subject": subject, "questions": questions}


def api_challenge(uid, user, body):
    try:
        challenge = get_daily_challenge()
    except Busy as exc:
        return err(str(exc), 503)
    except NoSource as exc:
        return err(str(exc), 404)
    except Exception:
        log.exception("daily challenge")
        return err("تعذّر تحميل تحدّي اليوم، جرّب بعد قليل.", 502)
    with db() as con:
        done = con.execute(
            "SELECT score,total FROM challenge_done WHERE user_id=? AND day=?",
            (uid, today_key())
        ).fetchone()
    subject = challenge["subject"]
    # A completed daily challenge is read-only: never mint another attempt for it.
    attempt_id = None if done else quiz_attempt_create(
        uid, subject, 0, "challenge", challenge["questions"]
    )
    if not done and not attempt_id:
        return err("تعذّر تجهيز جلسة التحدّي الآمنة. أعد المحاولة.", 503)
    return {
        "day": today_key(), "subject": subject, "name": subj_name(subject),
        "emoji": SUBJECTS[subject]["emoji"], "questions": quiz_public_questions(challenge["questions"]),
        "attempt_id": attempt_id, "done": dict(done) if done else None,
    }
def _api_challenge_old(uid, user, body):
    try: c = get_daily_challenge()
    except Busy as e: return err(str(e), 503)
    except Exception as e:
        log.warning("challenge: %s", e); return err("تعذّر تجهيز تحدّي اليوم الآن، جرّب بعد قليل.", 502)
    with db() as con: d = con.execute("SELECT score,total FROM challenge_done WHERE user_id=? AND day=?", (uid, today_key())).fetchone()
    s = c["subject"]
    return {"day": today_key(), "subject": s, "name": subj_name(s), "emoji": SUBJECTS[s]["emoji"], "questions": c["questions"], "done": dict(d) if d else None}

def api_challenge_result(uid, user, body):
    attempt = quiz_attempt_consume(uid, body.get("attempt_id"), "challenge")
    if not attempt:
        return err("جلسة التحدّي غير صالحة أو منتهية أو سبق إرسال نتيجتها. أعد فتح التحدّي.", 409)
    score, total, subject = attempt["score"], attempt["total"], attempt["subject"]
    with db() as con:
        n = con.execute(
            "INSERT OR IGNORE INTO challenge_done(user_id,day,score,total) VALUES(?,?,?,?)",
            (uid, today_key(), score, total),
        ).rowcount
        if n:
            con.execute(
                "INSERT INTO quiz_results(user_id,subject,score,total,created_at,kind) VALUES(?,?,?,?,?,'challenge')",
                (uid, subject, score, total, now_iso()),
            )
    if n:
        touch_activity(uid, score * 2 + 3)
    return {"ok": True, "counted": bool(n), "score": score, "total": total}
def lb_rows(kind, limit=30):
    wk = (baghdad_now() - timedelta(days=6)).strftime("%Y-%m-%d")
    ok = "u.hide_lb=0 AND u.banned=0"
    with db() as con:
        if kind == "study_day":
            q, a = f"SELECT a.user_id uid, a.focus_min v, u.first_name n FROM activity a JOIN users u ON u.user_id=a.user_id WHERE a.day=? AND a.focus_min>0 AND {ok} ORDER BY v DESC LIMIT ?", (today_key(), limit)
        elif kind == "study_week":
            q, a = f"SELECT a.user_id uid, SUM(a.focus_min) v, u.first_name n FROM activity a JOIN users u ON u.user_id=a.user_id WHERE a.day>=? AND {ok} GROUP BY a.user_id HAVING v>0 ORDER BY v DESC LIMIT ?", (wk, limit)
        elif kind == "points":
            q, a = f"SELECT a.user_id uid, SUM(a.points) v, u.first_name n FROM activity a JOIN users u ON u.user_id=a.user_id WHERE {ok} GROUP BY a.user_id HAVING v>0 ORDER BY v DESC LIMIT ?", (limit,)
        else:
            q, a = f"SELECT g.user_id uid, g.stars v, u.first_name n FROM game g JOIN users u ON u.user_id=g.user_id WHERE g.stars>0 AND {ok} ORDER BY v DESC LIMIT ?", (limit,)
        return [dict(r) for r in con.execute(q, a)]

def api_lb(uid, user, body):
    kind = str(body.get("kind") or "study_day")
    if kind not in LB_KINDS: return err("نوع غير معروف")
    if not _rate(("lb", uid), 40, 60): return err("بطّئ شوي", 429)
    rows = lb_rows(kind, 30)
    out = [{"rank": i, "name": (r["n"] or "طالب")[:18], "v": int(r["v"] or 0), "me": r["uid"] == int(uid), "ref": player_ref(r["uid"])} for i, r in enumerate(rows, 1)]
    me = next((x for x in out if x["me"]), None)
    mine = None
    if not me:
        allr = lb_rows(kind, 1000)
        for i, r in enumerate(allr, 1):
            if r["uid"] == int(uid): mine = {"rank": i, "name": "أنت", "v": int(r["v"] or 0), "me": True, "ref": player_ref(uid)}; break
    return {"kind": kind, "title": LB_KINDS[kind][0], "unit": LB_KINDS[kind][1], "rows": out[:20], "mine": me or mine}

def api_board(uid, user, body):
    return {"board": leaderboard(uid), "week_points": activity_totals(uid)["week_points"]}

def api_focus(uid, user, body):
    try: mins = int(body.get("minutes"))
    except (TypeError, ValueError): return err("بيانات غير صالحة")
    if not 1 <= mins <= 240: return err("المدة بين 1 و240 دقيقة")
    if hit_limited(_API_HITS, ("focus", uid), 12, 3600): return err("سجّلت جلسات كثيرة خلال ساعة.", 429)
    sub = _subj(body)
    focus_log(uid, mins, sub, str(body.get("note") or "")); touch_activity(uid, max(1, mins // 5), mins); _LIM.pop(uid, None)
    return {"ok": True, **focus_stats(uid)}

def api_focus_stats(uid, user, body):
    return focus_stats(uid)

def api_focus_goal(uid, user, body):
    g = _to_int(body.get("goal"), 10, 600)
    if not g: return err("الهدف بين 10 و600 دقيقة")
    with db() as con: con.execute("UPDATE users SET focus_goal=? WHERE user_id=?", (g, uid))
    return {"ok": True, "goal": g}

def api_player(uid, user, body):
    t, pos = player_by_ref(str(body.get("ref") or "")[:20])
    if not t: return err("هذا اللاعب غير متاح للعرض", 404)
    p = player_profile(t); p["rank"] = pos
    return p

def api_profile(uid, user, body):
    grade = str(body.get("grade") or "").strip()[:30]
    pref = body.get("preferred_subject") if body.get("preferred_subject") in SUBJECTS else ""
    with db() as con:
        con.execute("UPDATE users SET grade=?, preferred_subject=?, hide_lb=? WHERE user_id=?", (grade, pref, 1 if body.get("hide_lb") else 0, uid))
    return {"ok": True}

def api_clear(uid, user, body):
    db_clear_history(uid, 0); db_event(uid, "history_cleared", "miniapp")
    return {"ok": True}

ROUTES_GET = {"/api/init": api_init, "/api/board": api_board, "/api/chats": api_chat_list}
ROUTES_POST = {"/api/subject": api_subject, "/api/library": api_library, "/api/chat": api_chat, "/api/chats": api_chat_list, "/api/chat_history": api_chat_history, "/api/chat_delete": api_chat_delete, "/api/chat_rename": api_chat_rename, "/api/chat_pin": api_chat_pin, "/api/chat_edit": api_chat_edit, "/api/chat_regenerate": api_chat_regenerate, "/api/ocr": api_ocr, "/api/opinion": api_opinion, "/api/focus": api_focus, "/api/profile": api_profile, "/api/clear": api_clear, "/api/quiz": api_quiz, "/api/review": api_review, "/api/quiz/pick": api_quiz_pick, "/api/quiz_result": api_quiz_result, "/api/challenge_result": api_challenge_result, "/api/challenge": api_challenge}

# ── لوحة الإدارة داخل التطبيق (للمشرفين) ──
_UP_JOBS = {}
_UPLOAD_SEM = threading.BoundedSemaphore(2)

def _need_admin(uid):
    return None if is_admin(uid) else err("هذه الصفحة للمشرفين فقط.", 403)

def _need_owner(uid):
    return None if is_owner(uid) else err("هذا الإجراء للمالك فقط.", 403)

def _to_int(v, lo, hi):
    try: x = int(v)
    except (TypeError, ValueError): return None
    return x if lo <= x <= hi else None

def api_admin_overview(uid, user, body):
    g = _need_admin(uid)
    if g: return g
    with db() as con:
        counts = {"users": con.execute("SELECT COUNT(*) n FROM users").fetchone()["n"],
                  "materials": con.execute("SELECT COUNT(*) n FROM materials WHERE active=1").fetchone()["n"],
                  "chapters": con.execute("SELECT COUNT(*) n FROM chapters").fetchone()["n"],
                  "teachers": con.execute("SELECT COUNT(*) n FROM teachers WHERE active=1").fetchone()["n"]}
        chs = [dict(r) for r in con.execute("SELECT id,subject,title FROM chapters ORDER BY subject,ord,id")]
        mats = [dict(r) for r in con.execute("SELECT id,title,subject,telegram_url url FROM materials WHERE active=1 ORDER BY id DESC LIMIT 60")]
    out = {"is_owner": is_owner(uid), "counts": counts, "chapters": chs, "materials": mats,
           "sources": [{"id": r["id"], "title": r["title"], "subject": r["subject"], "kind": r["kind"], "pages": r["pages"], "chunks": r["chunks"]} for r in sources_list(("book",))],
           "teachers": [{"id": t["id"], "name": t["name"], "subject": subject_key(t["subject"]), "youtube": t["youtube_url"], "notes": t["notes"]} for t in teachers_of()],
           "max_upload_mb": MAX_UPLOAD // (1024 * 1024), "ocr_pages": OCR_MAX_PAGES}
    if is_owner(uid): out["admins"] = admin_list()
    return out

def api_admin_chapter(uid, user, body):
    g = _need_admin(uid)
    if g: return g
    sub, title = _subj(body), str(body.get("title") or "").strip()[:120]
    if not sub or not title: return err("اختر المادة واكتب عنوان الفصل")
    order = len(chapters_of(sub)) + 1
    with db() as con: con.execute("INSERT INTO chapters(subject,title,ord) VALUES(?,?,?) ON CONFLICT(subject,title) DO NOTHING", (sub, title, order))
    return {"ok": True}

def api_admin_chapter_del(uid, user, body):
    g = _need_admin(uid)
    if g: return g
    with db() as con: con.execute("DELETE FROM chapters WHERE id=?", (_to_int(body.get("id"), 1, 10**9) or 0,))
    return {"ok": True}

def api_admin_autochapters(uid, user, body):
    g = _need_admin(uid)
    if g: return g
    sub = _subj(body)
    if not sub: return err("اختر المادة")
    def run():
        try: titles = autochapters(sub)
        except RuntimeError as e: return err(str(e), 422)
        return {"ok": True, "count": len(titles), "titles": titles}
    return heavy_api(uid, run, count=False)

def api_admin_teacher(uid, user, body):
    g = _need_admin(uid)
    if g: return g
    name, sub = str(body.get("name") or "").strip()[:80], _subj(body)
    url, notes = str(body.get("youtube") or "").strip()[:300], str(body.get("notes") or "").strip()[:400]
    if not name or not sub: return err("اكتب اسم المدرّس واختر المادة")
    if url and not url.startswith("https://"): return err("رابط القناة يجب أن يبدأ بـ https://")
    with db() as con: con.execute("INSERT INTO teachers(name,subject,youtube_url,notes,created_at) VALUES(?,?,?,?,?)", (name, sub, url, notes, now_iso()))
    return {"ok": True}

def api_admin_teacher_del(uid, user, body):
    g = _need_admin(uid)
    if g: return g
    with db() as con: con.execute("UPDATE teachers SET active=0 WHERE id=?", (_to_int(body.get("id"), 1, 10**9) or 0,))
    return {"ok": True}

def api_admin_material(uid, user, body):
    g = _need_admin(uid)
    if g: return g
    title, sub, url = str(body.get("title") or "").strip()[:120], _subj(body), str(body.get("url") or "").strip()[:300]
    if not title or not sub: return err("اكتب عنوان الملزمة واختر المادة")
    if not url.startswith(("https://t.me/", "https://telegram.me/")): return err("الرابط يجب أن يكون رابط تيليجرام (https://t.me/…)")
    material_add(title, sub, url, by=uid)
    return {"ok": True}

def api_admin_material_del(uid, user, body):
    g = _need_admin(uid)
    if g: return g
    with db() as con: con.execute("UPDATE materials SET active=0 WHERE id=?", (_to_int(body.get("id"), 1, 10**9) or 0,))
    return {"ok": True}

def api_admin_source_del(uid, user, body):
    g = _need_admin(uid)
    if g: return g
    sid = _to_int(body.get("id"), 1, 10**9)
    return {"ok": True} if sid and source_delete(sid) else err("المصدر غير موجود", 404)

def api_admin_admin_add(uid, user, body):
    g = _need_owner(uid)
    if g: return g
    t = _to_int(body.get("user_id"), 1, 10**15)
    if not t: return err("اكتب رقم المستخدم (رقم تيليجرام) بالأرقام فقط")
    if t in OWNER_IDS: return err("هذا الحساب مالك أصلاً")
    admin_add(t, uid); db_event(t, "admin_added", uid)
    try: say(t, "تمت إضافتك مشرفاً في المدرّس الذكي. افتح التطبيق من حسابي ثم لوحة الإدارة.")
    except Exception: pass
    return {"ok": True}

def api_admin_admin_del(uid, user, body):
    g = _need_owner(uid)
    if g: return g
    t = _to_int(body.get("user_id"), 1, 10**15)
    return {"ok": True} if t and admin_del(t) else err("هذا الحساب ليس مشرفاً", 404)

def api_admin_job(uid, user, body):
    g = _need_admin(uid)
    if g: return g
    j = _UP_JOBS.get(str(body.get("id") or ""))
    if not j or (j["uid"] != uid and not is_owner(uid)): return err("المهمة غير موجودة", 404)
    return {k: j[k] for k in ("status", "pct", "msg") } | ({"result": j["result"]} if j.get("result") else {})

def validate_upload_meta(m):
    if not isinstance(m, dict): return None, "بيانات غير صالحة"
    fn = str(m.get("filename") or "")[:200]
    if Path(fn).suffix.lower() not in (".pdf", ".docx", ".txt"): return None, "المدعوم: PDF / DOCX / TXT"
    kind = m.get("kind") if m.get("kind") in ("book",) else None
    sub = m.get("subject") if m.get("subject") in SUBJECTS else None
    title = str(m.get("title") or "").strip()[:120]
    if not kind or not sub or not title: return None, "اختر النوع والمادة واكتب العنوان"
    out = {"filename": fn, "kind": kind, "subject": sub, "title": title, "year": _to_int(m.get("year"), 1990, 2035),
           "round": (str(m.get("round") or "")[:30] or None), "append_to": None, "start_page": _to_int(m.get("start_page"), 1, 5000)}
    a = _to_int(m.get("append_to"), 1, 10**9)
    if a:
        with db() as con: r = con.execute("SELECT kind FROM sources WHERE id=?", (a,)).fetchone()
        if not r or r["kind"] != kind: return None, "الملف الذي اخترته للإضافة إليه غير موجود"
        out["append_to"] = a
    return out, None

def start_upload_job(uid, raw, meta):
    st, key = claim(uid, "ingest")
    if st: return err("عندك رفع جارٍ، انتظر حتى ينتهي." if st == 1 else "النظام مشغول، جرّب بعد قليل.", 429 if st == 1 else 503)
    jid = secrets.token_hex(6)
    _UP_JOBS[jid] = {"uid": uid, "status": "run", "pct": 0, "msg": "جاري قراءة الملف…", "t": time.time()}
    def job():
        j = _UP_JOBS[jid]
        try:
            prog = lambda i, n: j.update(pct=int(100 * i / max(n, 1)), msg=f"قراءة الصفحات الممسوحة {i} من {n}")
            res = ingest_bytes(raw, meta["filename"], meta["title"], meta["subject"], meta["kind"], uid, meta["year"], meta["round"], prog, meta["append_to"], meta["start_page"])
            db_event(uid, f"{meta['kind']}_added", f"{meta['title']}:{res['chunks']}")
            j.update(status="done", pct=100, msg="تمت الإضافة", result={"pages": res["pages"], "chunks": res["chunks"], "notes": res["notes"], "appended": bool(res.get("appended"))})
        except Exception as e:
            STATS["errors"] += 1; log.warning("upload job: %s", e)
            j.update(status="error", msg=str(e)[:250])
    submit(key, job)
    return {"job": jid}

ROUTES_GET.update({"/api/admin/overview": api_admin_overview, "/api/admin/job": api_admin_job})
ROUTES_POST.update({"/api/admin/chapter": api_admin_chapter, "/api/admin/chapter_del": api_admin_chapter_del, "/api/admin/autochapters": api_admin_autochapters,
                    "/api/admin/teacher": api_admin_teacher, "/api/admin/teacher_del": api_admin_teacher_del,
                    "/api/admin/material": api_admin_material, "/api/admin/material_del": api_admin_material_del,
                    "/api/admin/source_del": api_admin_source_del, "/api/admin/admin_add": api_admin_admin_add, "/api/admin/admin_del": api_admin_admin_del})
ROUTES_GET.update({"/api/player": api_player, "/api/focus_stats": api_focus_stats})
ROUTES_POST.update({"/api/focus_goal": api_focus_goal})


# ══════════════════════════════════════════════════════════════════
#        النجوم + المزرعة + المتجر + تيوب (محاضرات المدرّسين)
# ══════════════════════════════════════════════════════════════════

CROPS = [("potato", "بطاطا", 25, 15), ("carrot", "جزر", 50, 25), ("tomato", "طماطم", 75, 40), ("watermelon", "بطيخ", 100, 50), ("corn", "ذرة", 120, 60),
         ("kiwi", "كيوي", 150, 75), ("strawberry", "فراولة", 250, 125), ("cherry", "كرز", 350, 175), ("banana", "موز", 400, 200), ("lemon", "ليمون", 500, 250),
         ("grape", "عنب", 600, 300), ("orange", "برتقال", 700, 350), ("blueberry", "توت", 800, 400), ("peach", "خوخ", 900, 450), ("apple", "تفاح", 1000, 500),
         ("pineapple", "أناناس", 1200, 600), ("pumpkin", "قرع", 1500, 750)]
CROP = {k: {"key": k, "name": n, "cost": c, "need": m, "sell": int(c * 1.6)} for k, n, c, m in CROPS}
FREE_THEMES = ("dark", "light", "emerald", "sunset", "p_girls")
THEME_SHOP = {"sky": ("سماوي", 150), "lime": ("ليموني", 150), "rose": ("وردي", 200), "royal": ("ملكي", 400), "gold": ("ذهبي", 800),
              "p_horses": ("المهرات", 300), "p_noor": ("المحقق نور", 300), "p_kian": ("كيان", 300), "p_rami": ("رامي", 300), "p_karar": ("قرار", 300)}
STICKER_SHOP = {"star": ("نجمة", 50), "moon": ("هلال", 100), "book": ("كتاب", 100), "cloud": ("غيمة", 150), "heart": ("قلب", 150),
                "cat": ("قطة", 250), "rocket": ("صاروخ", 300), "crown": ("تاج", 600)}
MAX_PLOTS = 9
START_STARS = 50

def game_init():
    with db() as con:
        con.executescript("""
            CREATE TABLE IF NOT EXISTS game(user_id INTEGER PRIMARY KEY, stars INTEGER NOT NULL DEFAULT 50, plots INTEGER NOT NULL DEFAULT 1,
                theme TEXT NOT NULL DEFAULT 'dark', sticker TEXT NOT NULL DEFAULT '', owned TEXT NOT NULL DEFAULT '[]', earned INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS farm(user_id INTEGER NOT NULL, plot INTEGER NOT NULL, crop TEXT NOT NULL, progress INTEGER NOT NULL DEFAULT 0,
                planted_at TEXT NOT NULL, PRIMARY KEY(user_id, plot));
            CREATE TABLE IF NOT EXISTS yt_follow(user_id INTEGER NOT NULL, teacher_id INTEGER NOT NULL, PRIMARY KEY(user_id, teacher_id));
            CREATE TABLE IF NOT EXISTS yt_sub(user_id INTEGER NOT NULL, cid TEXT NOT NULL, title TEXT NOT NULL DEFAULT '', added_at TEXT NOT NULL DEFAULT '', PRIMARY KEY(user_id, cid));
            CREATE TABLE IF NOT EXISTS house(user_id INTEGER PRIMARY KEY, name TEXT NOT NULL DEFAULT 'بيتي', owned TEXT NOT NULL DEFAULT '[]', placed TEXT NOT NULL DEFAULT '{}',
                chars TEXT NOT NULL DEFAULT '[]', created_at TEXT NOT NULL DEFAULT '');
            CREATE TABLE IF NOT EXISTS cities(user_id INTEGER PRIMARY KEY, name TEXT NOT NULL, norm TEXT NOT NULL UNIQUE, created_at TEXT NOT NULL, changes INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS world(user_id INTEGER PRIMARY KEY, objs TEXT NOT NULL DEFAULT '{}', lands TEXT NOT NULL DEFAULT '[]', cleared TEXT NOT NULL DEFAULT '[]', bx INTEGER NOT NULL DEFAULT 50, by INTEGER NOT NULL DEFAULT 50, nid INTEGER NOT NULL DEFAULT 1);
            CREATE TABLE IF NOT EXISTS town(user_id INTEGER PRIMARY KEY, items TEXT NOT NULL DEFAULT '{}', bx INTEGER NOT NULL DEFAULT 4, by INTEGER NOT NULL DEFAULT 5, ready TEXT NOT NULL DEFAULT '{}');
            CREATE TABLE IF NOT EXISTS house_invites(id INTEGER PRIMARY KEY AUTOINCREMENT, from_id INTEGER NOT NULL, to_id INTEGER NOT NULL, created_at REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS friends(user_id INTEGER NOT NULL, friend_id INTEGER NOT NULL, PRIMARY KEY(user_id, friend_id));
            CREATE TABLE IF NOT EXISTS rooms(code TEXT PRIMARY KEY, name TEXT NOT NULL, owner INTEGER NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS room_members(code TEXT NOT NULL, user_id INTEGER NOT NULL, last_seen REAL NOT NULL DEFAULT 0, studying INTEGER NOT NULL DEFAULT 0,
                since REAL NOT NULL DEFAULT 0, PRIMARY KEY(code, user_id));
        """)
        gc = {r["name"] for r in con.execute("PRAGMA table_info(game)")}
        if "fcode" not in gc: con.execute("ALTER TABLE game ADD COLUMN fcode TEXT DEFAULT ''")
        if "qday" not in gc: con.execute("ALTER TABLE game ADD COLUMN qday TEXT DEFAULT ''")
        if "qstars" not in gc: con.execute("ALTER TABLE game ADD COLUMN qstars INTEGER DEFAULT 0")
        con.execute("CREATE TABLE IF NOT EXISTS wlands(bx INTEGER NOT NULL, by INTEGER NOT NULL, user_id INTEGER NOT NULL, PRIMARY KEY(bx,by))")
        con.execute("CREATE TABLE IF NOT EXISTS whelp(user_id INTEGER NOT NULL, target INTEGER NOT NULL, at REAL NOT NULL)")
        wc = {r["name"] for r in con.execute("PRAGMA table_info(world)")}
        if "hs" not in wc: con.execute("ALTER TABLE world ADD COLUMN hs INTEGER NOT NULL DEFAULT -1")
        if "tv" not in wc: con.execute("ALTER TABLE world ADD COLUMN tv INTEGER NOT NULL DEFAULT 0")
        if "channel_id" not in {r["name"] for r in con.execute("PRAGMA table_info(teachers)")}:
            con.execute("ALTER TABLE teachers ADD COLUMN channel_id TEXT DEFAULT ''")

def game_row(uid):
    with db() as con:
        con.execute("INSERT OR IGNORE INTO game(user_id,stars) VALUES(?,?)", (int(uid), START_STARS))
        return dict(con.execute("SELECT * FROM game WHERE user_id=?", (int(uid),)).fetchone())

def game_owned(row):
    try: return [x for x in json.loads(row.get("owned") or "[]") if isinstance(x, str)]
    except Exception: return []

def game_on_focus(uid, mins):
    """كل دقيقة تركيز = نجمة (+20% للجلسات 50 دقيقة فأكثر) وتسقي كل نباتات المزرعة."""
    game_row(uid)
    gain = mins + (mins // 5 if mins >= 50 else 0)
    with db() as con:
        con.execute("UPDATE game SET stars=stars+?, earned=earned+? WHERE user_id=?", (gain, gain, int(uid)))
        con.execute("UPDATE farm SET progress=progress+? WHERE user_id=?", (int(mins), int(uid)))
    return gain

QUIZ_DAILY_CAP = 120
def game_on_quiz(uid, score, total):
    """نجمتان لكل إجابة صحيحة (+5 للعلامة الكاملة بـ5 أسئلة فأكثر)، بسقف يومي حتى لا تُستغل."""
    g = game_row(uid); day = today_key()
    used = g.get("qstars") or 0 if g.get("qday") == day else 0
    gain = min(max(0, score * 2 + (5 if total >= 5 and score == total else 0)), max(0, QUIZ_DAILY_CAP - used))
    if gain <= 0: return 0
    with db() as con:
        con.execute("UPDATE game SET stars=stars+?, earned=earned+?, qday=?, qstars=? WHERE user_id=?", (gain, gain, day, used + gain, int(uid)))
    return gain

def game_state(uid):
    g = game_row(uid)
    with db() as con:
        plots = [dict(r) for r in con.execute("SELECT plot,crop,progress FROM farm WHERE user_id=? ORDER BY plot", (int(uid),))]
    farm = []
    for r in plots:
        c = CROP.get(r["crop"])
        if c: farm.append({"plot": r["plot"], "crop": r["crop"], "progress": min(r["progress"], c["need"]), "need": c["need"], "ready": r["progress"] >= c["need"], "sell": c["sell"]})
    owned = game_owned(g)
    return {"stars": g["stars"], "earned": g["earned"], "plots": g["plots"], "max_plots": MAX_PLOTS, "unlock_cost": (300 * g["plots"] * _pmult("plot") // 100) if g["plots"] < MAX_PLOTS else 0,
            "theme": g["theme"], "sticker": g["sticker"], "owned": owned, "farm": farm,
            "crops": list(CROP.values()),
            "themes": [{"key": k, "name": n, "price": p, "owned": k in owned} for k, (n, p) in THEME_SHOP.items()],
            "stickers": [{"key": k, "name": n, "price": p, "owned": k in owned} for k, (n, p) in STICKER_SHOP.items()]}

def _spend(uid, cost):
    with db() as con:
        return con.execute("UPDATE game SET stars=stars-? WHERE user_id=? AND stars>=?", (int(cost), int(uid), int(cost))).rowcount == 1

def api_game(uid, user, body):
    return game_state(uid)

def api_farm(uid, user, body):
    act = str(body.get("action") or "")
    g = game_row(uid)
    if act == "unlock":
        if g["plots"] >= MAX_PLOTS: return err("كل المربعات مفتوحة")
        cost = 300 * g["plots"] * _pmult("plot") // 100
        if not _spend(uid, cost): return err("كوينزاتك لا تكفي لفتح مربع جديد")
        with db() as con: con.execute("UPDATE game SET plots=plots+1 WHERE user_id=?", (int(uid),))
    elif act in ("plant", "harvest"):
        try: plot = int(body.get("plot"))
        except (TypeError, ValueError): return err("مربع غير صالح")
        if not 0 <= plot < g["plots"]: return err("هذا المربع مقفل")
        with db() as con: cur = con.execute("SELECT crop,progress FROM farm WHERE user_id=? AND plot=?", (int(uid), plot)).fetchone()
        if act == "plant":
            c = CROP.get(str(body.get("crop") or ""))
            if cur: return err("المربع مزروع مسبقاً")
            if not c: return err("محصول غير معروف")
            if not _spend(uid, c["cost"]): return err("كوينزاتك لا تكفي لهذا المحصول")
            with db() as con: con.execute("INSERT OR REPLACE INTO farm(user_id,plot,crop,progress,planted_at) VALUES(?,?,?,0,?)", (int(uid), plot, c["key"], now_iso()))
        else:
            if not cur: return err("المربع فارغ")
            c = CROP.get(cur["crop"])
            if not c or cur["progress"] < c["need"]: return err("المحصول لم ينضج بعد، يحتاج مزيداً من ساعات الدراسة")
            with db() as con:
                if con.execute("DELETE FROM farm WHERE user_id=? AND plot=?", (int(uid), plot)).rowcount:
                    con.execute("UPDATE game SET stars=stars+? WHERE user_id=?", (c["sell"], int(uid)))
    else:
        return err("طلب غير معروف")
    return game_state(uid)

def api_shop(uid, user, body):
    act, kind, key = str(body.get("action") or ""), str(body.get("kind") or ""), str(body.get("key") or "")
    g = game_row(uid); owned = game_owned(g)
    cat = THEME_SHOP if kind == "theme" else STICKER_SHOP if kind == "sticker" else None
    if cat is None: return err("طلب غير صالح")
    if act == "buy":
        if key not in cat: return err("عنصر غير موجود")
        if key in owned: return err("تملكه مسبقاً")
        if not _spend(uid, cat[key][1]): return err("كوينزاتك لا تكفي")
        owned.append(key)
        with db() as con: con.execute("UPDATE game SET owned=? WHERE user_id=?", (json.dumps(owned), int(uid)))
    elif act == "equip":
        col = "theme" if kind == "theme" else "sticker"
        if kind == "theme" and key not in FREE_THEMES and key not in owned: return err("اشترِ الثيم أولاً")
        if kind == "sticker" and key and key not in owned: return err("اشترِ الملصق أولاً")
        if kind == "theme" and key not in FREE_THEMES and key not in THEME_SHOP: return err("ثيم غير موجود")
        with db() as con: con.execute(f"UPDATE game SET {col}=? WHERE user_id=?", (key, int(uid)))
    else:
        return err("طلب غير صالح")
    return game_state(uid)

# ── تيوب: محاضرات من قنوات المدرّسين عبر RSS الرسمي (بلا مفتاح API) ──
YT_TTL = 1800
_YT = {}; _YT_BAD = {}; _YT_META = {}; _YT_L = threading.Lock()
_YT_HDR = {"User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36", "Accept-Language": "ar,en;q=0.8", "Cookie": "CONSENT=YES+1; SOCS=CAI"}

def yt_channel_id(t):
    cid = (t.get("channel_id") or "").strip()
    if cid: return cid
    url = (t.get("youtube_url") or "").strip()
    m = re.search(r"/channel/(UC[\w-]{20,})", url)
    if not m and (url.startswith("https://") and "youtube.com" in url or "youtu.be" in url):
        if time.time() - _YT_BAD.get(url, 0) < 3600: return ""
        try:
            r = requests.get(url, headers=_YT_HDR, timeout=10)
            m = (re.search(r'"channelId":"(UC[\w-]{22})"', r.text) or re.search(r'channel_id=(UC[\w-]{22})', r.text)
                 or re.search(r'itemprop="(?:identifier|channelId)" content="(UC[\w-]{22})"', r.text) or re.search(r'/channel/(UC[\w-]{22})', r.text))
        except Exception as e:
            log.warning("yt resolve: %s", e); m = None
    if not m:
        _YT_BAD[url] = time.time(); return ""
    cid = m.group(1)
    try:
        with db() as con: con.execute("UPDATE teachers SET channel_id=? WHERE id=?", (cid, t["id"]))
    except Exception: pass
    return cid

def yt_fetch(cid):
    """آخر فيديوهات القناة (بالكاش 30 دقيقة، وعند الفشل نُبقي القديم)."""
    now = time.time()
    with _YT_L: hit = _YT.get(cid)
    if hit and now - hit[0] < YT_TTL: return hit[1]
    try:
        import xml.etree.ElementTree as ET
        r = requests.get("https://www.youtube.com/feeds/videos.xml", params={"channel_id": cid}, headers=_YT_HDR, timeout=10)
        r.raise_for_status()
        ns = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
        root = ET.fromstring(r.content); out = []
        _YT_META[cid] = (root.findtext("a:title", "", ns) or "").strip()[:80]
        for e in root.findall("a:entry", ns)[:15]:
            vid = (e.findtext("yt:videoId", "", ns) or "").strip()
            if not re.fullmatch(r"[\w-]{11}", vid): continue
            out.append({"id": vid, "title": (e.findtext("a:title", "", ns) or "").strip()[:160], "published": (e.findtext("a:published", "", ns) or "")[:19]})
        with _YT_L: _YT[cid] = (now, out)
        return out
    except Exception as e:
        log.warning("yt feed %s: %s", cid, str(e)[:80])
        with _YT_L: _YT[cid] = (now - YT_TTL + 120, hit[1] if hit else [])
        return hit[1] if hit else []

def yt_teachers():
    with db() as con:
        return [dict(r) for r in con.execute("""
            SELECT t.id,t.name,t.subject,t.youtube_url,COALESCE(t.channel_id,'') channel_id,
                   COUNT(f.user_id) followers
            FROM teachers t LEFT JOIN yt_follow f ON f.teacher_id=t.id
            WHERE t.active=1 AND t.youtube_url<>''
            GROUP BY t.id ORDER BY followers DESC,t.id DESC
        """)]

def api_yt_home(uid, user, body):
    mode = "mine" if body.get("mode") == "mine" else "all"
    q = ar_norm(str(body.get("q") or "")[:60]); channel_q = ar_norm(str(body.get("channel_q") or q)[:60]); subj = _subj(body)
    ts = yt_teachers()
    with db() as con: fol = {r["teacher_id"] for r in con.execute("SELECT teacher_id FROM yt_follow WHERE user_id=?", (int(uid),))}
    pool = [t for t in ts if (t["id"] in fol if mode == "mine" else True) and (not subj or subject_key(t["subject"]) == subj)]
    pool.sort(key=lambda t: (t["id"] not in fol, -int(t.get("followers", 0)), t["id"]))
    pool = pool[:14]
    def load(t):
        cid = yt_channel_id(t); t["channel_id"] = cid
        return t, (yt_fetch(cid) if cid else [])
    feed = []
    if pool:
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
            for t, vids in ex.map(load, pool):
                for v in vids:
                    if q and q not in ar_norm(v["title"] + " " + t["name"]): continue
                    feed.append({**v, "teacher_id": t["id"], "teacher": t["name"], "cid": t.get("channel_id") or "", "subject": subject_key(t["subject"]), "thumb": f"https://i.ytimg.com/vi/{v['id']}/mqdefault.jpg"})
    with db() as con: subs = [dict(r) for r in con.execute("SELECT cid,title FROM yt_sub WHERE user_id=? ORDER BY added_at DESC LIMIT 40", (int(uid),))]
    if mode == "mine" and not subj:
        def lsub(sc): return sc, yt_fetch(sc["cid"])
        if subs:
            with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
                for sc, vids in ex.map(lsub, subs[:12]):
                    for v in vids:
                        if q and q not in ar_norm(v["title"] + " " + sc["title"]): continue
                        feed.append({**v, "teacher_id": 0, "teacher": sc["title"], "cid": sc["cid"], "subject": "", "thumb": f"https://i.ytimg.com/vi/{v['id']}/mqdefault.jpg"})
    feed.sort(key=lambda v: v["published"], reverse=True)
    return {"teachers": [{"id": t["id"], "name": t["name"], "subject": subject_key(t["subject"]), "followed": t["id"] in fol, "cid": t.get("channel_id") or ""} for t in ts],
            "subs": subs, "feed": feed[:40], "followed": len(fol) + len(subs), "suggest": (yt_suggest(ts, q, subj) if mode == "all" else []),
            "channel_suggest": (yt_channel_search(channel_q, 8) if mode == "all" and len(channel_q) >= 2 else []),
            "api": bool(YT_KEY)}

def api_public_yt_home(body):
    """قائمة محاضرات عامة للزائر؛ لا تُحمّل أي بيانات أو تفضيلات شخصية."""
    public_body = dict(body or {})
    public_body["mode"] = "all"
    return api_yt_home(0, {"first_name": "زائر"}, public_body)

# ── اقتراحات تيوب عبر YouTube Data API (مفتاح YOUTUBE_API_KEY) ──
YT_SUG_TTL = 6 * 3600
_YT_SUG = {}
YT_MOTIVE = ["تحفيز طلاب السادس الاعدادي للدراسة", "كيف تذاكر بتركيز وتنجح", "طريقة تنظيم الوقت للمذاكرة", "قصة نجاح طالب بعد السادس الاعدادي"]
YT_SUBJ_Q = {}
def yt_search(q, n=8):
    if not YT_KEY: return []
    now = time.time(); hit = _YT_SUG.get(q)
    if hit and now - hit[0] < YT_SUG_TTL: return hit[1]
    try:
        r = requests.get("https://www.googleapis.com/youtube/v3/search", params={"part": "snippet", "q": q, "type": "video", "maxResults": n, "videoEmbeddable": "true",
            "safeSearch": "strict", "relevanceLanguage": "ar", "regionCode": "IQ", "key": YT_KEY}, timeout=10)
        r.raise_for_status(); out = []
        for it in r.json().get("items", []):
            vid = (it.get("id") or {}).get("videoId", ""); sn = it.get("snippet") or {}
            if not re.fullmatch(r"[\w-]{11}", vid or ""): continue
            out.append({"id": vid, "title": html.unescape(sn.get("title", ""))[:160], "published": (sn.get("publishedAt") or "")[:19], "channel": html.unescape(sn.get("channelTitle", ""))[:60], "cid": sn.get("channelId", "")})
        _YT_SUG[q] = (now, out); return out
    except Exception as e:
        log.warning("yt search: %s", str(e)[:100])
        _YT_SUG[q] = (now - YT_SUG_TTL + 300, hit[1] if hit else []); return hit[1] if hit else []

def yt_channel_search(q, n=8):
    """البحث عن قنوات يوتيوب حتى يگدر الطالب يكتشف مدرّساً ويتابعه."""
    q = str(q or "").strip()[:60]
    if not YT_KEY or len(q) < 2: return []
    key = "channel|" + q
    now = time.time(); hit = _YT_SUG.get(key)
    if hit and now - hit[0] < YT_SUG_TTL: return hit[1]
    try:
        r = requests.get("https://www.googleapis.com/youtube/v3/search", params={
            "part": "snippet", "q": q, "type": "channel", "maxResults": min(12, max(1, n)),
            "safeSearch": "strict", "relevanceLanguage": "ar", "regionCode": "IQ", "key": YT_KEY
        }, timeout=10)
        r.raise_for_status(); out = []
        for it in r.json().get("items", []):
            sn = it.get("snippet") or {}; cid = (it.get("id") or {}).get("channelId", "")
            if not _CID.match(cid or ""): continue
            thumbs = sn.get("thumbnails") or {}
            thumb = (thumbs.get("medium") or thumbs.get("default") or {}).get("url", "")
            out.append({"cid": cid, "title": html.unescape(sn.get("title", ""))[:100],
                        "description": html.unescape(sn.get("description", ""))[:220],
                        "thumb": thumb, "published": (sn.get("publishedAt") or "")[:19]})
        _YT_SUG[key] = (now, out); return out
    except Exception as e:
        log.warning("yt channel search: %s", str(e)[:100])
        _YT_SUG[key] = (now - YT_SUG_TTL + 300, hit[1] if hit else [])
        return hit[1] if hit else []

def yt_suggest(ts, q="", subj=""):
    """اقتراحات: غالبها عن المدرّسين المضافين ثم التحفيز."""
    if not YT_KEY: return []
    qs = []
    if q: qs = [q, q + " سادس اعدادي"]
    else:
        import random
        names = [t["name"] for t in ts]; random.shuffle(names)
        qs = [f"{n} شرح سادس اعدادي" for n in names[:3]] + [f"شرح {subj_name(subj)} سادس اعدادي العراق"] * bool(subj) + random.sample(YT_MOTIVE, 2)
        if not names: qs = [f"شرح {subj_name(subj)} سادس اعدادي العراق"] * bool(subj) + YT_MOTIVE[:3] + ["شرح منهج السادس الاعدادي العراق"]
    seen, out = set(), []
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        for lst in ex.map(yt_search, qs):
            for v in lst:
                if v["id"] not in seen: seen.add(v["id"]); out.append({**v, "thumb": f"https://i.ytimg.com/vi/{v['id']}/mqdefault.jpg", "teacher": v["channel"], "sug": 1})
    # تداخل بين المصادر حتى يختلط المحتوى
    return out[:24]

def api_yt_related(uid, user, body):
    vid = str(body.get("id") or ""); title = str(body.get("title") or "")[:80]
    out = []
    if YT_KEY and title:
        out = [{**v, "thumb": f"https://i.ytimg.com/vi/{v['id']}/mqdefault.jpg", "teacher": v["channel"], "sug": 1} for v in yt_search(title, 12) if v["id"] != vid]
    if len(out) < 6:
        for t in yt_teachers()[:6]:
            cid = yt_channel_id(t)
            for v in (yt_fetch(cid) if cid else [])[:4]:
                if v["id"] != vid and not any(o["id"] == v["id"] for o in out):
                    out.append({**v, "teacher": t["name"], "thumb": f"https://i.ytimg.com/vi/{v['id']}/mqdefault.jpg"})
    return {"related": out[:16]}

_CID = re.compile(r"^UC[\w-]{22}$")
def api_yt_sub(uid, user, body):
    cid = str(body.get("cid") or "").strip(); title = str(body.get("title") or "").strip()[:80]
    if not _CID.match(cid): return err("قناة غير صالحة")
    with db() as con:
        if body.get("on"):
            if con.execute("SELECT COUNT(*) n FROM yt_sub WHERE user_id=?", (int(uid),)).fetchone()["n"] >= 40: return err("وصلت حد الاشتراكات (40)")
            con.execute("INSERT OR REPLACE INTO yt_sub VALUES(?,?,?,?)", (int(uid), cid, title or _YT_META.get(cid, "قناة"), now_iso()))
        else: con.execute("DELETE FROM yt_sub WHERE user_id=? AND cid=?", (int(uid), cid))
    return {"ok": True}

def api_yt_channel(uid, user, body):
    cid = str(body.get("cid") or "").strip()
    if not _CID.match(cid): return err("قناة غير صالحة")
    vids = yt_fetch(cid)
    with db() as con:
        sub = con.execute("SELECT title FROM yt_sub WHERE user_id=? AND cid=?", (int(uid), cid)).fetchone()
        t = con.execute("SELECT id,name FROM teachers WHERE channel_id=? AND active=1", (cid,)).fetchone()
    title = (sub["title"] if sub else "") or (t["name"] if t else "") or _YT_META.get(cid) or str(body.get("title") or "")[:80] or "قناة"
    return {"cid": cid, "title": title, "subscribed": bool(sub), "teacher_id": t["id"] if t else 0,
            "videos": [{**v, "cid": cid, "teacher": title, "thumb": f"https://i.ytimg.com/vi/{v['id']}/mqdefault.jpg"} for v in vids]}

_PRES = {}
def api_presence(uid, user, body):
    now = time.time(); _PRES[int(uid)] = (now, bool(body.get("studying")))
    for k in [k for k, v in _PRES.items() if now - v[0] > 90]: _PRES.pop(k, None)
    return {"studying": sum(1 for v in _PRES.values() if v[1]), "online": len(_PRES)}

def api_admin_stars_list(uid, user, body):
    g = _need_admin(uid)
    if g: return g
    q = str(body.get("q") or "").strip()[:40]
    with db() as con:
        rows = con.execute("SELECT g.user_id id, g.stars, g.fcode, COALESCE(u.first_name,'') n FROM game g LEFT JOIN users u ON u.user_id=g.user_id ORDER BY g.stars DESC LIMIT 200").fetchall()
    out = [{"id": r["id"], "name": r["n"] or "طالب", "stars": r["stars"], "code": r["fcode"] or ""} for r in rows]
    if q: out = [o for o in out if q in str(o["id"]) or q in o["name"] or q.upper() == o["code"]]
    return {"users": out[:50]}

def api_admin_stars(uid, user, body):
    g = _need_admin(uid)
    if g: return g
    try: tid = int(body.get("id")); delta = int(body.get("delta"))
    except (TypeError, ValueError): return err("اكتب رقم الطالب والعدد")
    if not delta or abs(delta) > 1000000: return err("العدد غير صالح")
    game_row(tid)
    with db() as con:
        cur = con.execute("SELECT stars FROM game WHERE user_id=?", (tid,)).fetchone()["stars"]
        new = max(0, cur + delta)
        con.execute("UPDATE game SET stars=? WHERE user_id=?", (new, tid))
    log.info("admin %s stars %s: %+d -> %d", uid, tid, delta, new)
    return {"id": tid, "stars": new}

# ── لوحة تحكم الأزرار والإحصائيات (للمالك/المشرفين) ──
_BTN_KINDS = ("cb", "url", "webapp", "text"); _BTN_STYLES = ("", "primary", "success", "danger")

def api_admin_btns(uid, user, body):
    g = _need_admin(uid)
    if g: return g
    return {"btns": menu_load(True), "styles_native": _styles_supported()}

def _styles_supported():
    try: types.InlineKeyboardButton("x", callback_data="x", style="success"); return True
    except Exception: return False

def api_admin_btn_save(uid, user, body):
    g = _need_owner(uid)
    if g: return g
    label = str(body.get("label") or "").strip()[:40]; kind = str(body.get("kind") or "cb"); value = str(body.get("value") or "").strip()
    style = str(body.get("style") or ""); full = 1 if body.get("full") else 0; active = 0 if body.get("active") is False else 1
    if not label: return err("اكتب اسم الزر")
    if kind not in _BTN_KINDS or style not in _BTN_STYLES: return err("نوع غير صالح")
    if kind == "url" and not re.match(r"^(https?://|tg://)", value): return err("الرابط لازم يبدأ بـ https://")
    if kind == "text" and not value: return err("اكتب النص اللي يظهر عند الضغط")
    if kind == "cb" and not value.startswith("menu:"): return err("قيمة الزر الداخلي غير صالحة")
    if kind in ("text",): value = value[:1500]
    if kind == "url": value = value[:300]
    bid = body.get("id")
    with db() as con:
        if bid:
            if not con.execute("SELECT 1 FROM menu_btns WHERE id=?", (int(bid),)).fetchone(): return err("الزر غير موجود", 404)
            con.execute("UPDATE menu_btns SET label=?,kind=?,value=?,style=?,full=?,active=? WHERE id=?", (label, kind, value, style, full, active, int(bid)))
        else:
            if con.execute("SELECT COUNT(*) n FROM menu_btns").fetchone()["n"] >= 40: return err("وصلت الحد الأقصى (40 زر)")
            pos = (con.execute("SELECT COALESCE(MAX(pos),0)+1 p FROM menu_btns").fetchone()["p"])
            con.execute("INSERT INTO menu_btns(label,kind,value,style,pos,active,full) VALUES(?,?,?,?,?,?,?)", (label, kind, value, style, pos, active, full))
    return {"btns": menu_load(True)}

def api_admin_btn_del(uid, user, body):
    g = _need_owner(uid)
    if g: return g
    with db() as con: con.execute("DELETE FROM menu_btns WHERE id=?", (int(body.get("id") or 0),))
    return {"btns": menu_load(True)}

def api_admin_btn_move(uid, user, body):
    g = _need_owner(uid)
    if g: return g
    rows = menu_load(True); bid = int(body.get("id") or 0); d = -1 if int(body.get("dir") or 0) < 0 else 1
    ids = [r["id"] for r in rows]
    if bid not in ids: return err("الزر غير موجود", 404)
    i = ids.index(bid); j = i + d
    if 0 <= j < len(ids):
        ids[i], ids[j] = ids[j], ids[i]
        with db() as con:
            for p, x in enumerate(ids): con.execute("UPDATE menu_btns SET pos=? WHERE id=?", (p, x))
    return {"btns": menu_load(True)}

def api_admin_btn_reset(uid, user, body):
    g = _need_owner(uid)
    if g: return g
    with db() as con: con.execute("DELETE FROM menu_btns")
    return {"btns": menu_load(True)}

TILE_DEFAULTS = [("contrib", "ساهم بملزمة", 1),
                 ("town", "مزرعتي الكبيرة", 2), ("lb", "المتصدّرون", 3), ("rooms", "غرف الدراسة", 3), ("yt", "تيوب", 3)]
def tiles_get():
    with db() as con:
        con.execute("CREATE TABLE IF NOT EXISTS app_tiles(key TEXT PRIMARY KEY, label TEXT NOT NULL DEFAULT '', hidden INTEGER NOT NULL DEFAULT 0, pos INTEGER NOT NULL DEFAULT 0)")
        ov = {r["key"]: dict(r) for r in con.execute("SELECT * FROM app_tiles")}
    out = []
    for i, (k, lab, g) in enumerate(TILE_DEFAULTS):
        o = ov.get(k, {}); out.append({"key": k, "label": (o.get("label") or "").strip() or lab, "def": lab, "hidden": bool(o.get("hidden")), "group": g, "pos": o["pos"] if o and o.get("pos") else (i + 1) * 10})
    out.sort(key=lambda t: (t["group"], t["pos"]))
    return out

def api_admin_tiles(uid, user, body):
    g = _need_admin(uid)
    if g: return g
    k = body.get("key")
    if k is not None:
        k = str(k)
        if k not in {t[0] for t in TILE_DEFAULTS}: return err("غير صالح")
        cur = {t["key"]: t for t in tiles_get()}[k]
        label = str(body.get("label", cur["label"]))[:30].strip(); hidden = int(bool(body.get("hidden", cur["hidden"])))
        pos = cur["pos"]
        d = body.get("move")
        if d in (-1, 1):
            grp = [t for t in tiles_get() if t["group"] == cur["group"]]; i = [t["key"] for t in grp].index(k); j = i + d
            if 0 <= j < len(grp):
                with db() as con:
                    for n, t in enumerate(grp):
                        con.execute("INSERT INTO app_tiles(key,label,hidden,pos) VALUES(?,?,?,?) ON CONFLICT(key) DO UPDATE SET label=excluded.label,hidden=excluded.hidden,pos=excluded.pos",
                                    (t["key"], t["label"] if t["label"] != t["def"] else "", int(t["hidden"]), 0))
                    order = [t["key"] for t in grp]; order[i], order[j] = order[j], order[i]
                    for n, kk in enumerate(order): con.execute("UPDATE app_tiles SET pos=? WHERE key=?", ((n + 1) * 10 + cur["group"] * 1000, kk))
                return {"tiles": tiles_get()}
        with db() as con:
            con.execute("INSERT INTO app_tiles(key,label,hidden,pos) VALUES(?,?,?,?) ON CONFLICT(key) DO UPDATE SET label=excluded.label,hidden=excluded.hidden,pos=excluded.pos",
                        (k, "" if label == cur["def"] else label, hidden, pos))
        if body.get("reset"):
            with db() as con: con.execute("DELETE FROM app_tiles")
    elif body.get("reset"):
        with db() as con: con.execute("DELETE FROM app_tiles")
    return {"tiles": tiles_get()}

def api_admin_qbank(uid, user, body):
    g = _need_admin(uid)
    if g: return g
    if body.get("delete"): qb_delete([str(x) for x in (body["delete"] if isinstance(body["delete"], list) else [body["delete"]])][:50])
    sub = str(body.get("subject") or "all"); page = max(0, int(body.get("page") or 0)); q = str(body.get("q") or "").strip()[:40]; per = 20
    where = "status IN ('live','pend')"; p = []
    if sub != "all": where += " AND subject=?"; p.append(sub)
    if q:
        if q.lstrip("Qq").isdigit(): where += " AND id=?"; p.append(int(q.lstrip("Qq")))
        else: where += " AND q LIKE ?"; p.append("%" + q + "%")
    with db() as con:
        tot = con.execute(f"SELECT COUNT(*) n FROM qbank WHERE {where}", p).fetchone()["n"]
        rows = [dict(r) for r in con.execute(f"SELECT id,subject,q,opts,ans,explain,src,status,shown FROM qbank WHERE {where} ORDER BY id DESC LIMIT ? OFFSET ?", p + [per, page * per])]
    cnt = qb_counts()
    return {"total": tot, "page": page, "per": per, "items": rows, "on": qcfg("on", "0") == "1", "chan": bool(qcfg("chan")), "target": int(qcfg("target", "100") or 100),
            "counts": [{"s": s, "name": subj_name(s), "live": v.get("live", 0), "pend": v.get("pend", 0)} for s, v in cnt.items()]}

def _primary_channel():
    for c in CHANNEL_ENV:
        return int(c) if re.fullmatch(r"-?\d+", c) else c
    with db() as con: r = con.execute("SELECT chat_id FROM channels WHERE approved=1 ORDER BY added_at LIMIT 1").fetchone()
    return r["chat_id"] if r else None

def _stats_init():
    with db() as con:
        try: con.execute("ALTER TABLE users ADD COLUMN sub_chan INTEGER")
        except Exception: pass

def _day_ago(n): return (baghdad_now() - timedelta(days=n)).strftime("%Y-%m-%d")

def api_admin_stats(uid, user, body):
    g = _need_admin(uid)
    if g: return g
    _stats_init()
    d1, d7, d30 = _day_ago(1) , _day_ago(7), _day_ago(30)
    with db() as con:
        q1 = lambda sql, *a: con.execute(sql, a).fetchone()[0]
        out = {"total": q1("SELECT COUNT(*) FROM users"), "banned": q1("SELECT COUNT(*) FROM users WHERE banned=1"),
               "started": q1("SELECT COUNT(*) FROM users WHERE private_started=1"),
               "new1": q1("SELECT COUNT(*) FROM users WHERE joined_at>=?", d1), "new7": q1("SELECT COUNT(*) FROM users WHERE joined_at>=?", d7), "new30": q1("SELECT COUNT(*) FROM users WHERE joined_at>=?", d30),
               "act1": q1("SELECT COUNT(*) FROM users WHERE last_seen>=?", d1), "act7": q1("SELECT COUNT(*) FROM users WHERE last_seen>=?", d7), "act30": q1("SELECT COUNT(*) FROM users WHERE last_seen>=?", d30),
               "sub_yes": q1("SELECT COUNT(*) FROM users WHERE sub_chan=1"), "sub_no": q1("SELECT COUNT(*) FROM users WHERE sub_chan=0"), "sub_unk": q1("SELECT COUNT(*) FROM users WHERE sub_chan IS NULL"),
               "msgs": q1("SELECT COUNT(*) FROM messages WHERE role='user'"), "quizzes": q1("SELECT COUNT(*) FROM quiz_results"), "focus": q1("SELECT COALESCE(SUM(minutes),0) FROM focus_sessions")}
        days = {r["d"]: r["n"] for r in con.execute("SELECT substr(joined_at,1,10) d, COUNT(*) n FROM users WHERE joined_at>=? GROUP BY d", (_day_ago(13),))}
        out["series"] = [{"d": _day_ago(i)[5:], "n": days.get(_day_ago(i), 0)} for i in range(13, -1, -1)]
        out["top_btns"] = [dict(r) for r in con.execute("SELECT label,clicks FROM menu_btns WHERE clicks>0 ORDER BY clicks DESC LIMIT 8")] if con.execute("SELECT name FROM sqlite_master WHERE name='menu_btns'").fetchone() else []
    out["channel"] = bool(_primary_channel())
    return out

def api_admin_users(uid, user, body):
    g = _need_admin(uid)
    if g: return g
    _stats_init()
    q = str(body.get("q") or "").strip()[:40]; flt = str(body.get("f") or "all"); page = max(0, int(body.get("page") or 0))
    where, args = [], []
    if q.isdigit(): where.append("u.user_id=?"); args.append(int(q))
    elif q: where.append("(u.first_name LIKE ? OR u.username LIKE ?)"); args += [f"%{q}%", f"%{q}%"]
    if flt == "banned": where.append("u.banned=1")
    elif flt == "active": where.append("u.last_seen>=?"); args.append(_day_ago(7))
    elif flt == "sub": where.append("u.sub_chan=1")
    elif flt == "nosub": where.append("(u.sub_chan=0 OR u.sub_chan IS NULL)")
    w = ("WHERE " + " AND ".join(where)) if where else ""
    with db() as con:
        total = con.execute(f"SELECT COUNT(*) FROM users u {w}", args).fetchone()[0]
        rows = [dict(r) for r in con.execute(f"SELECT u.user_id id,u.first_name n,u.username un,u.joined_at j,u.last_seen ls,u.banned b,u.sub_chan sc FROM users u {w} ORDER BY u.last_seen DESC LIMIT 25 OFFSET ?", args + [page * 25])]
        ids = [r["id"] for r in rows]
        if ids:
            ph = ",".join("?" * len(ids))
            msgs = {r[0]: r[1] for r in con.execute(f"SELECT user_id,COUNT(*) FROM messages WHERE role='user' AND user_id IN ({ph}) GROUP BY user_id", ids)}
            qz = {r[0]: r[1] for r in con.execute(f"SELECT user_id,COUNT(*) FROM quiz_results WHERE user_id IN ({ph}) GROUP BY user_id", ids)}
            fm = {r[0]: r[1] for r in con.execute(f"SELECT user_id,COALESCE(SUM(minutes),0) FROM focus_sessions WHERE user_id IN ({ph}) GROUP BY user_id", ids)}
            try: gm = {r[0]: r[1] for r in con.execute(f"SELECT user_id,stars FROM game WHERE user_id IN ({ph})", ids)}
            except Exception: gm = {}
        else: msgs = qz = fm = gm = {}
    for r in rows:
        r.update(name=r.pop("n") or "طالب", msgs=msgs.get(r["id"], 0), quizzes=qz.get(r["id"], 0), focus=fm.get(r["id"], 0), coins=gm.get(r["id"], 0))
    return {"users": rows, "total": total, "page": page}

def api_admin_ban(uid, user, body):
    g = _need_owner(uid)
    if g: return g
    try: tid = int(body.get("id"))
    except (TypeError, ValueError): return err("رقم غير صالح")
    flag = 1 if body.get("flag") else 0
    if flag and tid in OWNER_IDS: return err("لا يمكن حظر المالك")
    with db() as con:
        con.execute("INSERT INTO users(user_id,joined_at,last_seen,banned) VALUES(?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET banned=excluded.banned", (tid, now_iso(), now_iso(), flag))
    _BAN.pop(tid, None); db_event(tid, "banned" if flag else "unbanned", uid)
    return {"id": tid, "banned": flag}

def api_admin_subcheck(uid, user, body):
    g = _need_admin(uid)
    if g: return g
    _stats_init(); ch = _primary_channel()
    if not ch: return err("ما أكو قناة معتمدة. اضبط CHANNEL_ID وخلّ البوت مشرفاً بالقناة.")
    one = body.get("id")
    with db() as con:
        if one: ids = [int(one)]
        else: ids = [r[0] for r in con.execute("SELECT user_id FROM users WHERE sub_chan IS NULL AND banned=0 ORDER BY last_seen DESC LIMIT 30")]
    done = bad = 0
    for tid in ids:
        try:
            st = bot.get_chat_member(ch, tid).status; val = 1 if st in ("member", "administrator", "creator") else 0
        except Exception as e:
            bad += 1
            if "chat not found" in str(e).lower() or "not enough rights" in str(e).lower() or "administrator" in str(e).lower(): return err("البوت لازم يكون مشرف بالقناة حتى يفحص الاشتراك.")
            continue
        with db() as con: con.execute("UPDATE users SET sub_chan=? WHERE user_id=?", (val, tid))
        done += 1; time.sleep(0.05)
    return {"checked": done, "failed": bad, "left": len(ids) - done - bad}

def api_yt_follow(uid, user, body):
    try: tid = int(body.get("id"))
    except (TypeError, ValueError): return err("مدرّس غير صالح")
    on = bool(body.get("on"))
    with db() as con:
        if not con.execute("SELECT 1 FROM teachers WHERE id=? AND active=1", (tid,)).fetchone(): return err("مدرّس غير موجود", 404)
        if on:
            if con.execute("SELECT COUNT(*) n FROM yt_follow WHERE user_id=?", (int(uid),)).fetchone()["n"] >= 60: return err("وصلت حد المتابعة")
            con.execute("INSERT OR IGNORE INTO yt_follow(user_id,teacher_id) VALUES(?,?)", (int(uid), tid))
        else: con.execute("DELETE FROM yt_follow WHERE user_id=? AND teacher_id=?", (int(uid), tid))
    return {"ok": True}

# ── الأصدقاء + غرف الدراسة ──
_CODE_AL = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
_RATE = {}
def _rate(uid, n=20, per=60):
    now = time.time(); lst = [t for t in _RATE.get(uid, []) if now - t < per]
    if len(lst) >= n: _RATE[uid] = lst; return False
    lst.append(now); _RATE[uid] = lst; return True
def _rcode(n):
    return "".join(random.choice(_CODE_AL) for _ in range(n))
def my_fcode(uid):
    g = game_row(uid)
    if g.get("fcode"): return g["fcode"]
    with db() as con:
        for _ in range(20):
            c = _rcode(6)
            if not con.execute("SELECT 1 FROM game WHERE fcode=?", (c,)).fetchone():
                con.execute("UPDATE game SET fcode=? WHERE user_id=?", (c, int(uid))); return c
    return ""
def _uname(con, uid):
    r = con.execute("SELECT first_name FROM users WHERE user_id=?", (int(uid),)).fetchone()
    return ((r["first_name"] if r else "") or "طالب")[:18]
def _studying(con, uid):
    r = con.execute("SELECT 1 FROM room_members WHERE user_id=? AND studying=1 AND last_seen>?", (int(uid), time.time() - 75)).fetchone()
    return bool(r)
def _are_friends(con, a, b):
    return bool(con.execute("SELECT 1 FROM friends WHERE user_id=? AND friend_id=?", (int(a), int(b))).fetchone())
def _share_room(con, a, b):
    return bool(con.execute("SELECT 1 FROM room_members x JOIN room_members y ON x.code=y.code WHERE x.user_id=? AND y.user_id=?", (int(a), int(b))).fetchone())
def _brief(con, fid):
    g = con.execute("SELECT stars,sticker,plots FROM game WHERE user_id=?", (int(fid),)).fetchone()
    td = con.execute("SELECT COALESCE(focus_min,0) f FROM activity WHERE user_id=? AND day=?", (int(fid), today_key())).fetchone()
    ready = 0
    for r in con.execute("SELECT crop,progress FROM farm WHERE user_id=?", (int(fid),)):
        c = CROP.get(r["crop"])
        if c and r["progress"] >= c["need"]: ready += 1
    return {"id": int(fid), "name": _uname(con, fid), "sticker": (g["sticker"] if g else ""), "stars": (g["stars"] if g else 0), "plots": (g["plots"] if g else 1),
            "ready": ready, "today": (td["f"] if td else 0), "studying": _studying(con, fid)}

def api_social(uid, user, body):
    code = my_fcode(uid)
    with db() as con:
        fr = [_brief(con, r["friend_id"]) for r in con.execute("SELECT friend_id FROM friends WHERE user_id=?", (int(uid),))]
    fr.sort(key=lambda f: (not f["studying"], -f["today"]))
    with db() as con:
        inv = [{"id": r["id"], "from": r["from_id"], "name": _uname(con, r["from_id"])} for r in con.execute(
            "SELECT id,from_id FROM house_invites WHERE to_id=? AND created_at>? ORDER BY id DESC LIMIT 10", (int(uid), time.time() - 3 * 86400))]
    return {"code": code, "friends": fr, "invites": inv}

def api_friend_add(uid, user, body):
    if not _rate(("fa", uid), 12): return err("حاول بعد قليل", 429)
    code = re.sub(r"[^A-Z2-9]", "", str(body.get("code") or "").upper())[:6]
    if len(code) != 6: return err("الكود 6 أحرف")
    my_fcode(uid)
    with db() as con:
        r = con.execute("SELECT user_id FROM game WHERE fcode=?", (code,)).fetchone()
        if not r: return err("ما لقيت هذا الكود", 404)
        fid = r["user_id"]
        if int(fid) == int(uid): return err("هذا كودك أنت")
        if con.execute("SELECT COUNT(*) n FROM friends WHERE user_id=?", (int(uid),)).fetchone()["n"] >= 60: return err("وصلت حد الأصدقاء")
        con.execute("INSERT OR IGNORE INTO friends VALUES(?,?)", (int(uid), int(fid)))
        con.execute("INSERT OR IGNORE INTO friends VALUES(?,?)", (int(fid), int(uid)))
    return api_social(uid, user, {})

def api_friend_del(uid, user, body):
    try: fid = int(body.get("id"))
    except (TypeError, ValueError): return err("غير صالح")
    with db() as con:
        con.execute("DELETE FROM friends WHERE (user_id=? AND friend_id=?) OR (user_id=? AND friend_id=?)", (int(uid), fid, fid, int(uid)))
    return api_social(uid, user, {})

def api_farm_view(uid, user, body):
    try: fid = int(body.get("id"))
    except (TypeError, ValueError): return err("غير صالح")
    with db() as con:
        if fid != int(uid) and not (_are_friends(con, uid, fid) or _share_room(con, uid, fid)): return err("لازم يكون صديقك أو بنفس غرفتك", 403)
        b = _brief(con, fid)
        wk = (baghdad_now() - timedelta(days=6)).strftime("%Y-%m-%d") if "datetime" in globals() else ""
        tot = con.execute("SELECT COALESCE(SUM(focus_min),0) f FROM activity WHERE user_id=?", (fid,)).fetchone()["f"]
        wkm = con.execute("SELECT COALESCE(SUM(focus_min),0) f FROM activity WHERE user_id=? AND day>=?", (fid, wk)).fetchone()["f"] if wk else 0
    st = game_state(fid)
    b.update({"farm": st["farm"], "earned": st["earned"], "total": tot, "week": wkm, "crops": [{"key": c["key"], "name": c["name"]} for c in CROP.values()]})
    return b

def _room_members(con, code, uid):
    now = time.time(); out = []
    for r in con.execute("SELECT user_id,last_seen,studying,since FROM room_members WHERE code=? ORDER BY studying DESC, last_seen DESC", (code,)):
        b = _brief(con, r["user_id"]); on = now - r["last_seen"] < 75
        out.append({"id": b["id"], "name": b["name"], "sticker": b["sticker"], "me": b["id"] == int(uid), "online": on, "studying": bool(r["studying"]) and on,
                    "mins": int(max(0, now - r["since"]) // 60) if (r["studying"] and on and r["since"]) else 0, "today": b["today"], "stars": b["stars"]})
    return out

def api_room_create(uid, user, body):
    if not _rate(("rc", uid), 6): return err("حاول بعد قليل", 429)
    name = str(body.get("name") or "").strip()[:30] or "غرفة دراسة"
    with db() as con:
        if con.execute("SELECT COUNT(*) n FROM rooms WHERE owner=?", (int(uid),)).fetchone()["n"] >= 5: return err("عندك 5 غرف، احذف غرفة أولاً")
        for _ in range(20):
            code = _rcode(5)
            if not con.execute("SELECT 1 FROM rooms WHERE code=?", (code,)).fetchone(): break
        con.execute("INSERT INTO rooms VALUES(?,?,?,?)", (code, name, int(uid), now_iso()))
        con.execute("INSERT OR REPLACE INTO room_members VALUES(?,?,?,0,0)", (code, int(uid), time.time()))
    return {"code": code, "name": name}

def api_room_join(uid, user, body):
    if not _rate(("rj", uid), 15): return err("حاول بعد قليل", 429)
    code = re.sub(r"[^A-Z2-9]", "", str(body.get("code") or "").upper())[:5]
    with db() as con:
        r = con.execute("SELECT name FROM rooms WHERE code=?", (code,)).fetchone()
        if not r: return err("ما لقيت غرفة بهذا الكود", 404)
        n = con.execute("SELECT COUNT(*) n FROM room_members WHERE code=? AND user_id<>?", (code, int(uid))).fetchone()["n"]
        if n >= 12: return err("الغرفة ممتلئة (12 طالب)")
        con.execute("INSERT OR IGNORE INTO room_members VALUES(?,?,?,0,0)", (code, int(uid), time.time()))
    return {"code": code, "name": r["name"]}

def api_room_state(uid, user, body):
    code = re.sub(r"[^A-Z2-9]", "", str(body.get("code") or "").upper())[:5]
    studying = 1 if body.get("studying") else 0
    try: el = max(0, min(int(body.get("elapsed") or 0), 14400))
    except (TypeError, ValueError): el = 0
    with db() as con:
        room = con.execute("SELECT code,name,owner FROM rooms WHERE code=?", (code,)).fetchone()
        if not room: return err("الغرفة غير موجودة", 404)
        if not con.execute("SELECT 1 FROM room_members WHERE code=? AND user_id=?", (code, int(uid))).fetchone(): return err("لست عضواً بالغرفة", 403)
        con.execute("UPDATE room_members SET last_seen=?, studying=?, since=? WHERE code=? AND user_id=?", (time.time(), studying, time.time() - el if studying else 0, code, int(uid)))
        return {"code": code, "name": room["name"], "owner": room["owner"] == int(uid), "members": _room_members(con, code, uid)}

def api_room_leave(uid, user, body):
    code = re.sub(r"[^A-Z2-9]", "", str(body.get("code") or "").upper())[:5]
    with db() as con:
        con.execute("DELETE FROM room_members WHERE code=? AND user_id=?", (code, int(uid)))
        room = con.execute("SELECT owner FROM rooms WHERE code=?", (code,)).fetchone()
        if room and room["owner"] == int(uid) and body.get("delete"):
            con.execute("DELETE FROM room_members WHERE code=?", (code,)); con.execute("DELETE FROM rooms WHERE code=?", (code,))
    return api_rooms(uid, user, {})

def api_rooms(uid, user, body):
    with db() as con:
        rs = []
        for r in con.execute("SELECT r.code,r.name,r.owner FROM rooms r JOIN room_members m ON m.code=r.code WHERE m.user_id=? ORDER BY r.created_at DESC", (int(uid),)):
            ms = _room_members(con, r["code"], uid)
            rs.append({"code": r["code"], "name": r["name"], "owner": r["owner"] == int(uid), "count": len(ms), "studying": sum(1 for m in ms if m["studying"])})
    return {"rooms": rs}

# ── البيت: سوبر ماركت (أدوات منزلية/أثاث/إضاءة فضائية) + شخصيات + دعوات الأصدقاء ──
HOUSE_SECTIONS = [
    ("tools", "أدوات منزلية", [("pot", "قدر", 40), ("oil", "زيت", 30), ("kettle", "غلاية", 60), ("fan", "مروحة", 90), ("vacuum", "مكنسة", 120), ("stove", "طباخ", 150),
                              ("fridge", "ثلاجة", 300), ("washer", "غسالة", 350), ("ac", "سبلت", 400), ("tv", "تلفزيون", 450)]),
    ("furniture", "أثاث", [("plant", "نبتة", 40), ("clock", "ساعة", 50), ("curtain", "ستارة", 70), ("rug", "سجادة", 80), ("shelf", "رف كتب", 100), ("desk", "مكتب دراسة", 120),
                          ("bed", "سرير", 200), ("sofa", "كنبة", 250)]),
    ("lamps", "مصابيح الفضاء", [("lamp_star", "مصباح نجمة", 100), ("lamp_moon", "مصباح هلال", 150), ("lamp_planet", "مصباح كوكب", 200), ("lamp_comet", "مصباح مذنب", 250), ("lamp_galaxy", "مصباح مجرّة", 300)]),
]
HOUSE_ITEM = {k: {"key": k, "name": n, "price": p, "section": sec} for sec, _, its in HOUSE_SECTIONS for k, n, p in its}
HOUSE_CHARS = [("bear", "دبدوب", 0), ("duck", "بطبوط", 100), ("bunny", "أرنوب", 120), ("catc", "قطوط", 150), ("fox", "ثعلوب", 200), ("owl", "بومة", 250)]
HOUSE_CHAR = {k: {"key": k, "name": n, "price": p} for k, n, p in HOUSE_CHARS}
HOUSE_SLOTS = 12
MAX_CHARS = 5
def _clean_name(t, n):
    t = re.sub(r"[<>&\"'`\\\\]", "", str(t or "")).strip()
    return re.sub(r"\s+", " ", t)[:n]

def house_row(uid):
    with db() as con:
        r = con.execute("SELECT * FROM house WHERE user_id=?", (int(uid),)).fetchone()
        if not r:
            con.execute("INSERT INTO house(user_id,name,owned,placed,chars,created_at) VALUES(?,?,?,?,?,?)", (int(uid), "بيتي", "[]", "{}", json.dumps([{"k": "bear", "name": "دبدوب"}], ensure_ascii=False), now_iso()))
            r = con.execute("SELECT * FROM house WHERE user_id=?", (int(uid),)).fetchone()
        d = dict(r)
    def jl(x, dflt):
        try: v = json.loads(x or "")
        except Exception: return dflt
        return v if isinstance(v, type(dflt)) else dflt
    d["owned"] = [k for k in jl(d["owned"], []) if k in HOUSE_ITEM]
    d["placed"] = {str(k): v for k, v in jl(d["placed"], {}).items() if str(k).isdigit() and 0 <= int(k) < HOUSE_SLOTS and v in d["owned"]}
    d["chars"] = [c for c in jl(d["chars"], []) if isinstance(c, dict) and c.get("k") in HOUSE_CHAR][:MAX_CHARS]
    return d

def _house_save(uid, d):
    with db() as con:
        con.execute("UPDATE house SET name=?, owned=?, placed=?, chars=? WHERE user_id=?",
                    (d["name"], json.dumps(d["owned"]), json.dumps(d["placed"]), json.dumps(d["chars"], ensure_ascii=False), int(uid)))

def house_state(uid, catalog=False):
    d = house_row(uid)
    val = sum(HOUSE_ITEM[k]["price"] for k in d["placed"].values() if k in HOUSE_ITEM)
    out = {"name": d["name"], "owned": d["owned"], "placed": d["placed"], "chars": d["chars"], "value": val, "slots": HOUSE_SLOTS, "max_chars": MAX_CHARS}
    if catalog:
        own = set(d["owned"]); have = {c["k"] for c in d["chars"]}
        out["sections"] = [{"key": sec, "name": nm, "items": [{**HOUSE_ITEM[k], "owned": k in own} for k, _, _ in its]} for sec, nm, its in HOUSE_SECTIONS]
        out["char_shop"] = [{**c, "owned": c["key"] in have} for c in HOUSE_CHAR.values()]
    return out

def api_house(uid, user, body):
    return house_state(uid, True)

def api_house_act(uid, user, body):
    act = str(body.get("action") or ""); d = house_row(uid)
    if act == "rename":
        n = _clean_name(body.get("name"), 24)
        if not n: return err("اكتب اسماً لبيتك")
        d["name"] = n
    elif act == "buy":
        k = str(body.get("item") or ""); it = HOUSE_ITEM.get(k)
        if not it: return err("قطعة غير موجودة")
        if k in d["owned"]: return err("تملكها من قبل")
        if not _spend(uid, it["price"]): return err("كوينزاتك لا تكفي")
        d["owned"].append(k)
    elif act == "place":
        k = str(body.get("item") or ""); sl = str(body.get("slot"))
        if k not in d["owned"]: return err("لا تملك هذه القطعة")
        if not sl.isdigit() or not 0 <= int(sl) < HOUSE_SLOTS: return err("مكان غير صالح")
        d["placed"] = {a: b for a, b in d["placed"].items() if b != k}; d["placed"][sl] = k
    elif act == "remove":
        d["placed"].pop(str(body.get("slot")), None)
    elif act == "char_buy":
        k = str(body.get("key") or ""); c = HOUSE_CHAR.get(k)
        if not c: return err("شخصية غير موجودة")
        if any(x["k"] == k for x in d["chars"]): return err("موجودة ببيتك")
        if len(d["chars"]) >= MAX_CHARS: return err(f"البيت يتسع لـ{MAX_CHARS} شخصيات")
        if c["price"] and not _spend(uid, c["price"]): return err("كوينزاتك لا تكفي")
        d["chars"].append({"k": k, "name": c["name"]})
    elif act == "char_name":
        try: i = int(body.get("idx")); n = _clean_name(body.get("name"), 14)
        except (TypeError, ValueError): return err("غير صالح")
        if not 0 <= i < len(d["chars"]) or not n: return err("اكتب اسماً")
        d["chars"][i]["name"] = n
    elif act == "char_remove":
        try: i = int(body.get("idx"))
        except (TypeError, ValueError): return err("غير صالح")
        if 0 <= i < len(d["chars"]): d["chars"].pop(i)
    else: return err("إجراء غير معروف")
    _house_save(uid, d)
    return {"house": house_state(uid, True), "game": game_state(uid)}

def api_house_view(uid, user, body):
    try: fid = int(body.get("id"))
    except (TypeError, ValueError): return err("غير صالح")
    with db() as con:
        if fid != int(uid) and not (_are_friends(con, uid, fid) or _share_room(con, uid, fid)): return err("لازم يكون صديقك أو بنفس غرفتك", 403)
    return house_state(fid)


# ── المدينة: خريطة تشتري إليها أشياء وتحطها، والدب يمشي عليها ──
TOWN_COLS, TOWN_ROWS, TOWN_MAX = 9, 11, 80
TOWN_SECTIONS = [
    ("nature", "طبيعة", [("tree", "شجرة", 30), ("apple", "شجرة تفاح", 60), ("palm", "نخلة", 80), ("bush", "شجيرة", 15), ("flower", "ورود", 20), ("pond", "بركة", 100)]),
    ("build", "مباني", [("tent", "خيمة", 150), ("house", "بيت صغير", 200), ("barn", "حظيرة", 250), ("bakery", "مخبز", 300), ("mill", "طاحونة", 350), ("school", "مدرسة", 500), ("well", "بئر", 120)]),
    ("decor", "ديكور", [("fence", "سياج", 10), ("crate", "صندوق", 25), ("hay", "كومة قش", 35), ("lamp", "عمود إنارة", 50), ("bench", "مقعد", 50), ("fountain", "نافورة", 180)]),
]
TOWN_PROD = {"apple": (20, 12, "تفاح"), "palm": (30, 35, "تمر"), "well": (15, 15, "ماء"), "pond": (20, 14, "سمك"), "barn": (25, 30, "بيض"), "bakery": (30, 40, "خبز"), "mill": (40, 55, "طحين")}
TOWN_ITEM = {k: {"key": k, "name": n, "price": p, "section": sec} for sec, _, its in TOWN_SECTIONS for k, n, p in its}

def town_row(uid):
    with db() as con:
        r = con.execute("SELECT * FROM town WHERE user_id=?", (int(uid),)).fetchone()
        if not r:
            con.execute("INSERT INTO town(user_id) VALUES(?)", (int(uid),))
            r = con.execute("SELECT * FROM town WHERE user_id=?", (int(uid),)).fetchone()
        d = dict(r)
    try: raw = json.loads(d["items"] or "{}")
    except Exception: raw = {}
    items = {}
    for k, v in (raw.items() if isinstance(raw, dict) else []):
        try: x, y = (int(t) for t in str(k).split(","))
        except Exception: continue
        if 0 <= x < TOWN_COLS and 0 <= y < TOWN_ROWS and v in TOWN_ITEM: items[f"{x},{y}"] = v
    d["items"] = items
    try: rd = json.loads(d.get("ready") or "{}")
    except Exception: rd = {}
    d["ready"] = {k: float(v) for k, v in (rd.items() if isinstance(rd, dict) else []) if k in items and isinstance(v, (int, float))}
    for k, v in items.items():
        if v in TOWN_PROD and k not in d["ready"]: d["ready"][k] = time.time() + TOWN_PROD[v][0] * 60
    if f"{d['bx']},{d['by']}" in items or not (0 <= d["bx"] < TOWN_COLS and 0 <= d["by"] < TOWN_ROWS): d["bx"], d["by"] = 4, 5
    return d

def town_state(uid, catalog=False):
    d = town_row(uid)
    out = {"cols": TOWN_COLS, "rows": TOWN_ROWS, "items": d["items"], "bear": {"x": d["bx"], "y": d["by"]},
           "value": sum(TOWN_ITEM[v]["price"] for v in d["items"].values()), "count": len(d["items"]), "max": TOWN_MAX,
           "now": time.time(), "ready": {k: max(0, int(t - time.time())) for k, t in d["ready"].items()},
           "prod": {k: {"min": m, "coins": c, "what": w} for k, (m, c, w) in TOWN_PROD.items()}}
    if catalog: out["sections"] = [{"key": sec, "name": nm, "items": [TOWN_ITEM[k] for k, _, _ in its]} for sec, nm, its in TOWN_SECTIONS]
    return out

def _town_save(uid, d):
    with db() as con: con.execute("UPDATE town SET items=?, bx=?, by=?, ready=? WHERE user_id=?", (json.dumps(d["items"]), int(d["bx"]), int(d["by"]), json.dumps(d["ready"]), int(uid)))

def _xy(body, a="x", b="y"):
    try: x, y = int(body.get(a)), int(body.get(b))
    except (TypeError, ValueError): return None
    return (x, y) if 0 <= x < TOWN_COLS and 0 <= y < TOWN_ROWS else None

def api_town(uid, user, body):
    return town_state(uid, True)

def api_town_act(uid, user, body):
    act = str(body.get("action") or ""); d = town_row(uid); it = d["items"]
    p = _xy(body)
    if not p: return err("مكان غير صالح")
    key = f"{p[0]},{p[1]}"
    if act == "place":
        k = str(body.get("item") or ""); c = TOWN_ITEM.get(k)
        if not c: return err("قطعة غير موجودة")
        if key in it: return err("المكان مشغول")
        if p == (d["bx"], d["by"]): return err("الدب واقف هنا")
        if len(it) >= TOWN_MAX: return err("المدينة امتلأت")
        if not _spend(uid, c["price"]): return err("كوينزاتك لا تكفي")
        it[key] = k
        if k in TOWN_PROD: d["ready"][key] = time.time() + TOWN_PROD[k][0] * 60
    elif act == "collect":
        k = it.get(key)
        if k not in TOWN_PROD: return err("ما كو شي يُجمع هنا")
        if d["ready"].get(key, 0) > time.time(): return err("لسه ما جهز")
        mins, coins, what = TOWN_PROD[k]
        d["ready"][key] = time.time() + mins * 60
        with db() as con: con.execute("UPDATE game SET stars=stars+?, earned=earned+? WHERE user_id=?", (coins, coins, int(uid)))
    elif act == "sell":
        k = it.pop(key, None); d["ready"].pop(key, None)
        if not k: return err("ما كو شي هنا")
        with db() as con: con.execute("UPDATE game SET stars=stars+? WHERE user_id=?", (TOWN_ITEM[k]["price"] // 2, int(uid)))
    elif act == "move":
        q = _xy(body, "tx", "ty")
        if not q: return err("مكان غير صالح")
        tk = f"{q[0]},{q[1]}"
        if key not in it: return err("ما كو شي هنا")
        if tk in it: return err("المكان مشغول")
        if q == (d["bx"], d["by"]): return err("الدب واقف هنا")
        it[tk] = it.pop(key)
        if key in d["ready"]: d["ready"][tk] = d["ready"].pop(key)
    elif act == "bear":
        if key in it: return err("مكان مشغول")
        d["bx"], d["by"] = p
    else: return err("إجراء غير معروف")
    _town_save(uid, d)
    return {"town": town_state(uid), "game": game_state(uid)}

def api_town_view(uid, user, body):
    try: fid = int(body.get("id"))
    except (TypeError, ValueError): return err("غير صالح")
    with db() as con:
        if fid != int(uid) and not (_are_friends(con, uid, fid) or _share_room(con, uid, fid)): return err("لازم يكون صديقك أو بنفس غرفتك", 403)
    return town_state(fid)

# ── عالم المزرعة الكبير (إيزومتري): خريطة 100×100 مربع، أراضي تُفتح، حقول وأبنية ──
WORLD_N, WORLD_BLOCK, WORLD_SEED = 100, 10, 2026
WORLD_LIM = 4000   # حدود تقنية فقط (الخريطة عملياً بلا نهاية)
def _winb(x, y): return -WORLD_LIM <= x < WORLD_LIM and -WORLD_LIM <= y < WORLD_LIM
WORLD_START_BLOCKS = ["4,4", "5,4", "4,5", "5,5"]
WORLD_MAX_OBJS = 1500
WORLD_ITEMS = {
    # key: (الاسم, القسم, عرض, عمق, السعر, الإنتاج (دقائق, كوينز) أو None)
    "field": ("حقل", "fields", 2, 2, 40, None),
    "barn": ("حظيرة", "build", 3, 3, 400, (30, 15)), "windmill": ("طاحونة", "build", 3, 3, 450, (35, 18)),
    "house": ("بيت ريفي", "build", 3, 3, 350, (40, 20)), "shed": ("كوخ أدوات", "build", 2, 2, 150, (20, 8)),
    "oldbarn": ("حظيرة قديمة", "build", 3, 3, 350, (30, 14)), "cottage": ("بيت خشبي", "build", 3, 3, 350, (40, 20)),
    "mosque": ("جامع", "build", 3, 3, 600, (60, 40)), "school": ("مدرسة", "build", 3, 3, 500, (50, 28)),
    "bakery": ("مخبز", "market", 2, 2, 280, (20, 11)), "stall2": ("سوق خضار", "market", 3, 3, 300, (25, 13)),
    "market": ("بسطة السوق", "market", 2, 2, 250, (20, 10)), "cart": ("عربة خضار", "market", 1, 1, 90, (12, 5)),
    "apple": ("شجرة تفاح", "nature", 1, 1, 60, (15, 4)), "berry": ("شجرة توت", "nature", 1, 1, 80, (20, 6)),
    "oak": ("شجرة سنديان", "nature", 1, 1, 30, None), "pine": ("شجرة صنوبر", "nature", 1, 1, 30, None),
    "bushf": ("شجيرة ورد", "nature", 1, 1, 25, None), "bush": ("شجيرة", "nature", 1, 1, 20, None), "flowers": ("زهور", "nature", 1, 1, 15, None),
    "cow": ("بقرة", "animals", 1, 1, 120, (20, 7)), "sheep": ("خروف", "animals", 1, 1, 90, (15, 5)), "pig": ("خنزير", "animals", 1, 1, 80, (15, 4)),
    "hen": ("دجاجة", "animals", 1, 1, 30, (10, 2)), "hen2": ("دجاجة بنية", "animals", 1, 1, 30, (10, 2)),
    "goose": ("إوزة", "animals", 1, 1, 40, (15, 3)), "rabbit": ("أرنب", "animals", 1, 1, 35, (10, 2)), "chick": ("كتكوت", "animals", 1, 1, 20, (8, 1)),
    "barrel": ("برميل", "decor", 1, 1, 15, None), "crate": ("صندوق", "decor", 1, 1, 15, None), "hay": ("قشّ", "decor", 1, 1, 20, None),
    "wall": ("سور حجري", "decor", 1, 1, 20, None), "lantern": ("فانوس", "decor", 1, 1, 25, None),
    "fence": ("سياج", "decor", 1, 1, 5, None), "road": ("طريق", "decor", 1, 1, 2, None), "bridge": ("جسر خشبي", "decor", 2, 2, 150, None),
}
WORLD_CATS = [("fields", "حقول"), ("build", "مباني"), ("market", "أسواق"), ("nature", "طبيعة"), ("animals", "حيوانات"), ("decor", "ديكور")]
WORLD_WALK = {"field", "road"}          # قطع يمشي عليها الدب
WORLD_CROPS = {   # key: (الاسم, تكلفة البذور, الدقائق, المكافأة)
    "wheat": ("قمح", 6, 2, 9), "potato": ("بطاطا", 10, 4, 15), "carrot": ("جزر", 16, 8, 24), "corn": ("ذرة", 28, 15, 42),
    "tomato": ("طماطم", 45, 25, 68), "sunflower": ("دوار الشمس", 70, 40, 105), "strawberry": ("فراولة", 110, 60, 165), "watermelon": ("بطيخ", 170, 90, 255),
}
_WT = {}

def _wh(x, y, s):
    n = (x * 374761393 + y * 668265263 + s * 1274126177) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    n ^= n >> 16
    return n / 4294967295.0

def _wnoise(x, y, s):
    x0, y0 = math.floor(x), math.floor(y); fx, fy = x - x0, y - y0
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a, b, c, d = _wh(x0, y0, s), _wh(x0 + 1, y0, s), _wh(x0, y0 + 1, s), _wh(x0 + 1, y0 + 1, s)
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy

def _wfbm(x, y, s):
    return (_wnoise(x, y, s) * 0.6 + _wnoise(x * 2.1, y * 2.1, s + 7) * 0.28 + _wnoise(x * 4.3, y * 4.3, s + 13) * 0.12)

def terr_at(x, y):
    """نوع الخانة (0 عشب، 1 ماء، 2 شجرة، 3 صخرة) — خريطة لا نهائية بنفس القيم لكل اللاعبين. أنهار فقط، ومنطقة صافية حول مركز كل مدينة."""
    cx, cy = (x // 100) * 100 + 50, (y // 100) * 100 + 50
    dc = math.hypot(x - cx, y - cy)
    rv = _wnoise(x / 46.0, y / 46.0, WORLD_SEED + 31) * 0.82 + _wnoise(x / 15.0, y / 15.0, WORLD_SEED + 37) * 0.18
    if abs(rv - 0.5) < 0.026 and dc > 11: return "1"
    tv = _wfbm(x / 7.0, y / 7.0, WORLD_SEED + 101)
    if tv > 0.60 and _wh(x, y, 5) < 0.72 and dc > 8.5: return "2"
    if _wh(x, y, 9) < 0.014 and dc > 3: return "3"
    if dc <= 8.5 and _wh(x, y, 11) < 0.035 and dc > 5.5: return "2"
    return "0"

_SPIRAL = []
def slot_xy(n):
    """رقم المدينة → خانة على حلقات حول المركز (كل خانة 100×100 مربع)."""
    if not _SPIRAL:
        for r in range(0, 40):
            ring = [(x, y) for x in range(-r, r + 1) for y in range(-r, r + 1) if max(abs(x), abs(y)) == r]
            ring.sort(key=lambda p: math.atan2(p[1], p[0]) % (2 * math.pi)); _SPIRAL.extend(ring)
    return _SPIRAL[min(n, len(_SPIRAL) - 1)]

def _shift_world(d, dx, dy):
    for o in d["objs"].values(): o["x"] += dx; o["y"] += dy
    d["lands"] = [f"{int(a) + dx // 10},{int(b) + dy // 10}" for a, b in (l.split(",") for l in d["lands"])]
    d["cleared"] = [f"{int(a) + dx},{int(b) + dy}" for a, b in (l.split(",") for l in d["cleared"])]
    d["bx"] += dx; d["by"] += dy

def _world_fix(d):
    """يرجّع أي قطعة صارت على ماء/شجرة بعد تغيير الخريطة إلى أقرب مكان فاضي داخل أراضيه، وإلا يبيعها ويرجع نصف سعرها."""
    refund = 0
    for o in sorted(d["objs"].values(), key=lambda o: o["id"]):
        e = _world_free(d, o["k"], o["x"], o["y"], skip=o["id"])
        if e is None or e == "المكان مشغول": continue
        found = None
        for r in range(1, 16):
            for dx in range(-r, r + 1):
                for dy in range(-r, r + 1):
                    if max(abs(dx), abs(dy)) != r: continue
                    if _world_free(d, o["k"], o["x"] + dx, o["y"] + dy, skip=o["id"]) is None: found = (o["x"] + dx, o["y"] + dy); break
                if found: break
            if found: break
        if found: o["x"], o["y"] = found
        else: refund += WORLD_ITEMS[o["k"]][4] // 2; d["objs"].pop(str(o["id"]), None)
    return refund

def world_row(uid):
    with db() as con:
        r = con.execute("SELECT * FROM world WHERE user_id=?", (int(uid),)).fetchone()
        if not r:
            n = (con.execute("SELECT COALESCE(MAX(hs),-1)+1 n FROM world").fetchone()["n"])
            sx, sy = slot_xy(n); dx, dy = sx * 100, sy * 100
            objs = {"1": {"id": 1, "k": "field", "x": 45 + dx, "y": 46 + dy, "c": "", "t": 0}, "2": {"id": 2, "k": "field", "x": 48 + dx, "y": 46 + dy, "c": "", "t": 0},
                    "3": {"id": 3, "k": "apple", "x": 53 + dx, "y": 47 + dy, "c": "", "t": time.time()}}
            lands = [f"{int(a.split(',')[0]) + sx * 10},{int(a.split(',')[1]) + sy * 10}" for a in WORLD_START_BLOCKS]
            con.execute("INSERT INTO world(user_id,objs,lands,cleared,bx,by,nid,hs,tv) VALUES(?,?,?,?,?,?,?,?,?)",
                        (int(uid), json.dumps(objs), json.dumps(lands), "[]", 50 + dx, 50 + dy, 4, n, 2))
            for l in lands:
                a, b = l.split(","); con.execute("INSERT OR IGNORE INTO wlands(bx,by,user_id) VALUES(?,?,?)", (int(a), int(b), int(uid)))
            r = con.execute("SELECT * FROM world WHERE user_id=?", (int(uid),)).fetchone()
        d = _world_parse(dict(r))
        if d.get("hs", -1) < 0 or d.get("tv", 0) < 2:
            if d.get("hs", -1) < 0:
                n = con.execute("SELECT COALESCE(MAX(hs),-1)+1 n FROM world").fetchone()["n"]; sx, sy = slot_xy(n)
                _shift_world(d, sx * 100, sy * 100); d["hs"] = n
            refund = _world_fix(d); d["tv"] = 2
            con.execute("UPDATE world SET hs=?, tv=2 WHERE user_id=?", (d["hs"], int(uid)))
            _world_save(con, uid, d)
            if refund: con.execute("UPDATE game SET stars=stars+? WHERE user_id=?", (refund, int(uid)))
            for l in d["lands"]:
                a, b = l.split(","); con.execute("INSERT OR IGNORE INTO wlands(bx,by,user_id) VALUES(?,?,?)", (int(a), int(b), int(uid)))
        return d

def _world_parse(d):
    def jl(x, dflt):
        try: v = json.loads(x or "")
        except Exception: return dflt
        return v if isinstance(v, type(dflt)) else dflt
    d["objs"] = {str(k): v for k, v in jl(d["objs"], {}).items() if isinstance(v, dict) and v.get("k") in WORLD_ITEMS}
    d["lands"] = [x for x in jl(d["lands"], []) if isinstance(x, str)] or list(WORLD_START_BLOCKS)
    d["cleared"] = [x for x in jl(d["cleared"], []) if isinstance(x, str)]
    return d

def _world_save(con, uid, d):
    con.execute("UPDATE world SET objs=?, lands=?, cleared=?, bx=?, by=?, nid=? WHERE user_id=?",
                (json.dumps(d["objs"], separators=(",", ":")), json.dumps(d["lands"]), json.dumps(d["cleared"]), int(d["bx"]), int(d["by"]), int(d["nid"]), int(uid)))

def world_public(d, coins):
    hs = d.get("hs", 0) if d.get("hs", 0) >= 0 else 0; hx, hy = slot_xy(hs)
    return {"n": WORLD_N, "block": WORLD_BLOCK, "home": [50 + hx * 100, 50 + hy * 100], "lands": d["lands"], "cleared": d["cleared"], "bear": {"x": d["bx"], "y": d["by"]},
            "objs": list(d["objs"].values()), "coins": coins, "now": time.time(), "max": WORLD_MAX_OBJS,
            "unlock_cost": _world_unlock_cost(d)}

def _world_unlock_cost(d): return max(0, min(1500, 100 + 60 * max(0, len(d["lands"]) - len(WORLD_START_BLOCKS))) * _pmult("land") // 100)

def _world_cells(d, skip=None):
    """الخانات المشغولة: {(x,y): key} لكل القطع (ما عدا skip)."""
    occ = {}
    for o in d["objs"].values():
        if skip is not None and o["id"] == skip: continue
        it = WORLD_ITEMS[o["k"]]
        for i in range(it[2]):
            for j in range(it[3]): occ[(o["x"] + i, o["y"] + j)] = o["k"]
    return occ

def _world_free(d, k, x, y, skip=None):
    it = WORLD_ITEMS[k]; occ = _world_cells(d, skip); lands = set(d["lands"]); cl = set(d["cleared"])
    for i in range(it[2]):
        for j in range(it[3]):
            cx, cy = x + i, y + j
            if not _winb(cx, cy): return "خارج الخريطة"
            if f"{cx // WORLD_BLOCK},{cy // WORLD_BLOCK}" not in lands: return "هذي الأرض مقفلة"
            ch = terr_at(cx, cy)
            if ch == "1" and k != "bridge": return "ما تكدر تبني على الماء"
            if ch in "23" and f"{cx},{cy}" not in cl: return "امسح الشجرة أو الصخرة أول"
            if (cx, cy) in occ: return "المكان مشغول"
    return None

def _world_walkable(d, x, y):
    if not _winb(x, y): return False
    if f"{x // WORLD_BLOCK},{y // WORLD_BLOCK}" not in set(d["lands"]): return False
    ch = terr_at(x, y)
    if ch == "1" or (ch in "23" and f"{x},{y}" not in set(d["cleared"])): return False
    k = _world_cells(d).get((x, y))
    return k is None or k in WORLD_WALK

_CITY_BAD = ("المدرس", "الاستاذ", "الأستاذ", "ادمن", "أدمن", "admin", "owner", "المالك", "telegram", "تيليجرام", "http", "www", ".com", "@")
def _city_norm(n):
    n = re.sub(r"[\u064B-\u0652\u0640]", "", n.lower())
    n = n.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"[\s_\-]+", "", n)

def city_name(uid):
    with db() as con: r = con.execute("SELECT name FROM cities WHERE user_id=?", (int(uid),)).fetchone()
    return r["name"] if r else ""

def api_city(uid, user, body):
    name = body.get("name")
    if name is None: return {"name": city_name(uid)}
    if not _rate("city%s" % uid, 8, 60): return err("بطّي شوية وجرّب بعد دقيقة", 429)
    name = re.sub(r"\s+", " ", str(name)).strip()
    if not 3 <= len(name) <= 20: return err("الاسم من 3 إلى 20 حرف")
    if not re.fullmatch(r"[\u0600-\u06FFA-Za-z0-9 _\-]+", name): return err("استخدم حروف وأرقام فقط")
    low = name.lower()
    if any(b in low for b in _CITY_BAD): return err("هذا الاسم غير مسموح")
    norm = _city_norm(name)
    if len(norm) < 3: return err("الاسم قصير")
    with db() as con:
        cur = con.execute("SELECT name,changes FROM cities WHERE user_id=?", (int(uid),)).fetchone()
        if cur and cur["changes"] >= 3: return err("وصلت حد تغيير الاسم (3 مرات)")
        other = con.execute("SELECT user_id FROM cities WHERE norm=?", (norm,)).fetchone()
        if other and other["user_id"] != int(uid): return err("هذا الاسم مأخوذ، اختر اسماً ثانياً")
        if cur: con.execute("UPDATE cities SET name=?,norm=?,changes=changes+1 WHERE user_id=?", (name, norm, int(uid)))
        else: con.execute("INSERT INTO cities(user_id,name,norm,created_at) VALUES(?,?,?,?)", (int(uid), name, norm, now_iso()))
    return {"name": name}

def api_world(uid, user, body):
    game_row(uid)
    d = world_row(uid)
    with db() as con: coins = con.execute("SELECT stars FROM game WHERE user_id=?", (int(uid),)).fetchone()["stars"]
    out = world_public(d, coins)
    out["city"] = city_name(uid)
    out["catalog"] = {"cats": [{"key": k, "name": n} for k, n in WORLD_CATS],
                      "items": [{"key": k, "name": v[0], "cat": v[1], "fw": v[2], "fh": v[3], "price": v[4], "prod": ({"min": v[5][0], "coins": v[5][1]} if v[5] else None)} for k, v in WORLD_ITEMS.items()],
                      "crops": [{"key": k, "name": v[0], "cost": v[1], "min": v[2], "reward": v[3]} for k, v in WORLD_CROPS.items()]}
    return out

def _home_of(hs):
    hx, hy = slot_xy(hs if hs is not None and hs >= 0 else 0); return [50 + hx * 100, 50 + hy * 100]

def api_world_view(uid, user, body):
    """مدن الطلاب الآخرين داخل مستطيل العرض (بمربعات الخريطة)."""
    if not _rate(("wv", uid), 120, 60): return err("بطّئ شوي", 429)
    try: x0, y0, x1, y1 = [int(body.get(k)) for k in ("x0", "y0", "x1", "y1")]
    except (TypeError, ValueError): return err("طلب غير صالح")
    if x1 - x0 > 500 or y1 - y0 > 500 or x1 < x0 or y1 < y0: return err("نطاق كبير")
    b0x, b1x, b0y, b1y = x0 // 10 - 1, x1 // 10 + 1, y0 // 10 - 1, y1 // 10 + 1
    with db() as con:
        owners = [r["user_id"] for r in con.execute("SELECT DISTINCT user_id FROM wlands WHERE bx BETWEEN ? AND ? AND by BETWEEN ? AND ? AND user_id!=? LIMIT 40", (b0x, b1x, b0y, b1y, int(uid)))]
        out = []
        for o in owners:
            w = con.execute("SELECT w.objs,w.lands,w.hs,c.name FROM world w LEFT JOIN cities c ON c.user_id=w.user_id WHERE w.user_id=?", (o,)).fetchone()
            if not w: continue
            try: objs = json.loads(w["objs"] or "{}"); lands = json.loads(w["lands"] or "[]")
            except Exception: continue
            ol = [o2 for o2 in objs.values() if isinstance(o2, dict) and o2.get("k") in WORLD_ITEMS and x0 - 4 <= o2["x"] <= x1 + 4 and y0 - 4 <= o2["y"] <= y1 + 4]
            ll = [l for l in lands if b0x <= int(l.split(",")[0]) <= b1x and b0y <= int(l.split(",")[1]) <= b1y]
            out.append({"city": w["name"] or "", "home": _home_of(w["hs"]), "objs": [{"id": q["id"], "k": q["k"], "x": q["x"], "y": q["y"], "c": q.get("c", ""), "t": q.get("t", 0)} for q in ol], "lands": ll})
    return {"players": out, "now": time.time()}

def api_city_search(uid, user, body):
    q = _city_norm(str(body.get("q") or "").strip()[:30])
    with db() as con:
        if q: rows = con.execute("SELECT c.name,c.user_id,w.hs FROM cities c JOIN world w ON w.user_id=c.user_id WHERE c.norm LIKE ? ORDER BY length(c.norm) LIMIT 10", ("%" + q + "%",)).fetchall()
        else: rows = con.execute("SELECT c.name,c.user_id,w.hs FROM cities c JOIN world w ON w.user_id=c.user_id ORDER BY random() LIMIT 8").fetchall()
    return {"cities": [{"name": r["name"], "home": _home_of(r["hs"]), "me": r["user_id"] == int(uid)} for r in rows]}

def _world_help(uid, city, con):
    """مساعدة مدينة طالب: تقصّر وقت محاصيله وتعطي المساعد كوينز. حدّ: 6 مساعدات باليوم ومرة كل ساعتين لكل مدينة."""
    t = con.execute("SELECT c.user_id FROM cities c WHERE c.norm=?", (_city_norm(city),)).fetchone()
    if not t or t["user_id"] == int(uid): return None, "ما لقيت المدينة"
    tid = t["user_id"]; now = time.time()
    if con.execute("SELECT COUNT(*) n FROM whelp WHERE user_id=? AND at>?", (int(uid), now - 86400)).fetchone()["n"] >= 6: return None, "وصلت حد المساعدات اليوم (6)"
    if con.execute("SELECT 1 FROM whelp WHERE user_id=? AND target=? AND at>?", (int(uid), tid, now - 7200)).fetchone(): return None, "ساعدت هذي المدينة قبل شوي، ارجع بعد ساعتين"
    row = con.execute("SELECT * FROM world WHERE user_id=?", (tid,)).fetchone()
    if not row: return None, "المدينة غير موجودة"
    td = _world_parse(dict(row)); n = 0
    for o in td["objs"].values():
        if o["k"] == "field" and o["c"] in WORLD_CROPS:
            c = WORLD_CROPS[o["c"]]
            if now < o["t"] + c[2] * 60: o["t"] -= c[2] * 60 * 0.15; n += 1
    if not n: return None, "ما كو محاصيل تنتظر مساعدة عندهم هسة"
    _world_save(con, tid, td); con.execute("INSERT INTO whelp(user_id,target,at) VALUES(?,?,?)", (int(uid), tid, now))
    return 8, ""

def api_world_act(uid, user, body):
    if not _rate(("wa", uid), 240, 60): return err("بطّئ شوي", 429)
    act = str(body.get("action") or "")
    game_row(uid)
    def num(k):
        try: return int(body.get(k))
        except (TypeError, ValueError): return None
    d = world_row(uid)
    with db() as con:
        coins = con.execute("SELECT stars FROM game WHERE user_id=?", (int(uid),)).fetchone()["stars"]
        now = time.time(); msg = ""

        def spend(c):
            nonlocal coins
            if coins < c: return False
            coins -= c; return True
        def find(oid):
            o = d["objs"].get(str(oid)); return o
        if act == "place":
            k = str(body.get("k") or ""); x, y = num("x"), num("y")
            if k not in WORLD_ITEMS or x is None or y is None: return err("طلب غير صالح")
            if len(d["objs"]) >= WORLD_MAX_OBJS: return err("العالم امتلأ بالقطع")
            e = _world_free(d, k, x, y)
            if e: return err(e)
            if not spend(WORLD_ITEMS[k][4]): return err("كوينزاتك لا تكفي")
            oid = d["nid"]; d["nid"] += 1
            d["objs"][str(oid)] = {"id": oid, "k": k, "x": x, "y": y, "c": "", "t": now if WORLD_ITEMS[k][5] else 0}
        elif act == "placeline":
            k = str(body.get("k") or ""); cells = body.get("cells")
            if k not in ("fence", "wall", "road") or not isinstance(cells, list) or not 1 <= len(cells) <= 80: return err("طلب غير صالح")
            if len(d["objs"]) + len(cells) > WORLD_MAX_OBJS: return err("العالم امتلأ بالقطع")
            seen = set(); pts = []
            for c in cells:
                try: cx, cy = int(c[0]), int(c[1])
                except Exception: return err("طلب غير صالح")
                if (cx, cy) in seen: continue
                seen.add((cx, cy)); pts.append((cx, cy))
            tot = WORLD_ITEMS[k][4] * len(pts)
            for cx, cy in pts:
                e = _world_free(d, k, cx, cy)
                if e: return err(e)
            if not spend(tot): return err("كوينزاتك لا تكفي")
            for cx, cy in pts:
                oid = d["nid"]; d["nid"] += 1
                d["objs"][str(oid)] = {"id": oid, "k": k, "x": cx, "y": cy, "c": "", "t": 0}
        elif act == "move":
            o = find(num("id")); x, y = num("x"), num("y")
            if not o or x is None or y is None: return err("طلب غير صالح")
            e = _world_free(d, o["k"], x, y, skip=o["id"])
            if e: return err(e)
            o["x"], o["y"] = x, y
        elif act == "sell":
            o = find(num("id"))
            if not o: return err("القطعة غير موجودة")
            refund = WORLD_ITEMS[o["k"]][4] // 2
            if o["c"] and o["k"] == "field": refund += WORLD_CROPS.get(o["c"], ("", 0))[1] // 2
            coins += refund; d["objs"].pop(str(o["id"]))
        elif act == "clear":
            x, y = num("x"), num("y")
            if x is None or y is None or not _winb(x, y): return err("طلب غير صالح")
            ch = terr_at(x, y)
            if ch not in "23" or f"{x},{y}" in d["cleared"]: return err("ما كو شي يُمسح هنا")
            if f"{x // WORLD_BLOCK},{y // WORLD_BLOCK}" not in d["lands"]: return err("هذي الأرض مقفلة")
            if not spend(12 if ch == "2" else 25): return err("كوينزاتك لا تكفي")
            d["cleared"].append(f"{x},{y}")
        elif act == "unlock":
            bx, by = num("bx"), num("by")
            if bx is None or by is None or not (abs(bx) < WORLD_LIM // WORLD_BLOCK and abs(by) < WORLD_LIM // WORLD_BLOCK): return err("طلب غير صالح")
            key = f"{bx},{by}"
            if key in d["lands"]: return err("الأرض مفتوحة")
            if not any(f"{bx + a},{by + b}" in d["lands"] for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))): return err("افتح الأراضي المجاورة أول")
            own = con.execute("SELECT user_id FROM wlands WHERE bx=? AND by=?", (bx, by)).fetchone()
            if own and own["user_id"] != int(uid): return err("هذي الأرض مملوكة لطالب ثاني")
            if not spend(_world_unlock_cost(d)): return err("كوينزاتك لا تكفي")
            d["lands"].append(key); con.execute("INSERT OR IGNORE INTO wlands(bx,by,user_id) VALUES(?,?,?)", (bx, by, int(uid)))
        elif act == "plant":
            o = find(num("id")); c = WORLD_CROPS.get(str(body.get("crop") or ""))
            if not o or o["k"] != "field" or not c: return err("طلب غير صالح")
            if o["c"]: return err("الحقل مزروع")
            if not spend(c[1]): return err("كوينزاتك لا تكفي لهذي البذور")
            o["c"] = str(body.get("crop")); o["t"] = now
        elif act == "harvest":
            o = find(num("id"))
            if not o or o["k"] != "field" or not o["c"]: return err("ما كو شي يُحصد")
            c = WORLD_CROPS.get(o["c"])
            if not c: o["c"] = ""
            else:
                if now < o["t"] + c[2] * 60 - 2: return err("لسه ما نضج")
                coins += c[3]; msg = f"+{c[3]}"; o["c"] = ""; o["t"] = 0
        elif act == "collect":
            o = find(num("id")); pr = WORLD_ITEMS[o["k"]][5] if o else None
            if not o or not pr: return err("ما كو شي يُجمع هنا")
            if now < o["t"] + pr[0] * 60 - 2: return err("لسه ما جهز")
            coins += pr[1]; msg = f"+{pr[1]}"; o["t"] = now
        elif act == "help":
            rw, why = _world_help(uid, str(body.get("city") or ""), con)
            if rw is None: return err(why)
            coins += rw; msg = f"+{rw}"
        elif act == "bear":
            x, y = num("x"), num("y")
            if x is None or y is None or not _world_walkable(d, x, y): return err("ما أكدر أوصل هناك")
            d["bx"], d["by"] = x, y
        else: return err("إجراء غير معروف")
        con.execute("UPDATE game SET stars=? WHERE user_id=?", (coins, int(uid)))
        _world_save(con, uid, d)
    r = world_public(d, coins); r["msg"] = msg
    return r

def api_invite(uid, user, body):
    try: to = int(body.get("to"))
    except (TypeError, ValueError): return err("غير صالح")
    if not _rate(("inv", uid), 10, 3600): return err("دعوات كثيرة، حاول لاحقاً", 429)
    with db() as con:
        if not _are_friends(con, uid, to): return err("لازم يكون صديقك", 403)
        if con.execute("SELECT 1 FROM house_invites WHERE from_id=? AND to_id=? AND created_at>?", (int(uid), to, time.time() - 600)).fetchone(): return err("دعوتَه قبل قليل")
        con.execute("INSERT INTO house_invites(from_id,to_id,created_at) VALUES(?,?,?)", (int(uid), to, time.time()))
        me = _uname(con, uid); hn = house_row(uid)["name"]
    try: bot.send_message(to, f"🏠 {esc(me)} يدعوك لزيارة بيته «{esc(hn)}» بتطبيق الأستاذ. افتح التطبيق ← أصدقائي.", parse_mode="HTML")
    except Exception: pass
    return {"ok": True}

def api_invite_clear(uid, user, body):
    with db() as con: con.execute("DELETE FROM house_invites WHERE to_id=? AND id=?", (int(uid), int(body.get("id") or 0)))
    return {"ok": True}

_api_init_base, _api_focus_base = api_init, api_focus
def api_init(uid, user, body):
    d = _api_init_base(uid, user, body)
    if isinstance(d, dict) and "error" not in d:
        # بيانات اللعبة إضافية؛ عطلها أو تعذّر جدولها لا ينبغي أن يمنع فتح التطبيق.
        try: d["game"] = game_state(uid)
        except Exception:
            log.exception("game state during app init")
            d["game"] = None
        try: d["tiles"] = tiles_get()
        except Exception:
            log.exception("tiles")
            d["tiles"] = []
    return d

def api_focus(uid, user, body):
    r = _api_focus_base(uid, user, body)
    if isinstance(r, dict) and r.get("ok"):
        try:
            gain = game_on_focus(uid, int(body.get("minutes")))
            r["stars_gain"] = gain; r["game"] = game_state(uid)
        except Exception: log.exception("game focus")
    return r

ROUTES_GET.update({"/api/init": api_init, "/api/game": api_game, "/api/social": api_social, "/api/rooms": api_rooms, "/api/house": api_house, "/api/town": api_town, "/api/lb": api_lb, "/api/world": api_world})
ROUTES_POST.update({"/api/focus": api_focus, "/api/farm": api_farm, "/api/shop": api_shop, "/api/yt_home": api_yt_home, "/api/yt_follow": api_yt_follow, "/api/yt_related": api_yt_related, "/api/yt_sub": api_yt_sub, "/api/yt_channel": api_yt_channel, "/api/presence": api_presence,
                    "/api/admin/stars_list": api_admin_stars_list, "/api/admin/stars": api_admin_stars,
                    "/api/admin/btns": api_admin_btns, "/api/admin/btn_save": api_admin_btn_save, "/api/admin/btn_del": api_admin_btn_del, "/api/admin/btn_move": api_admin_btn_move, "/api/admin/btn_reset": api_admin_btn_reset, "/api/admin/tiles": api_admin_tiles, "/api/admin/qbank": api_admin_qbank,
                    "/api/admin/stats": api_admin_stats, "/api/admin/users": api_admin_users, "/api/admin/ban": api_admin_ban, "/api/admin/subcheck": api_admin_subcheck,
                    "/api/social": api_social, "/api/house": api_house, "/api/house_act": api_house_act, "/api/town": api_town, "/api/lb": api_lb, "/api/world": api_world, "/api/world_view": api_world_view, "/api/city_search": api_city_search, "/api/city": api_city, "/api/world_act": api_world_act, "/api/town_act": api_town_act, "/api/town_view": api_town_view, "/api/house_view": api_house_view, "/api/invite": api_invite, "/api/invite_clear": api_invite_clear, "/api/friend_add": api_friend_add, "/api/friend_del": api_friend_del, "/api/farm_view": api_farm_view,
                    "/api/room_create": api_room_create, "/api/room_join": api_room_join, "/api/room_state": api_room_state, "/api/room_leave": api_room_leave, "/api/rooms": api_rooms})



# ═══════════════════════════════════════════════════════════════════
#               خادم الويب: خيوط محدودة + مهلات + رفض عند الامتلاء
# ═══════════════════════════════════════════════════════════════════

INDEX_PATH = os.path.join(APP_DIR, "index.html")
_INDEX = {"mtime": 0, "data": b""}
MAX_BODY = 6 * 1024 * 1024
SECURITY_HEADERS = {
    "Content-Security-Policy": ("default-src 'self'; script-src 'self' 'unsafe-inline' https://telegram.org https://cdn.jsdelivr.net; "
                                "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://fonts.googleapis.com; "
                                "font-src 'self' data: https://cdn.jsdelivr.net https://fonts.gstatic.com; img-src 'self' data: blob: https://i.ytimg.com https://yt3.ggpht.com; connect-src 'self'; frame-src https://www.youtube-nocookie.com https://www.youtube.com; "
                                "frame-ancestors https://web.telegram.org https://*.telegram.org https://telegram.org; base-uri 'none'; form-action 'none'"),
    "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "Cache-Control": "no-store"}

def load_index():
    try:
        mt = os.path.getmtime(INDEX_PATH)
        if mt != _INDEX["mtime"]:
            with open(INDEX_PATH, "rb") as f: raw = f.read()
            ver = MAIN_HASH + hashlib.sha1(raw).hexdigest()[:8]
            _INDEX.update(mtime=mt, ver=ver, data=raw.replace(b"__APP_VERSION__", ver.encode()))
        return _INDEX["data"]
    except OSError:
        return None

def app_version():
    load_index()
    return _INDEX.get("ver") or MAIN_HASH

class PoolHTTPServer(HTTPServer):
    """خادم محمي من الإغراق:
    1) بوابة: الاتصال لا يصل لعمّال الويب إلا بعد أن يُرسل بيانات فعلاً (الاتصالات الخاملة لا تأخذ عاملاً).
    2) مجمّع خيوط ثابت؛ إن امتلأ يرد 503 فوراً.  3) سقف اتصالات لكل IP.  4) مهلة كلية لاستلام الطلب (انظر Handler)."""
    daemon_threads = True
    request_queue_size = 128
    GATE_WAIT = 10          # أقصى انتظار لأول بيانات
    MAX_PENDING = 512

    def __init__(self, addr, handler, workers=HTTP_WORKERS, backlog=48):
        super().__init__(addr, handler)
        self.pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="http")
        self._sem = threading.BoundedSemaphore(workers + backlog)
        self._glock = threading.Lock()
        self._conns = defaultdict(int)
        self._incoming = queue.SimpleQueue()
        self._wake_r, self._wake_w = socket.socketpair()
        self._wake_r.setblocking(False)
        self._workers_n = workers
        threading.Thread(target=self._gate_loop, daemon=True, name="http-gate").start()

    def _reject(self, request, ip=None):
        try: request.sendall(b"HTTP/1.0 503 Service Unavailable\r\nConnection: close\r\nRetry-After: 5\r\nContent-Length: 0\r\n\r\n")
        except Exception: pass
        self.shutdown_request(request)
        if ip is not None:
            with self._glock: self._conns[ip] = max(0, self._conns[ip] - 1)

    def process_request(self, request, client_address):
        ip = client_address[0]
        cap = 10**6 if ip in ("127.0.0.1", "::1") else 10      # خلف النفق كل الاتصالات محلية فلا سقف لها
        with self._glock:
            full = self._conns[ip] >= cap
            if not full: self._conns[ip] += 1
        if full: return self._reject(request)
        self._incoming.put((request, client_address, time.time() + self.GATE_WAIT))
        try: self._wake_w.send(b"x")
        except Exception: pass

    def _dispatch(self, request, client_address):
        ip = client_address[0]
        if not self._sem.acquire(blocking=False): return self._reject(request, ip)
        def run():
            try:
                request.setblocking(True)
                self.finish_request(request, client_address)
            except Exception: pass
            finally:
                self.shutdown_request(request); self._sem.release()
                with self._glock: self._conns[ip] = max(0, self._conns[ip] - 1)
        try: self.pool.submit(run)
        except Exception:
            self._sem.release(); self._reject(request, ip)

    def _drop(self, sock, addr):
        self.shutdown_request(sock)
        with self._glock: self._conns[addr[0]] = max(0, self._conns[addr[0]] - 1)

    def _gate_loop(self):
        """لا يُسلَّم اتصال لعامل إلا بعد وصول ترويسات HTTP كاملة؛ الخامل والناقص يُقطعان بالمهلة دون أخذ عامل."""
        sel = selectors.DefaultSelector()
        sel.register(self._wake_r, selectors.EVENT_READ, None)
        waiting, partial = {}, {}      # waiting: لا بيانات بعد (مسجّل بالمحدِّد) | partial: بدأت البيانات ولم تكتمل الترويسات
        while True:
            try:
                try:
                    while True:
                        req, addr, dl = self._incoming.get_nowait()
                        if len(waiting) + len(partial) >= self.MAX_PENDING: self._reject(req, addr[0]); continue
                        try:
                            req.setblocking(False); sel.register(req, selectors.EVENT_READ, None); waiting[req] = (addr, dl)
                        except Exception: self._reject(req, addr[0])
                except queue.Empty:
                    pass
                for key, _ in sel.select(timeout=0.25):
                    if key.fileobj is self._wake_r:
                        try: self._wake_r.recv(4096)
                        except Exception: pass
                        continue
                    sock = key.fileobj; sel.unregister(sock)
                    partial[sock] = waiting.pop(sock)
                now = time.time()
                for sock in list(partial):
                    addr, dl = partial[sock]
                    try: data = sock.recv(8192, socket.MSG_PEEK)
                    except (BlockingIOError, InterruptedError): data = None
                    except Exception: data = b""
                    if data == b"":
                        del partial[sock]; self._drop(sock, addr)
                    elif data and (b"\r\n\r\n" in data or b"\n\n" in data or len(data) >= 8192):
                        del partial[sock]; self._dispatch(sock, addr)
                    elif dl < now:
                        del partial[sock]; self._drop(sock, addr)
                for sock in [s_ for s_, (_a, dl) in waiting.items() if dl < now]:
                    addr, _dl = waiting.pop(sock)
                    try: sel.unregister(sock)
                    except Exception: pass
                    self._drop(sock, addr)
            except Exception:
                log.exception("http gate"); time.sleep(0.2)

    def handle_error(self, request, client_address):
        log.debug("http error from %s", client_address)

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"      # اتصال لكل طلب: لا تبقى خيوط معلّقة
    timeout = 6                        # مهلة كل قراءة
    server_version = "Mudarris"
    HEADER_DEADLINE, BODY_DEADLINE = 10, 30    # مهلة كلية لاستلام الترويسات / الجسم (تقطع slowloris)

    def setup(self):
        super().setup()
        self._timer = None
        self._arm(self.HEADER_DEADLINE)

    def _kill(self):
        try: self.connection.shutdown(socket.SHUT_RDWR)
        except Exception: pass

    def _arm(self, secs):
        self._disarm()
        self._timer = threading.Timer(secs, self._kill); self._timer.daemon = True; self._timer.start()

    def _disarm(self):
        t = getattr(self, "_timer", None)
        if t: t.cancel()

    def finish(self):
        self._disarm()
        try: super().finish()
        except Exception: pass

    def log_message(self, *a): pass

    def _ip(self):
        ip = self.client_address[0]
        if ip in ("127.0.0.1", "::1"):                        # خلف النفق/البروكسي المحلي فقط نصدّق الترويسات
            fwd = self.headers.get("CF-Connecting-IP") or (self.headers.get("X-Forwarded-For") or "").split(",")[0].strip()
            if fwd: return fwd[:64]
        return ip

    def _send(self, code, body, ctype, extra=None):
        try:
            self.send_response(code)
            self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(body)))
            self.send_header("Connection", "close")
            for k, v in {**SECURITY_HEADERS, **(extra or {})}.items(): self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD": self.wfile.write(body)
        except Exception: pass

    def _json(self, code, obj):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def _reject_early(self):
        self.close_connection = True

    def _auth(self):
        user = validate_init_data(self.headers.get("X-Telegram-Init-Data", "")) or session_user(self.headers.get("X-Session", ""))
        if not user: self._json(401, {"error": "الجلسة غير صالحة أو انتهت. أغلق التطبيق وافتحه من تيليجرام من جديد."}); return None
        return user

    def _dispatch(self, fn, user, body):
        uid = int(user["id"])
        # Apply the Telegram bot ban consistently to every authenticated Mini App API.
        if db_is_banned(uid): return self._json(403, {"error": "🚫 تم تقييد وصولك إلى البوت."})
        if maint_on() and not is_admin(uid): return self._json(503, {"error": re.sub(r"<[^>]+>", "", maint_msg()), "maint": True})
        _fm = fsub_missing(uid)
        if _fm: return self._json(403, {"error": "اشترك بالقناة أولاً للمتابعة.", "fsub": [{"name": c.get("name") or "القناة", "url": c.get("url") or ""} for c in _fm]})
        if hit_limited(_API_HITS, ("u", uid), 120):
            return self._json(429, {"error": "طلبات كثيرة، تمهّل قليلاً."})
        try: res = fn(uid, user, body)
        except Exception:
            log.exception("api %s", self.path); res = err("خطأ داخلي، جرّب بعد قليل.", 500)
        code = res.pop("_code", 200) if isinstance(res, dict) else 200
        self._json(code, res)

    def _upload(self, user):
        """رفع كتاب خام (بدون JSON) من التطبيق: الوصف في الترويسة X-Meta، والقراءة في مهمة خلفية."""
        uid = int(user["id"]); self.close_connection = True
        if not is_admin(uid): return self._json(403, {"error": "هذه الصفحة للمشرفين فقط."})
        try: n = int(self.headers.get("Content-Length") or 0)
        except ValueError: n = -1
        if n <= 0 or n > MAX_UPLOAD:
            return self._json(413, {"error": f"حجم الملف يجب أن يكون أقل من {MAX_UPLOAD // (1024 * 1024)} ميغابايت. قسّمه وأضف كل جزء على حدة."})
        try: meta = json.loads(unquote(self.headers.get("X-Meta") or "{}"))
        except Exception: return self._json(400, {"error": "بيانات الملف غير صالحة"})
        meta, bad = validate_upload_meta(meta)
        if bad: return self._json(400, {"error": bad})
        if not _UPLOAD_SEM.acquire(blocking=False): return self._json(503, {"error": "رفع آخر جارٍ، حاول بعد قليل."})
        try:
            self._arm(UPLOAD_DEADLINE)
            try:
                self.connection.settimeout(30)
                raw = self.rfile.read(n)
            except Exception:
                raw = b""
            finally:
                self._disarm()
        finally:
            _UPLOAD_SEM.release()
        if len(raw) != n: return self._json(400, {"error": "انقطع الرفع، أعد المحاولة."})
        res = start_upload_job(uid, raw, meta)
        self._json(res.pop("_code", 200), res)

    def do_HEAD(self): self.do_GET()

    def do_GET(self):
        self._disarm()
        path = urlparse(self.path).path
        if hit_limited(_IP_HITS, self._ip(), 240): return self._json(429, {"error": "too many requests"})
        if path in ("/", "/index.html"):
            data = load_index()
            if data is None: return self._send(404, "index.html غير موجود بجانب main.py".encode(), "text/plain; charset=utf-8")
            return self._send(200, data, "text/html; charset=utf-8")
        if path == "/health":
            return self._json(200, {"ok": True, "jobs": len(INFLIGHT)})
        if path == "/api/version": return self._json(200, {"v": app_version()})
        if path == "/api/maint": return self._json(200, {"on": maint_on(), "msg": re.sub(r"<[^>]+>", "", maint_msg())})
        if path == "/api/auth/poll":
            tok = str(dict(parse_qsl(urlparse(self.path).query)).get("token", ""))[:40]
            return self._json(200, login_poll(tok, self.headers.get("User-Agent", "")))
        if path == "/manifest.webmanifest":
            return self._send(200, json.dumps(manifest_dict(), ensure_ascii=False).encode(), "application/manifest+json; charset=utf-8", {"Cache-Control": "public, max-age=3600"})
        if path == "/sw.js":
            return self._send(200, sw_js().encode(), "application/javascript; charset=utf-8", {"Cache-Control": "no-cache", "Service-Worker-Allowed": "/"})
        if path in ICONS:
            return self._send(200, icon_bytes(path), "image/png", {"Cache-Control": "public, max-age=86400"})
        if path.startswith("/avatar/"):
            ref = path[8:].replace(".jpg", "")
            if not re.fullmatch(r"[0-9a-f]{12}", ref): return self._send(404, b"not found", "text/plain")
            data = avatar_bytes(ref)
            if not data: return self._send(404, b"no", "text/plain", {"Cache-Control": "public, max-age=600"})
            return self._send(200, data, "image/jpeg", {"Cache-Control": "public, max-age=21600"})
        if path.startswith("/static/"):
            fp = os.path.realpath(os.path.join(STATIC_DIR, path[len("/static/"):]))
            if not fp.startswith(os.path.realpath(STATIC_DIR) + os.sep) or not os.path.isfile(fp) or os.path.getsize(fp) > 5 * 1024 * 1024:
                return self._send(404, b"not found", "text/plain")
            stt = os.stat(fp); etag = '"%x-%x"' % (int(stt.st_mtime), stt.st_size)
            if self.headers.get("If-None-Match") == etag: return self._send(304, b"", "text/plain", {"ETag": etag, "Cache-Control": "no-cache"})
            with open(fp, "rb") as f: data = f.read()
            return self._send(200, data, mimetypes.guess_type(fp)[0] or "application/octet-stream", {"ETag": etag, "Cache-Control": "no-cache"})
        fn = ROUTES_GET.get(path)
        if not fn: return self._send(404, b"not found", "text/plain")
        user = self._auth()
        if user: self._dispatch(fn, user, dict(parse_qsl(urlparse(self.path).query)))

    def do_POST(self):
        path = urlparse(self.path).path
        if hit_limited(_IP_HITS, self._ip(), 240):
            self.close_connection = True; return self._json(429, {"error": "too many requests"})
        if path == "/api/auth/start":
            self.close_connection = True
            if hit_limited(_IP_HITS, ("auth", self._ip()), 12, 600): return self._json(429, {"error": "محاولات كثيرة، انتظر قليلاً ثم جرّب."})
            if not BOT_USERNAME: return self._json(503, {"error": "البوت غير جاهز بعد، جرّب بعد لحظات."})
            tok, code = login_create(self.headers.get("User-Agent", ""))
            return self._json(200, {"token": tok, "code": code, "link": f"https://t.me/{BOT_USERNAME}?start=login_{tok}", "expires": LOGIN_TTL})
        if path == "/api/auth/logout":
            self.close_connection = True; session_revoke(self.headers.get("X-Session", "")); return self._json(200, {"ok": True})
        if path == "/api/public/yt_home":
            # مشاهدة المحاضرات العامة لا تتطلب حساباً، مع حواجز للحد من استهلاك YouTube API.
            if hit_limited(_IP_HITS, ("public-yt", self._ip()), 12, 60) or hit_limited(_API_HITS, ("public-yt-global",), 60, 60):
                return self._json(429, {"error": "طلبات البحث كثيرة حالياً. انتظر دقيقة وحاول مرة ثانية."})
            try: n = int(self.headers.get("Content-Length") or 0)
            except ValueError: n = -1
            if n < 0 or n > MAX_BODY:
                self.close_connection = True; return self._json(413, {"error": "الطلب كبير جداً"})
            self._arm(self.BODY_DEADLINE)
            try: body = json.loads(self.rfile.read(n) or b"{}") if n else {}
            except Exception:
                return self._json(400, {"error": "JSON غير صالح"})
            finally: self._disarm()
            if not isinstance(body, dict): return self._json(400, {"error": "طلب غير صالح"})
            result = api_public_yt_home(body)
            code = result.pop("_code", 200) if isinstance(result, dict) else 200
            return self._json(code, result)
        if path == "/api/admin/upload":
            user = self._auth()
            if not user:
                self.close_connection = True; return
            return self._upload(user)
        fn = ROUTES_POST.get(path)
        if not fn:
            self.close_connection = True; return self._send(404, b"not found", "text/plain")
        user = self._auth()
        if not user:
            self.close_connection = True; return
        try: n = int(self.headers.get("Content-Length") or 0)
        except ValueError: n = -1
        if n < 0 or n > MAX_BODY:
            self.close_connection = True; return self._json(413, {"error": "الطلب كبير جداً"})
        self._arm(self.BODY_DEADLINE)
        try: body = json.loads(self.rfile.read(n) or b"{}") if n else {}
        except Exception:
            return self._json(400, {"error": "JSON غير صالح"})
        finally:
            self._disarm()
        if not isinstance(body, dict): return self._json(400, {"error": "طلب غير صالح"})
        self._dispatch(fn, user, body)

def web_supervisor():
    """يعيد تشغيل خادم الويب تلقائياً إن سقط."""
    while True:
        try:
            srv = PoolHTTPServer(("0.0.0.0", WEB_PORT), Handler)
            log.info("🌐 خادم التطبيق يعمل على المنفذ %d (خيوط: %d)", WEB_PORT, HTTP_WORKERS)
            srv.serve_forever(poll_interval=0.5)
        except Exception:
            log.exception("web server crashed — restarting in 3s")
        time.sleep(3)


# ═══════════════════════════════════════════════════════════════════
#                  نفق Cloudflare (إن لم تضبط WEBAPP_URL)
# ═══════════════════════════════════════════════════════════════════

def ensure_cloudflared():
    import shutil
    exe = shutil.which("cloudflared")
    if exe: return exe
    win = platform.system() == "Windows"
    local = os.path.join(APP_DIR, "cloudflared.exe" if win else "cloudflared")
    if os.path.isfile(local): return local
    mach = platform.machine().lower(); sysname = platform.system()
    if sysname == "Linux": asset = "cloudflared-linux-" + ("arm64" if mach in ("aarch64", "arm64") else "arm" if mach.startswith("arm") else "amd64")
    elif win: asset = "cloudflared-windows-amd64.exe"
    else: raise RuntimeError("ثبّت cloudflared يدوياً (brew install cloudflared) أو اضبط WEBAPP_URL")
    log.info("⬇️ تنزيل cloudflared…")
    with requests.get(f"https://github.com/cloudflare/cloudflared/releases/latest/download/{asset}", stream=True, timeout=60) as r:
        r.raise_for_status()
        with open(local, "wb") as f:
            for chunk in r.iter_content(1 << 16): f.write(chunk)
    os.chmod(local, 0o755)
    return local

def apply_webapp_url(url):
    changed = url != WEB["url"]; WEB["url"] = url
    log.info("🌐 رابط التطبيق: %s", url)
    try: bot.set_chat_menu_button(menu_button=types.MenuButtonWebApp(text="🎨 التطبيق", web_app=types.WebAppInfo(url=url)))
    except Exception as e: log.warning("menu button: %s", e)
    if changed:
        for oid in OWNER_IDS:
            try: say(oid, f"🌐 رابط التطبيق الجديد:\n<code>{esc(url)}</code>\n(للرابط الثابت اضبط WEBAPP_URL)")
            except Exception: pass

def ensure_ngrok():
    import shutil, tarfile
    exe = shutil.which("ngrok")
    if exe: return exe
    local = os.path.join(APP_DIR, "ngrok")
    if os.path.isfile(local): return local
    mach = platform.machine().lower()
    arch = "arm64" if mach in ("aarch64", "arm64") else "arm" if mach.startswith("arm") else "amd64"
    if platform.system() != "Linux": raise RuntimeError("ثبّت ngrok يدوياً")
    log.info("⬇️ تنزيل ngrok…")
    url = f"https://bin.equinox.io/c/bNyj1mQVY4c/ngrok-v3-stable-linux-{arch}.tgz"
    tgz = local + ".tgz"
    with requests.get(url, stream=True, timeout=90) as r:
        r.raise_for_status()
        with open(tgz, "wb") as f:
            for chunk in r.iter_content(1 << 16): f.write(chunk)
    with tarfile.open(tgz) as t: t.extract("ngrok", APP_DIR)
    os.remove(tgz); os.chmod(local, 0o755)
    return local

NGROK_PROC = None
def _kill_ngrok(strays=True):
    """يوقف ngrok الحالي، وأي ngrok يتيم بقي من تشغيل سابق (execv لا يقتل العمليات الفرعية)."""
    global NGROK_PROC
    try:
        if NGROK_PROC and NGROK_PROC.poll() is None: NGROK_PROC.terminate()
    except Exception: pass
    if not strays: return
    me = os.getpid()
    try:
        for d in os.listdir("/proc"):
            if not d.isdigit() or int(d) == me: continue
            try: cmd = open(f"/proc/{d}/cmdline", "rb").read().decode("utf-8", "ignore").replace("\0", " ")
            except OSError: continue
            if "ngrok" in cmd and " http " in cmd and "python" not in cmd:
                try: os.kill(int(d), 15)
                except OSError: pass
    except OSError: pass

def ngrok_loop():
    """نفق ngrok بدومين ثابت (مجاني): NGROK_AUTHTOKEN + NGROK_DOMAIN. الرابط لا يتغير بين التشغيلات."""
    delay = 10
    if NGROK_DOMAIN: apply_webapp_url("https://" + NGROK_DOMAIN)
    _kill_ngrok(); time.sleep(3)
    while True:
        try:
            exe = ensure_ngrok()
            cmd = [exe, "http", str(WEB_PORT), "--authtoken", NGROK_TOKEN, "--log", "stdout", "--log-format", "json"]
            if NGROK_DOMAIN: cmd += ["--url", "https://" + NGROK_DOMAIN]
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            global NGROK_PROC; NGROK_PROC = proc
            for line in proc.stdout:
                try: j = json.loads(line)
                except Exception: continue
                if j.get("lvl") == "eror" or j.get("err"): log.warning("ngrok: %s", str(j.get("err") or j.get("msg"))[:200])
                u = j.get("url") or ""
                if j.get("msg") == "started tunnel" and u.startswith("https://") and not NGROK_DOMAIN:
                    apply_webapp_url(u); delay = 10
                if j.get("msg") == "started tunnel": delay = 10
            proc.wait()
        except Exception as e:
            log.warning("ngrok: %s", e)
        time.sleep(delay); delay = min(delay * 2, 300)

def tunnel_loop():
    delay = 10
    while True:
        try:
            exe = ensure_cloudflared()
            cmd = [exe, "tunnel", "--no-autoupdate", "run", "--token", CF_TUNNEL_TOKEN] if CF_TUNNEL_TOKEN else [exe, "tunnel", "--url", f"http://127.0.0.1:{WEB_PORT}", "--no-autoupdate"]
            proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
            for line in proc.stderr:
                m = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", line)
                if m: apply_webapp_url(m.group(0)); delay = 10
            proc.wait()
        except Exception as e:
            log.warning("tunnel: %s", e)
        time.sleep(delay); delay = min(delay * 2, 300)


# ═══════════════════════════════════════════════════════════════════
#                        صيانة دورية + التشغيل
# ═══════════════════════════════════════════════════════════════════

# ── تحديث تلقائي من GitHub: يسحب main.py و index.html ويعيد التشغيل إذا تغيّرا ──
GH_MAIN = _env("GITHUB_MAIN_FILE") or os.path.basename(os.path.abspath(__file__))     # اسم ملف البوت بالمستودع (افتراضياً نفس اسم الملف اللي يشتغل)
GH_FILES = ((GH_MAIN, os.path.abspath(__file__)), ("index.html", os.path.join(APP_DIR, "index.html")),
            # Keep the private trace helper in sync too; it is imported at startup and needs a restart after download.
            ("tools/question_trace.py", os.path.join(APP_DIR, "tools", "question_trace.py")),
            ("world.js", os.path.join(STATIC_DIR, "world.js")), ("atlas.png", os.path.join(STATIC_DIR, "atlas.png")), ("atlas.json", os.path.join(STATIC_DIR, "atlas.json")), ("stickers.webp", os.path.join(STATIC_DIR, "stickers.webp")), ("stickers.json", os.path.join(STATIC_DIR, "stickers.json")), ("icon-192.png", os.path.join(STATIC_DIR, "icons", "icon-192.png")), ("icon-512.png", os.path.join(STATIC_DIR, "icons", "icon-512.png")), ("icon-maskable.png", os.path.join(STATIC_DIR, "icons", "icon-maskable.png")))
GH_OPTIONAL = {"world.js", "atlas.png", "atlas.json", "stickers.webp", "stickers.json", "icon-192.png", "icon-512.png", "icon-maskable.png"}
def _gh_hdr():
    h = {"User-Agent": "teacher-bot-updater"}
    if GH_TOKEN: h["Authorization"] = f"token {GH_TOKEN}"
    return h

def _gh_names():
    r = requests.get(f"https://api.github.com/repos/{GH_REPO}/contents/", params={"ref": GH_BRANCH}, headers=_gh_hdr(), timeout=25)
    if r.status_code != 200: raise RuntimeError(f"قائمة المستودع: HTTP {r.status_code}")
    return [x["name"] for x in r.json() if x.get("type") == "file"]

def _gh_find(name):
    """إذا اسم الملف ما طابق ما بالمستودع (مثلاً main-23.py) نختار أقرب ملف من نفس النوع."""
    names = _gh_names(); ext = os.path.splitext(name)[1]
    if name in names: return name
    same = [n for n in names if n.endswith(ext) and n not in ("requirements.txt",)]
    stem = os.path.splitext(name)[0].lower()
    pick = [n for n in same if n.lower().startswith(stem.split("-")[0])] or same
    if len(pick) == 1: return pick[0]
    pick.sort(key=lambda n: [int(x) if x.isdigit() else 0 for x in re.split(r"(\d+)", n)], reverse=True)   # أحدث رقم (main-24 قبل main-23)
    if pick: return pick[0]
    raise RuntimeError(f"ما لقيت ملف {ext} بالمستودع")

def _gh_get(name):
    url = f"https://raw.githubusercontent.com/{GH_REPO}/{GH_BRANCH}/{name}"
    r = requests.get(url, headers=_gh_hdr(), timeout=25)
    if r.status_code == 404:
        alt = _gh_find(name)
        if alt != name: r = requests.get(f"https://raw.githubusercontent.com/{GH_REPO}/{GH_BRANCH}/{alt}", headers=_gh_hdr(), timeout=25); name = alt
    if r.status_code != 200: raise RuntimeError(f"{name}: HTTP {r.status_code}")
    return r.content

UPDATE_VALIDATION = []

def selfupdate(force=False):
    """يرجع قائمة الملفات التي تغيّرت (وطبّقها) أو [] ."""
    global UPDATE_VALIDATION
    UPDATE_VALIDATION = []
    if not GH_REPO: return None
    new = {}
    for name, path in GH_FILES:
        try: data = _gh_get(name)
        except Exception:
            if name in GH_OPTIONAL: continue
            raise
        try: cur = open(path, "rb").read()
        except OSError: cur = b""
        if hashlib.sha256(data).digest() == hashlib.sha256(cur).digest(): continue
        if name.endswith(".py") and hashlib.sha256(data).hexdigest() in _bad_hashes(): continue      # نسخة سبّبت انهياراً سابقاً
        if name.endswith(".py"):
            try: compile(data.decode("utf-8"), name, "exec")
            except Exception as e: raise RuntimeError(f"{name} فيه خطأ برمجي، ما انطبّق: {e}")
            UPDATE_VALIDATION.append("نجح فحص صياغة Python: " + name)
        elif name.endswith(".html"):
            if b"</html>" not in data: raise RuntimeError(f"{name} غير مكتمل")
            UPDATE_VALIDATION.append("نجح فحص اكتمال HTML: " + name)
        elif name.endswith(".png"):
            if not data.startswith(b"\x89PNG"): raise RuntimeError(f"{name} ليس صورة صالحة")
            UPDATE_VALIDATION.append("نجح فحص ترويسة PNG: " + name)
        elif name.endswith(".json"):
            try: json.loads(data.decode("utf-8"))
            except Exception: raise RuntimeError(f"{name} JSON غير صالح")
            UPDATE_VALIDATION.append("نجح تحليل JSON: " + name)
        elif name.endswith(".js"):
            if len(data) < 2000 or b"WorldGame" not in data: raise RuntimeError(f"{name} غير مكتمل")
            UPDATE_VALIDATION.append("نجح فحص اكتمال JavaScript: " + name)
        else:
            UPDATE_VALIDATION.append("تم تنزيل الملف والتحقق من وجوده: " + name)
        new[name] = (path, data, cur)
    for name, (path, data, cur) in new.items():
        if cur:
            try: open(path + ".bak", "wb").write(cur)
            except OSError: pass
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".new"
        with open(tmp, "wb") as f: f.write(data)
        os.replace(tmp, path)
    return list(new)


def _update_report_html(changed, error="", trigger="manual"):
    """يبني تقرير HTML تفصيلياً: الملفات، أحجامها، بصماتها، الفحوصات، وبيانات النسخة."""
    stamp = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")
    failed = bool(error)
    status = "فشل التحديث" if failed else "تم التحديث بنجاح"
    status_color = "#b42318" if failed else "#067647"
    changed = [str(x) for x in (changed or [])]
    validations = list(UPDATE_VALIDATION or [])
    trigger_label = ("تحديث يدوي بأمر /update" if trigger == "manual" else
                     "تحديث تلقائي من GitHub" if trigger == "automatic" else
                     "تقرير استعادة بعد إعادة التشغيل")

    def esc_html(value):
        return html.escape(str(value if value is not None else ""), quote=True)

    def file_audit(name):
        entry = next(((n, p) for n, p in GH_FILES if n == name), None)
        if not entry:
            return (name, "غير معروف", "غير معروف", "غير متاح", "غير متاح")
        _, path = entry
        old_path = path + ".bak"
        try:
            with open(path, "rb") as stream:
                current = stream.read()
            new_size = len(current)
            new_hash = hashlib.sha256(current).hexdigest()
        except OSError:
            new_size, new_hash = None, "الملف غير موجود"
        try:
            with open(old_path, "rb") as stream:
                previous = stream.read()
            old_size = len(previous)
            old_hash = hashlib.sha256(previous).hexdigest()
        except OSError:
            old_size, old_hash = None, "لا توجد نسخة احتياطية"
        size_text = (f"{old_size:,} بايت" if old_size is not None else "غير متاح")
        new_size_text = (f"{new_size:,} بايت" if new_size is not None else "غير متاح")
        return (name, size_text, new_size_text, old_hash, new_hash)

    audit = [file_audit(name) for name in changed]
    if audit:
        file_rows = "".join(
            "<tr><td><code>" + esc_html(row[0]) + "</code></td><td>" +
            esc_html(row[1]) + "</td><td>" + esc_html(row[2]) +
            "</td><td><code>" + esc_html(row[3]) + "</code></td><td><code>" +
            esc_html(row[4]) + "</code></td></tr>" for row in audit
        )
    else:
        file_rows = "<tr><td colspan='5'>لا توجد ملفات تغيّرت في هذه العملية.</td></tr>"

    validation_rows = "".join("<li>" + esc_html(x) + "</li>" for x in validations)
    if not validation_rows:
        validation_rows = "<li>لم تُسجل فحوصات لهذه العملية.</li>"

    # بيانات آخر commit من GitHub اختيارية؛ فشل طلبها لا يعطّل إنشاء التقرير.
    commit_sha = "غير متاح"
    commit_message = "لم يتم جلب رسالة commit"
    commit_url = "https://github.com/" + str(GH_REPO).strip("/") + "/commits/" + str(GH_BRANCH)
    try:
        api_url = "https://api.github.com/repos/" + str(GH_REPO).strip("/") + "/commits/" + str(GH_BRANCH)
        response = requests.get(api_url, headers=_gh_hdr(), timeout=5)
        if response.status_code == 200:
            commit_data = response.json()
            commit_sha = str(commit_data.get("sha", ""))[:40] or commit_sha
            commit_message = (commit_data.get("commit", {}).get("message", "") or "").splitlines()[0][:240] or commit_message
            commit_url = commit_data.get("html_url") or commit_url
    except Exception as exc:
        log.info("update report commit metadata unavailable: %s", str(exc)[:100])

    summary_items = []
    if changed:
        summary_items.append(f"تم استبدال {len(changed)} ملف/ملفات بعد اجتياز فحوصات التحقق المسجلة.")
    else:
        summary_items.append("لم يتم استبدال أي ملف.")
    if any(x.endswith(".py") for x in changed):
        summary_items.append("تضمّنت العملية ملف Python رئيسياً؛ فحص المحدّث صياغته قبل تطبيقه.")
    if any(x.endswith(".js") for x in changed):
        summary_items.append("تضمّنت العملية ملفات JavaScript؛ فحص المحدّث اكتمال الملف ومحتواه المتوقع.")
    if any(x.endswith((".json", ".html", ".png")) for x in changed):
        summary_items.append("تضمّنت العملية أصول واجهة أو بيانات؛ طُبقت فحوصات النوع والاكتمال المناسبة.")
    summary_rows = "".join("<li>" + esc_html(x) + "</li>" for x in summary_items)

    error_block = ""
    if failed:
        error_block = (
            "<section class='danger'><h2>تفاصيل الخطأ</h2><pre>" +
            esc_html(_safe_update_error(error)) + "</pre></section>"
        )

    actions_url = "https://github.com/" + str(GH_REPO).strip("/") + "/actions"
    workflow_url = actions_url + "?query=branch%3A" + str(GH_BRANCH).replace("/", "%2F")
    try:
        memory_text = gov_line() if "GOV" in globals() else "غير متاح"
    except Exception:
        memory_text = "غير متاح"
    python_text = os.sys.version.split()[0] if getattr(os, "sys", None) else "غير متاح"
    runtime_path = globals().get("__file__", os.path.join(APP_DIR, "bot.py"))
    runtime_file = os.path.basename(os.path.abspath(runtime_path))
    validation_note = (
        "هذه فحوصات محلية نفذها محدّث البوت قبل استبدال الملفات. "
        "اختبارات المشروع الشاملة لا تُنفّذ على خادم الاستضافة؛ افتح سجل GitHub Actions للتحقق منها. "
        "كما أن نجاح تنزيل الملف وفحصه لا يثبت وحده نجاح كل ميزة بعد إعادة التشغيل."
    )

    return (
        "<!doctype html><html lang='ar' dir='rtl'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<title>تقرير تحديث المدرّس الذكي - التقرير التفصيلي</title><style>"
        "body{font-family:Tahoma,Arial,sans-serif;background:#f3f5f9;color:#182230;margin:0;padding:18px;line-height:1.8}"
        "main{max-width:1050px;margin:auto;background:#fff;border:1px solid #e4e7ec;border-radius:16px;padding:24px}"
        "h1{font-size:25px;margin:0 0 8px}h2{font-size:18px;margin:0 0 12px}"
        "section{border-top:1px solid #eaecf0;padding-top:17px;margin-top:22px}"
        ".status{color:" + status_color + ";font-weight:bold;font-size:19px}"
        ".meta{color:#667085;font-size:13px;line-height:2}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px}"
        ".tile{background:#f8fafc;border:1px solid #eaecf0;border-radius:10px;padding:12px;overflow-wrap:anywhere}"
        ".tile b{display:block;font-size:12px;color:#667085}.tile span{font-size:14px}"
        "li{margin:7px 0;overflow-wrap:anywhere}code,pre{direction:ltr;text-align:left;white-space:pre-wrap;overflow-wrap:anywhere}"
        "table{width:100%;border-collapse:collapse;font-size:12px;display:block;overflow-x:auto;white-space:nowrap}"
        "th,td{border:1px solid #eaecf0;padding:9px;text-align:right;vertical-align:top}th{background:#f8fafc}"
        "a{color:#175cd3}.danger{border-top-color:#fda29b}.hint{background:#fffaeb;border:1px solid #fedf89;padding:12px;border-radius:10px}"
        "footer{margin-top:26px;color:#667085;font-size:12px}"
        "</style></head><body><main><h1>تقرير تطوير وتحديث الأستاذ</h1>"
        "<p class='status'>" + status + "</p>"
        "<div class='grid'>"
        "<div class='tile'><b>وقت التنفيذ</b><span>" + esc_html(stamp) + "</span></div>"
        "<div class='tile'><b>نوع العملية</b><span>" + esc_html(trigger_label) + "</span></div>"
        "<div class='tile'><b>المستودع / الفرع</b><span>" + esc_html(GH_REPO) + " / " + esc_html(GH_BRANCH) + "</span></div>"
        "<div class='tile'><b>الملفات المتغيرة</b><span>" + str(len(changed)) + "</span></div>"
        "<div class='tile'><b>ملف التشغيل على الخادم</b><span>" + esc_html(runtime_file) + "</span></div>"
        "<div class='tile'><b>إصدار Python</b><span>" + esc_html(python_text) + "</span></div>"
        "<div class='tile'><b>حالة الذاكرة وقت التقرير</b><span>" + esc_html(memory_text) + "</span></div>"
        "<div class='tile'><b>Commit الفرع</b><span><a href='" + esc_html(commit_url) + "'>" + esc_html(commit_sha[:12]) + "</a></span></div>"
        "</div>"
        "<section><h2>ملخص ما نفذه التحديث</h2><ul>" + summary_rows + "</ul>"
        "<p class='meta'>رسالة آخر commit: " + esc_html(commit_message) + "</p></section>"
        "<section><h2>تفاصيل الملفات قبل وبعد التحديث</h2>"
        "<table><thead><tr><th>الملف</th><th>الحجم السابق</th><th>الحجم الجديد</th><th>SHA-256 السابق</th><th>SHA-256 الجديد</th></tr></thead>"
        "<tbody>" + file_rows + "</tbody></table>"
        "<p class='meta'>البصمات للتحقق من تطابق الملفات. إذا لم تتوفر نسخة احتياطية يظهر ذلك صراحةً.</p></section>"
        "<section><h2>الفحوصات التي نفذها المحدّث</h2><ul>" + validation_rows + "</ul>"
        "<div class='hint'>" + esc_html(validation_note) + "</div>"
        "<p><a href='" + esc_html(actions_url) + "'>فتح GitHub Actions</a> · "
        "<a href='" + esc_html(workflow_url) + "'>عرض تشغيلات الفرع</a></p></section>"
        + error_block +
        "<section><h2>ما لا يؤكده هذا التقرير</h2><ul>"
        "<li>لا يؤكد نجاح كل وظيفة داخل تيليجرام بعد إعادة التشغيل.</li>"
        "<li>لا يعتبر فحص صياغة Python بديلاً عن اختبارات الوحدة والتكامل.</li>"
        "<li>لا يدرج أسرار ENV أو مفاتيح API أو توكنات أو بيانات الطلاب.</li>"
        "</ul></section>"
        "<footer>تقرير داخلي خاص يُرسل إلى OWNER_ID فقط. أُنشئ بواسطة نظام تحديث الأستاذ.</footer>"
        "</main></body></html>"
    )

def _safe_update_error(error):
    detail = str(error or "")
    hidden = [BOT_TOKEN, GH_TOKEN, OCR_KEY, *GROQ_KEYS, *GEMINI_KEYS, *MISTRAL_KEYS,
              *OPENROUTER_KEYS, *QWEN_KEYS, *CEREBRAS_KEYS]
    for secret in hidden:
        if secret:
            detail = detail.replace(secret, "[مخفي]")
    return detail[:1200] or "سبب غير محدد"


def send_update_report(changed, error="", trigger="manual"):
    """يرسل ملف HTML خاصاً إلى المالكين فقط، ولا يرسل التقارير للمشرفين."""
    if not OWNER_IDS:
        log.warning("update report skipped: OWNER_ID is not configured")
        return 0
    try:
        document = _update_report_html(changed, error=error, trigger=trigger).encode("utf-8")
        filename = "ustaz-update-" + datetime.now().strftime("%Y%m%d-%H%M%S") + ".html"
        caption = "📋 تقرير تحديث الأستاذ · " + ("فشل" if error else "تم")
        sent = 0
        for owner_id in sorted(OWNER_IDS):
            try:
                attachment = io.BytesIO(document)
                attachment.name = filename
                bot.send_document(owner_id, attachment, caption=caption)
                sent += 1
            except Exception as exc:
                log.warning("owner update report delivery failed (%s): %s", owner_id, _safe_update_error(exc)[:180])
        if sent:
            # بصمة النسخ الاحتياطية تمنع تكرار التقرير بعد إعادة التشغيل.
            marker = os.path.join(APP_DIR, ".update-report-sent.json")
            backups = {}
            for name, path in GH_FILES:
                if name not in changed: continue
                backup = path + ".bak"
                try:
                    with open(backup, "rb") as stream:
                        backups[name] = hashlib.sha256(stream.read()).hexdigest()
                except OSError:
                    backups[name] = ""
            tmp = marker + ".new"
            with open(tmp, "w", encoding="utf-8") as stream:
                json.dump(backups, stream, ensure_ascii=False)
            os.replace(tmp, marker)
        return sent
    except Exception as exc:
        log.exception("could not build update report: %s", _safe_update_error(exc)[:180])
        return 0


def _send_boot_update_report():
    """يلتقط تحديث أول تشغيل حتى لو النسخة القديمة لم تكن تعرف ميزة التقارير."""
    marker = os.path.join(APP_DIR, ".update-report-sent.json")
    try:
        with open(marker, encoding="utf-8") as stream:
            sent_before = json.load(stream)
    except Exception:
        sent_before = {}
    changed = []
    for name, path in GH_FILES:
        backup = path + ".bak"
        try:
            with open(backup, "rb") as stream:
                digest = hashlib.sha256(stream.read()).hexdigest()
        except OSError:
            continue
        if sent_before.get(name) != digest:
            changed.append(name)
    if not changed:
        return 0
    UPDATE_VALIDATION[:] = [
        "اكتُشفت نسخة احتياطية أحدث من آخر تقرير؛ التحديث السابق استبدل الملفات بعد فحوصات محدّث GitHub."
    ]
    return send_update_report(changed, trigger="after_restart")


def _restart():
    log.warning("🔄 تحديث من GitHub: إعادة تشغيل البوت")
    _kill_ngrok(); time.sleep(2)
    try: os.execv(sys.executable, [sys.executable] + sys.argv)
    except Exception as e: log.error("restart failed: %s", e); os._exit(3)

DASHBOARD_PUBLISH_INTERVAL = _int("DASHBOARD_PUBLISH_INTERVAL", 300, 60, 3600)

def dashboard_metrics_publish_loop():
    """Publish only aggregate counters periodically when an explicit token is configured."""
    time.sleep(30)
    command = [sys.executable, os.path.join(APP_DIR, "tools", "publish_dashboard_metrics.py"),
               "--events", _DASHBOARD_METRICS_PATH]
    while True:
        try:
            proc = subprocess.run(command, cwd=APP_DIR, env=os.environ.copy(),
                                  capture_output=True, text=True, timeout=75)
            if proc.returncode == 0:
                log.info("dashboard metrics: %s", (proc.stdout or "updated").strip()[:240])
            else:
                log.warning("dashboard metrics publish failed (exit %s): %s",
                            proc.returncode, (proc.stderr or "no details")[-240:])
        except Exception as exc:
            log.warning("dashboard metrics publisher unavailable: %s", str(exc)[:160])
        time.sleep(DASHBOARD_PUBLISH_INTERVAL)

def update_loop():
    time.sleep(20)
    while True:
        try:
            ch = selfupdate()
            if ch:
                log.info("GitHub: تحدّث %s", ", ".join(ch))
                send_update_report(ch, trigger="automatic")
                _wait_idle(); _restart()
        except Exception as e: log.warning("GitHub update: %s", str(e)[:160])
        time.sleep(GH_EVERY * 60)

def api_admin_question_traces(uid, user, body):
    if not is_owner(uid): return err("هذا السجل للمالك فقط.", 403)
    list_trace_rows = globals().get("_list_question_traces")
    get_trace_row = globals().get("_get_question_trace")
    if not list_trace_rows or not get_trace_row:
        return err("وحدة تتبع الأسئلة غير مثبتة على الخادم.", 503)
    trace_id = str(body.get("id") or "").strip()
    if trace_id:
        trace = get_trace_row(trace_id)
        return {"trace": trace} if trace else err("السؤال غير موجود أو انتهت مدة الاحتفاظ به.", 404)
    try: limit = max(1, min(200, int(body.get("limit") or 100)))
    except (TypeError, ValueError): limit = 100
    return {"items": list_trace_rows(limit)}

ROUTES_GET.update({"/api/admin/question-traces": api_admin_question_traces, "/api/exams": api_exams, "/api/cards": api_cards, "/api/week": api_week})
ROUTES_POST.update({"/api/cd_set": api_cd_set, "/api/cd_del": api_cd_del, "/api/remind_set": api_remind_set, "/api/card_add": api_card_add, "/api/card_del": api_card_del,
                    "/api/admin/maint": api_admin_maint, "/api/admin/limit": api_admin_limit, "/api/admin/prices": api_admin_prices})

def maintenance_loop():
    n = 0
    while True:
        time.sleep(600); n += 1
        try:
            now = time.time()
            for store in (_IP_HITS, _API_HITS, _CHAT_HITS):
                for k in [k for k, dq in list(store.items()) if not dq or now - dq[-1] > 3600]: store.pop(k, None)
            for d in (USER_LAST, _UPS):
                for k in [k for k, t in list(d.items()) if now - t > 3600]: d.pop(k, None)
            for k in [k for k, t in list(_BAN.items()) if now - t[1] > 300]: _BAN.pop(k, None)
            for k in [k for k, j in list(_UP_JOBS.items()) if now - j['t'] > 3600]: _UP_JOBS.pop(k, None)
            with db() as con:
                con.execute("DELETE FROM events WHERE id NOT IN (SELECT id FROM events ORDER BY id DESC LIMIT 20000)")
                con.execute("DELETE FROM daily_usage WHERE day < ?", ((baghdad_now() - timedelta(days=40)).strftime("%Y-%m-%d"),))
                con.execute("DELETE FROM daily_challenge WHERE day < ?", ((baghdad_now() - timedelta(days=14)).strftime("%Y-%m-%d"),))
                con.execute("DELETE FROM opinions WHERE created_at < ?", ((datetime.utcnow() - timedelta(days=30)).isoformat(timespec="seconds"),))
                if n % 6 == 0:
                    try: con.execute("PRAGMA wal_checkpoint(PASSIVE)")
                    except sqlite3.OperationalError: pass
        except Exception:
            log.exception("maintenance")

def main():
    global BOT_USERNAME
    boot_guard()
    if not BOT_TOKEN: raise SystemExit("❌ BOT_TOKEN غير موجود في .env")
    if not OWNER_IDS: log.warning("⚠️ OWNER_ID غير مضبوط — لن تعمل أوامر المالك")
    if not (GROQ_KEYS or GEMINI_KEYS or MISTRAL_KEYS or OPENROUTER_KEYS): log.warning("لا يوجد أي مفتاح ذكاء اصطناعي — البوت لن يجيب")
    if not GEMINI_KEYS: log.warning("ℹ️ بدون Gemini: لا بحث حيّ لآراء الملازم/المدرّسين ولا OCR للصور بالرؤية")
    db_init(); game_init()
    try: BOT_USERNAME = bot.get_me().username or ""
    except Exception as e: log.warning("get_me: %s", e)
    try: qb_init()
    except Exception: log.exception("qb_init")
    try: ai_init()
    except Exception: log.exception("ai_init")
    tl_start()
    gov_start(); boot_ok_start(); qa_init(); keys_load(); brain_start()
    # The worker is idle by default; it only generates reviewed question-bank items
    # after the owner enables the bank from its Telegram control panel.
    threading.Thread(target=qb_worker, daemon=True, name="qbank").start()
    threading.Thread(target=web_supervisor, daemon=True, name="web").start()
    threading.Thread(target=maintenance_loop, daemon=True, name="maint").start()
    threading.Thread(target=provider_health_loop, daemon=True, name="provider-health").start()
    threading.Thread(target=remind_loop, daemon=True, name="remind").start()
    if _DASHBOARD_METRICS_ENABLED:
        if _env("DASHBOARD_GITHUB_TOKEN"):
            threading.Thread(target=dashboard_metrics_publish_loop, daemon=True, name="dashboard-metrics").start()
            log.info("anonymous dashboard metrics enabled; publishing every %d seconds", DASHBOARD_PUBLISH_INTERVAL)
        else:
            log.warning("dashboard metrics recording enabled; auto-publishing disabled until DASHBOARD_GITHUB_TOKEN is configured")
    if GH_REPO: threading.Thread(target=update_loop, daemon=True, name="ghupdate").start(); log.info("🔁 تحديث تلقائي من GitHub: %s@%s كل %d د", GH_REPO, GH_BRANCH, GH_EVERY)
    if NGROK_TOKEN: threading.Thread(target=ngrok_loop, daemon=True, name="ngrok").start()
    elif not WEB["url"] or CF_TUNNEL_TOKEN: threading.Thread(target=tunnel_loop, daemon=True, name="tunnel").start()
    else: log.info("🌐 رابط التطبيق من الإعدادات: %s", WEB["url"])
    try:
        bot.set_my_commands([types.BotCommand(c, d) for c, d in (("start", "البداية"), ("help", "المساعدة"), ("stats", "إحصائياتي"),
                                                                    ("webapp", "فتح التطبيق"), ("materials", "آخر الملازم"), ("clear", "مسح ذاكرتي"), ("exam", "مواعيد امتحاناتي"), ("plan", "خطة اليوم"), ("week", "إحصائيات الأسبوع"), ("cards", "بطاقات المراجعة"), ("remind", "تذكير الدراسة"), ("id", "معرّفي"))])
    except Exception as e: log.warning("set commands: %s", e)
    try: _send_boot_update_report()
    except Exception: log.exception("boot update report")
    log.info("المدرّس الذكي v3 يعمل — مفاتيح: Groq %d | Gemini %d | Mistral %d | OpenRouter %d | حدّ التزامن %d", len(GROQ_KEYS), len(GEMINI_KEYS), len(MISTRAL_KEYS), len(OPENROUTER_KEYS), LLM_CONCURRENCY)
    while True:
        try:
            bot.remove_webhook()
            bot.infinity_polling(timeout=30, long_polling_timeout=30, allowed_updates=["message", "callback_query", "channel_post", "my_chat_member"])
        except KeyboardInterrupt:
            raise SystemExit(0)
        except Exception:
            log.exception("polling crashed — restarting in 5s")
            time.sleep(5)

if __name__ == "__main__":
    main()
