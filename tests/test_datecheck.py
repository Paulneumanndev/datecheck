import json

import pytest

from datecheck import check, cli, extract


def kinds(text, **kw):
    return [f.kind for f in check(text, **kw).findings]


@pytest.mark.parametrize("text, want", [
    ("on March 3, 2026", (3, 3, 2026)), ("on 3 March 2026", (3, 3, 2026)), ("on the 3rd of March 2026", (3, 3, 2026)),
    ("Sept. 5, 2025", (5, 9, 2025)), ("am 3. März 2026", (3, 3, 2026)), ("am 3.3.2026", (3, 3, 2026)),
    ("2026-03-03", (3, 3, 2026)), ("on March 3", (3, 3, None)), ("am 24. Dezember", (24, 12, None)),
])
def test_formats(text, want):
    d, = extract(text)
    assert (d.day, d.month, d.year) == want


@pytest.mark.parametrize("text", ["version 1.2.2026", "on 3/4/2026", "it may 5 times", "March 40 percent", "in 2026",
                                  "see `2026-02-30`", "https://x.org/2026-02-30/a", "May 5% of users"])
def test_left_alone(text):
    assert not check(text).findings


def test_weekday():
    f, = check("The vote is on Wednesday, March 3, 2026.").findings
    assert f.kind == "weekday" and "Tuesday" in f.message and "March 4, 2026" in f.suggestion
    assert not check("The vote is on Tuesday, March 3, 2026.").findings
    f, = check("Die Sitzung ist am Mittwoch, dem 3. März 2026, und das im Rathaus.").findings
    assert "Dienstag" in f.message and "4. März 2026" in f.suggestion
    assert not check("Sitzung am Dienstag, 3.3.2026").findings


def test_weekday_without_year_needs_publication_date():
    text = "The vote is on Wednesday, March 3."
    assert kinds(text) == [] and kinds(text, published="2026-02-20") == ["weekday"]
    assert kinds("The office reopens on Saturday, January 2.", published="2026-12-29") == []  # next year
    # a text about 1989 means the ninth of November of that year
    assert kinds("The Wall fell in 1989. On Thursday, November 9, crowds gathered.", published="2026-11-20") == []


def test_impossible():
    assert kinds("Due on February 29, 2026.") == ["impossible"]
    assert kinds("Due on February 29, 2028. Fällig am 31. April.") == ["impossible"]


def test_ages():
    p = "2026-12-29"
    assert kinds("Jane Doe, born May 12, 1970, is a 55-year-old engineer.", published=p) == ["age"]
    assert kinds("Jane Doe, born May 12, 1970, is a 56-year-old engineer.", published=p) == []
    assert kinds("Jane Doe, born in 1970, is a 55-year-old engineer.", published=p) == []
    assert kinds("Der 50-jährige Autor wurde am 1. Januar 1970 geboren.", published=p) == ["age"]
    assert kinds("The painter (1912–1990) died aged 80.") == ["age"]
    assert kinds("The painter (1912–1990) died aged 77.") == []
    assert kinds("She was born on May 1, 1920 and died on April 1, 2000 at age 80.") == ["age"]
    # someone else's age or another moment is not judged
    assert kinds("Born in 1970, she was aged 20 when she left in 1990.", published=p) == []
    assert kinds("Born in 1970, she has a 12-year-old son and a 9-year-old daughter.", published=p) == []


def test_elapsed():
    p = "2026-12-29"
    assert kinds("The law passed 15 years ago, in 2016.", published=p) == ["elapsed"]
    assert kinds("The law passed ten years ago, in 2016.", published=p) == []
    assert kinds("Das Gesetz kam vor zwanzig Jahren. Das andere vor 20 Jahren, im Jahr 2016.", published=p) == ["elapsed"]
    assert kinds("The law passed about 15 years ago, in 2016.", published=p) == []


def test_order():
    assert kinds("The fair runs from March 8 to March 3, 2026.") == ["order"]
    assert kinds("The fair runs from March 3 to March 8, 2026.") == []
    assert kinds("Closed from December 28 to January 3, 2027.") == []
    assert kinds("In office 2019–2015.") == ["order"]
    assert kinds("Zwischen dem 8. März 2026 und dem 3. März 2026 war das Amt zu.") == ["order"]


def test_sources():
    src = {"release": "The mine closed on 4 June 2019. Talks resume on July 1."}
    r = check("The mine closed on June 4, 2019. Talks resume on July 1, 2026. The strike began June 5, 2019.", src)
    assert r.sourced == {"exact": 1, "partial": 1, "missing": 1}
    assert "4 June 2019 (release, line 1)" in r.findings[0].suggestion
    assert r.failed() and not r.failed("calendar") and not r.failed("none")


def test_cli(tmp_path, capsys):
    f = tmp_path / "d.md"
    f.write_text("On Wednesday, March 3, 2026.", encoding="utf-8")
    assert cli.main([str(f)]) == 1 and "WRONG WEEKDAY" in capsys.readouterr().out
    assert cli.main([str(f), "-f", "json", "--fail-on", "none"]) == 0
    assert json.loads(capsys.readouterr().out)["findings"][0]["kind"] == "weekday"
    f.write_text("On Tuesday, March 3, 2026.", encoding="utf-8")
    assert cli.main([str(f), "-f", "markdown"]) == 0 and "1 date, 0 findings" in capsys.readouterr().out
