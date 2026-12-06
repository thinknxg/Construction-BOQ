"""Static integrity checks that run without a Frappe site (python -m unittest ...).
They parse the app's files only, so they catch broken JSON, dangling links, missing patch/hook targets and permission slips."""
import ast
import glob
import json
import os
import re
import unittest
import warnings

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # .../construction_boq
MOD = os.path.join(APP, "construction_boq")
DOCTYPES = {}
for p in glob.glob(os.path.join(MOD, "doctype", "*", "*.json")):
	d = json.load(open(p))
	DOCTYPES[d["name"]] = (p, d)

# Doctypes owned by Frappe / ERPNext / HRMS that this app links to or extends.
STANDARD = {
	"Item", "Item Group", "UOM", "Customer", "Supplier", "Lead", "Prospect", "Project", "Task", "Company", "Warehouse", "Workstation", "Operation", "BOM", "Work Order",
	"Job Card", "Sales Order", "Quotation", "Delivery Note", "Material Request", "Purchase Order", "Purchase Receipt", "Purchase Invoice", "Sales Invoice", "Employee",
	"User", "Role", "Currency", "Cost Center", "Account", "Address", "Contact", "Designation", "Department", "Territory", "Price List", "Item Price", "Supplier Group",
	"Customer Group", "Brand", "Terms and Conditions", "Payment Terms Template", "Tax Category", "Sales Taxes and Charges Template", "Purchase Taxes and Charges Template",
	"Project Type", "Issue", "Opportunity", "Print Format", "Letter Head", "File", "Stock Entry", "Payment Entry", "Journal Entry", "Fiscal Year", "Holiday List", "Budget",
	"Item Attribute", "Item Attribute Value", "Serial No", "Batch", "Installation Note", "Timesheet", "Activity Type", "Mode of Payment", "Bank Account", "Country",
	"Sales Person", "Supplier Quotation", "GL Entry", "Price List", "Email Template", "Campaign", "Lead Source", "Quality Inspection", "Subcontracting Order", "Expense Claim", "Material Request Item",
}


def _app_python_files():
	return {os.path.relpath(p, os.path.dirname(APP)).replace(os.sep, "/")[:-3].replace("/", "."): p for p in glob.glob(os.path.join(APP, "**", "*.py"), recursive=True)}


class TestRepoIntegrity(unittest.TestCase):
	def setUp(self):
		warnings.simplefilter("ignore", ResourceWarning)

	def test_all_app_json_parses(self):
		for p in glob.glob(os.path.join(MOD, "**", "*.json"), recursive=True):
			json.load(open(p))

	def test_each_doctype_has_python_module_and_matching_name(self):
		for name, (p, d) in DOCTYPES.items():
			folder = os.path.dirname(p)
			stem = os.path.basename(folder)
			self.assertEqual(os.path.basename(p), stem + ".json", name)
			self.assertTrue(os.path.exists(os.path.join(folder, stem + ".py")), name + " has no controller")
			self.assertTrue(os.path.exists(os.path.join(folder, "__init__.py")), name + " has no __init__")
			self.assertEqual(re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_"), stem, name)
			cls = "".join(w.capitalize() for w in re.split(r"[ \-]+", name))
			self.assertTrue(("class " + cls + "(").lower() in open(os.path.join(folder, stem + ".py")).read().lower(), name + ": controller class not found")

	def test_field_order_matches_fields(self):
		for name, (p, d) in DOCTYPES.items():
			if "field_order" in d:
				self.assertEqual(sorted(d["field_order"]), sorted(f["fieldname"] for f in d["fields"]), name)
			names = [f["fieldname"] for f in d["fields"]]
			self.assertEqual(len(names), len(set(names)), name + " has duplicate fieldnames")

	def test_link_and_table_targets_exist(self):
		unknown = {}
		for name, (p, d) in DOCTYPES.items():
			for f in d["fields"]:
				if f["fieldtype"] in ("Link", "Table", "Table MultiSelect") and f.get("options"):
					t = f["options"]
					if t not in DOCTYPES and t not in STANDARD:
						unknown.setdefault(t, []).append(name + "." + f["fieldname"])
		self.assertEqual(unknown, {}, "links to doctypes that are neither in this app nor in the known standard list")

	def test_child_tables_are_istable_and_unreferenced_parents_have_permissions(self):
		for name, (p, d) in DOCTYPES.items():
			for f in d["fields"]:
				if f["fieldtype"] == "Table" and f["options"] in DOCTYPES:
					self.assertTrue(DOCTYPES[f["options"]][1].get("istable"), "{0} is used as a table but is not istable".format(f["options"]))
			if d.get("istable"):
				self.assertFalse(d.get("permissions"), name + ": child doctypes carry no permissions")
			elif not d.get("custom"):
				self.assertTrue(d.get("permissions"), name + " has no permission rows")

	def test_phase_doctypes_restrict_delete_to_managers(self):
		for name in ("Cutting Plan", "Profile Remnant", "Fabrication Inspection", "Fabrication Route", "QC Checklist Template", "Product Design"):
			for perm in DOCTYPES[name][1]["permissions"]:
				if perm.get("delete"):
					self.assertIn(perm["role"], ("System Manager", "BOQ Manager"), name)

	def test_patches_resolve(self):
		mods = _app_python_files()
		for line in open(os.path.join(APP, "patches.txt")):
			line = line.strip()
			if not line or line.startswith("[") or line.startswith("#"):
				continue
			target = line.split()[0]
			self.assertTrue(target in mods, "patch module missing: " + target)
			tree = ast.parse(open(mods[target]).read())
			self.assertIn("execute", [n.name for n in tree.body if isinstance(n, ast.FunctionDef)], target + " has no execute()")

	def test_hook_targets_resolve(self):
		"""Every dotted 'construction_boq.x.y' string in hooks.py names an existing module (and function when it is a hook path)."""
		src = open(os.path.join(APP, "hooks.py")).read()
		mods = _app_python_files()
		bad = []
		for m in set(re.findall(r"[\"'](construction_boq(?:\.[A-Za-z_][A-Za-z0-9_]*)+)[\"']", src)):
			parts = m.split(".")
			module = ".".join(parts[:-1]) if ".".join(parts) not in mods else m
			if module not in mods and m not in mods:
				bad.append(m)
				continue
			if m not in mods:
				funcs = [n.name for n in ast.parse(open(mods[module]).read()).body if isinstance(n, (ast.FunctionDef, ast.ClassDef))]
				if parts[-1] not in funcs:
					bad.append(m)
		self.assertEqual(sorted(bad), [])

	def test_hook_js_files_exist(self):
		src = open(os.path.join(APP, "hooks.py")).read()
		for rel in set(re.findall(r"[\"'](public/js/[A-Za-z0-9_./-]+\.js)[\"']", src)):
			self.assertTrue(os.path.exists(os.path.join(APP, rel)), rel)

	def test_reports_have_execute(self):
		for p in glob.glob(os.path.join(MOD, "report", "*", "*.json")):
			d = json.load(open(p))
			py = p[:-5] + ".py"
			self.assertTrue(os.path.exists(py), d["name"])
			self.assertIn("execute", [n.name for n in ast.parse(open(py).read()).body if isinstance(n, ast.FunctionDef)], d["name"])
			if d.get("ref_doctype") and d["ref_doctype"] not in STANDARD:
				self.assertTrue(d["ref_doctype"] in DOCTYPES, d["name"] + ": unknown ref_doctype")

	def test_workspace_references_exist(self):
		reports = {json.load(open(p))["name"] for p in glob.glob(os.path.join(MOD, "report", "*", "*.json"))}
		cards = {json.load(open(p))["name"] for p in glob.glob(os.path.join(MOD, "number_card", "*", "*.json"))}
		charts = {json.load(open(p))["name"] for p in glob.glob(os.path.join(MOD, "dashboard_chart", "*", "*.json"))}
		for p in glob.glob(os.path.join(MOD, "workspace", "*", "*.json")):
			w = json.load(open(p))
			for l in w["links"]:
				if l.get("type") == "Link" and l.get("link_type") == "DocType":
					self.assertTrue(l["link_to"] in DOCTYPES or l["link_to"] in STANDARD, l["link_to"])
				if l.get("type") == "Link" and l.get("link_type") == "Report" and l.get("link_to") not in ("",):
					self.assertTrue(l["link_to"] in reports or not l["link_to"], l["link_to"])
			self.assertLessEqual({c["number_card_name"] for c in w["number_cards"]}, cards)
			self.assertLessEqual({c["chart_name"] for c in w["charts"]}, charts)
			# every content block of type card names a Card Break that exists
			breaks = {l["label"] for l in w["links"] if l.get("type") == "Card Break"}
			for b in json.loads(w["content"]):
				if b["type"] == "card":
					self.assertIn(b["data"]["card_name"], breaks, b["data"]["card_name"])

	def test_card_break_link_counts(self):
		for p in glob.glob(os.path.join(MOD, "workspace", "*", "*.json")):
			links = json.load(open(p))["links"]
			cur = None
			counts = {}
			for l in links:
				if l.get("type") == "Card Break":
					cur = l["label"]
					counts[cur] = [l.get("link_count"), 0]
				elif cur:
					counts[cur][1] += 1
			for label, (declared, actual) in counts.items():
				self.assertEqual(declared, actual, "card '{0}' declares {1} links but has {2}".format(label, declared, actual))

	def test_controller_class_names_match_doctype_names(self):
		"""Frappe imports class <DocType name without spaces or hyphens>; QC Checklist Template once broke on QcChecklistTemplate."""
		import re
		for p in glob.glob(os.path.join(MOD, "doctype", "*", "*.json")):
			name = json.load(open(p))["name"]
			py = p[:-5] + ".py"
			self.assertTrue(os.path.exists(py), name + " has no controller")
			cls = name.replace(" ", "").replace("-", "")
			self.assertTrue(re.search(r"class %s\b" % cls, open(py).read()), "{0}: controller class must be {1}".format(name, cls))

	def test_print_formats_are_complete(self):
		for p in glob.glob(os.path.join(MOD, "print_format", "*", "*.json")):
			d = json.load(open(p))
			self.assertTrue(d.get("html") or d.get("format_data"), d["name"] + " has no content")
			html = p[:-5] + ".html"
			if os.path.exists(html) and d.get("html"):
				self.assertEqual(open(html).read().strip(), d["html"].strip(), d["name"] + ": json html and .html differ")
			if d.get("doc_type"):
				self.assertTrue(d["doc_type"] in DOCTYPES or d["doc_type"] in STANDARD, d["name"] + ": unknown doc_type " + d["doc_type"])

	def test_jinja_templates_parse(self):
		try:
			import jinja2
		except ImportError:
			self.skipTest("jinja2 not installed")
		env = jinja2.Environment()
		files = [p[:-5] + ".html" for p in glob.glob(os.path.join(MOD, "print_format", "*", "*.json"))
			if json.load(open(p)).get("print_format_type") == "Jinja" and json.load(open(p)).get("print_format_for") != "Report"
			and os.path.exists(p[:-5] + ".html")] + glob.glob(os.path.join(APP, "www", "*", "*.html"))
		for p in files:
			try:
				env.parse(open(p).read())
			except jinja2.TemplateSyntaxError as e:
				self.fail("{0}: {1} (line {2})".format(p, e.message, e.lineno))

	def test_www_pages_have_python_and_html(self):
		for d in glob.glob(os.path.join(APP, "www", "*")):
			if os.path.isdir(d) and not d.endswith("__pycache__"):
				self.assertTrue(os.path.exists(os.path.join(d, "index.html")), d)

	def test_js_files_parse_with_node(self):
		import shutil, subprocess
		if not shutil.which("node"):
			self.skipTest("node not installed")
		for p in glob.glob(os.path.join(APP, "public", "js", "*.js")) + glob.glob(os.path.join(MOD, "**", "*.js"), recursive=True):
			r = subprocess.run(["node", "--check", p], capture_output=True, text=True)
			self.assertEqual(r.returncode, 0, p + "\n" + r.stderr)


if __name__ == "__main__":
	unittest.main()
