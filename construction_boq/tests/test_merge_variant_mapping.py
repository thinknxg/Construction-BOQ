import importlib.util, os, sys, types, unittest

# the patch imports frappe at module level: stub it so the pure mapping function can be tested without a site
for n in ("frappe", "frappe.utils"):
	sys.modules.setdefault(n, types.ModuleType(n))
sys.modules["frappe.utils"].flt = getattr(sys.modules["frappe.utils"], "flt", float)
sys.modules["frappe.utils"].now = getattr(sys.modules["frappe.utils"], "now", lambda: "")
_p = os.path.join(os.path.dirname(__file__), "..", "patches", "merge_variant_into_colour.py")
_s = importlib.util.spec_from_file_location("mvic", _p)
m = importlib.util.module_from_spec(_s); _s.loader.exec_module(m)


class TestMapping(unittest.TestCase):
	def test_existing_colour_reused_case_insensitively(self):
		out, create = m.mapping([{"name": "Silver Coating", "amount": 5}, {"name": "Polish", "amount": 2}], ["silver coating"])
		self.assertEqual(out, {"Silver Coating": "silver coating", "Polish": "Polish"})
		self.assertEqual([v["name"] for v in create], ["Polish"])

	def test_nothing_to_create_when_all_match(self):
		self.assertEqual(m.mapping([{"name": "A", "amount": 0}], ["A"]), ({"A": "A"}, []))
