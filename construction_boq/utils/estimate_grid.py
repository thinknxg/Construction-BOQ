import json
import frappe

WORKS = ['type', 'work_title', 'item_name', 'profile_image', 'width', 'height', 'area', 'qty', 'total_lm', 'perimeter', 'mat_price', 'labour_qty', 'labour_rate', 'labour', 'transport_qty', 'transport_rate', 'transport', 'misc', 'total_mat', 'oh_percent', 'profit_percent', 'net_amount', 'unit_rate', 'amount', 'work_status']
COMPS = ['work_title', 'item_group', 'item_code', 'item_name', 'weight', 'qty', 'uom', 'rate', 'variant', 'variant_amount', 'amount']


def _cols(names):
    return [{"fieldname": n, "columns": 2, "sticky": 0} for n in names]


def apply():
    """Runs after every migrate: sets the Estimate table column layouts for all users."""
    layouts = {"Estimate Component": _cols(COMPS), "Estimate Work": _cols(WORKS)}
    users = frappe.get_all("User", filters={"enabled": 1, "user_type": "System User"}, pluck="name")
    cache = frappe.cache() if callable(frappe.cache) else frappe.cache
    for user in users:
        row = frappe.db.sql("select data from `__UserSettings` where user = %s and doctype = 'Estimate'", (user,))
        data = json.loads(row[0][0]) if row and row[0][0] else {}
        data.setdefault("GridView", {}).update(layouts)
        if row:
            frappe.db.sql("update `__UserSettings` set data = %s where user = %s and doctype = 'Estimate'", (json.dumps(data), user))
        else:
            frappe.db.sql("insert into `__UserSettings` (user, doctype, data) values (%s, 'Estimate', %s)", (user, json.dumps(data)))
        try:
            cache.hdel("_user_settings", "Estimate::" + user)
        except Exception:
            pass
    frappe.db.commit()
