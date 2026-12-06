import frappe
from frappe.utils import cint

from construction_boq.utils import work_filter

SORTABLE = {"name", "item_name"}


@frappe.whitelist()
def unsuitable_items(material_type=None, product_category=None, profile_system=None):
	"""Item codes that do not fit a Work with this Material Type / Product Category / Profile System."""
	frappe.has_permission("Item", "read", throw=True)
	if not (material_type or product_category or profile_system):
		return []
	systems = frappe.get_all("Profile System", filters={"disabled": 0}, fields=["name", "material_type", "product_category"])
	profiles = frappe.get_all("Profile", filters={"disabled": 0}, fields=["item", "material_type", "profile_system"])
	sets = frappe.get_all("Hardware Set", filters={"disabled": 0}, fields=["name", "profile_system"])
	by_set = {}
	for r in frappe.get_all("Hardware Set Item", filters={"parenttype": "Hardware Set"}, fields=["parent", "item_code"]):
		by_set.setdefault(r.parent, []).append(r.item_code)
	sets = [{"profile_system": h.profile_system, "items": by_set.get(h.name, [])} for h in sets]
	return work_filter.excluded_items(profiles, sets, systems, material_type, product_category, profile_system)


@frappe.whitelist()
def search_items(search=None, item_group=None, sort="name", direction="asc", start=0, page_length=20,
		material_type=None, product_category=None, profile_system=None, profile=None):
	"""One page of enabled Items for the Estimate 'Add Component' dialog, plus the total match count."""
	frappe.has_permission("Item", "read", throw=True)
	sort = sort if sort in SORTABLE else "name"
	direction = "desc" if str(direction).lower() == "desc" else "asc"
	filters = {"disabled": 0}
	out = unsuitable_items(material_type, product_category, profile_system)
	if out:
		filters["name"] = ["not in", out]
	if item_group:
		filters["item_group"] = item_group
	has_profile = frappe.get_meta("Item").has_field("profile")
	if profile and has_profile:
		filters["profile"] = profile
	or_filters = None
	q = (search or "").strip()
	if q:
		if "%" not in q:
			q = "%{0}%".format(q)
		or_filters = [["item_code", "like", q], ["item_name", "like", q]]
	total = len(frappe.get_all("Item", filters=filters, or_filters=or_filters, pluck="name", limit_page_length=0))
	rows = frappe.get_all(
		"Item", filters=filters, or_filters=or_filters,
		fields=["name", "item_name", "item_group", "stock_uom", "image"] + (["profile"] if has_profile else []),
		order_by="{0} {1}".format(sort, direction),
		limit_start=cint(start), limit_page_length=min(cint(page_length) or 20, 100),
	)
	return {"total": total, "rows": rows}
