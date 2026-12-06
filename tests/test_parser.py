"""Safety net for the updater: a saved sample of each kind of listing page, and what the parser must read from it.
Run with:  python -m unittest discover -s tests
If a test fails after you change scripts/update.py, the change broke something the site relies on."""
import json, os, sys, unittest, datetime as dt
HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import update

def sample(name):
    with open(os.path.join(HERE, "samples", name), encoding="utf-8") as f:
        return f.read()

class Parser(unittest.TestCase):
    def test_men_listing(self):
        fx = update.parse(sample("man-city.txt"), "mc")
        self.assertEqual([(f["h"], f["a"]) for f in fx],
                         [("Man City", "Fulham"), ("Man City", "Napoli"), ("Arsenal", "Man City"),
                          ("Man City", "Leeds United"), ("Barcelona", "Man City")])   # the women's match is left out
        self.assertEqual(fx[0]["iso"], "2026-11-21T12:30:00+00:00")
        self.assertEqual(fx[1]["comp"], "UEFA Champions League League Phase")

    def test_joined_channel_names_are_split(self):
        fx = update.parse(sample("man-city.txt"), "mc")
        self.assertEqual(fx[0]["ch"], ["TNT Sports 1", "TNT Sports Ultimate", "HBO Max"])
        self.assertEqual(fx[2]["ch"], ["Sky Sports Main Event", "Sky Sports Premier League"])

    def test_unconfirmed_channel_is_noted(self):
        fx = update.parse(sample("man-city.txt"), "mc")
        self.assertEqual(fx[3]["ch"], ["Sky Sports"])
        self.assertIn("Channel to be confirmed", fx[3]["note"])
        self.assertEqual(fx[4]["ch"], [])                        # no channel listed at all
        self.assertIn("Channel to be confirmed", fx[4]["note"])
        self.assertEqual(fx[0]["note"], "")

    def test_england_women(self):
        fx = update.parse(sample("england-women.txt"), "li")
        self.assertEqual(len(fx), 2)
        self.assertEqual((fx[0]["h"], fx[0]["a"]), ("Ukraine", "England"))
        self.assertEqual(fx[0]["ch"], ["ITV1", "ITVX"])          # STV and STV Player are dropped

    def test_club_names_use_one_spelling(self):
        for raw, want in [("Tottenham", "Tottenham Hotspur"), ("West Ham", "West Ham United"), ("Inter", "Inter Milan"),
                          ("Häcken", "Hacken"), ("Manchester City Women", "Man City"), ("Arsenal", "Arsenal")]:
            self.assertEqual(update.tidy(raw), want)

class LayoutCheck(unittest.TestCase):
    def test_pages_with_fixtures_have_rows(self):
        self.assertEqual(update.blocks(sample("man-city.txt")), 6)
        self.assertEqual(update.blocks(sample("england-women.txt")), 2)

    def test_quiet_and_broken_pages_are_told_apart(self):
        none = sample("none-listed.txt")
        self.assertEqual(update.blocks(none), 0)
        self.assertIn(update.NONE_LISTED, none)                  # a quiet spell, not a fault
        broken = sample("layout-changed.txt")
        self.assertEqual(update.blocks(broken), 0)
        self.assertNotIn(update.NONE_LISTED, broken)             # looks like a changed layout

    def test_team_fetch_reports_both(self):
        pages = {"england-on-tv.html": sample("none-listed.txt"), "man-city-on-tv.html": sample("layout-changed.txt")}
        original = update.page_text
        update.page_text = lambda slug: pages[slug]
        try:
            update.DIAG.clear()
            got, src, ok = update.fetch_team("en")
            self.assertEqual((got, ok), ([], True))              # nothing upcoming is healthy
            got, src, ok = update.fetch_team("mc")
            self.assertFalse(ok)
            self.assertIn("mc", update.DIAG)                     # flagged as a possible layout change
        finally:
            update.page_text = original
            update.DIAG.clear()

class Formula1(unittest.TestCase):
    def test_sessions_flags_and_sprint_marker(self):
        class R:
            status_code, text = 200, ""
            def raise_for_status(self): pass
            def json(self):
                s = lambda d, t: {"date": d, "time": t}
                return {"MRData": {"RaceTable": {"Races": [{
                    "raceName": "São Paulo Grand Prix", "date": "2026-11-08", "time": "17:00:00Z",
                    "Circuit": {"Location": {"country": "Brazil"}},
                    "FirstPractice": s("2026-11-06", "11:30:00Z"), "SprintQualifying": s("2026-11-06", "15:30:00Z"),
                    "Sprint": s("2026-11-07", "11:00:00Z"), "Qualifying": s("2026-11-07", "15:00:00Z")}]}}}
        original, update.requests.get = update.requests.get, lambda *a, **k: R()
        pause, update.PAUSE = update.PAUSE, 0
        try:
            fx = update.f1_year(2026)
        finally:
            update.requests.get, update.PAUSE = original, pause
        self.assertEqual([f["comp"] for f in fx], ["Formula 1, Sprint Qualifying", "Formula 1, Qualifying", "Formula 1, Sprint", "Formula 1, Race"])
        self.assertTrue(all(f["cc"] == "br" and f["sp"] and f["ch"] == ["Sky Sports F1"] for f in fx))   # practice is left out

class EmbedOnly(unittest.TestCase):
    def test_rewrites_only_the_fallback_line(self):
        import tempfile, shutil, re
        tmp, cwd = tempfile.mkdtemp(), os.getcwd()
        try:
            shutil.copy(os.path.join(HERE, "..", "sports.html"), tmp)
            os.chdir(tmp)
            now = dt.datetime.now(update.LON)
            soon = {"t": "mc", "iso": (now + dt.timedelta(days=2)).isoformat(), "comp": "x", "h": "Man City", "a": "Fulham", "ch": [], "note": "", "tbc": False}
            later = dict(soon, iso=(now + dt.timedelta(days=60)).isoformat())
            json.dump({"updated": "now", "updated_iso": now.isoformat(), "health": {}, "fixtures": [soon, later]}, open("fixtures.json", "w"))
            before = open("sports.html", encoding="utf-8").read()
            update.embed_only()
            after = open("sports.html", encoding="utf-8").read()
            strip = lambda h: re.sub(r"^const EMBED=.*;$", "", h, flags=re.M)
            self.assertEqual(strip(before), strip(after))        # nothing but the fallback line changed
            snap = json.loads(re.search(r"^const EMBED=(.*);$", after, re.M).group(1))
            self.assertEqual(len(snap["fixtures"]), 1)           # only the next three weeks
        finally:
            os.chdir(cwd)
            shutil.rmtree(tmp)

class CacheStamp(unittest.TestCase):
    def test_fingerprint_ignores_the_fixtures_copy(self):
        import stamp_sw, tempfile, shutil
        tmp = tempfile.mkdtemp()
        cwd = os.getcwd()
        try:
            for name in stamp_sw.FILES:
                shutil.copy(os.path.join(HERE, "..", name), tmp)
            os.chdir(tmp)
            before = stamp_sw.fingerprint()
            with open("sports.html", encoding="utf-8") as f:
                html = f.read()
            import re
            other = re.sub(r"^const EMBED=.*;$", 'const EMBED={"fixtures":[]};', html, flags=re.M)
            self.assertNotEqual(other, html)
            with open("sports.html", "w", encoding="utf-8") as f:
                f.write(other)
            self.assertEqual(stamp_sw.fingerprint(), before)     # only the fixtures copy changed: same name
            with open("sports.html", "w", encoding="utf-8") as f:
                f.write(html + "\n<!-- changed -->")
            self.assertNotEqual(stamp_sw.fingerprint(), before)
        finally:
            os.chdir(cwd)
            shutil.rmtree(tmp)

class Formula1Retry(unittest.TestCase):
    def test_a_blip_is_retried(self):
        replies = []
        class R:
            def __init__(self, code): self.status_code, self.text = code, "busy"
            def raise_for_status(self): pass
            def json(self): return {"MRData": {"RaceTable": {"Races": []}}}
        def fake_get(*a, **k):
            replies.append(1)
            return R(503 if len(replies) < 3 else 200)          # two busy replies, then fine
        original, update.requests.get = update.requests.get, fake_get
        saved = (update.PAUSE, update.RETRY_PAUSE)
        update.PAUSE, update.RETRY_PAUSE = 0, [0, 0]
        try:
            self.assertEqual(update.f1_races(2026), [])
            self.assertEqual(len(replies), 3)
            replies.clear()
            update.requests.get = lambda *a, **k: R(503)        # always busy: gives up with a readable reason
            with self.assertRaises(RuntimeError) as cm:
                update.f1_races(2026)
            self.assertIn("503", str(cm.exception))
        finally:
            update.requests.get = original
            update.PAUSE, update.RETRY_PAUSE = saved

if __name__ == "__main__":
    unittest.main()
