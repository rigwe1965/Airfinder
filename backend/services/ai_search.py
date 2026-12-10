"""Natural-language flight search: turns "3 business class seats New York to London
next Tuesday" into origin, destination, date, passengers, cabin and budget.

Rule-based (no model call): every city and airport in the airport database is
understood, in any order ("from X to Y", "X to Y", "to Y from X", "X - Y").
An airport code counts only when written in capitals and known (so the word
"new" is never read as an airport).
"""
import re
import unicodedata
from datetime import datetime, timedelta

from backend.services.mock_flights import AIRPORTS

# A city with several airports maps to its main international one.
_PREFERRED = {
    'london': 'LHR', 'paris': 'CDG', 'new york': 'JFK', 'istanbul': 'IST',
    'milan': 'MXP', 'washington dc': 'IAD', 'chicago': 'ORD', 'bangkok': 'BKK',
    'shanghai': 'PVG', 'beijing': 'PEK', 'seoul': 'ICN', 'tokyo': 'HND',
}

# Other names people type: local spellings, short forms, airport names.
_ALIASES = {
    'nyc': 'JFK', 'new york city': 'JFK', 'washington': 'IAD', 'dc': 'IAD',
    'muenchen': 'MUC', 'munchen': 'MUC', 'koln': 'CGN', 'koeln': 'CGN',
    'nurnberg': 'NUE', 'nuernberg': 'NUE', 'duesseldorf': 'DUS',
    'frankfurt am main': 'FRA', 'hanover': 'HAJ', 'wien': 'VIE', 'zurich': 'ZRH',
    'roma': 'FCO', 'milano': 'MXP', 'lisboa': 'LIS', 'praha': 'PRG',
    'warszawa': 'WAW', 'kobenhavn': 'CPH', 'bruxelles': 'BRU', 'brussel': 'BRU',
    'joburg': 'JNB', 'heathrow': 'LHR', 'gatwick': 'LGW', 'stansted': 'STN',
    'orly': 'ORY', 'charles de gaulle': 'CDG', 'narita': 'NRT', 'haneda': 'HND',
    'jfk': 'JFK', 'la guardia': 'LGA', 'laguardia': 'LGA', 'bombay': 'BOM',
    'saigon': 'SGN', 'peking': 'PEK', 'mallorca': 'PMI', 'majorca': 'PMI',
}

_NUMBER_WORDS = {
    'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5,
    'six': 6, 'seven': 7, 'eight': 8, 'nine': 9, 'a couple of': 2,
}

MONTH_MAP = {
    'january': 1, 'february': 2, 'march': 3, 'april': 4, 'may': 5, 'june': 6,
    'july': 7, 'august': 8, 'september': 9, 'october': 10, 'november': 11, 'december': 12,
    'jan': 1, 'feb': 2, 'mar': 3, 'apr': 4, 'jun': 6, 'jul': 7, 'aug': 8,
    'sep': 9, 'sept': 9, 'oct': 10, 'nov': 11, 'dec': 12,
}
_WEEKDAYS = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday']

CABIN_KEYWORDS = [  # checked in this order: the longer phrase first
    ('premium economy', 'premium_economy'), ('business', 'business'),
    ('first class', 'first'), ('premium', 'premium_economy'),
    ('economy', 'economy'), ('cheap', 'economy'), ('budget', 'economy'),
]

# Prices are shown on the site with a euro sign and the stored fare number as it is
# (frontend/js/locale.js formats, it does not convert), so a budget is compared as typed.


def _fold(text: str) -> str:
    """Lower case, accents removed (Düsseldorf -> dusseldorf, São Paulo -> sao paulo).
    Keeps one character per character, so positions match the original text."""
    out = []
    for ch in text:
        base = ''.join(c for c in unicodedata.normalize('NFKD', ch) if not unicodedata.combining(c))
        out.append(base.lower() if len(base) == 1 else ch.lower()[:1] or ch)
    return ''.join(out)


def _build_place_index():
    index = {}
    for code, info in AIRPORTS.items():
        city = _fold(info['city'])
        index.setdefault(city, _PREFERRED.get(city, code))
        if city.endswith(' dc'):
            index.setdefault(city[:-3], _PREFERRED.get(city, code))
    for code in _PREFERRED.values():
        assert code in AIRPORTS, code
    for name, code in _ALIASES.items():
        if code in AIRPORTS:
            index.setdefault(name, code)
    # longest names first, so "new york city" wins over "new york"
    return sorted(index.items(), key=lambda kv: -len(kv[0]))


_PLACES = _build_place_index()


def _find_places(query: str):
    """Every city, alias or capital-letter airport code in the query, in order of appearance:
    [(start, end, code)]. Spans never overlap."""
    folded = _fold(query)
    taken = [False] * len(folded)
    found = []
    for name, code in _PLACES:
        for m in re.finditer(r'(?<![a-z0-9])' + re.escape(name) + r'(?![a-z0-9])', folded):
            if not any(taken[m.start():m.end()]):
                found.append((m.start(), m.end(), code))
                for i in range(m.start(), m.end()):
                    taken[i] = True
    # Airport codes only as typed in capitals, and only real ones ("NEW" is not an airport).
    for m in re.finditer(r'(?<![A-Za-z])([A-Z]{3})(?![A-Za-z])', query):
        if m.group(1) in AIRPORTS and not any(taken[m.start():m.end()]):
            found.append((m.start(), m.end(), m.group(1)))
    found.sort()
    return found


def _route(query: str, places):
    """(origin, destination, known) from the places found and the words around them."""
    folded = _fold(query)
    origin = destination = None
    for start, end, code in places:
        before = folded[max(0, start - 8):start]
        if re.search(r'\bfrom\s+$', before) and origin is None:
            origin = code
        elif re.search(r'(\bto|\binto|->|→|-|–)\s*$', before) and destination is None:
            destination = code
    rest = [c for _, _, c in places if c not in (origin, destination)]
    if origin is None and rest:
        origin = rest.pop(0)
    if destination is None and rest:
        destination = rest.pop(0)
    if origin and origin == destination:
        destination = None
    return origin, destination


def _next_weekday(today, weekday):
    """The coming day of that name, never today ("next Tuesday" said on a Thursday = in 5 days)."""
    return today + timedelta(days=((weekday - today.weekday()) % 7) or 7)


def _month_day(year_hint, month, day, today):
    try:
        d = datetime(year_hint or today.year, month, day)
    except ValueError:
        return None
    if year_hint is None and d.date() < today.date():
        d = d.replace(year=d.year + 1)
    return d


def _dates(q: str, today):
    """Departure date (and a return date when "for N days/weeks" or "returning ..." is said)."""
    dep = None
    m = re.search(r'\b(\d{4})-(\d{2})-(\d{2})\b', q)
    if m:
        dep = _month_day(int(m.group(1)), int(m.group(2)), int(m.group(3)), today)
    month_names = '|'.join(sorted(MONTH_MAP, key=len, reverse=True))
    if dep is None:
        m = re.search(r'\b(\d{1,2})(?:st|nd|rd|th)?(?:\s+of)?\s+(' + month_names + r')\b', q) \
            or re.search(r'\b(' + month_names + r')\s+(\d{1,2})(?:st|nd|rd|th)?\b', q)
        if m:
            a, b = m.group(1), m.group(2)
            day, month = (int(a), MONTH_MAP[b]) if a.isdigit() else (int(b), MONTH_MAP[a])
            dep = _month_day(None, month, day, today)
    if dep is None:
        m = re.search(r'\b(\d{1,2})[./](\d{1,2})(?:[./](\d{4}))?\b', q)  # 24.12 or 24/12 (day first, as in Europe)
        if m:
            dep = _month_day(int(m.group(3)) if m.group(3) else None, int(m.group(2)), int(m.group(1)), today)
    if dep is None:
        if 'day after tomorrow' in q:
            dep = today + timedelta(days=2)
        elif 'tomorrow' in q:
            dep = today + timedelta(days=1)
        elif 'today' in q or 'tonight' in q:
            dep = today
        elif 'this weekend' in q or 'next weekend' in q:
            dep = _next_weekday(today, 5)
        elif re.search(r'\bnext week\b', q):
            dep = today + timedelta(days=7 - today.weekday())  # next Monday
        elif re.search(r'\bnext month\b', q):
            first = (today.replace(day=1) + timedelta(days=32)).replace(day=1)
            dep = first.replace(day=15)
        elif re.search(r'\bthis month\b', q):
            dep = today + timedelta(days=7)
        else:
            m = re.search(r'\bin\s+(\d+|' + '|'.join(_NUMBER_WORDS) + r')\s+(day|week)s?\b', q)
            if m:
                n = int(m.group(1)) if m.group(1).isdigit() else _NUMBER_WORDS[m.group(1)]
                dep = today + timedelta(days=n * (7 if m.group(2) == 'week' else 1))
    if dep is None:
        for i, name in enumerate(_WEEKDAYS):
            m = re.search(r'\b(next\s+|this\s+|on\s+)?' + name + r'\b', q)
            if m:
                dep = _next_weekday(today, i)
                break
    if dep is None:
        for name, month in sorted(MONTH_MAP.items(), key=lambda kv: -len(kv[0])):
            if name == 'may' and not re.search(r'\b(in|of|during|early|late|mid)\s+may\b', q):
                continue  # "may" is usually the verb
            if re.search(r'\b' + name + r'\b', q):
                dep = _month_day(None, month, 15, today)
                break

    ret = None
    if dep is not None:
        m = re.search(r'\bfor\s+(\d+|a|one|' + '|'.join(_NUMBER_WORDS) + r')\s+(night|day|week)s?\b', q)
        if m:
            n = 1 if m.group(1) in ('a', 'one') else int(m.group(1)) if m.group(1).isdigit() else _NUMBER_WORDS[m.group(1)]
            ret = dep + timedelta(days=n * (7 if m.group(2) == 'week' else 1))
    return dep, ret


def _passengers(q: str):
    nums = r'(\d+|' + '|'.join(sorted(_NUMBER_WORDS, key=len, reverse=True)) + r')'
    people = r'(?:passengers?|people|persons?|adults?|pax|travell?ers?|seats?|tickets?|of us|colleagues|employees|staff)'
    m = re.search(r'\b' + nums + r'\s+(?:\w+\s+){0,2}?' + people + r'\b', q) \
        or re.search(r'\b(?:family|group|team) of\s+' + nums + r'\b', q) \
        or re.search(r'\bfor\s+' + nums + r'\b(?!\s*(?:night|day|week|month|hour|[$€£]|eur|usd))', q)
    if not m:
        return 1
    n = m.group(1)
    n = int(n) if n.isdigit() else _NUMBER_WORDS[n]
    return max(1, min(n, 9))


def _budget_usd(q: str):
    m = re.search(r'(?:under|below|less than|max(?:imum)?|budget(?: of)?|up to|no more than)\s*'
                  r'([$€£])?\s*([\d][\d.,]*)\s*(k\b)?\s*(eur(?:os?)?|usd|dollars?|gbp|pounds?|€|\$|£)?', q)
    if not m:
        return None
    digits = re.sub(r'[.,](?=\d{3}\b)', '', m.group(2)).replace(',', '.')
    try:
        amount = float(digits)
    except ValueError:
        return None
    if m.group(3):
        amount *= 1000
    return round(amount, 2)


def parse_natural_language(query: str, _today=None) -> dict:
    today = _today or datetime.utcnow()
    q = _fold(query).strip()
    places = _find_places(query)
    origin, destination = _route(query, places)

    dep, ret = _dates(q, today)
    if dep is None:
        dep = today + timedelta(days=14)

    cabin = 'economy'
    for keyword, value in CABIN_KEYWORDS:
        if re.search(r'\b' + keyword + r'\b', q):
            cabin = value
            break

    return {
        'origin': origin,
        'destination': destination,
        'departure_date': dep.strftime('%Y-%m-%d'),
        'return_date': ret.strftime('%Y-%m-%d') if ret else None,
        'passengers': _passengers(q),
        'cabin': cabin,
        'budget_max_usd': _budget_usd(q),
        'raw_query': query,
    }


def understood_places(query: str):
    """Names of the places recognised, for telling the visitor what was missing."""
    return [AIRPORTS[c]['city'] for _, _, c in _find_places(query)]
