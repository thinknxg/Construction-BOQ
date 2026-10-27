import frappe
from frappe.utils import flt, nowdate


@frappe.whitelist()
def get_item_rate(item_code, price_list=None):
    """Selling rate for an item: Item Price (preferred list, then any valid), else Item standard rate."""
    if not item_code:
        return None
    price_list = price_list or frappe.db.get_single_value("Selling Settings", "selling_price_list")
    rows = frappe.db.sql("""
        select price_list_rate, price_list from `tabItem Price`
        where item_code = %(item)s and selling = 1
          and (valid_from is null or valid_from <= %(today)s)
          and (valid_upto is null or valid_upto >= %(today)s)
        order by (price_list = %(pl)s) desc, ifnull(valid_from, '1900-01-01') desc, modified desc
        limit 1
    """, {"item": item_code, "today": nowdate(), "pl": price_list}, as_dict=True)
    if rows:
        return {"rate": flt(rows[0].price_list_rate), "source": "Item Price: " + rows[0].price_list}
    std = frappe.db.get_value("Item", item_code, "standard_rate")
    if std:
        return {"rate": flt(std), "source": "Item standard rate"}
    return None
