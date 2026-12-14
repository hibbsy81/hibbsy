"""Two extra safety nets.
1. Real pages: every file in tests/samples/real/ is read by the parser and checked. Name each file after its team
   (mc, mw, aw, mu, cw, li, en), e.g. en.html (a saved copy of the page) or mc.txt (its text).
2. The whole update run, with the network faked: a bad page must never wipe good fixtures."""
import contextlib, glob, io, json, os, shutil, sys, tempfile, unittest, datetime as dt
from unittest import mock
from bs4 import BeautifulSoup
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import update

def read(path):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    return BeautifulSoup(text, "html.parser").get_text("\n") if path.endswith(".html") else text

class RealPages(unittest.TestCase):
    def test_every_saved_page(self):
        files = sorted(glob.glob(os.path.join(HERE, "samples", "real", "*.*")))
        self.assertTrue(files)
        for path in files:
            name = os.path.basename(path)
            with self.subTest(page=name):
                key, text = name.split(".")[0], read(path)
                self.assertIn(key, update.PAGES, "name the file after a team, e.g. mc.html")
                got = update.parse(text, key)
                if update.NONE_LISTED not in text:
                    self.assertTrue(got, "no fixtures read from a page that should have some")
                lines = [l.strip() for l in text.splitlines() if l.strip()]
                for i in range(len(lines) - 2):
                    m = update.MATCH.match(lines[i + 1])
                    if not (update.TIME.match(lines[i]) and m and update.TEAM[key](m[1] + " v " + m[2])):
                        continue
                    # everything between the competition and the next kick-off or date must be a channel we know
                    stop = next((j for j in range(i + 3, len(lines))
                                 if update.TIME.match(lines[j]) or update.DATE.match(lines[j])), None)
                    if stop is not None:                  # the last match runs into the page footer
                        unknown = [l for l in lines[i + 3:stop] if update.channels(l) is None]
                        self.assertEqual(unknown, [], f"unrecognised channel after {lines[i + 1]}")

    def test_man_city_as_read_on_13_december_2026(self):
        got = update.parse(read(os.path.join(HERE, "samples", "real", "mc.txt")), "mc")
        self.assertEqual(len(got), 10)                    # the under-18 and under-21 matches are left out
        self.assertEqual((got[0]["h"], got[0]["a"], got[0]["comp"]), ("Man City", "Bradford City", "Carabao Cup Quarter-Final"))
        self.assertEqual(got[0]["ch"], ["Sky Sports Main Event", "Sky Sports Football"])      # Ultra HDR is dropped
        lens = next(f for f in got if f["h"] == "RC Lens")
        self.assertEqual((lens["ch"], lens["note"]), (["HBO Max", "TNT Sports"], "Channel to be confirmed"))

class Mutv(unittest.TestCase):
    def test_mutv_is_read(self):
        text = "\n".join(["Wednesday 16th December 2026", "19:00", "Newcastle United Women v Manchester United Women",
                          "Women's Players Cup Group Stage", "MUTV"])
        got = update.parse(text, "mu")
        self.assertEqual((got[0]["ch"], got[0]["note"]), (["MUTV"], ""))

class Placeholders(unittest.TestCase):
    def test_real_listing_replaces_placeholder(self):
        rows = [{"t": t, "date": "2027-01-10", "time": "14:00", "h": "Man City", "a": "Chelsea"} for t in ("mw", "cw")]
        now = dt.datetime(2026, 12, 14, tzinfo=update.LON)
        with mock.patch.object(update.json, "load", lambda f: rows), mock.patch("builtins.open", mock.mock_open()):
            before = update.wsl_fallback([], now)
            listed = dict(before[0], iso="2027-01-09T12:30:00+00:00", ch=["BBC One"], ph=False)
            after = update.wsl_fallback([listed], now)
        self.assertEqual([f["t"] for f in before], ["mw", "cw"])
        self.assertEqual([(f["t"], f["iso"], f["ch"]) for f in after], [("cw", listed["iso"], ["BBC One"])])

class WholeRun(unittest.TestCase):
    """update.main() in a temporary folder. Six fixtures are already saved for Man City."""
    def setUp(self):
        self.now = dt.datetime.now(update.LON)
        self.tmp, self.cwd = tempfile.mkdtemp(), os.getcwd()
        os.chdir(self.tmp)

    def tearDown(self):
        os.chdir(self.cwd)
        shutil.rmtree(self.tmp)

    def fx(self, days):
        return {"t": "mc", "iso": (self.now + dt.timedelta(days=days)).isoformat(), "comp": "Premier League",
                "h": "Man City", "a": f"Club {days}", "ch": [], "note": "", "tbc": False}

    def run_update(self, mc_result, hours_since_good_read):
        last = (self.now - dt.timedelta(hours=hours_since_good_read)).isoformat()
        with open("fixtures.json", "w") as f:
            json.dump({"fixtures": [self.fx(d) for d in range(1, 7)], "health": {"mc": {"last_ok_iso": last}}}, f)
        team = lambda key: mc_result if key == "mc" else ([], "page", True)
        with mock.patch.object(update, "fetch_team", team), \
             mock.patch.object(update, "fetch_f1", lambda: ([], "api", True)), \
             mock.patch.object(update, "load_robots", lambda: None), \
             mock.patch.dict(update.DIAG, clear=True), \
             contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()), \
             self.assertRaises(SystemExit) as stop:
            update.main()
        with open("fixtures.json") as f:
            return stop.exception.code, json.load(f)

    def test_a_first_failure_keeps_fixtures_without_alerting(self):
        code, saved = self.run_update(([], "", False), 12)
        self.assertEqual((code, len(saved["fixtures"])), (0, 6))

    def test_a_repeated_failure_keeps_fixtures_and_alerts(self):
        code, saved = self.run_update(([], "", False), 30)
        self.assertEqual((code, len(saved["fixtures"])), (1, 6))

    def test_a_suspiciously_short_page_is_not_trusted(self):
        code, saved = self.run_update(([self.fx(1)], "page", False), 12)
        self.assertEqual(len(saved["fixtures"]), 6)

    def test_a_good_page_replaces_the_old_fixtures(self):
        code, saved = self.run_update(([self.fx(d) for d in range(2, 7)], "page", False), 12)
        self.assertEqual((code, len(saved["fixtures"])), (0, 5))

if __name__ == "__main__":
    unittest.main()
