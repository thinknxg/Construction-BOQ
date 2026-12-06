"""python -m unittest construction_boq.tests.test_optional_fields"""
import glob
import json
import os
import unittest

from construction_boq.utils import optional_fields as o

APP = os.path.dirname(os.path.dirname(__file__))


class TestOptionalFields(unittest.TestCase):
	def test_filter(self):
		e = [{"dt": "Payroll Entry", "fieldname": "a"}, {"dt": "Item", "fieldname": "b"}]
		self.assertEqual(o.entries_for({"Item"}, e), [e[1]])

	def test_hrms_doctypes_stay_out_of_the_fixture(self):
		hr = {"Expense Claim", "Expense Claim Detail", "Expense Taxes and Charges", "Leave Encashment", "Payroll Entry"}
		fixture = json.load(open(os.path.join(APP, "fixtures", "custom_field.json")))
		self.assertFalse(hr & {x["dt"] for x in fixture}, "an HRMS doctype in the fixture makes sites without HRMS skip the whole file")
		self.assertTrue({x["dt"] for x in json.load(open(os.path.join(APP, "hrms_custom_fields.json")))} <= hr)
