"""Link between Product Costing sheets and Estimate works rows.

pick_sheet (in estimate_calc, pure) chooses the sheet; find_costing reads the database and is called by the Estimate form
("Costing Prices" button): it returns the selling price per unit (Net Price: after discount, before tax) of the newest
cost sheet for each Product Design and price tier.
"""
import frappe
from frappe import _
from frappe.utils import flt

from construction_boq.utils.estimate_calc import pick_sheet


@frappe.whitelist()
def find_costing(designs, tier):
	"""designs: JSON list of Product Design names. Returns {"threshold": %, "found": {design: {...}}, "missing": [...]}"""
	designs = frappe.parse_json(designs) or []
	if tier not in ("Dealer", "Contractor", "Retail"):
		frappe.throw(_("Choose a price tier"))
	frappe.has_permission("Product Costing", "read", throw=True)
	rev = {d.name: d.revision for d in frappe.get_all("Product Design", filters={"name": ["in", designs or [""]]}, fields=["name", "revision"])}
	by = {}
	for s in frappe.get_all("Product Costing", filters={"product_design": ["in", designs or [""]], "price_tier": tier},
			fields=["name", "product_design", "price_tier", "design_revision", "calculated_on", "net_price"]):
		by.setdefault(s.product_design, []).append(s)
	found, missing = {}, []
	for d in designs:
		s, stale = pick_sheet(by.get(d, []), rev.get(d), tier)
		if s:
			found[d] = {"costing": s["name"], "price": flt(s["net_price"]), "stale": stale}
		else:
			missing.append(d)
	return {"threshold": flt(frappe.db.get_single_value("BOQ Settings", "costing_variance_percent")), "found": found, "missing": missing}
