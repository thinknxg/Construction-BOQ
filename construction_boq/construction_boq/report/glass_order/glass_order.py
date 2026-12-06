import frappe
from frappe import _
from frappe.utils import cint

from construction_boq.utils import engineering, glass_order, procurement

COLUMNS = [
	{"fieldname": "glass_type", "label": _("Glass Type"), "fieldtype": "Link", "options": "Glass Type", "width": 170},
	{"fieldname": "thickness_mm", "label": _("Thickness (mm)"), "fieldtype": "Float", "width": 100},
	{"fieldname": "width_mm", "label": _("Width (mm)"), "fieldtype": "Float", "width": 100},
	{"fieldname": "height_mm", "label": _("Height (mm)"), "fieldtype": "Float", "width": 100},
	{"fieldname": "qty", "label": _("Panes"), "fieldtype": "Int", "width": 70},
	{"fieldname": "area_m2", "label": _("Net Area (m2)"), "fieldtype": "Float", "precision": 3, "width": 110},
	{"fieldname": "wastage_percent", "label": _("Wastage %"), "fieldtype": "Percent", "width": 90},
	{"fieldname": "order_area_m2", "label": _("Order Area (m2)"), "fieldtype": "Float", "precision": 3, "width": 120},
	{"fieldname": "processing_charge", "label": _("Processing"), "fieldtype": "Currency", "width": 100},
	{"fieldname": "supplier", "label": _("Supplier"), "fieldtype": "Link", "options": "Supplier", "width": 140},
]


def _glass_rows(f):
	given = [k for k in ("estimate", "sales_order", "product_design") if f.get(k)]
	if len(given) != 1:
		frappe.throw(_("Choose exactly one of Estimate, Sales Order or Product Design"))
	if f.estimate:
		frappe.has_permission("Estimate", "read", f.estimate, throw=True)
		return _panes(engineering.estimate_engineering(f.estimate))
	if f.sales_order:
		frappe.has_permission("Sales Order", "read", f.sales_order, throw=True)
		pairs = procurement._design_qty_pairs("Sales Order", f.sales_order)
	else:
		frappe.has_permission("Product Design", "read", f.product_design, throw=True)
		pairs = [(f.product_design, max(cint(f.units), 1))]
	rows, cache = [], {}
	for design, n in pairs:
		e = cache.get(design) or cache.setdefault(design, engineering.design_engineering(design))
		rows += _panes(dict(e, glazing=engineering.glazing.scale(e["glazing"], n)))
	return rows


def _panes(eng):
	"""Glass to order: an insulating or laminated unit is ordered as its panes (component glass types), cut to the unit size."""
	return [{"glass_type": p["glass_type"], "width_mm": p["width_mm"], "height_mm": p["height_mm"], "qty": p["qty"], "area_m2": p["area_m2"]} for p in eng["glazing"]["panes"]]


def execute(filters=None):
	f = frappe._dict(filters or {})
	rows = _glass_rows(f)
	names = {r["glass_type"] for r in rows if r.get("glass_type")}
	types = {g.name: g for g in frappe.get_all("Glass Type", filters={"name": ["in", list(names) or [""]]},
		fields=["name", "thickness_mm", "wastage_percent", "processing_charge_per_sqm", "supplier"])}
	data = glass_order.summarise(rows, types)
	if any(r["glass_type"] == glass_order.NO_TYPE for r in data):
		frappe.msgprint(_("Some panels have no Glass Type: choose one on the Product Design so they can be ordered."), indicator="orange", alert=True)
	return COLUMNS, data
