import json
import os

import frappe


def apply():
    """Give users the table column layouts shipped in grid_layouts.json, only where they have none saved."""
    path = frappe.get_app_path("construction_boq", "grid_layouts.json")
    if not os.path.exists(path):
        return
    layouts = json.load(open(path))
    users = frappe.get_all("User", filters={"enabled": 1, "user_type": "System User", "name": ["!=", "Guest"]}, pluck="name")
    for dt, tables in layouts.items():
        if not frappe.db.exists("DocType", dt):
            continue
        for user in users:
            row = frappe.db.sql("select data from `__UserSettings` where user = %s and doctype = %s", (user, dt))
            data = json.loads(row[0][0] or "{}") if row else {}
            grid = data.setdefault("GridView", {})
            changed = False
            for child, cols in tables.items():
                if child not in grid:
                    grid[child] = cols
                    changed = True
            if not changed:
                continue
            payload = json.dumps(data)
            if row:
                frappe.db.sql("update `__UserSettings` set data = %s where user = %s and doctype = %s", (payload, user, dt))
            else:
                frappe.db.sql("insert into `__UserSettings` (user, doctype, data) values (%s, %s, %s)", (user, dt, payload))
            try:
                frappe.cache.hdel("_user_settings", "{0}::{1}".format(dt, user))
            except Exception:
                pass
