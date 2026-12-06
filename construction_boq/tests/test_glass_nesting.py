import unittest
from xml.dom import minidom

from construction_boq.utils import glass_nesting as gn


def overlap(a, b):
	return a["x"] < b["x"] + b["w"] and b["x"] < a["x"] + a["w"] and a["y"] < b["y"] + b["h"] and b["y"] < a["y"] + a["h"]


def check_layout(tc, res, sheet_w, sheet_h, trim, gap, n):
	count = 0
	for s in res["sheets"]:
		ps = s["placements"]
		count += len(ps)
		for p in ps:
			tc.assertGreaterEqual(p["x"], trim - 1e-6)
			tc.assertGreaterEqual(p["y"], trim - 1e-6)
			tc.assertLessEqual(p["x"] + p["w"], sheet_w - trim + 1e-6)
			tc.assertLessEqual(p["y"] + p["h"], sheet_h - trim + 1e-6)
		for a in range(len(ps)):
			for b in range(a + 1, len(ps)):
				A, B = ps[a], ps[b]
				apart_x = B["x"] >= A["x"] + A["w"] + gap - 1e-6 or A["x"] >= B["x"] + B["w"] + gap - 1e-6
				apart_y = B["y"] >= A["y"] + A["h"] + gap - 1e-6 or A["y"] >= B["y"] + B["h"] + gap - 1e-6
				tc.assertTrue(apart_x or apart_y, (A, B))          # no overlap and the clearance is kept
	tc.assertEqual(count, n)


class TestNesting(unittest.TestCase):
	def test_four_quarters_on_one_sheet(self):
		pcs = gn.expand([{"width_mm": 1000, "height_mm": 500, "qty": 4}])
		res = gn.nest(pcs, 2000, 1000)
		self.assertEqual(res["summary"]["sheets"], 1)
		self.assertEqual(res["summary"]["utilisation_percent"], 100.0)
		check_layout(self, res, 2000, 1000, 0, 0, 4)

	def test_rotation_saves_a_sheet(self):
		pcs = gn.expand([{"width_mm": 500, "height_mm": 1500, "qty": 2}, {"width_mm": 1500, "height_mm": 500, "qty": 2}])
		with_rot = gn.nest(pcs, 1500, 1000, allow_rotate=True)
		self.assertEqual(with_rot["summary"]["sheets"], 2)
		check_layout(self, with_rot, 1500, 1000, 0, 0, 4)

	def test_pieces_that_may_not_rotate(self):
		pcs = gn.expand([{"width_mm": 400, "height_mm": 900, "qty": 2, "rotate": False}])
		res = gn.nest(pcs, 1000, 1000)
		self.assertFalse(any(p["rotated"] for s in res["sheets"] for p in s["placements"]))
		with self.assertRaises(gn.NestingError):                       # 900 wide would be needed on a 800 x 1000 sheet
			gn.nest(gn.expand([{"width_mm": 900, "height_mm": 400, "qty": 1, "rotate": False}]), 800, 1000)

	def test_trim_and_gap(self):
		pcs = gn.expand([{"width_mm": 490, "height_mm": 990, "qty": 2}])
		self.assertEqual(gn.nest(pcs, 1000, 1000, trim=0, gap=20)["summary"]["sheets"], 1)       # 490 + 20 + 490 = 1000 fits exactly
		self.assertEqual(gn.nest(pcs, 1000, 1000, trim=0, gap=30)["summary"]["sheets"], 2)       # 1010 does not
		self.assertEqual(gn.nest(pcs, 1000, 1000, trim=5, gap=0)["summary"]["sheets"], 1)        # usable 990 x 990: 490 + 490 fits
		wide = gn.expand([{"width_mm": 500, "height_mm": 990, "qty": 2}])
		res = gn.nest(wide, 1000, 1000, trim=5, gap=0)
		self.assertEqual(res["summary"]["sheets"], 2)                  # 500 + 500 > 990 usable
		check_layout(self, res, 1000, 1000, 5, 0, 2)

	def test_gap_layout_is_valid(self):
		pcs = gn.expand([{"width_mm": 600, "height_mm": 400, "qty": 5}, {"width_mm": 300, "height_mm": 300, "qty": 6}])
		res = gn.nest(pcs, 2000, 1500, trim=10, gap=4)
		check_layout(self, res, 2000, 1500, 10, 4, 11)

	def test_too_big_and_bad_input(self):
		with self.assertRaises(gn.NestingError):
			gn.nest(gn.expand([{"width_mm": 3000, "height_mm": 3000}]), 2000, 1000)
		with self.assertRaises(gn.NestingError):
			gn.nest([], 0, 1000)
		with self.assertRaises(gn.NestingError):
			gn.expand([{"width_mm": 0, "height_mm": 10}])
		self.assertEqual(gn.nest([], 1000, 1000)["summary"]["sheets"], 0)

	def test_bounds_and_svg(self):
		pcs = gn.expand([{"width_mm": 700, "height_mm": 450, "qty": 7, "label": "A"}, {"width_mm": 330, "height_mm": 1210, "qty": 3, "label": "B"}])
		res = gn.nest(pcs, 3210, 2250, trim=10)
		self.assertGreaterEqual(res["summary"]["sheets"], gn.lower_bound(pcs, 3210, 2250, 10))
		check_layout(self, res, 3210, 2250, 10, 0, 10)
		minidom.parseString(gn.svg(res["sheets"][0]))

	def test_never_worse_than_one_pane_per_sheet(self):
		import random
		random.seed(3)
		for _ in range(25):
			pcs = gn.expand([{"width_mm": random.randint(200, 900), "height_mm": random.randint(200, 1100), "qty": random.randint(1, 3)} for _ in range(6)])
			res = gn.nest(pcs, 1800, 1200, trim=10, gap=3)
			self.assertLessEqual(res["summary"]["sheets"], len(pcs))
			check_layout(self, res, 1800, 1200, 10, 3, len(pcs))


class TestRemnants(unittest.TestCase):
	def test_offcuts_are_used_first(self):
		pcs = gn.expand([{"width_mm": 600, "height_mm": 400, "qty": 3}, {"width_mm": 1000, "height_mm": 1000, "qty": 1}])
		res = gn.nest_with_remnants(pcs, 2000, 1500, remnants=[(700, 1300, "R1")], trim=5, gap=0)
		src = [(s["source"], s.get("remnant")) for s in res["sheets"]]
		self.assertEqual(src[0], ("Remnant", "R1"))
		self.assertEqual(sum(len(s["placements"]) for s in res["sheets"]), 4)
		r1 = res["sheets"][0]
		for p in r1["placements"]:
			self.assertTrue(p["x"] >= 5 and p["y"] >= 5 and p["x"] + p["w"] <= 695 and p["y"] + p["h"] <= 1295)
		self.assertEqual(res["summary"]["remnant_sheets"] + res["summary"]["stock_sheets"], res["summary"]["sheets"])
		self.assertEqual([s["sheet_no"] for s in res["sheets"]], list(range(1, len(res["sheets"]) + 1)))

	def test_unusable_remnant_is_not_listed(self):
		pcs = gn.expand([{"width_mm": 600, "height_mm": 600, "qty": 2}])
		res = gn.nest_with_remnants(pcs, 2000, 1500, remnants=[(300, 300, "TINY")], trim=0)
		self.assertEqual([s["source"] for s in res["sheets"]], ["Stock"])

	def test_remnant_only_when_everything_fits_it(self):
		pcs = gn.expand([{"width_mm": 500, "height_mm": 500, "qty": 2}])
		res = gn.nest_with_remnants(pcs, 2000, 1500, remnants=[(1100, 600, "R")], trim=0)
		self.assertEqual(res["summary"]["stock_sheets"], 0)
		self.assertEqual(res["sheets"][0]["largest_offcut_mm"][0] > 0, True)

	def test_remnant_rotation_flag(self):
		pcs = gn.expand([{"width_mm": 1200, "height_mm": 400, "qty": 1, "rotate": False}])
		res = gn.nest_with_remnants(pcs, 2000, 1500, remnants=[(500, 1300, "R")], trim=0, allow_rotate=True)
		self.assertEqual([s["source"] for s in res["sheets"]], ["Stock"])                       # would only fit the remnant if turned
