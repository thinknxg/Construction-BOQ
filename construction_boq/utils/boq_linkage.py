"""
Shared helpers that keep BOQ Item / BOQ Procurement Tracker quantities
in sync with Material Request, Purchase Order, Purchase Receipt,
Purchase Invoice and Stock Entry documents that are tagged against a BOQ
(via the against_boq / against_boq_item custom fields added by install.py).

Every handler below does a full recompute (sum of all currently submitted
documents) rather than an incremental +/- update, so on_submit and
on_cancel are handled identically and correctly by the same code path.
"""
import frappe
from frappe.utils import flt


def _sum_by_boq_item(child_table, parent_table, qty_field, extra_condition=""):
	rows = frappe.db.sql(
		f"""select c.against_boq_item as boq_item, sum(c.{qty_field}) as total_qty
		from `tab{child_table}` c
		inner join `tab{parent_table}` p on p.name = c.parent
		where p.docstatus = 1 and ifnull(c.against_boq_item, '') != '' {extra_condition}
		group by c.against_boq_item""",
		as_dict=True,
	)
	return {r.boq_item: flt(r.total_qty) for r in rows}


def _update_tracker_and_item(boq_item_row, field, value):
	if not boq_item_row:
		return
	boq = frappe.db.get_value("BOQ Item", boq_item_row, "parent")
	if not boq:
		return

	frappe.db.set_value("BOQ Item", boq_item_row, field, value)

	tracker = frappe.db.get_value(
		"BOQ Procurement Tracker", {"boq": boq, "boq_item": boq_item_row}, "name"
	)
	if tracker:
		frappe.db.set_value("BOQ Procurement Tracker", tracker, field, value)

	required = flt(frappe.db.get_value("BOQ Item", boq_item_row, "required_qty"))
	consumed = flt(frappe.db.get_value("BOQ Item", boq_item_row, "consumed_qty"))
	balance = required - consumed
	frappe.db.set_value("BOQ Item", boq_item_row, "balance_qty", balance)
	if tracker:
		frappe.db.set_value("BOQ Procurement Tracker", tracker, "balance_qty", balance)
		frappe.db.set_value("BOQ Procurement Tracker", tracker, "last_updated", frappe.utils.now())


def _rows_with_boq_item(doc):
	return [row for row in doc.get("items", []) if getattr(row, "against_boq_item", None)]


def on_material_request_update(doc, method):
	totals = _sum_by_boq_item("Material Request Item", "Material Request", "qty")
	for row in _rows_with_boq_item(doc):
		_update_tracker_and_item(row.against_boq_item, "requested_qty", totals.get(row.against_boq_item, 0))


def on_purchase_order_update(doc, method):
	totals = _sum_by_boq_item("Purchase Order Item", "Purchase Order", "qty")
	for row in _rows_with_boq_item(doc):
		_update_tracker_and_item(row.against_boq_item, "ordered_qty", totals.get(row.against_boq_item, 0))


def on_purchase_receipt_update(doc, method):
	totals = _sum_by_boq_item("Purchase Receipt Item", "Purchase Receipt", "qty")
	for row in _rows_with_boq_item(doc):
		_update_tracker_and_item(row.against_boq_item, "received_qty", totals.get(row.against_boq_item, 0))


def on_purchase_invoice_update(doc, method):
	# Captures direct billed cost (e.g. subcontract / service lines) that never
	# passes through stock, so BOQ vs Actual can still value it.
	totals = _sum_by_boq_item("Purchase Invoice Item", "Purchase Invoice", "amount")
	for row in _rows_with_boq_item(doc):
		frappe.db.set_value(
			"BOQ Item", row.against_boq_item, "actual_invoiced_amount", totals.get(row.against_boq_item, 0)
		)


def on_stock_entry_update(doc, method):
	# Consumption = outgoing issue against the BOQ (source warehouse set, no target warehouse)
	totals = _sum_by_boq_item(
		"Stock Entry Detail", "Stock Entry", "qty",
		extra_condition="and ifnull(c.t_warehouse,'')='' and ifnull(c.s_warehouse,'')!=''",
	)
	for row in _rows_with_boq_item(doc):
		_update_tracker_and_item(row.against_boq_item, "consumed_qty", totals.get(row.against_boq_item, 0))


# ---- Inherit the BOQ link from the source line (Material Request -> PO -> Receipt -> Invoice) ----
import functools

_BOQ_SOURCES = {
    "Purchase Order": [("material_request_item", "Material Request Item")],
    "Purchase Receipt": [("purchase_order_item", "Purchase Order Item"), ("material_request_item", "Material Request Item")],
    "Purchase Invoice": [("po_detail", "Purchase Order Item"), ("pr_detail", "Purchase Receipt Item")],
    "Stock Entry": [("material_request_item", "Material Request Item")],
}


def _inherit_boq_link(doc):
    for row in doc.get("items", []):
        if getattr(row, "against_boq_item", None):
            continue
        for field, source in _BOQ_SOURCES.get(doc.doctype, []):
            ref = row.get(field)
            if not ref:
                continue
            vals = frappe.db.get_value(source, ref, ["against_boq", "against_boq_item"], as_dict=True)
            if vals and vals.against_boq_item:
                row.against_boq, row.against_boq_item = vals.against_boq, vals.against_boq_item
                row.db_set({"against_boq": vals.against_boq, "against_boq_item": vals.against_boq_item}, update_modified=False)
                break


def _inherit_first(fn):
    @functools.wraps(fn)
    def wrapper(doc, method=None, *args, **kwargs):
        _inherit_boq_link(doc)
        return fn(doc, method, *args, **kwargs)
    return wrapper


for _name in ("on_purchase_order_update", "on_purchase_receipt_update", "on_purchase_invoice_update", "on_stock_entry_update"):
    if _name in globals() and not getattr(globals()[_name], "__wrapped__", None):
        globals()[_name] = _inherit_first(globals()[_name])


def fill_boq_link_stock_entry(doc, method=None):
    """Link Stock Entry lines to the project's submitted BOQ item (matched on item, narrowed by budget head)."""
    for row in doc.get("items", []):
        if row.get("against_boq_item") or not row.get("item_code"):
            continue
        project = row.get("project") or doc.get("project")
        if not project:
            continue
        matches = frappe.db.sql(
            """select i.name, i.parent, i.budget_head from `tabBOQ Item` i
            inner join `tabBOQ` b on b.name = i.parent
            where b.docstatus = 1 and coalesce(nullif(b.sub_project_link, ''), b.project) = %s and i.item_code = %s""",
            (project, row.item_code), as_dict=True)
        if row.get("budget_head"):
            matches = [m for m in matches if m.budget_head == row.budget_head] or matches
        if len(matches) != 1:
            continue
        row.against_boq, row.against_boq_item = matches[0].parent, matches[0].name
        if not row.get("project"):
            row.project = project
        if not row.get("budget_head") and matches[0].budget_head:
            row.budget_head = matches[0].budget_head
