import frappe
from frappe.utils import cint

SORTABLE = {"name", "item_name"}


@frappe.whitelist()
def search_items(search=None, item_group=None, sort="name", direction="asc", start=0, page_length=20):
	"""One page of enabled Items for the Estimate 'Add Component' dialog, plus the total match count."""
	frappe.has_permission("Item", "read", throw=True)
	sort = sort if sort in SORTABLE else "name"
	direction = "desc" if str(direction).lower() == "desc" else "asc"
	filters = {"disabled": 0}
	if item_group:
		filters["item_group"] = item_group
	or_filters = None
	q = (search or "").strip()
	if q:
		if "%" not in q:
			q = "%{0}%".format(q)
		or_filters = [["item_code", "like", q], ["item_name", "like", q]]
	total = len(frappe.get_all("Item", filters=filters, or_filters=or_filters, pluck="name", limit_page_length=0))
	rows = frappe.get_all(
		"Item", filters=filters, or_filters=or_filters,
		fields=["name", "item_name", "item_group", "stock_uom", "image"],
		order_by="{0} {1}".format(sort, direction),
		limit_start=cint(start), limit_page_length=min(cint(page_length) or 20, 100),
	)
	return {"total": total, "rows": rows}
