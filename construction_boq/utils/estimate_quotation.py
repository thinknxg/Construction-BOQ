import frappe
from frappe.utils import cint, flt

from construction_boq.utils.quote_source import quote_rate, sheet_ready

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
    if not frappe.db.exists("Custom Field", "Quotation-product_costing"):
        frappe.get_doc({
            "doctype": "Custom Field", "dt": "Quotation", "fieldname": "product_costing", "label": "Product Costing",
            "fieldtype": "Link", "options": "Product Costing", "insert_after": "estimate", "no_copy": 1, "read_only": 1,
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


def _size(est, work_title):
    for c in est.components:
        if c.work_title == work_title and (flt(c.get("width")) or flt(c.get("height"))):
            return flt(c.get("width")), flt(c.get("height"))
    return 0, 0


@frappe.whitelist()
def make_quotation(source_name, target_doc=None):
    est = frappe.get_doc("Estimate", source_name)
    shared = ensure_item()
    q = frappe.new_doc("Quotation")
    q.estimate = est.name
    from construction_boq.utils.lead_flow import party_for_estimate
    q.quotation_to, q.party_name = party_for_estimate(est)
    q.lead = est.get("lead")
    q.project_title = est.get("project_title")
    q.company = frappe.db.get_single_value("Global Defaults", "default_company") or frappe.defaults.get_user_default("Company") \
        or frappe.db.get_value("Company", {}, "name")
    for w in est.works:
        has_item = bool(w.work_title) and bool(frappe.db.exists("Item", w.work_title))
        code = w.work_title if has_item else shared
        info = frappe.db.get_value("Item", code, ["item_name", "stock_uom"], as_dict=True) if has_item else None
        label = (info.item_name if info else w.work_title) or code
        # A work that uses its cost sheet price quotes that price; other works keep the existing material-price rule.
        rate, _src = quote_rate(w.get("use_costing_rate"), flt(w.get("costing_price")), flt(w.mat_price))
        qty = flt(w.get("qty")) or 1
        q.append("items", {
            "item_code": code, "item_name": label, "description": label,
            "qty": qty, "uom": (info.stock_uom if info else "Nos"),
            "price_list_rate": rate, "rate": rate, "work_type": label,
            "size_width": flt(w.get("width")), "size_height": flt(w.get("height")),
            "product_design": w.get("product_design"),
        })
    return q


@frappe.whitelist()
def make_quotation_from_costing(source_name, target_doc=None):
    """Product Costing as the source of truth: one quotation line at the sheet's Net Price per unit. Customer is chosen on the Quotation."""
    pc = frappe.get_doc("Product Costing", source_name)
    problems = sheet_ready(flt(pc.net_price), cint(pc.qty))
    if problems:
        frappe.throw("<br>".join(problems))
    dsn = frappe.db.get_value("Product Design", pc.product_design, ["design_title", "status"], as_dict=True)
    code = ensure_item()
    label = (dsn.design_title if dsn and dsn.get("design_title") else pc.product_design)
    q = frappe.new_doc("Quotation")
    q.product_costing = pc.name
    q.quotation_to = "Customer"
    q.company = frappe.db.get_single_value("Global Defaults", "default_company") or frappe.defaults.get_user_default("Company") \
        or frappe.db.get_value("Company", {}, "name")
    q.append("items", {"item_code": code, "item_name": label, "description": label, "qty": cint(pc.qty), "uom": "Nos",
        "price_list_rate": flt(pc.net_price), "rate": flt(pc.net_price), "work_type": label, "product_design": pc.product_design})
    return q


@frappe.whitelist()
def work_item_query(doctype, txt, searchfield, start, page_len, filters):
    f = frappe.parse_json(filters) if isinstance(filters, str) else filters
    if not isinstance(f, dict):
        f = {}
    cond = ""
    codes = ("",)
    if "codes" in f:
        cond = " and name in %(codes)s"
        codes = tuple(f["codes"]) or ("",)
    else:
        cond = " and item_group = 'Finished Goods'"
    return frappe.db.sql("""
        select name, item_name from `tabItem`
        where disabled = 0 and is_sales_item = 1 and (name like %(t)s or item_name like %(t)s)""" + cond + """
        order by name limit %(s)s, %(l)s
    """, {"t": "%{}%".format(txt or ""), "s": cint(start), "l": cint(page_len), "codes": codes})
