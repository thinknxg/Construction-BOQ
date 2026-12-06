"""python -m unittest construction_boq.tests.test_quote_source"""
import unittest

from construction_boq.utils import quote_source as q


class TestQuoteSource(unittest.TestCase):
	def test_rate_source(self):
		self.assertEqual(q.quote_rate(1, 90, 80), (90, "Product Costing"))
		self.assertEqual(q.quote_rate(0, 90, 80), (80, "Estimate"))
		self.assertEqual(q.quote_rate(1, 0, 80), (80, "Estimate"))
		self.assertEqual(q.quote_rate(0, 90, 0), (90, "Product Costing"))   # estimate has no price: the cost sheet drives it
		self.assertEqual(q.quote_rate(0, 0, 0), (0.0, ""))
		self.assertEqual(q.quote_rate(None, None, None), (0.0, ""))

	def test_sheet_ready(self):
		self.assertEqual(q.sheet_ready(10, 1), [])
		self.assertEqual(len(q.sheet_ready(0, 1)), 1)
		self.assertEqual(len(q.sheet_ready(0, 0)), 2)
