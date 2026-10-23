import frappe
from frappe import _


@frappe.whitelist()
def get_bom_status(items):
    """For each item: its active, default, submitted BOM (or None)."""
    out = []
    for item in dict.fromkeys(frappe.parse_json(items) or []):
        bom = frappe.db.get_value("BOM", {"item": item, "is_active": 1, "is_default": 1, "docstatus": 1}, "name")
        out.append({"item_code": item, "bom": bom})
    return out


def link_sales_order(doc, method=None):
    """A Work Order saved with a Project but no Sales Order is linked to the earliest open Sales Order row
    of that project for the same item, so Produced Qty reaches the schedule."""
    if not doc.get("production_item"):
        return
    if doc.get("sales_order"):
        if not doc.get("sales_order_item"):
            row = frappe.get_all("Sales Order Item", filters={"parent": doc.sales_order, "item_code": doc.production_item},
                                 pluck="name", order_by="idx asc", limit=1)
            if row:
                doc.sales_order_item = row[0]
        return
    if not doc.get("project"):
        return
    rows = frappe.db.sql("""
        select soi.name, soi.parent
        from `tabSales Order Item` soi
        join `tabSales Order` so on so.name = soi.parent
        where so.docstatus = 1 and so.status not in ('Closed', 'Stopped', 'Completed')
          and so.project = %s and soi.item_code = %s and soi.qty > ifnull(soi.work_order_qty, 0)
        order by so.transaction_date, so.creation, soi.idx limit 1
    """, (doc.project, doc.production_item), as_dict=True)
    if rows:
        doc.sales_order = rows[0].parent
        doc.sales_order_item = rows[0].name
        frappe.msgprint(_("Linked to Sales Order {0}").format(rows[0].parent), alert=True)
