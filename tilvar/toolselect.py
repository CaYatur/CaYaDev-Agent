"""Which tools to offer: none for plain greetings, only the relevant ones when many (MCP) tools exist."""
from __future__ import annotations

import re

_GREET = (r"merhaba|merhabalar|selam|selamlar|selamün aleyküm|slm|hey|hi|hello|günaydın|iyi (?:günler|akşamlar|geceler|sabahlar)|"
          r"nasılsın|nasılsınız|naber|ne haber|ne yapıyorsun|teşekkürler|teşekkür ederim|sağ ol|sağol|eyvallah|tamam|tamamdır|"
          r"anladım|peki|olur|harika|süper|çok iyi|güzel|görüşürüz|hoşça kal|bay bay|bye|thanks|thank you|ok|okay|evet|hayır|"
          r"kimsin|adın ne|sen kimsin|neler yapabilirsin|ne yapabilirsin|bana yardım(?:cı)? olabilir misin|yardım eder misin|"
          r"nasıl yardımcı olabilirsin|sana bir şey soracağım|bir şey soracağım")
_CHITCHAT_RE = re.compile(rf"^(?:{_GREET})(?:\s+(?:{_GREET}))*(?:\s+(?:sen|siz|misin|musun|mısın|canım|dostum|kanka|asistan|bot|nasılsın))*$")
_URL_OR_DIGIT = re.compile(r"https?://|\d")


def is_chitchat(text: str) -> bool:
    """Conservative: only greetings / thanks / 'what can you do' style turns. Anything with a URL or digits is real work."""
    t = (text or "").lower().replace("İ", "i").replace("I", "ı")
    t = re.sub(r"[^\w\sçğıöşü]", " ", t)
    t = " ".join(t.split())
    if not t or len(t.split()) > 7 or _URL_OR_DIGIT.search(t):
        return False
    return bool(_CHITCHAT_RE.match(t))


CORE_TOOLS = ("web_search", "url_reader", "calculator", "datetime")


def _words(s: str) -> set[str]:
    return {w[:5] for w in re.findall(r"[a-zçğıöşü0-9]{3,}", (s or "").lower())}


def select_tools(schemas: list[dict], query: str, max_n: int) -> tuple[list[dict], int]:
    """Returns (offered, hidden_count). Keeps the core built-ins and the tools most relevant to the request."""
    if max_n <= 0 or len(schemas) <= max_n:
        return schemas, 0
    q = _words(query)
    ql = (query or "").lower()

    def score(s: dict) -> float:
        fn = s["function"]
        name = fn["name"]
        sc = len(q & _words(name.replace("_", " ") + " " + fn.get("description", ""))) + 0.5 * len(q & _words(name.replace("_", " ")))
        if name.lower() in ql or name.split("__")[-1].lower() in ql:
            sc += 5
        if name in CORE_TOOLS:
            sc += 0.4
        return sc

    core = [s for s in schemas if s["function"]["name"] in CORE_TOOLS]
    rest = sorted((s for s in schemas if s not in core), key=score, reverse=True)
    chosen = (core + rest)[:max_n]
    order = {s["function"]["name"]: i for i, s in enumerate(schemas)}
    chosen.sort(key=lambda s: order[s["function"]["name"]])  # keep a stable order (KV-cache friendly)
    return chosen, len(schemas) - len(chosen)


# ---------- auto search heuristic ----------
_QWORDS = re.compile(r"\b(nedir|nedır|ne demek|ne demektir|kimdir|kim\b|kimin|ne zaman|nerede|nereden|nereli|hangi|kaç yaşında|"
                     r"ne işe yarar|nasıl bir|kurucusu|sahibi|fiyatı|sürümü|what is|what's|who is|who's|when did|when is|where is)", re.I)
_RECENT = re.compile(r"\b(son dakika|güncel|bugün|bugünkü|dün|yarın|şu an|şu anda|şimdi|haber|haberleri|fiyatı|fiyatları|döviz|"
                     r"dolar|euro|bitcoin|hava durumu|maç|skor|seçim|yeni sürüm|son sürüm|çıktı mı|20[2-3]\d)\b", re.I)
_TASK = re.compile(r"\b(yaz|yazar mısın|yazsana|oluştur|üret|çevir|özetle|düzelt|düzenle|hesapla|kodla|kodu|fonksiyon|script|"
                   r"tablo yap|listele|anlatır mısın bir hikaye|hikaye|şiir|mail|e-posta|dosya|klasör)\b", re.I)
_MATH = re.compile(r"\d\s*[-+*/x×^]\s*\d")


def _proper_like(tok: str, first: bool) -> bool:
    core = re.sub(r"[^\wçğıöşüÇĞİÖŞÜ.-]", "", tok)
    core = core.split("'")[0].split("’")[0]
    if len(core) < 2:
        return False
    if any(c.isupper() for c in core[1:]) and any(c.islower() for c in core):  # CaYaDev, iPhone, OpenAI
        return True
    if re.search(r"[a-zA-Z]\d|\d[a-zA-Z]", core):  # qwen3, v4, ps5
        return True
    if core.isupper() and len(core) >= 2 and core.isalpha():  # NASA, GPT
        return True
    return (not first) and core[0].isupper()


_DATETIME = re.compile(r"(saat kaç|saati kaç|günlerden ne|bugün (?:ayın|haftanın|hangi gün|ne günü|günlerden)|bugün ne(?:dir)?(?: günü)?\s*\??$|hangi gündeyiz|bugünün tarihi|tarih(?:i)? (?:ne|kaç)|bugün (?:tarih|ayın kaçı)|ayın kaçı|kaçıncı gün|what time|what day|today'?s date)", re.I)


def is_datetime_question(text: str) -> bool:
    t = " ".join((text or "").split())
    return bool(t) and len(t) <= 160 and bool(_DATETIME.search(t))


def is_math_question(text: str) -> bool:
    return bool(_MATH.search(" ".join((text or "").split())))


_VAGUE = {"bu", "şu", "su", "o", "bunlar", "şunlar", "bunu", "şunu", "bunun", "şunun", "bunda", "şunda", "burada",
          "burası", "şurası", "ne", "nedir", "nedır", "mesela", "acaba", "peki", "ya", "ki", "mı", "mi", "mu", "mü", "nasıl", "nasil",
          "nereden", "nerede", "kim", "kimdir", "hangi", "ney", "şey", "sey", "bir", "ve", "ile", "da", "de", "için", "bana", "lütfen",
          "erişim", "ulaşırım", "ulaşabilirim", "bulurum", "anlat", "açıkla", "sence", "what", "is", "this", "that", "it", "these",
          "those", "who", "how", "where", "which", "the", "a", "an", "do", "does", "mean", "means", "here", "there", "about"}
_DEICTIC = re.compile(r"\b(bu|şu|bunlar|şunlar|bunu|şunu|burada|this|that|these|it)\b", re.I)


def content_words(text: str) -> list[str]:
    return [w for w in re.findall(r"[\wçğıöşüÇĞİÖŞÜ.+#-]+", (text or "").lower()) if w not in _VAGUE and len(w) > 1]


def is_vague_query(text: str) -> bool:
    """Only pronouns / question words ("bu ne mesela", "what is this"): nothing to search for."""
    return not content_words(text)


def is_deictic(text: str) -> bool:
    t = " ".join((text or "").split())
    return bool(_DEICTIC.search(t)) and len(content_words(t)) <= 1


def needs_search(text: str) -> str | None:
    """'force' = run web_search before the model answers, 'nudge' = add a hint, None = nothing."""
    t = " ".join((text or "").split())
    if is_vague_query(t) or is_deictic(t):
        return None
    if not t or len(t) > 300 or is_datetime_question(t) or is_chitchat(t) or "http://" in t or "https://" in t or _MATH.search(t):
        return None
    words = t.split()
    if len(words) > 30 or _TASK.search(t) or re.search(r"\b(nasılsın|nasılsınız|naber|nasıl gidiyor|teşekkür)", t, re.I):
        return None
    q = _QWORDS.search(t)
    proper = any(_proper_like(w, i == 0) for i, w in enumerate(words))
    if _RECENT.search(t):
        return "force"
    if q:
        subject = t[:q.start()].strip(" ,.?!:;")
        subj_words = [w for w in subject.split() if len(w) > 1]
        if proper or len(subj_words) >= 2:
            return "force"
        return "nudge"
    if proper and t.endswith("?"):
        return "force"
    return None


_INSTR = re.compile(r"\b(kısa(ca)?|kaynaklı|kaynak göster|detaylı|ayrıntılı|bilgi ver|açıkla|anlat|özetle|lütfen|bana)\b", re.I)
_LEAD_Q = re.compile(r"\s+(nedir|nelerdir|kimdir|ne demek(tir)?|ne işe yarar|neyi amaçlar|ne yapar)\s*$", re.I)


def clean_query(q: str, max_words: int = 12, max_chars: int = 120) -> str:
    """Tool-input hygiene: no bracketed headers like "[Yazar botundan mesaj]", at most ~12 words / 120 chars."""
    t = " ".join((q or "").split())
    t = re.sub(r"^(\[[^\]]{0,80}\]\s*)+", "", t)
    t = re.sub(r"\s*[—-]\s*Gönderen:.*$", "", t)
    words = t.split()[:max_words]
    t = " ".join(words)
    if len(t) > max_chars:
        t = t[:max_chars].rsplit(" ", 1)[0]
    return t.strip()


def search_query(text: str) -> str:
    """Server-built query for the forced search: the subject of the first real question, without headers,
    instructions ("kısa ve kaynaklı bilgi ver") or follow-up questions."""
    t = clean_query(text, 60, 400).strip()
    t = re.sub(r"^(internette|webde|web'de|google'da)\s+ara[:,]?\s*", "", t, flags=re.I)
    sents = [s.strip(" ?!.,;:") for s in re.split(r"(?<=[.?!])\s+", t) if s.strip(" ?!.,;:")]
    keep = [s for s in sents if not (_INSTR.search(s) and len(s.split()) <= 6)] or sents
    main = keep[0] if keep else t
    core = _LEAD_Q.sub("", main).strip()
    if core and len(core.split()) <= 4 and _LEAD_Q.search(main):
        main = core
    return clean_query(main.strip(" ?!.") or t)
