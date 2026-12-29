"""Command line: datecheck draft.md [-s source ...] [--published YYYY-MM-DD]."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

from . import __version__, core, sources

LABEL = {"weekday": "WRONG WEEKDAY", "impossible": "NO SUCH DAY", "age": "WRONG AGE", "elapsed": "WRONG INTERVAL",
         "order": "REVERSED RANGE", "source": "NO SOURCE"}


def _summary(r: core.Report) -> str:
    text = f"{r.dates} {'date' if r.dates == 1 else 'dates'}, " \
           f"{len(r.findings)} {'finding' if len(r.findings) == 1 else 'findings'}"
    if r.sourced:
        text += f"; in the sources: {r.sourced['exact']} exact, {r.sourced['partial']} without a year, " \
                f"{r.sourced['missing']} missing"
    return text


def render_text(r: core.Report, draft: str) -> str:
    out = []
    for f in r.findings:
        out.append(f"{draft}:{f.line}  {LABEL[f.kind]:<14}  {f.text}\n    {f.message}")
        if f.suggestion:
            out.append(f"    {'nearest' if f.kind == 'source' else 'fits'}: {f.suggestion}")
    return "\n".join([*out, "", _summary(r)] if out else [_summary(r)])


def render_markdown(r: core.Report, draft: str) -> str:
    def cell(t: str) -> str:
        return t.replace("|", "\\|").replace("\n", " ")

    out = [f"### Date check: {draft}", "", _summary(r)]
    if r.findings:
        out += ["", "| Line | Finding | In the text | Why | Fits |", "|---:|---|---|---|---|"]
        out += [f"| {f.line} | {LABEL[f.kind]} | {cell(f.text)} | {cell(f.message)} | {cell(f.suggestion)} |"
                for f in r.findings]
    return "\n".join(out)


def _day(value: str) -> dt.date:
    try:
        return dt.date.today() if value == "today" else dt.date.fromisoformat(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"expected YYYY-MM-DD or today, got {value!r}")


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to a legacy code page
    ap = argparse.ArgumentParser(prog="datecheck", description="Check the dates in a text.")
    ap.add_argument("--version", action="version", version=__version__)
    ap.add_argument("draft", help="text file to check, or - for stdin")
    ap.add_argument("-s", "--source", action="append", default=[], help="source file or URL (repeatable)")
    ap.add_argument("-p", "--published", type=_day,
                    help="publication date, YYYY-MM-DD or today; needed for ages and \"ten years ago\"")
    ap.add_argument("-f", "--format", choices=("text", "markdown", "json"), default="text")
    ap.add_argument("--fail-on", choices=("any", "calendar", "none"), default="any",
                    help="exit 1 on any finding (default), only on findings from arithmetic, or never")
    ap.add_argument("--lang", choices=("auto", "en", "de"), default="auto", help="language of the suggestions")
    a = ap.parse_args(argv)
    if a.draft == "-":
        text = sys.stdin.buffer.read().decode("utf-8") if hasattr(sys.stdin, "buffer") else sys.stdin.read()
    else:
        text = Path(a.draft).read_text(encoding="utf-8")
    report = core.check(text, sources.load_all(a.source), a.published, a.lang)
    name = "stdin" if a.draft == "-" else a.draft
    if a.format == "json":
        print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
    else:
        print((render_markdown if a.format == "markdown" else render_text)(report, name))
    return 1 if report.failed(a.fail_on) else 0


if __name__ == "__main__":
    sys.exit(main())
