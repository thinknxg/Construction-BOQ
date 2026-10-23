import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

PANELS = "\nSandwich Panel\nLouver\nKick Plate\nFull Glass\nHalf Glass & Half Panel"


def _missing(doctype, fields):
    meta = frappe.get_meta(doctype)
    return [f for f in fields if not meta.has_field(f["fieldname"])]


def setup():
    """Runs after migrate: fields for the door and window schedule."""
    D = "Data"
    F = "Float"
    soi = [
        {"fieldname": "work_type", "label": "Type", "fieldtype": D, "insert_after": "item_name", "in_list_view": 1},
        {"fieldname": "size_width", "label": "Width (mm)", "fieldtype": F, "insert_after": "work_type", "in_list_view": 1},
        {"fieldname": "size_height", "label": "Height (mm)", "fieldtype": F, "insert_after": "size_width", "in_list_view": 1},
        {"fieldname": "opening_location", "label": "Location", "fieldtype": D, "insert_after": "size_height"},
        {"fieldname": "panel_type", "label": "Panel / Glass Type", "fieldtype": "Select", "options": PANELS, "insert_after": "opening_location"},
        {"fieldname": "delivered_frame_qty", "label": "Delivery Qty - Frame", "fieldtype": F, "insert_after": "panel_type", "allow_on_submit": 1},
        {"fieldname": "delivered_shutter_qty", "label": "Delivery Qty - Shutter", "fieldtype": F, "insert_after": "delivered_frame_qty", "allow_on_submit": 1},
        {"fieldname": "delivered_glass_qty", "label": "Delivery Qty - Glass", "fieldtype": F, "insert_after": "delivered_shutter_qty", "allow_on_submit": 1},
        {"fieldname": "installed_qty", "label": "Installed Qty", "fieldtype": F, "insert_after": "delivered_glass_qty", "allow_on_submit": 1},
        {"fieldname": "installation_finish_date", "label": "Installation Finish Date", "fieldtype": "Date", "insert_after": "installed_qty", "allow_on_submit": 1},
        {"fieldname": "installation_remarks", "label": "Notes & Remarks", "fieldtype": D, "insert_after": "installation_finish_date", "allow_on_submit": 1},
    ]
    qi = [
        {"fieldname": "opening_location", "label": "Location", "fieldtype": D, "insert_after": "size_height"},
        {"fieldname": "panel_type", "label": "Panel / Glass Type", "fieldtype": "Select", "options": PANELS, "insert_after": "opening_location"},
    ]
    so = [
        {"fieldname": "job_no", "label": "Job No", "fieldtype": D, "insert_after": "po_date"},
        {"fieldname": "starting_date", "label": "Starting Date", "fieldtype": "Date", "insert_after": "job_no"},
        {"fieldname": "do_no", "label": "D.O. No", "fieldtype": D, "insert_after": "starting_date"},
        {"fieldname": "ral_colour_1", "label": "RAL Colour 1", "fieldtype": D, "insert_after": "do_no"},
        {"fieldname": "ral_colour_2", "label": "RAL Colour 2", "fieldtype": D, "insert_after": "ral_colour_1"},
    ]
    todo = {}
    for dt, fields in (("Sales Order Item", soi), ("Quotation Item", qi), ("Sales Order", so)):
        m = _missing(dt, fields)
        if m:
            todo[dt] = m
    if todo:
        create_custom_fields(todo, update=True)
    finish_fields()


def finish_fields():
    """Key opening fields show as grid columns by default; opening and header details stay editable after submit."""
    for dt in ("Sales Order Item", "Quotation Item"):
        for fn in ("work_type", "opening_location", "size_width", "size_height", "panel_type"):
            name = "%s-%s" % (dt, fn)
            if frappe.db.exists("Custom Field", name):
                frappe.db.set_value("Custom Field", name, {"in_list_view": 1, "columns": 1})
    for name in ("Sales Order-job_no", "Sales Order-starting_date", "Sales Order-do_no", "Sales Order-ral_colour_1",
                 "Sales Order-ral_colour_2", "Sales Order Item-work_type", "Sales Order Item-opening_location",
                 "Sales Order Item-panel_type", "Sales Order Item-size_width", "Sales Order Item-size_height"):
        if frappe.db.exists("Custom Field", name):
            frappe.db.set_value("Custom Field", name, "allow_on_submit", 1)
    for dt in ("Sales Order", "Sales Order Item", "Quotation", "Quotation Item"):
        frappe.clear_cache(doctype=dt)
