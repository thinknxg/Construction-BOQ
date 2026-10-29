import frappe
from frappe.utils import flt

ITEM_CODE = "Estimate Work"


def ensure_item():
    name = frappe.db.get_value("Item", {"item_name": ITEM_CODE}, order_by="creation asc")
    if name:
        return name
    group = "Services" if frappe.db.exists("Item Group", "Services") else frappe.db.get_value("Item Group", {"is_group": 0}, "name")
    vals = {
        "doctype": "Item", "item_code": ITEM_CODE, "item_name": ITEM_CODE, "item_group": group,
        "stock_uom": "Nos", "is_stock_item": 0, "is_sales_item": 1, "is_purchase_item": 0,
        "description": "Work total from an Estimate",
    }
    meta = frappe.get_meta("Item")
    if frappe.db.get_single_value("Stock Settings", "item_naming_by") == "Naming Series" and meta.has_field("naming_series"):
        df = meta.get_field("naming_series")
        opts = [o for o in (df.options or "").split("\n") if o]
        series = df.default or (opts[0] if opts else None)
        if series:
            vals["naming_series"] = series
    return frappe.get_doc(vals).insert(ignore_permissions=True).name


def setup():
    if not frappe.db.exists("Custom Field", "Quotation-estimate"):
        frappe.get_doc({
            "doctype": "Custom Field", "dt": "Quotation", "fieldname": "estimate", "label": "Estimate",
            "fieldtype": "Link", "options": "Estimate", "insert_after": "party_name", "no_copy": 1,
        }).insert(ignore_permissions=True)
    for _dt in ("Stock Settings", "Selling Settings"):
        if frappe.get_meta(_dt).has_field("auto_insert_price_list_rate_if_missing"):
            frappe.db.set_single_value(_dt, "auto_insert_price_list_rate_if_missing", 0)
    for n in frappe.get_all("Item Price", filters={"item_code": ITEM_CODE}, pluck="name"):
        frappe.delete_doc("Item Price", n, ignore_permissions=True)
    try:
        ensure_item()
    except Exception:
        frappe.log_error(title="estimate work item not created")


@frappe.whitelist()
def make_quotation(source_name, target_doc=None):
    est = frappe.get_doc("Estimate", source_name)
    item = ensure_item()
    q = frappe.new_doc("Quotation")
    q.estimate = est.name
    q.quotation_to = "Customer"
    q.company = frappe.db.get_single_value("Global Defaults", "default_company") or frappe.defaults.get_user_default("Company")
    for w in est.works:
        rate = flt(w.mat_price)
        qty = flt(w.get("qty")) or 1
        q.append("items", {
            "item_code": item, "item_name": w.work_title or item, "description": w.work_title or item,
            "qty": qty, "uom": "Nos", "price_list_rate": rate, "rate": rate, "work_type": w.work_title,
        })
    return q
