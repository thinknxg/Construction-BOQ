import unittest

from construction_boq.utils.finished_item import resolve_item


class TestResolveItem(unittest.TestCase):
	def test_explicit_wins(self):
		self.assertEqual(resolve_item("A", "B"), "A")

	def test_falls_back_to_design_default(self):
		self.assertEqual(resolve_item("", "B"), "B")
		self.assertEqual(resolve_item(None, " B "), "B")

	def test_none_when_neither(self):
		self.assertIsNone(resolve_item(None, None))
