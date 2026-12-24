"""
Ultra-accurate, typo & Hinglish-tolerant original-song matcher (zero extra dependencies).

Handles:
  * spelling mistakes            "arjit singh" -> "Arijit Singh", "kesriya" -> "Kesariya"
  * Hinglish spelling variants   "kesaria", "tum hee ho", "jindagi", "saiyara", "chana merya"
  * spacing mistakes             "tumhiho" -> "Tum Hi Ho"
  * Song + Singer lock           "tum hi ho arijit" -> strongly locks onto BOTH song & singer
  * filler words                 "play kesariya full video song lyrics original"
  * strict Original-Only guard   slowed / reverb / lofi / remix / cover / ai cover / karaoke /
                                 dj / status / shorts / 1-hour compilations are heavily penalized
                                 unless the user explicitly asked for them.
"""
import math
import re
import unicodedata
from difflib import SequenceMatcher
from typing import List, Sequence

try:  # optional
    from unidecode import unidecode as _unidecode
except Exception:  # pragma: no cover
    _unidecode = None


# Words that people add to a query but that are not part of the song name.
_FILLER = frozenset(
    {
        "official", "video", "videos", "audio", "lyric", "lyrics", "lyrical",
        "full", "song", "songs", "hd", "4k", "8k", "mv", "hq", "play", "please",
        "plz", "pls", "visualizer", "visualiser", "ft", "feat", "featuring",
        "gana", "gaana", "bajao", "baja", "chalao", "sunao", "original",
        "orignal", "orginal", "orgnal", "asli", "real", "by", "from", "the",
        "music", "track", "mp3", "sound", "version",
    }
)

# Versions sung by someone else / covers / edits the user does NOT want unless explicitly requested.
_HEAVY_NOISE = (
    "slowed", "reverb", "lofi", "lo fi", "8d", "16d", "3d audio", "karaoke",
    "ringtone", "caller tune", "instrumental", "remix", "mashup", "medley",
    "cover", "sped up", "speed up", "nightcore", "bass boosted", "reaction",
    "tutorial", "status", "shorts", "reprise", "unplugged", "acoustic",
    "female", "male", "tribute", "recreated", "recreation", "rendition",
    "female version", "male version", "piano", "guitar", "flute", "violin",
    "bgm", "bootleg", "whatsapp", "ring", "dj", "dj remix", "dj song",
    "dj mix", "dj version", "djsong", "djremix", "hard bass", "bass mix",
    "vibration", "arkestra", "orchestra", "stage show", "live show",
    "dholki", "banjo", "edm", "parody", "spoof", "comedy", "funny", "roast",
    "meme", "memes", "prank", "vlog", "podcast", "interview", "dance",
    "choreography", "reel", "reels", "challenge", "troll", "sketch", "react",
    "reacts", "mimicry", "dubbing", "teaser", "trailer", "promo", "making",
    "bts", "ai cover", "ai version", "fan made", "fanmade", "chipmunk",
    "8bit", "8 bit", "amv", "edit", "edits", "slowed reverb", "lofi flip",
    "lofi remix", "sung by", "cover by", "harmonium", "tabla", "saxophone",
)
_LIGHT_NOISE = (
    "live", "jukebox", "nonstop", "non stop",
    "full album", "all songs", "best of", "top 10", "playlist", "hours",
    "concert", "performance", "mtv", "award", "awards",
)
_LONG_OK_WORDS = (
    "mix", "jukebox", "hour", "hours", "album", "nonstop", "non stop", "playlist", "mashup"
)
_SHORT_OK_WORDS = ("short", "shorts", "ringtone", "status", "clip", "reel")

_OFFICIAL_HINTS = (
    "vevo", "topic", "official", "t series", "tseries", "sony music", "zee music",
    "saregama", "speed records", "tips", "yrf", "times music", "think music",
    "lahari", "gaana", "jiosaavn", "white hill", "desi melodies", "sagahits",
    "jass records", "crown records", "humble music", "eros now", "shemaroo",
    "universal music", "warner music", "atlantic", "republic records",
    "columbia records", "interscope", "def jam", "dharma", "panj aab",
    "dm desi melodies", "vyrloriginals", "vyrl originals", "play dmf",
    "desi music factory", "t series apna punjab", "sony music india",
    "zee music company", "tips official", "yrf music", "saregama music",
    # Bhojpuri / Haryanvi / Rajasthani
    "wave music", "worldwide records", "hamar bhojpuri", "hum bhojpuri",
    "drj records", "team films", "global music junction", "sonotek",
    "mor music", "ndj music", "nav haryanvi", "rdc rajasthani", "veena music",
    # South Indian (Tamil, Telugu, Kannada, Malayalam) & Regional
    "aditya music", "junglee music", "anand audio", "sony music south",
    "manorama music", "svf", "everest marathi", "krup music",
    # DHH / Indie / Devotional
    "kalamkaar", "gully gang", "azadi records", "mass appeal", "coke studio",
    "bhakti sagar", "t series bhakti", "shemaroo bhakti",
)

_BRACKETS = re.compile(r"[\(\[\{].*?[\)\]\}]")
_SEG_SPLIT = re.compile(r"\s*(?:\||//|\u2013|\u2014|\s-\s|:\s|\s/\s)\s*")


# --------------------------------------------------------------------------- #
# text helpers
# --------------------------------------------------------------------------- #
_DEV_VOWELS = {
    "अ": "a", "आ": "aa", "इ": "i", "ई": "ee", "उ": "u", "ऊ": "oo",
    "ऋ": "ri", "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au", "ऑ": "o",
}
_DEV_CONS = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "ng",
    "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "ny",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n",
    "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
    "य": "y", "र": "r", "ल": "l", "व": "v", "श": "sh",
    "ष": "sh", "स": "s", "ह": "h", "ळ": "l",
}
_DEV_MATRAS = {
    "ा": "a", "ि": "i", "ी": "i", "ु": "u", "ू": "u", "ृ": "ri",
    "े": "e", "ै": "ai", "ो": "o", "ौ": "au", "ॉ": "o", "्": "",
    "ं": "n", "ँ": "n", "ः": "h", "़": "",
}


def _translit_devanagari(s: str) -> str:
    if not any("\u0900" <= ch <= "\u097F" for ch in s):
        return s
    out = []
    n = len(s)
    i = 0
    while i < n:
        ch = s[i]
        if ch in _DEV_VOWELS:
            out.append(_DEV_VOWELS[ch])
        elif ch in _DEV_CONS:
            base = _DEV_CONS[ch]
            nxt = s[i + 1] if i + 1 < n else ""
            if nxt == "़":
                i += 1
                nxt = s[i + 1] if i + 1 < n else ""
            if nxt in _DEV_MATRAS:
                out.append(base + _DEV_MATRAS[nxt])
                i += 1
            elif nxt in _DEV_CONS or nxt in _DEV_VOWELS:
                out.append(base + "a")
            else:
                out.append(base)
        elif ch in _DEV_MATRAS:
            out.append(_DEV_MATRAS[ch])
        else:
            out.append(ch)
        i += 1
    return "".join(out)


def ascii_lower(text) -> str:
    t = _translit_devanagari(str(text or ""))
    if _unidecode is not None:
        try:
            t = _unidecode(t)
        except Exception:
            pass
    t = unicodedata.normalize("NFKD", t)
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = t.lower().replace("&", " and ")
    return re.sub(r"[\u2019'`]", "", t)  # don't -> dont


def words(text, strip_filler: bool = True, drop_brackets: bool = False) -> List[str]:
    t = ascii_lower(text)
    if drop_brackets:
        t = _BRACKETS.sub(" ", t)
    toks = re.findall(r"[a-z0-9]+", t)
    if strip_filler:
        kept = [w for w in toks if w not in _FILLER]
        return kept or toks  # never strip everything
    return toks


def normalize_key(text) -> str:
    """Stable cache key: lower-case ascii words without filler."""
    return " ".join(words(text, strip_filler=True))


def strip_filler_query(text) -> str:
    return " ".join(words(text, strip_filler=True))


def _phon(w: str) -> str:
    """Enhanced Hinglish phonetic key so spelling variants compare equal."""
    if not w:
        return ""
    w = w.replace("w", "v").replace("z", "j").replace("q", "k").replace("x", "ks")
    w = w.replace("ck", "k").replace("c", "k")
    w = re.sub(r"(?<=[bcdgjkpstvf])h", "", w)  # th dh bh gh jh kh ph sh ch -> t d b g j k p s k
    w = w.replace("f", "p")
    w = w.replace("ee", "i").replace("ii", "i").replace("oo", "u").replace("uu", "u")
    w = w.replace("ae", "e").replace("ai", "e").replace("ay", "e")
    w = w.replace("au", "o").replace("aw", "o").replace("ou", "o")
    w = w.replace("eya", "ia").replace("iya", "ia").replace("ya", "ia")
    w = w.replace("iy", "i")
    if len(w) > 3 and w.endswith("h"):
        w = w[:-1]  # shah/sha, allah/alla
    return re.sub(r"(.)\1+", r"\1", w)  # aa -> a, tt -> t ...


def _consonant_skel(w: str) -> str:
    """Consonant skeleton for extreme vowel-drop typos like 'kesrya' vs 'kesariya', 'arjt' vs 'arijit'."""
    p = _phon(w)
    if len(p) <= 3:
        return p
    return p[0] + re.sub(r"[aeiou]", "", p[1:])


def _tok_sim(a: str, b: str) -> float:
    """Similarity of two single words, 0..1 (0 when clearly different)."""
    if a == b:
        return 1.0
    pa, pb = _phon(a), _phon(b)
    if pa == pb:
        return 0.97
    min_l, max_l = min(len(a), len(b)), max(len(a), len(b))
    if min_l <= 2:
        return 0.0  # very short words ("ke", "pr", "pa") must match exactly
    # Vowel-drop typo check ("kesrya" vs "kesariya", "arjt" vs "arijit", "shrya" vs "shreya")
    if min_l >= 4:
        ca, cb = _consonant_skel(a), _consonant_skel(b)
        if len(ca) >= 3 and ca == cb:
            return 0.91
    # Prevent short 3-4 letter words matching unrelated longer words ("kera" vs "kerala")
    if min_l <= 4 and (max_l - min_l) >= 2:
        return 0.0
    r = max(SequenceMatcher(None, a, b).ratio(), SequenceMatcher(None, pa, pb).ratio())
    if min_l >= 4 and (a.startswith(b) or b.startswith(a)) and (min_l / max_l) >= 0.75:
        r = max(r, 0.85)
    return r if r >= 0.72 else 0.0


def _coverage(q_toks: Sequence[str], hay: Sequence[str]) -> float:
    """How much of the query is found (fuzzily) in the haystack words."""
    total = got = 0.0
    for q in q_toks:
        w = len(q) + 1
        total += w
        best = 0.0
        for h in hay:
            s = _tok_sim(q, h)
            if s > best:
                best = s
                if best >= 1.0:
                    break
        got += w * best
    return got / total if total else 0.0


def _matched_token_ratio(q_toks: Sequence[str], hay: Sequence[str], thresh: float = 0.74) -> float:
    """Fraction of query tokens that matched at least one token in hay."""
    if not q_toks or not hay:
        return 0.0
    hits = sum(1 for q in q_toks if any(_tok_sim(q, h) >= thresh for h in hay))
    return hits / len(q_toks)


def _precision(q_toks: Sequence[str], seg: Sequence[str]) -> float:
    """How much of a title segment is explained by the query."""
    if not seg:
        return 0.0
    hit = sum(1 for t in seg if any(_tok_sim(t, q) >= 0.8 for q in q_toks))
    return hit / len(seg)


def _segments(title: str) -> List[List[str]]:
    t = _BRACKETS.sub(" ", ascii_lower(title))
    out = []
    for part in _SEG_SPLIT.split(t):
        w = words(part, strip_filler=True)
        if w:
            out.append(w)
    whole = words(title, strip_filler=True, drop_brackets=True)
    if whole:
        out.append(whole)
    return out


# --------------------------------------------------------------------------- #
# scoring
# --------------------------------------------------------------------------- #
_FOREIGN_SCRIPT_RE = re.compile(
    r"[\u0400-\u04FF\u0500-\u052F\u0600-\u06FF\u0590-\u05FF\u0E00-\u0E7F\u3040-\u30FF\u4E00-\u9FFF\uAC00-\uD7AF]"
)


def has_foreign_script(text: str) -> bool:
    return bool(_FOREIGN_SCRIPT_RE.search(str(text or "")))


def text_score(query: str, title: str, extra: str = "") -> float:
    """0..1 : how well `title` (+ artist/channel in `extra`) matches `query`."""
    if not query or not title:
        return 0.0
    # Block Cyrillic ("Арзуу"), Arabic, CJK, Korean, Thai when user searched in Latin/Devanagari
    if has_foreign_script(title) and not has_foreign_script(query):
        return 0.0
    q = words(query, strip_filler=True)
    if not q:
        return 0.0

    t_full = words(title, strip_filler=True)
    e_toks = words(extra, strip_filler=True)
    hay = t_full + e_toks
    cov = _coverage(q, hay)

    segs = _segments(title) or [t_full]
    prec = max(_precision(q, s) for s in segs)
    # Scale precision by coverage so a 1-word false match cannot inflate score
    score = 0.78 * cov + 0.22 * (prec * min(1.0, cov * 1.35))

    # Song + Singer dual-field lock:
    # When user gives >=2 words (e.g. "kesariya arijit" or "tum hi ho arijit singh"),
    # reward results where BOTH the primary title AND the artist/channel (or secondary segment) match!
    if len(q) >= 2 and cov >= 0.72:
        primary_seg = segs[0] if segs else t_full
        secondary_hay = e_toks + [tok for seg in segs[1:-1] for tok in seg]
        if secondary_hay:
            hit_primary = any(_tok_sim(qt, pt) >= 0.78 for qt in q for pt in primary_seg)
            hit_secondary = any(
                _tok_sim(qt, st) >= 0.78
                and not any(_tok_sim(qt, pt) >= 0.85 for pt in primary_seg)
                for qt in q
                for st in secondary_hay
            )
            if hit_primary and hit_secondary:
                score = min(1.0, score + 0.08)

    # Spacing / spelling mistakes on the whole name: "tumhiho" vs "tum hi ho"
    cq = _phon("".join(q))
    views = ["".join(s) for s in segs] + ["".join(t_full)]
    best_c = max((SequenceMatcher(None, cq, _phon(v)).ratio() for v in views if v), default=0.0)
    if best_c >= 0.78:
        score = max(score, 0.96 * best_c)
    return min(1.0, score)


def candidate_score(
    query: str,
    title: str,
    extra: str = "",
    duration_sec: int = 0,
    popularity: int = 0,
) -> float:
    """
    Final ranking score for one search result (can be a bit above 1.0 because of
    popularity / official-channel / song+singer lock bonuses used to break ties).
    """
    score = text_score(query, title, extra)
    if score <= 0:
        return 0.0

    q_toks = words(query, strip_filler=True)
    t_full = words(title, strip_filler=True)
    e_toks = words(extra, strip_filler=True)

    # Extra penalty if user provided a multi-word query (like Song + Singer) and a big
    # chunk of the query tokens are completely missing from title+channel!
    if len(q_toks) >= 2:
        matched_frac = _matched_token_ratio(q_toks, t_full + e_toks)
        if matched_frac < 0.55:
            score -= 0.25

    q_str = " " + " ".join(words(query, strip_filler=False)) + " "
    t_str = " " + " ".join(words(title, strip_filler=False)) + " "
    e_str = " " + " ".join(words(extra, strip_filler=False)) + " "

    # If the user typed any variant word (slowed, remix, karaoke ...) they want that
    # kind of version, so do not penalise those tags.
    wants_variant = any(f" {tag} " in q_str for tag in _HEAVY_NOISE)
    has_heavy_noise = False
    if not wants_variant:
        for tag in _HEAVY_NOISE:
            if f" {tag} " in t_str or f" {tag} " in e_str:
                score -= 0.65
                has_heavy_noise = True
                break
    for tag in _LIGHT_NOISE:
        if f" {tag} " in t_str and f" {tag} " not in q_str:
            score -= 0.22
            break

    # Slightly prefer real studio audio/video over random fan lyric videos (unless user asked for lyrics)
    if (
        not has_heavy_noise
        and " lyric " not in q_str
        and " lyrics " not in q_str
        and " lyrical " not in q_str
        and any(w in t_str for w in (" lyrics ", " lyric video "))
        and not any(f" {h} " in e_str for h in _OFFICIAL_HINTS)
    ):
        score -= 0.10

    if duration_sec:
        if duration_sec < 60 and not any(f" {w} " in q_str for w in _SHORT_OK_WORDS):
            score -= 0.55
        elif duration_sec > 900 and not any(f" {w} " in q_str for w in _LONG_OK_WORDS):
            score -= 0.35

    # Strong popularity & official-label priority so the REAL original singer ALWAYS beats covers!
    if popularity and popularity > 0:
        score += min(0.24, math.log10(popularity + 1) * 0.027)

    is_official_channel = any(f" {h} " in e_str for h in _OFFICIAL_HINTS)
    if is_official_channel and not has_heavy_noise:
        score += 0.16
        if " topic " in e_str or " vevo " in e_str:
            score += 0.05

    # Clean studio music signal boost
    if not has_heavy_noise:
        if any(
            f" {w} " in t_str
            for w in ("official audio", "official music video", "official video", "full audio", "full video")
        ):
            score += 0.08
        elif any(
            f" {w} " in t_str or f" {w} " in e_str
            for w in ("song", "audio", "music", "records", "films")
        ):
            score += 0.04

    return max(0.0, score)
