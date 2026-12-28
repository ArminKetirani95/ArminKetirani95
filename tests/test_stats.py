import importlib.util
from pathlib import Path
from datetime import date, timedelta
import unittest
import xml.etree.ElementTree as ET

path = Path(__file__).resolve().parents[1] / "scripts" / "update_stats.py"
spec = importlib.util.spec_from_file_location("stats", path)
stats = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stats)


def fixture(n=365):
    chunks = []
    for i in range(n):
        day = date(2025, 1, 1) + timedelta(days=i)
        level, title = (1, "2 contributions") if i == 42 else (0, "No contributions")
        chunks.append(f'<td class="ContributionCalendar-day" data-date="{day}" id="day{i}" data-level="{level}"></td><tool-tip for="day{i}">{title} on January 1st.</tool-tip>')
    return "".join(chunks)


class StatsTests(unittest.TestCase):
    def test_calendar_and_render(self):
        rows = stats.parse_calendar(fixture())
        self.assertEqual(len(rows), 365)
        self.assertEqual(sum(r[2] for r in rows), 2)
        svg = stats.render_svg(rows)
        ET.fromstring(svg)
        self.assertIn("2 contributions in the last year", svg)
        self.assertEqual(svg.count("<title>"), 365)

    def test_reject_incomplete_calendar(self):
        with self.assertRaises(ValueError):
            stats.parse_calendar(fixture(100))

    def test_reject_bad_tooltip(self):
        with self.assertRaises(ValueError):
            stats.parse_calendar(fixture().replace("2 contributions", "Unknown activity"))

    def test_reject_inconsistent_levels(self):
        with self.assertRaises(ValueError):
            stats.parse_calendar(fixture().replace('data-level="1"', 'data-level="0"'))

if __name__ == "__main__":
    unittest.main()
