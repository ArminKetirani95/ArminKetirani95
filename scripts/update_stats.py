#!/usr/bin/env python3
"""Refresh the SVG from GitHub's publicly displayed contribution calendar.

The source is GitHub's public profile calendar HTML, not private account data.
No API key or third-party stats service is required. Fail closed if its markup
changes, leaving the previous SVG intact.
"""
from __future__ import annotations

import argparse
import calendar
from datetime import date, timedelta
from html import escape
from html.parser import HTMLParser
from pathlib import Path
import re
import time
from urllib.request import Request, urlopen

USERNAME = "ArminKetirani95"
ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "images" / "github_stats.svg"


class CalendarParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.cells = {}
        self.tooltips = {}
        self.active = None
        self.buffer = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "td" and "ContributionCalendar-day" in a.get("class", "").split():
            if a.get("data-date") and a.get("data-level") and a.get("id"):
                self.cells[a["id"]] = (date.fromisoformat(a["data-date"]), int(a["data-level"]))
        if tag == "tool-tip" and a.get("for"):
            self.active = a["for"]
            self.buffer = []

    def handle_data(self, data):
        if self.active is not None:
            self.buffer.append(data)

    def handle_endtag(self, tag):
        if tag == "tool-tip" and self.active is not None:
            self.tooltips[self.active] = "".join(self.buffer).strip()
            self.active = None


def parse_calendar(document: str) -> list[tuple[date, int, int]]:
    parser = CalendarParser()
    parser.feed(document)
    rows = []
    for key, (day, level) in parser.cells.items():
        tip = parser.tooltips.get(key, "")
        match = re.match(r"^(No|[\d,]+) contributions? on\b", tip, re.IGNORECASE)
        if not match or not 0 <= level <= 4:
            raise ValueError(f"Unrecognized data for {day}: {tip!r}")
        count = 0 if match[1].lower() == "no" else int(match[1].replace(",", ""))
        if (count == 0) != (level == 0):
            raise ValueError(f"Inconsistent count and intensity for {day}")
        rows.append((day, level, count))
    rows.sort()
    if not 350 <= len(rows) <= 375:
        raise ValueError(f"Unexpected calendar length: {len(rows)}")
    if any((b[0] - a[0]).days != 1 for a, b in zip(rows, rows[1:])):
        raise ValueError("Calendar contains gaps or duplicate dates")
    return rows


def get_calendar() -> str:
    url = f"https://github.com/users/{USERNAME}/contributions"
    request = Request(url, headers={"User-Agent": f"{USERNAME}-profile-calendar/1.0", "Accept": "text/html", "Accept-Language": "en-US,en;q=0.9"})
    for attempt in range(3):
        try:
            with urlopen(request, timeout=30) as response:
                return response.read().decode("utf-8")
        except OSError:
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)
    raise RuntimeError("Unable to retrieve calendar")


def render_svg(rows: list[tuple[date, int, int]]) -> str:
    start, end = rows[0][0], rows[-1][0]
    sunday = start - timedelta(days=(start.weekday()+1) % 7)
    total = sum(row[2] for row in rows)
    range_label = f"{start:%d %b %Y} – {end:%d %b %Y}"
    lines = [f'<svg xmlns="http://www.w3.org/2000/svg" width="700" height="160" viewBox="0 0 700 160" role="img" aria-label="{total:,} contributions from {start} through {end}">',
             '<style>.bg{fill:#fff;stroke:#d0d7de}.txt{fill:#24292f}.muted{fill:#57606a}.l0{fill:#ebedf0}.l1{fill:#9be9a8}.l2{fill:#40c463}.l3{fill:#30a14e}.l4{fill:#216e39}@media(prefers-color-scheme:dark){.bg{fill:#0d1117;stroke:#30363d}.txt{fill:#e6edf3}.muted{fill:#8b949e}.l0{fill:#161b22}.l1{fill:#0e4429}.l2{fill:#006d32}.l3{fill:#26a641}.l4{fill:#39d353}}</style>',
             '<rect class="bg" x="1" y="1" width="698" height="158" rx="8"/>',
             '<g font-family="Arial, Helvetica, sans-serif">',
             f'<text class="txt" x="18" y="24" font-size="15" font-weight="600">{total:,} contributions in the last year</text>',
             f'<text class="muted" x="682" y="24" text-anchor="end" font-size="10">{range_label}</text>']
    x0, y0, step = 44, 49, 12
    for weekday, label in [(1,"Mon"),(3,"Wed"),(5,"Fri")]:
        lines.append(f'<text class="muted" x="35" y="{y0+weekday*step+8}" text-anchor="end" font-size="9">{label}</text>')
    seen = set()
    last_col = -10
    for day, level, count in rows:
        index = (day-sunday).days
        col, row = divmod(index, 7)
        x, y = x0+col*step, y0+row*step
        month = (day.year, day.month)
        if month not in seen and col-last_col >= 3:
            lines.append(f'<text class="muted" x="{x}" y="42" font-size="9">{calendar.month_abbr[day.month]}</text>')
            seen.add(month)
            last_col = col
        lines.append(f'<rect class="l{level}" x="{x}" y="{y}" width="10" height="10" rx="2"><title>{escape(str(day))}: {count} contribution{"s" if count != 1 else ""}</title></rect>')
    lines.append('<text class="muted" x="18" y="148" font-size="10">GitHub profile contribution activity</text><text class="muted" x="579" y="148" font-size="10">Less</text>')
    for i in range(5):
        lines.append(f'<rect class="l{i}" x="{607+i*12}" y="139" width="10" height="10" rx="2"/>')
    lines.append('<text class="muted" x="669" y="148" font-size="10">More</text></g></svg>')
    return "\n".join(lines)+"\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--html", type=Path, help="Local calendar HTML for offline verification")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    document = args.html.read_text(encoding="utf-8") if args.html else get_calendar()
    rows = parse_calendar(document)
    svg = render_svg(rows)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_suffix(".tmp")
    temporary.write_text(svg, encoding="utf-8")
    temporary.replace(args.output)
    print(f"Rendered {len(rows)} days and {sum(r[2] for r in rows)} contributions.")

if __name__ == "__main__":
    main()
