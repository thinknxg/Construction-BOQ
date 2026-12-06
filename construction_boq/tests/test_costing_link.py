import unittest

from construction_boq.utils import estimate_calc as cl


def sheet(name, tier, rev, when, price):
	return {"name": name, "price_tier": tier, "design_revision": rev, "calculated_on": when, "net_price": price}


class TestPickSheet(unittest.TestCase):
	S = [sheet("A", "Retail", 2, "2026-01-01", 500), sheet("B", "Retail", 2, "2026-03-01", 520), sheet("C", "Retail", 1, "2026-06-01", 400),
		sheet("D", "Dealer", 2, "2026-04-01", 300), sheet("E", "Retail", 2, "2026-05-01", 0)]

	def test_newest_sheet_of_the_tier_on_the_current_revision(self):
		s, stale = cl.pick_sheet(self.S, 2, "Retail")
		self.assertEqual((s["name"], stale), ("B", False))      # E has no price, C is an older revision

	def test_other_tier(self):
		self.assertEqual(cl.pick_sheet(self.S, 2, "Dealer")[0]["name"], "D")

	def test_older_revision_is_used_but_flagged(self):
		s, stale = cl.pick_sheet(self.S, 3, "Retail")
		self.assertEqual((s["name"], stale), ("C", True))

	def test_none(self):
		self.assertEqual(cl.pick_sheet(self.S, 2, "Contractor"), (None, False))
		self.assertEqual(cl.pick_sheet([], 1, "Retail"), (None, False))


if __name__ == "__main__":
	unittest.main()
