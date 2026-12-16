import unittest
from datetime import date
from pathlib import Path

import app
import database
import services

DATA = Path(__file__).parent / "sample_data"
TODAY = date(2026, 12, 15)


class PlatformTest(unittest.TestCase):
    def setUp(self):
        self.con = database.connect()
        self.errors = database.load_folder(self.con, DATA)
        self.people = services.all_customers(self.con, today=TODAY)

    def tearDown(self):
        self.con.close()

    def find(self, name):
        return [p for p in self.people if p["name"] == name]

    def test_matching(self):
        self.assertEqual(len(self.find("Asha Rao")), 1)   # merged across systems
        self.assertEqual(len(self.find("Chen Li")), 2)    # birth dates differ
        self.assertEqual(len(self.people), 6)

    def test_totals_alerts_and_bad_rows(self):
        asha = self.find("Asha Rao")[0]
        self.assertEqual(asha["portfolio_value"], 31120.0)
        self.assertEqual(asha["total_cover"], 520000)
        ben = self.find("Ben Carter")[0]
        self.assertIn("Motor policy P102 renews in 13 days", ben["alerts"])
        self.assertIn("Claim C2 is open", ben["alerts"])
        self.assertEqual(len(self.errors), 1)  # claim for a missing policy

    def test_reload_does_not_duplicate(self):
        database.load_folder(self.con, DATA)
        self.assertEqual(services.all_customers(self.con, today=TODAY), self.people)

    def test_pages(self):
        self.assertIn("Asha Rao", app.home(self.con, ""))
        self.assertNotIn("<script>", app.home(self.con, "<script>"))
        self.assertIn("P100", app.detail(self.find("Asha Rao")[0]))


if __name__ == "__main__":
    unittest.main()
