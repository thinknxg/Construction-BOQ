import unittest
from unittest import mock

try:
	from construction_boq.utils import sales_flow
except ImportError:                                   # plain python without the framework: runs under bench only
	raise unittest.SkipTest("needs the framework (run with bench run-tests)")


class TestWorkOrderWarehouses(unittest.TestCase):
	def test_company_defaults_win(self):
		with mock.patch.object(sales_flow.frappe.db, "get_value", return_value=("WIP", "FG")):
			self.assertEqual(sales_flow.work_order_warehouses("C"), ("WIP", "FG"))

	def test_manufacturing_settings_fill_the_gaps(self):
		ms = {"default_wip_warehouse": "MS-WIP", "default_fg_warehouse": "MS-FG"}
		with mock.patch.object(sales_flow.frappe.db, "get_value", return_value=("WIP", None)), \
				mock.patch.object(sales_flow.frappe, "get_single", return_value=mock.Mock(get=lambda k: ms[k])):
			self.assertEqual(sales_flow.work_order_warehouses("C"), ("WIP", "MS-FG"))
