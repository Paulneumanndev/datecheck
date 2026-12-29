"""Check the dates in a text: against the calendar, against each other and against sources.

Every finding is arithmetic or matching, never a guess. Dates that cannot be read
unambiguously (such as 3/4/2026) are left alone.
"""
from __future__ import annotations

import datetime as dt
import re
from dataclasses import asdict, dataclass, field

MONTHS = {m: i for i, names in enumerate([
    "january jan januar jän jänner", "february feb februar", "march mar märz mär maerz", "april apr",
    "may mai", "june jun juni", "july jul juli", "august aug", "september sept sep", "october oct oktober okt",
    "november nov", "december dec dezember dez"], 1) for m in names.split()}
DAYS = {d: i for i, names in enumerate([
    "monday montag", "tuesday dienstag", "wednesday mittwoch", "thursday donnerstag", "friday freitag",
    "saturday samstag sonnabend", "sunday sonntag"]) for d in names.split()}
EN_DAYS = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()
DE_DAYS = "Montag Dienstag Mittwoch Donnerstag Freitag Samstag Sonntag".split()

_M = "(?:" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")\b\.?"
_W = "(?:" + "|".join(sorted(DAYS, key=len, reverse=True)) + ")"
_LEAD = rf"(?:\b(?P<wd>{_W})(?:\s*,\s*|\s+)(?:(?:the|dem|den|der)\s+)?)?"
_Y = r"(?P<y>(?:1[5-9]|20)\d\d)(?!\d)"
_PATTERNS = [re.compile(p, re.I) for p in (
    rf"{_LEAD}(?<![\d./-])(?P<d>\d{{1,2}})(?:\.|st|nd|rd|th)?\s+(?:of\s+)?(?P<m>{_M})(?:,?\s+{_Y})?",   # 3 March 2026, 3. März 2026
    rf"{_LEAD}\b(?P<m>{_M})\s+(?P<d>\d{{1,2}})(?:st|nd|rd|th)?(?![\d.:]\d|\d|\s*(?:%|percent|million|billion))(?:,?\s+{_Y})?",  # March 3, 2026
    rf"{_LEAD}(?<![\d./-])(?P<d>\d{{1,2}})\.\s?(?P<m>\d{{1,2}})\.\s?{_Y}",                                # 3.3.2026
    rf"{_LEAD}(?<![\d./-])(?P<y>(?:1[5-9]|20)\d\d)-(?P<m>\d\d)-(?P<d>\d\d)(?![\d-])",                      # 2026-03-03
)]
_CODE = re.compile(r"```.*?```|`[^`\n]*`|https?://\S+|\]\([^)\s]*\)", re.S)
_GERMAN = re.compile(r"\b(?:der|die|das|und|nicht|ist|mit|für|auf|dem|den|von|am|im|wurde)\b", re.I)
_ENGLISH = re.compile(r"\b(?:the|and|not|is|with|for|on|of|to|that|was)\b", re.I)
_SENTENCE = re.compile(r"(?<=[a-zäöüß\d)\"”“][.!?])\s+(?=[A-ZÄÖÜ\"“„])|\n\s*\n")

_AGE = re.compile(r"\b(?P<a>\d{1,3})[- ]years?[- ]old\b|\bage[d]?\s+(?:of\s+)?(?P<b>\d{1,3})\b(?!\s*(?:to|-|–))"
                  r"|\b(?P<c>\d{1,3})\s+Jahre\s+alt\b|\b(?P<d>\d{1,3})-jährige[rnms]?\b|\bim Alter von (?P<e>\d{1,3})\b", re.I)
_BORN = re.compile(r"\b(?:born|geboren|geb\.)\s*(?:on|in|am|im Jahr)?\s*$|\*\s*$", re.I)
_BORN_AFTER = re.compile(r"^\s*(?:in\s+[\w .-]{2,40}?\s+)?geboren\b", re.I)
_DIED = re.compile(r"\b(?:died|dies|death|starb|gestorben|verstorben|verstarb|stirbt)\b", re.I)
_YEAR = re.compile(r"(?<![\d.,/-])((?:1[5-9]|20)\d\d)(?![\d%]|[.,]\d|-\d)")
_LIFE = re.compile(r"\((?:born\s+)?(?P<b>(?:1[5-9]|20)\d\d)\s?[–-]\s?(?P<d>(?:1[5-9]|20)\d\d)\)")
_RANGE = re.compile(r"(?<![\d.,/–-])((?:1[5-9]|20)\d\d)\s?(?:–|-|\bto\b|\bbis\b)\s?((?:1[5-9]|20)\d\d)(?![\d–-])")
_WORDNUM = {w: i for i, ws in enumerate([
    "one a ein einem einen", "two zwei", "three drei", "four vier", "five fünf", "six sechs", "seven sieben",
    "eight acht", "nine neun", "ten zehn"], 1) for w in ws.split()}
_NUM = r"(?P<n>\d{1,3}|" + "|".join(_WORDNUM) + ")"
_AGO = re.compile(rf"\b{_NUM}\s+years?\s+ago\b|\bvor\s+{_NUM.replace('<n>', '<n2>')}\s+Jahr(?:en)?\b", re.I)
_HEDGE = re.compile(r"\b(?:about|around|roughly|some|nearly|almost|more than|over|less than|at least|rund|etwa|fast|"
                    r"knapp|mehr als|über|gut|weniger als)\s*(?:vor\s*)?$", re.I)


@dataclass
class Date:
    text: str
    start: int
    end: int
    line: int
    day: int
    month: int
    year: int | None
    weekday: int | None = None

    @property
    def value(self) -> dt.date | None:
        try:
            return dt.date(self.year or 2000, self.month, self.day)  # 2000 is a leap year
        except ValueError:
            return None


@dataclass
class Finding:
    kind: str       # weekday, impossible, age, elapsed, order, source
    text: str
    line: int
    message: str
    suggestion: str = ""


@dataclass
class Report:
    dates: int
    findings: list[Finding]
    sourced: dict[str, int] = field(default_factory=dict)  # exact, partial, missing

    def failed(self, fail_on: str = "any") -> bool:
        """'any' fails on every finding, 'calendar' ignores dates that are only missing from the sources."""
        if fail_on == "none":
            return False
        return any(fail_on == "any" or f.kind != "source" for f in self.findings)

    def to_dict(self) -> dict:
        return {"dates": self.dates, "sourced": self.sourced, "findings": [asdict(f) for f in self.findings]}


def language(text: str) -> str:
    return "de" if len(_GERMAN.findall(text)) > len(_ENGLISH.findall(text)) else "en"


def _clean(text: str) -> str:
    """Blank out code and links without moving anything."""
    return _CODE.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)


def extract(text: str) -> list[Date]:
    clean, out = _clean(text), []
    for pattern in _PATTERNS:
        for m in pattern.finditer(clean):
            if any(m.start() < d.end and d.start < m.end() for d in out):
                continue
            raw = m["m"].lower().rstrip(".")
            month = MONTHS.get(raw) or (int(raw) if raw.isdigit() else 0)
            # "may 5" and "march 12" in lower case are more likely verbs than months
            if m["m"][0].islower() and raw in ("may", "march", "mar"):
                continue
            day = int(m["d"])
            if not 1 <= month <= 12 or not 1 <= day <= 31:
                if raw.isdigit() or day > 31 and not m["y"]:
                    continue  # version numbers and the like
            wd = m["wd"]
            out.append(Date(m.group(0).strip(), m.start(), m.end(), text.count("\n", 0, m.start()) + 1, day, month,
                            int(m["y"]) if m["y"] else None, DAYS[wd.lower()] if wd else None))
    return sorted(out, key=lambda d: d.start)


def _show(d: dt.date, lang: str) -> str:
    if lang == "de":
        names = "Januar Februar März April Mai Juni Juli August September Oktober November Dezember".split()
        return f"{d.day}. {names[d.month - 1]} {d.year}"
    names = "January February March April May June July August September October November December".split()
    return f"{names[d.month - 1]} {d.day}, {d.year}"


def _age(born: dt.date, on: dt.date) -> int:
    return on.year - born.year - ((on.month, on.day) < (born.month, born.day))


def _calendar(d: Date, published: dt.date | None, lang: str, years: set[int]) -> Finding | None:
    if d.value is None:
        return Finding("impossible", d.text, d.line, "this day does not exist")
    if d.weekday is None or d.year and d.year < 1583:  # before the Gregorian calendar
        return None
    names = DE_DAYS if lang == "de" else EN_DAYS
    if d.year:
        if d.value.weekday() == d.weekday:
            return None
        near = [d.value + dt.timedelta(days=n) for n in range(-3, 4)]
        fit = next(x for x in near if x.weekday() == d.weekday)
        return Finding("weekday", d.text, d.line, f"{_show(d.value, lang)} is a {names[d.value.weekday()]}",
                       f"{names[d.value.weekday()]}, or {_show(fit, lang)}")
    if published is None:
        return None
    # No year given: usually the closest occurrence to the publication date is meant. If the
    # text names a year in which the weekday fits, it may be about that year instead.
    for y in years:
        if y > 1582 and not (d.month == 2 and d.day == 29) and dt.date(y, d.month, d.day).weekday() == d.weekday:
            return None
    options = []
    for y in (published.year - 1, published.year, published.year + 1):
        try:
            options.append(dt.date(y, d.month, d.day))
        except ValueError:
            pass
    if not options:
        return None
    meant = min(options, key=lambda x: abs((x - published).days))
    if meant.weekday() == d.weekday or abs((meant - published).days) > 120:
        return None
    return Finding("weekday", d.text, d.line, f"{_show(meant, lang)} is a {names[meant.weekday()]}",
                   names[meant.weekday()])


def _spans(text: str, dates: list[Date]):
    pos = 0
    for m in _SENTENCE.finditer(text):
        if any(d.start < m.start() < d.end for d in dates):
            continue  # the full stop in "3. März"
        yield pos, m.start()
        pos = m.end()
    yield pos, len(text)


def _ages(s: str, base: int, dates: list[Date], published: dt.date | None, line) -> list[Finding]:
    ages = [(m, int(next(g for g in m.groups() if g))) for m in _AGE.finditer(s)]
    if len(ages) != 1:
        return []  # with several ages in a sentence it is unclear whose is whose
    m, age = ages[0]
    life = list(_LIFE.finditer(s))
    if len(life) == 1 and _DIED.search(s):
        b, d = int(life[0]["b"]), int(life[0]["d"])
        if age not in (d - b, d - b - 1):
            return [Finding("age", m.group(0), line(base + m.start()), f"{b} to {d} makes {d - b - 1} or {d - b}",
                            f"{d - b - 1} or {d - b}")]
        return []
    full = [d for d in dates if base <= d.start < base + len(s) and d.year and d.value]
    born = [d for d in full if _BORN.search(s[:d.start - base]) or _BORN_AFTER.search(s[d.end - base:])]
    years = [y for y in _YEAR.finditer(s) if not any(d.start - base <= y.start() < d.end - base for d in full)]
    born_years = [y for y in years if _BORN.search(s[:y.start()]) or _BORN_AFTER.search(s[y.end():])]
    if len(born) + len(born_years) != 1:
        return []
    death = [d for d in full if d not in born]
    if _DIED.search(s):
        if len(death) != 1:
            return []
        on = death[0].value
    elif death or len(years) > len(born_years):
        return []  # the age may belong to another moment ("aged 20 in 1990")
    else:
        on = published
    if on is None:
        return []
    if born:
        want = [_age(born[0].value, on)]
    else:
        diff = on.year - int(born_years[0].group(1))
        want = [diff - 1, diff]
    if age in want:
        return []
    text = " or ".join(map(str, want))
    return [Finding("age", m.group(0), line(base + m.start()), f"the dates given make {text} on {on.isoformat()}", text)]


def _elapsed(s: str, base: int, published: dt.date | None, line) -> list[Finding]:
    if published is None:
        return []
    agos = list(_AGO.finditer(s))
    years = list(_YEAR.finditer(s))
    if len(agos) != 1 or len(years) != 1:
        return []
    m, y = agos[0], years[0]
    between = s[min(m.end(), y.end()):max(m.start(), y.start())]
    if not re.fullmatch(r"[\s,(–-]*(?:back\s+)?(?:in|im Jahr|im Jahre|also|genau)?[\s,)–-]*", between, re.I):
        return []  # only "ten years ago, in 2016" and "2016, ten years ago"
    if _HEDGE.search(s[:m.start()]) or re.search(r"\bvor\s+(?:rund|etwa|fast|knapp|mehr als|über|gut)", m.group(0), re.I):
        return []
    raw = (m["n"] or m["n2"]).lower()
    n = int(raw) if raw.isdigit() else _WORDNUM[raw]
    real = published.year - int(y.group(1))
    if abs(real - n) <= 1:
        return []
    return [Finding("elapsed", s[min(m.start(), y.start()):max(m.end(), y.end())], line(base + m.start()),
                    f"{y.group(1)} is {real} years before {published.year}", str(real))]


def _order(s: str, base: int, dates: list[Date], line) -> list[Finding]:
    out = []
    for m in _RANGE.finditer(s):
        a, b = int(m.group(1)), int(m.group(2))
        if a > b:
            out.append(Finding("order", m.group(0), line(base + m.start()), "the range ends before it starts"))
    here = [d for d in dates if base <= d.start < base + len(s)]
    for a, b in zip(here, here[1:]):
        gap = s[a.end - base:b.start - base]
        lead = s[:a.start - base]
        if not (re.fullmatch(r"\s*(?:–|-|to|until|through|bis(?:\s+zum)?)\s*", gap, re.I)
                or re.search(r"\b(?:between|zwischen(?:\s+dem)?)\s*$", lead, re.I)
                and re.fullmatch(r"\s*(?:and|und)(?:\s+dem)?\s*", gap, re.I)):
            continue
        year_a = a.year or b.year
        if not year_a or not b.year or not a.value or not b.value:
            continue
        # "December 28 to January 3, 2027" runs over New Year and is fine
        if a.year is None and a.month > b.month and a.month - b.month > 6:
            continue
        if (year_a, a.month, a.day) > (b.year, b.month, b.day):
            out.append(Finding("order", s[a.start - base:b.end - base], line(base + a.start),
                               "the range ends before it starts"))
    return out


def _sourced(dates: list[Date], sources: dict[str, str], lang: str) -> tuple[list[Finding], dict[str, int]]:
    pool = [(name, d) for name, doc in sources.items() for d in extract(doc)]
    count, out = {"exact": 0, "partial": 0, "missing": 0}, []
    for d in dates:
        if d.value is None:
            continue  # already reported as a day that does not exist
        same = [s for _, s in pool if (s.month, s.day) == (d.month, d.day)]
        if any(s.year == d.year for s in same):
            count["exact"] += 1
        elif any(s.year is None or d.year is None for s in same):
            count["partial"] += 1  # one side leaves out the year
        else:
            count["missing"] += 1
            near = [(n, s) for n, s in pool
                    if (s.month, s.day) == (d.month, d.day)
                    or s.year == d.year and (s.month == d.month or s.day == d.day)]
            tip = "; ".join(dict.fromkeys(f"{s.text} ({n}, line {s.line})" for n, s in near[:3]))
            out.append(Finding("source", d.text, d.line, "not in the sources", tip))
    return out, count


def check(text: str, sources: dict[str, str] | None = None, published: dt.date | str | None = None,
          lang: str = "auto") -> Report:
    """Check every date in text. published (a date or "YYYY-MM-DD") enables ages and "years ago"."""
    if isinstance(published, str):
        published = dt.date.fromisoformat(published)
    lang = language(text) if lang == "auto" else lang
    dates, clean = extract(text), _clean(text)

    def line(pos: int) -> int:
        return text.count("\n", 0, pos) + 1

    years = {int(y) for y in _YEAR.findall(clean)} | {d.year for d in dates if d.year}
    findings = [f for d in dates if (f := _calendar(d, published, lang, years))]
    for a, b in _spans(clean, dates):
        s = clean[a:b]
        findings += _ages(s, a, dates, published, line) + _elapsed(s, a, published, line) + _order(s, a, dates, line)
    count: dict[str, int] = {}
    if sources:
        missing, count = _sourced(dates, sources, lang)
        findings += missing
    return Report(len(dates), sorted(findings, key=lambda f: f.line), count)
