"""Manual site QA for Is Profile? on Item: bench --site <site> execute construction_boq.tests.site_qa_item_profile.run
Everything runs in one transaction that is rolled back at the end, so the site is left as it was."""
import frappe


def _item(code, **kw):
	d = {"doctype": "Item", "item_code": code, "item_name": code, "item_group": "All Item Groups", "stock_uom": "Nos", "is_stock_item": 0}
	d.update(kw)
	return frappe.get_doc(d)


def run():
	res = []
	ok = lambda name, cond, detail="": (res.append((name, bool(cond))), print("PASS" if cond else "FAIL", name, detail))
	mt = frappe.get_all("Material Type", pluck="name", limit=1)
	if not mt:
		mt = [frappe.get_doc({"doctype": "Material Type", "material_type": "QA Aluminium"}).insert().name]
	psys = frappe.db.get_value("Profile System", {"material_type": mt[0]}) or frappe.get_all("Profile System", fields=["name", "material_type"], limit=1)[0]
	if isinstance(psys, dict):
		mt, psys = [psys["material_type"]], psys["name"]
	d = dict(is_profile=1, pf_material_type=mt[0], pf_system=psys, pf_stock_length=6000, pf_weight_per_metre=1.25, pf_cost_per_metre=410, pf_saw_kerf_mm=3)
	frappe.db.savepoint("qa")
	# 1. create
	it = _item("QA-PROF-001", **d).insert()
	ok("Item saved", frappe.db.exists("Item", "QA-PROF-001"))
	p = frappe.db.get_value("Profile", "QA-PROF-001", ["name", "item", "stock_length", "weight_per_metre", "material_type", "profile_system", "description"], as_dict=True)
	ok("Profile created with the same code as the Item Code", p and p.name == "QA-PROF-001")
	ok("Profile details came from the Item", p and p.stock_length == 6000 and p.weight_per_metre == 1.25 and p.profile_system == psys)
	ok("Profile.item links back to the Item", p and p.item == "QA-PROF-001")
	ok("Item.profile links to the Profile", frappe.db.get_value("Item", "QA-PROF-001", "profile") == "QA-PROF-001")
	# 2. edit: load existing details, no duplicate
	it = frappe.get_doc("Item", "QA-PROF-001")
	it.run_method("onload")
	ok("onload fills the Profile details", it.pf_stock_length == 6000 and it.pf_system == psys)
	it.pf_cost_per_metre = 555
	it.save()
	ok("edit updates the same Profile, no duplicate", frappe.db.count("Profile", {"profile_code": "QA-PROF-001"}) == 1 and frappe.db.get_value("Profile", "QA-PROF-001", "cost_per_metre") == 555)
	# 3. unticked -> no Profile
	_item("QA-PLAIN-001", is_profile=0).insert()
	ok("unticked Item creates no Profile", not frappe.db.exists("Profile", "QA-PLAIN-001") and not frappe.db.get_value("Item", "QA-PLAIN-001", "profile"))
	n = frappe.db.count("Profile")
	i2 = _item("QA-PLAIN-002", is_profile=1, pf_system=None)
	try:
		i2.insert(); ok("missing details are refused", False)
	except Exception as e:
		ok("missing Profile details are refused", True, str(e)[:60])
	# 4. failure leaves nothing behind
	bad = _item("QA-BAD-001", **dict(d, pf_stock_length=-5))
	try:
		bad.insert(); ok("bad Profile refused", False)
	except Exception:
		ok("bad Profile is refused and no Item is left behind", not frappe.db.exists("Item", "QA-BAD-001") and not frappe.db.exists("Profile", "QA-BAD-001"))
	wrong = frappe.get_all("Material Type", filters={"name": ["!=", mt[0]]}, pluck="name", limit=1)
	if wrong:
		b2 = _item("QA-BAD-002", **dict(d, pf_material_type=wrong[0]))
		try:
			b2.insert(); ok("system / material mismatch refused", False)
		except Exception:
			ok("system / material mismatch refused with no Item left", not frappe.db.exists("Item", "QA-BAD-002"))
	# 4b. stock length is optional
	_item("QA-NOLEN-001", **dict(d, pf_stock_length=None)).insert()
	ok("a Profile Item can be saved without a stock length", frappe.db.exists("Profile", "QA-NOLEN-001"))
	# 5. existing non-profile item with a Profile link still works
	pi = _item("QA-PLAIN-003", profile="QA-PROF-001").insert()
	ok("a normal Item can still link to a Profile", frappe.db.get_value("Item", "QA-PLAIN-003", "profile") == "QA-PROF-001")
	# 6. profile owned by another item
	try:
		_item("QA-DUP-001", **dict(d, profile="QA-PROF-001")).insert(); ok("different Profile refused", False)
	except Exception:
		ok("a Profile Item cannot point at another Profile", True)
	# 7. untick later: Profile kept, nothing new
	it = frappe.get_doc("Item", "QA-PROF-001")
	it.is_profile = 0
	it.save()
	ok("unticking keeps the existing Profile and creates nothing", frappe.db.exists("Profile", "QA-PROF-001") and frappe.db.count("Profile", {"profile_code": "QA-PROF-001"}) == 1)
	it.is_profile = 1
	it.save()
	# 8. delete the Item: it takes its Profile (not shared with... QA-PLAIN-003 uses it, so refused)
	try:
		frappe.delete_doc("Item", "QA-PROF-001"); ok("delete blocked while another Item uses the Profile", False)
	except Exception:
		ok("delete blocked while another Item uses the Profile", True)
	frappe.delete_doc("Item", "QA-PLAIN-003")
	frappe.delete_doc("Item", "QA-PROF-001")
	ok("deleting a Profile Item removes its Profile", not frappe.db.exists("Profile", "QA-PROF-001"))
	frappe.db.rollback()
	print("item profile QA: {0} passed, {1} failed".format(sum(1 for r in res if r[1]), sum(1 for r in res if not r[1])))
