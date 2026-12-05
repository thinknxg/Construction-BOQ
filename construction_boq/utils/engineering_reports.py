import frappe
from frappe import _

from construction_boq.utils import engineering as eng

COLS = {
	"cutting": [
		("work_title", _("Work Title"), "Link", "Item", 140), ("design", _("Design"), "Link", "Product Design", 110),
		("profile", _("Profile"), "Link", "Profile", 120), ("piece", _("Piece"), "Data", None, 150), ("component_type", _("Component"), "Data", None, 100),
		("length_mm", _("Cutting Length (mm)"), "Float", None, 120), ("qty", _("Qty"), "Int", None, 70),
		("angle_1", _("Angle 1"), "Float", None, 70), ("angle_2", _("Angle 2"), "Float", None, 70), ("joint_type", _("Joint"), "Data", None, 90),
		("refs", _("Panels"), "Data", None, 160)],
	"glass": [
		("work_title", _("Work Title"), "Link", "Item", 140), ("design", _("Design"), "Link", "Product Design", 110), ("ref", _("Panel"), "Data", None, 70),
		("glass_type", _("Glass Type"), "Link", "Glass Type", 140), ("opening_type", _("Opening"), "Data", None, 110),
		("width_mm", _("Width (mm)"), "Float", None, 100), ("height_mm", _("Height (mm)"), "Float", None, 100),
		("qty", _("Qty"), "Int", None, 70), ("area_m2", _("Area (m²)"), "Float", None, 90)],
	"hardware": [
		("work_title", _("Work Title"), "Link", "Item", 140), ("design", _("Design"), "Link", "Product Design", 110),
		("item_code", _("Item"), "Link", "Item", 160), ("qty", _("Qty"), "Int", None, 70), ("refs", _("Panels"), "Data", None, 180)],
	"consumption": [
		("profile", _("Profile"), "Link", "Profile", 140), ("pieces", _("Pieces"), "Int", None, 80), ("cut_length_m", _("Cut Length (m)"), "Float", None, 110),
		("kerf_allowance_m", _("Kerf + Allowance (m)"), "Float", None, 130), ("waste_percent", _("Waste %"), "Percent", None, 80),
		("required_m", _("Required (m)"), "Float", None, 110), ("stock_length_m", _("Stock Length (m)"), "Float", None, 110), ("bars", _("Bars (indicative)"), "Int", None, 110)],
}


def run(kind, filters):
	filters = frappe._dict(filters or {})
	columns = [{"fieldname": f, "label": l, "fieldtype": t, "options": o, "width": w} for f, l, t, o, w in COLS[kind]]
	if not filters.product_design and not filters.estimate:
		return columns, []
	if filters.product_design and filters.estimate:
		frappe.throw(_("Choose either a Product Design or an Estimate, not both"))
	data = eng.get_engineering(filters.product_design, filters.estimate)
	rows = data["consumption" if kind == "consumption" else kind]
	if filters.product_design:
		rows = [dict(r, design=filters.product_design) for r in rows]
	return columns, rows
