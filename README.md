# datecheck

Finds the dates in a text that cannot be right: a Wednesday that was a Tuesday, a February 29 in 2026, a 57-year-old born in 1970, "five years ago, in 2018". With sources, it also lists every date the sources do not contain.

Language models write dates fluently and get them wrong quietly. So do people. The check is calendar arithmetic and matching, so there is no model, no API key and no guessing. English and German, no dependencies.

```bash
pip install datecheck
datecheck draft.md --published 2026-02-20 -s release.txt
```

```
draft.md:3  WRONG WEEKDAY   Wednesday, March 3, 2026
    March 3, 2026 is a Tuesday
    fits: Tuesday, or March 4, 2026
draft.md:5  WRONG INTERVAL  5 years ago, in 2018
    2018 is 8 years before 2026
    fits: 8
draft.md:5  NO SOURCE       June 14, 2019
    not in the sources
    nearest: 4 June 2019 (release.txt, line 1)
draft.md:7  NO SUCH DAY     February 29, 2026
    this day does not exist
draft.md:7  WRONG AGE       57-year-old
    the dates given make 55 on 2026-02-20
    fits: 55

4 dates, 5 findings; in the sources: 2 exact, 0 without a year, 1 missing
```

That is the real output for [`examples/draft.md`](examples/draft.md).

## What it checks

| Finding | Example |
|---|---|
| WRONG WEEKDAY | "Wednesday, March 3, 2026" was a Tuesday |
| NO SUCH DAY | "February 29, 2026", "31. April" |
| WRONG AGE | "born May 12, 1970, is a 57-year-old lawyer"; "(1912–1990) died aged 80" |
| WRONG INTERVAL | "5 years ago, in 2018" in a text from 2026 |
| REVERSED RANGE | "from March 8 to March 3, 2026", "2019–2015" |
| NO SOURCE | the date is not in any source; the nearest ones are shown |

Ages and intervals need to know when the text appeared: pass `--published YYYY-MM-DD` or `--published today`. It also lets datecheck judge weekdays on dates without a year ("Wednesday, March 3").

It reads `March 3, 2026`, `3 March 2026`, `the 3rd of March`, `Sept. 5`, `3. März 2026`, `3.3.2026` and `2026-03-03`.

## False alarms

A checker that cries wolf gets switched off, so datecheck stays silent when a case is unclear: several ages in one sentence, hedges such as "about ten years ago", or `3/4/2026`, which means different days in different countries.

Run on eight long pages (Wikipedia in English and German, one NASA release) with 3,579 dates, version 0.1.0 reports nothing. An earlier build raised one false alarm there, on a weekday belonging to a year named elsewhere in the article, and that case is now a test.

## Use

```bash
datecheck draft.md                          # calendar checks only
datecheck draft.md -s source.txt -s https://example.org/release
cat draft.md | datecheck - -f json
datecheck draft.md --fail-on calendar       # do not fail on dates missing from the sources
```

Exit code 1 means there were findings. Output as text, `-f markdown` or `-f json`.

### In Python

```python
from datecheck import check

report = check(text, {"release": source_text}, published="2026-02-20")
for f in report.findings:
    print(f.line, f.kind, f.text, f.message, f.suggestion)
```

### GitHub Action

```yaml
- uses: Paulneumanndev/datecheck@v0.1.0
  with:
    draft: article.md
    published: today
    sources: |
      sources/release.txt
```

## Limits

- Relative dates ("last Tuesday", "next month") are not resolved.
- An age is only checked when the birth date or year stands in the same sentence.
- "NO SOURCE" means the date is not written in the source. It may still be right.
- A date without a year in the text or the source counts as a partial match, not as confirmed.

## Related

[misquote](https://github.com/Paulneumanndev/misquote) checks quotes, [numcheck](https://github.com/Paulneumanndev/numcheck) checks figures, [factdiff](https://github.com/Paulneumanndev/factdiff) compares two versions of a text. [factcheck-mcp](https://github.com/Paulneumanndev/factcheck-mcp) gives all four to an AI assistant.

## License

MIT
