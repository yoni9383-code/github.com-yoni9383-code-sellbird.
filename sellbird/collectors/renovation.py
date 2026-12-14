"""Free website signals for selling high-end interior renovation.

A renovator rarely sells to the homeowner cold: the work comes through the
people homeowners already trust, so these signals describe *prescribers*:
interior designers and architects who need a contractor for their projects,
estate agents whose buyers need works costed, hotels and property managers.

Every detector reads HTML Sellbird already fetched (or one more page of the
same site), costs nothing and calls no model. Each answers from what the site
itself says, in French or English:

- ``luxury_terms``: the words that place a business at the top of its market
  ("haut de gamme", "prestige", "d'exception", "luxury", "bespoke"...).
- ``renovation_listings``: how many times the site offers a property as
  needing works ("à rénover", "travaux à prévoir", "to renovate"...). For an
  estate agent this is the strongest signal there is: every such sale has a
  buyer who needs a renovator.
- ``max_listing_price``: the highest price in euros (or pounds, dollars,
  francs) the page shows, to tell a prestige agency from a high-street one.
- ``portfolio_link``: the page where a designer or architect shows its own
  projects ("Réalisations", "Projets", "Portfolio"), so they run projects
  that need a contractor.
"""

from __future__ import annotations

import re
import unicodedata
from html import unescape
from urllib.parse import urljoin, urlparse

# The words a business uses when it sells to the top of the market. Matched
# with accents dropped and on word boundaries, so "luxe" doesn't match "luxembourg".
LUXURY_TERMS = (
    "haut de gamme", "haut-de-gamme", "luxe", "luxueux", "luxueuse", "prestige",
    "prestigieux", "prestigieuse", "d'exception", "exceptionnel", "exceptionnelle",
    "sur mesure", "sur-mesure", "raffine", "raffinee", "savoir-faire", "artisanat d'art",
    "high-end", "high end", "luxury", "luxurious", "bespoke", "prestigious",
    "upscale", "premium", "five-star", "5 etoiles", "5*",
    # Hebrew (prefixes such as ה, ו, ב, ל and endings are allowed: see _term_re)
    "יוקרה", "יוקרתי", "פרימיום", "ברמה גבוהה", "רמת גימור גבוהה", "בהתאמה אישית",
    "אקסקלוסיבי", "בוטיק",
)
_HEBREW = re.compile(r"[\u0590-\u05ff]")
# One-letter Hebrew prefixes (and, the, in, to, from, that, as) glue onto words.
_HE_PREFIX = "[ובהלמשכ]{0,2}"


def _term_re(term: str) -> str:
    """A term as a pattern on its own word: "luxe" never matches inside
    "luxembourg". A Hebrew term may carry prefixes and any ending
    ("והיוקרתיים" is "יוקרתי")."""
    body = re.escape(term).replace("'", "['’]")
    if _HEBREW.search(term):
        return r"(?<![\w-])" + _HE_PREFIX + body
    return r"(?<![\w-])" + body + r"(?![\w-])"


_LUXURY_RES = tuple((term, re.compile(_term_re(term))) for term in LUXURY_TERMS)
# "5*" ends in a non-word character, so it needs its own boundary.
_LUXURY_RES = tuple((t, re.compile(r"(?<![\w*])5\*(?!\w)") if t == "5*" else rx)
                    for t, rx in _LUXURY_RES)

# A property offered as needing works.
RENOVATION_PHRASES = (
    "a renover", "a renover entierement", "renovation a prevoir", "travaux a prevoir",
    "gros travaux", "a rafraichir", "a restaurer", "a rehabiliter", "rafraichissement a prevoir",
    "potentiel a exploiter", "a moderniser", "a remettre au gout du jour",
    "to renovate", "needs renovation", "in need of renovation", "requires renovation",
    "needs updating", "in need of modernisation", "in need of modernization",
    "renovation project", "fixer-upper", "fixer upper", "refurbishment project",
    # Hebrew: "to renovate", "needs renovation", "potential to add value"
    "לשיפוץ", "דורש שיפוץ", "דורשת שיפוץ", "טעון שיפוץ", "טעונה שיפוץ",
    "מצריך שיפוץ", "מצריכה שיפוץ", "זקוק לשיפוץ", "זקוקה לשיפוץ", "פוטנציאל להשבחה",
)
_RENOVATION_RE = re.compile("|".join(
    f"(?:{_term_re(p)})" for p in sorted(RENOVATION_PHRASES, key=len, reverse=True)))

# The link text of a page showing a designer's or architect's own work.
PORTFOLIO_ANCHORS = (
    "realisations", "nos realisations", "projets", "nos projets", "portfolio",
    "references", "nos references", "chantiers", "nos chantiers", "galerie",
    "our work", "projects", "our projects", "case studies", "gallery",
    "פרויקטים", "פרוייקטים", "הפרויקטים שלנו", "תיק עבודות", "עבודות", "העבודות שלנו", "גלריה",
)
_PORTFOLIO_SEGMENTS = {"realisations", "realisation", "projets", "projet", "portfolio",
                       "references", "chantiers", "projects", "our-work", "work",
                       "galerie", "gallery", "nos-realisations", "nos-projets"}

# Where an agency lists what it sells, when the homepage shows no prices.
LISTING_PATHS = ("/acheter", "/achat", "/vente", "/a-vendre", "/biens", "/nos-biens",
                 "/annonces", "/proprietes", "/biens-a-vendre", "/properties",
                 "/for-sale", "/listings", "/buy")

# The lowest price worth calling a listing: below it a number with a euro
# sign is a fee, a rent or a price per square metre.
MIN_LISTING_PRICE = 50_000


def _fold(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", str(text or "").lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c)).replace("’", "'")


def page_text(html: str) -> str:
    """Visible text of a page, folded: no scripts, styles or tags."""
    html = re.sub(r"(?is)<(script|style|noscript|template|svg)\b.*?</\1>", " ", html or "")
    html = re.sub(r"(?s)<!--.*?-->", " ", html)
    text = unescape(re.sub(r"(?s)<[^>]+>", " ", html))
    text = text.replace(" ", " ").replace(" ", " ")
    return re.sub(r"\s+", " ", _fold(text)).strip()


def luxury_terms(html: str) -> list[str]:
    """The top-of-market words the page uses, each once, in catalog order."""
    text = page_text(html)
    found = []
    for term, rx in _LUXURY_RES:
        key = term.replace("-", " ")
        if rx.search(text) and key not in found:
            found.append(key)
    return found


def renovation_listings(html: str) -> int:
    """How many times the page offers a property as needing works."""
    return len(_RENOVATION_RE.findall(page_text(html)))


# A price: digits grouped by spaces, dots, commas or thin spaces, or a short
# number with "M"/"million", next to a currency sign or word.
_NUM = r"\d{1,3}(?:[ .,']\d{3})+|\d+(?:[.,]\d+)?"
_CUR = r"(?:€|eur(?:os?)?\b|£|\$|chf\b|fcfa\b|₪|ש[\"״]?ח|nis\b|ils\b)"
_MULT = r"(?:\s?(?:m|mio|million|millions|mn|מיליון|מליון)(?![\w]))"
_PRICE_RES = (
    re.compile(rf"(?P<num>{_NUM})(?P<mult>{_MULT})?\s?{_CUR}"),          # 1 250 000 € / 2,5 M€
    re.compile(rf"{_CUR}\s?(?P<num>{_NUM})(?P<mult>{_MULT})?"),          # €1,250,000 / €2.5m
)


def _to_number(raw: str, mult: str) -> float | None:
    raw = raw.strip()
    if mult:
        try:
            return float(raw.replace(" ", "").replace(",", ".")) * 1_000_000
        except ValueError:
            return None
    digits = re.sub(r"[ .,']", "", raw)
    # "1,5" or "2.75" without a multiplier is not a property price.
    if re.fullmatch(r"\d+[.,]\d{1,2}", raw):
        return None
    try:
        return float(digits)
    except ValueError:
        return None


def max_listing_price(html: str) -> int | None:
    """The highest plausible property price shown on the page, or None."""
    text = page_text(html)
    best = None
    for rx in _PRICE_RES:
        for m in rx.finditer(text):
            value = _to_number(m.group("num"), (m.group("mult") or "").strip())
            if value is None or value < MIN_LISTING_PRICE or value > 500_000_000:
                continue
            # "/m2", "par mois", "/mois", "per month": not a sale price.
            tail = text[m.end():m.end() + 14]
            if re.match(r"\s?(?:/|par |per |hc\b|cc\b|charges)", tail):
                continue
            best = value if best is None else max(best, value)
    return int(best) if best is not None else None


def portfolio_link(html: str, base_url: str, domain: str) -> tuple[str, str] | None:
    """(anchor text, url) of the site's own projects page, or None."""
    for m in re.finditer(r'(?is)<a\b[^>]*href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', html or ""):
        url = urljoin(base_url.rstrip("/") + "/", m.group(1).strip())
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower().removeprefix("www.")
        if parsed.scheme not in ("http", "https") or not (host == domain or host.endswith("." + domain)):
            continue
        anchor = re.sub(r"\s+", " ", unescape(re.sub(r"(?s)<[^>]+>", " ", m.group(2)))).strip()
        folded = _fold(anchor).strip(" .:")
        segments = {_fold(s) for s in parsed.path.split("/") if s}
        if folded in PORTFOLIO_ANCHORS or (segments & _PORTFOLIO_SEGMENTS and len(folded) <= 40):
            return anchor[:60] or parsed.path, url
    return None


def format_price(value: float) -> str:
    """1250000 -> "1,25 M€"; 850000 -> "850 000 €" (French style)."""
    if value >= 1_000_000:
        return f"{value / 1_000_000:.2f}".rstrip("0").rstrip(".").replace(".", ",") + " M€"
    return f"{int(value):,}".replace(",", " ") + " €"


# ── French speakers (abroad, or anywhere) ──

FRENCH_SPOKEN = (
    "on parle francais", "nous parlons francais", "parlons francais", "parle francais",
    "francophone", "francophones", "french speaking", "french-speaking",
    "we speak french", "service en francais", "accompagnement en francais",
    "דובר צרפתית", "דוברת צרפתית", "דוברי צרפתית", "בצרפתית",
)
_SPOKEN_RE = re.compile("|".join(f"(?:{_term_re(p)})" for p in FRENCH_SPOKEN))
_FR_WORDS = re.compile(r"(?<![\w'])(?:le|la|les|des|du|et|vous|nous|pour|avec|est|une|sur|dans|votre|nos)(?![\w'])")
_EN_WORDS = re.compile(r"(?<![\w'])(?:the|and|you|we|for|with|is|our|your|in|of|to)(?![\w'])")


def site_language(html: str) -> str:
    """"fr", "he", "en" or "" for the page's main language: its own
    <html lang>, else what the visible text is mostly written in."""
    m = re.search(r"(?is)<html\b[^>]*\blang\s*=\s*[\"']?([a-z]{2})", html or "")
    if m:
        return m.group(1).lower()
    text = page_text(html)
    if not text:
        return ""
    hebrew = len(_HEBREW.findall(text))
    latin = len(re.findall(r"[a-z]", text))
    if hebrew > latin:
        return "he"
    fr, en = len(_FR_WORDS.findall(text)), len(_EN_WORDS.findall(text))
    if fr == en == 0:
        return ""
    return "fr" if fr > en else "en"


def french_speaking(html: str, base_url: str = "") -> tuple[int, str]:
    """How French-speaking a business is, from its homepage: 2 when the site
    itself is in French, 1 when it has a French version or says it speaks
    French, else 0; with how it was seen."""
    lang = site_language(html)
    if lang == "fr":
        return 2, "site en français"
    raw = html or ""
    if re.search(r'(?is)hreflang\s*=\s*["\']?fr', raw) or re.search(
            r'(?is)<a\b[^>]*href=["\'][^"\']*/fr(?:[/-]|["\'])', raw) or re.search(
            r"(?is)<a\b[^>]*>\s*(?:fran[cç]ais|fr)\s*</a>", raw):
        return 1, "version française du site"
    if _SPOKEN_RE.search(page_text(raw)):
        return 1, "dit parler français"
    return 0, ""
