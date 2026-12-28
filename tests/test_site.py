import datetime as dt
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "web"), str(ROOT / "pipeline")]
import build as site  # noqa: E402
import daily  # noqa: E402


class SiteTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data, self.out = Path(tmp.name) / "data", Path(tmp.name) / "dist"

    def add(self, first, count, skip=()):
        for n in range(count):
            d = dt.date.fromisoformat(first) + dt.timedelta(days=n)
            if str(d) not in skip:
                daily.write_sample(d, self.data)

    def page(self, rel):
        return (self.out / rel).read_text(encoding="utf-8")

    def nav(self, rel="index.html"):
        return re.findall(r'daily/([\d-]+)/', self.page(rel).split("<ol class=\"week\">")[1].split("</ol>")[0])

    def test_seven_days_in_nav_and_older_in_archive(self):
        self.add("2026-12-20", 10)
        site.build(self.data, self.out)
        self.assertEqual(self.nav(), [f"2026-12-{n}" for n in range(23, 30)])
        listed = re.findall(r'data-day="([\d-]+)"', self.page("archive/index.html"))
        self.assertEqual(listed, ["2026-12-22", "2026-12-21", "2026-12-20"])

    def test_address_survives_the_move_to_the_archive(self):
        self.add("2026-12-20", 7)
        site.build(self.data, self.out)
        self.assertIn("2026-12-20", self.nav())
        self.add("2026-12-27", 1)
        site.build(self.data, self.out)
        self.assertNotIn("2026-12-20", self.nav())
        self.assertTrue((self.out / "daily/2026-12-20/index.html").is_file())

    def test_missed_day_is_a_gap_not_an_extra_older_day(self):
        self.add("2026-12-20", 10, skip={"2026-12-26"})
        site.build(self.data, self.out)
        self.assertEqual(len(self.nav()), 6)
        self.assertNotIn("2026-12-22", self.nav())

    def test_every_internal_link_resolves(self):
        self.add("2026-12-20", 10)
        site.build(self.data, self.out)
        for page in self.out.rglob("index.html"):
            for ref in re.findall(r'(?:href|src)="([^"#]+)"', page.read_text(encoding="utf-8")):
                if not ref.startswith(("https:", "data:")):
                    self.assertTrue((page.parent / ref).resolve().is_file(), f"{page}: {ref}")

    def test_every_page_switches_to_the_same_page_in_the_other_language(self):
        self.add("2026-12-20", 10)
        site.build(self.data, self.out)
        english = {p.relative_to(self.out) for p in self.out.rglob("index.html") if "zh" not in p.relative_to(self.out).parts}
        chinese = {p.relative_to(self.out / "zh") for p in (self.out / "zh").rglob("index.html")}
        self.assertEqual(english, chinese)
        for rel in english:
            for here, there, tag in ((self.out, self.out / "zh", "zh-Hans"), (self.out / "zh", self.out, "en-AU")):
                href = re.search(rf'<a href="([^"]+)" lang="{tag}"', (here / rel).read_text(encoding="utf-8"))[1]
                self.assertEqual(((here / rel).parent / href).resolve(), (there / rel).resolve())

    def test_a_day_without_chinese_is_rejected(self):
        self.add("2026-12-29", 1)
        f = self.data / "2026-12-29.json"
        day = json.loads(f.read_text(encoding="utf-8"))
        del day["zh"]
        f.write_text(json.dumps(day), encoding="utf-8")
        with self.assertRaises(ValueError):
            site.build(self.data, self.out)

    def test_content_is_escaped(self):
        self.add("2026-12-29", 1)
        f = self.data / "2026-12-29.json"
        day = json.loads(f.read_text())
        day["en"]["headline"] = "<script>alert(1)</script>"
        f.write_text(json.dumps(day))
        site.build(self.data, self.out)
        self.assertNotIn("<script>alert", self.page("index.html"))

    def test_brief_length_is_enforced(self):
        self.add("2026-12-29", 1)
        f = self.data / "2026-12-29.json"
        day = json.loads(f.read_text())
        day["en"]["what_changed"] = "word " * 200
        f.write_text(json.dumps(day))
        with self.assertRaises(ValueError):
            site.build(self.data, self.out)

    def test_all_samples_are_valid_and_labelled(self):
        self.add("2027-01-01", 10)
        self.assertTrue(all(d["sample"] for d in site.load(self.data).values()))

    def test_every_published_day_is_a_sample(self):
        self.assertEqual([d.name for d in (ROOT / "data").iterdir()], ["sample"])
        self.assertTrue(all(d["sample"] for d in site.load(ROOT / "data/sample").values()))

    def test_sydney_date_in_summer_and_winter(self):
        z = ZoneInfo("Australia/Sydney")
        for utc, local in (("2026-12-28T20:00", "2026-12-29 07:00"), ("2027-07-01T21:00", "2027-07-02 07:00")):
            now = dt.datetime.fromisoformat(utc).replace(tzinfo=dt.timezone.utc)
            self.assertEqual(f"{now.astimezone(z):%Y-%m-%d %H:%M}", local)
            self.assertEqual(str(daily.sydney_today(now)), local[:10])


if __name__ == "__main__":
    unittest.main()
