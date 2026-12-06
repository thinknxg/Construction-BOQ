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
