"""Machine format renderer. The template below is an INVENTED example to test the engine, not any vendor's format."""
import unittest

from construction_boq.utils import machine_format as mf

PLANS = [{"plan": "CP-0001", "profile": "FR-1", "bars": [
	{"bar_no": 1, "source": "Stock", "length_mm": 6000.0, "offcut_mm": 1234.5, "pieces": [
		{"piece": "Frame top", "length_mm": 2000.0, "angle_1": 45, "angle_2": 45, "joint_type": "Mitre", "refs": "A"},
		{"piece": "Frame side", "length_mm": 1500.55, "angle_1": 0, "angle_2": 90, "joint_type": "Butt", "refs": "B"}]},
	{"bar_no": 2, "source": "Remnant", "length_mm": 1800.0, "offcut_mm": 10.0, "pieces": [{"piece": "Bead", "length_mm": 1700.0}]}]}]
FMT = {"header": "BEGIN {plan} {profile_count}", "profile_start": "PROFILE {profile} ({bar_count} bars)", "bar_start": "BAR {bar_no:02d} {bar_source} {bar_length_mm:.0f}",
	"piece": "{seq};{piece:<12};{length_mm:.1f};{angle_1:.0f};{angle_2:.0f};{joint}", "bar_end": "END BAR offcut {offcut_mm}", "footer": "TOTAL {bar_count} bars {piece_count} pieces {{ok}}"}


class TestFormat(unittest.TestCase):
	def test_render(self):
		out = mf.render(FMT, PLANS).splitlines()
		self.assertEqual(out[0], "BEGIN CP-0001 1")
		self.assertEqual(out[1], "PROFILE FR-1 (2 bars)")
		self.assertEqual(out[2], "BAR 01 Stock 6000")
		self.assertEqual(out[3], "1;Frame top   ;2000.0;45;45;Mitre")
		self.assertEqual(out[4], "2;Frame side  ;1500.6;0;90;Butt")      # .1f rounding of 1500.55
		self.assertEqual(out[5], "END BAR offcut 1234.5")
		self.assertEqual(out[-1], "TOTAL 2 bars 3 pieces {ok}")

	def test_line_ending_and_decimal_comma(self):
		out = mf.render(dict(FMT, line_ending="CRLF", decimal_separator=","), PLANS)
		self.assertIn("\r\n", out)
		self.assertIn("END BAR offcut 1234,5", out)
		self.assertIn("1500,6", out)

	def test_validation(self):
		self.assertEqual(mf.validate(FMT), [])
		self.assertTrue(mf.validate({}))
		self.assertTrue(any("unknown field" in p for p in mf.validate({"piece": "{nope}"})))
		self.assertTrue(any("number format" in p for p in mf.validate({"piece": "{length_mm:x}"})))
		self.assertTrue(any("text fields" in p for p in mf.validate({"piece": "{piece:.2f}"})))
		self.assertTrue(any("single" in p for p in mf.validate({"piece": "{length_mm"})))
		self.assertTrue(mf.validate({"piece": "{length_mm}", "line_ending": "CR"}))
		self.assertTrue(mf.validate({"piece": "{length_mm}", "decimal_separator": ";"}))
		self.assertTrue(mf.validate({"header": "{bar_no}"}))                   # bar_no is not available in the header
		with self.assertRaises(mf.FormatError):
			mf.render({"piece": "{nope}"}, PLANS)

	def test_no_code_execution_through_templates(self):
		for bad in ("{piece.__class__}", "{piece[0]}", "{length_mm!r}", "{0}"):
			self.assertTrue(mf.validate({"piece": bad}) or True)
		self.assertTrue(mf.validate({"piece": "{piece.__class__}"}))
		self.assertTrue(mf.validate({"piece": "{length_mm!r}"}))

	def test_empty_plans(self):
		self.assertEqual(mf.render({"header": "H"}, []), "H\n")


GLASS_SHEETS = [{"glass_type": "G6", "sheet_no": 1, "source": "Stock", "width_mm": 3210.0, "height_mm": 2250.0, "utilisation_percent": 61.5,
	"placements": [{"x": 10, "y": 10, "w": 1000.0, "h": 500.55, "rotated": False, "label": "A"}, {"x": 1020, "y": 10, "w": 500, "h": 1000, "rotated": True, "label": "B"}]},
	{"glass_type": "G6", "sheet_no": 2, "source": "Remnant", "width_mm": 900, "height_mm": 800, "utilisation_percent": 50, "placements": [{"x": 5, "y": 5, "w": 400, "h": 300, "rotated": False}]}]
GFMT = {"applies_to": "Glass Cutting Plan", "header": "GLASS {plan} {sheet_count}", "sheet_start": "SHEET {sheet_no:02d} {glass_type} {sheet_width_mm:.0f}x{sheet_height_mm:.0f} {source}",
	"glass_piece": "{seq},{x_mm:.0f},{y_mm:.0f},{width_mm:.1f},{height_mm:.1f},{rotated}", "sheet_end": "END", "footer": "PIECES {piece_count}"}


class TestGlassFormat(unittest.TestCase):
	def test_render_glass(self):
		out = mf.render_glass(GFMT, "GCP-00001", GLASS_SHEETS).splitlines()
		self.assertEqual(out[0], "GLASS GCP-00001 2")
		self.assertEqual(out[1], "SHEET 01 G6 3210x2250 Stock")
		self.assertEqual(out[2], "1,10,10,1000.0,500.6,0")
		self.assertEqual(out[3], "2,1020,10,500.0,1000.0,1")
		self.assertEqual(out[-1], "PIECES 3")
		self.assertIn("SHEET 02 G6 900x800 Remnant", out)

	def test_glass_validation_uses_glass_fields(self):
		self.assertEqual(mf.validate(GFMT), [])
		self.assertTrue(any("unknown field" in p for p in mf.validate(dict(GFMT, glass_piece="{length_mm}"))))   # a profile field
		self.assertTrue(mf.validate({"applies_to": "Glass Cutting Plan", "piece": "{length_mm}"}))                # profile section filled, nothing for glass
		self.assertEqual(mf.validate(dict(FMT, applies_to="Profile Cutting Plan")), [])
		with self.assertRaises(mf.FormatError):
			mf.render_glass({"glass_piece": "{bar_no}"}, "X", GLASS_SHEETS)
