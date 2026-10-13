import frappe

DOCTYPES = {"Material Request", "Purchase Order", "Purchase Receipt", "Purchase Invoice",
            "Stock Entry", "Delivery Note", "Sales Invoice", "BOQ"}
TABLES = {"BOQ": "boq_items"}


@frappe.whitelist()
def get_item_budget_head(item_code, company=None):
    """Default Budget Head from the item's Item Defaults (the company's row first, then any row)."""
    if not item_code or not frappe.db.has_column("Item Default", "budget_head"):
        return None
    head = None
    if company:
        head = frappe.db.get_value(
            "Item Default", {"parent": item_code, "parenttype": "Item", "company": company}, "budget_head")
    return head or frappe.db.get_value(
        "Item Default", {"parent": item_code, "parenttype": "Item", "budget_head": ["!=", ""]}, "budget_head")


def default_budget_head(doc, method=None):
    """Fill a blank row Budget Head from the item's Item Defaults (BOQ-linked rows are left to the BOQ)."""
    if doc.doctype not in DOCTYPES or doc.docstatus != 0:
        return
    company = doc.get("company")
    for row in doc.get(TABLES.get(doc.doctype, "items")) or []:
        if row.get("budget_head") or row.get("against_boq_item") or not row.get("item_code"):
            continue
        head = get_item_budget_head(row.item_code, company)
        if head:
            row.budget_head = head
