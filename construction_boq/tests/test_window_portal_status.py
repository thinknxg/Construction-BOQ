"""order_status is pure; importing the module needs frappe, so stub it for the unit run."""
import sys
import types
import unittest


class TestStatus(unittest.TestCase):
	def setUp(self):
		for name in ("frappe", "construction_boq.utils.portal"):
			self._saved = getattr(self, "_saved", {})
			self._saved[name] = sys.modules.get(name)
		fr = types.ModuleType("frappe")
		fr._ = lambda s: s
		fr.whitelist = lambda f=None, **k: f if f else (lambda g: g)
		fr.session = types.SimpleNamespace(user="x")
		sys.modules["frappe"] = fr
		po = types.ModuleType("construction_boq.utils.portal")
		po.get_customer_for_user = lambda u: None
		sys.modules["construction_boq.utils.portal"] = po
		sys.modules.pop("construction_boq.utils.window_portal", None)
		from construction_boq.utils import window_portal
		self.m = window_portal

	def tearDown(self):
		for k, v in self._saved.items():
			if v is None:
				sys.modules.pop(k, None)
			else:
				sys.modules[k] = v
		sys.modules.pop("construction_boq.utils.window_portal", None)

	def test_progress(self):
		s = self.m.order_status
		self.assertEqual(s({}, [], ""), "Order confirmed")
		self.assertEqual(s({}, ["In Process", "Completed"], ""), "In production")
		self.assertEqual(s({}, ["Completed", "Completed"], ""), "Ready for dispatch")
		self.assertEqual(s({"per_delivered": 100}, ["Completed"], ""), "Delivered")
		self.assertEqual(s({"per_delivered": 100}, [], "Installed"), "Installed")


if __name__ == "__main__":
	unittest.main()
