"""python -m unittest construction_boq.tests.test_drawing_approval"""
import unittest

from construction_boq.utils import drawing_approval as da


class TestDrawingApproval(unittest.TestCase):
	def test_decision_checks(self):
		self.assertEqual(da.check_decision("Approved", "A B"), [])
		self.assertEqual(len(da.check_decision("Approved", "  ")), 1)
		self.assertEqual(len(da.check_decision("Maybe", "A")), 1)
		self.assertEqual(len(da.check_decision("Changes Requested", "A", "")), 1)
		self.assertEqual(da.check_decision("Changes Requested", "A", "wider"), [])

	def test_state(self):
		self.assertEqual(da.state([], "s1"), "Not yet reviewed")
		a = {"decision": "Approved", "design_modified": "s1"}
		self.assertEqual(da.state([a], "s1"), "Approved")
		self.assertEqual(da.state([a], "s2"), "Drawing revised, please review again")
		self.assertEqual(da.state([{"decision": "Changes Requested", "design_modified": "s1"}, a], "s1"), "Changes requested")
		self.assertEqual(da.state([a, {"decision": "Changes Requested", "design_modified": "s1"}], "s1"), "Approved")  # newest first wins
