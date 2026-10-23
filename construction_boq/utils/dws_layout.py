import frappe


def _set(dt, fieldname, **vals):
    name = frappe.db.get_value("Custom Field", {"dt": dt, "fieldname": fieldname})
    if name:
        frappe.db.set_value("Custom Field", name, vals)
    else:
        frappe.get_doc(dict(doctype="Custom Field", dt=dt, fieldname=fieldname, **vals)).insert(ignore_permissions=True)


def setup():
    """Door window schedule header fields on Sales Order, delivery quantities on BOM."""
    _set("Sales Order", "dws_column_break", fieldtype="Column Break", label="", insert_after="delivery_date")
    _set("Sales Order", "job_no", fieldtype="Data", label="Job No", insert_after="dws_column_break", allow_on_submit=1)
    _set("Sales Order", "starting_date", fieldtype="Date", label="Starting Date", insert_after="job_no", allow_on_submit=1)
    _set("Sales Order", "do_no", fieldtype="Data", label="D.O. No", insert_after="starting_date", allow_on_submit=1)
    _set("Sales Order", "ral_colour_1", fieldtype="Data", label="RAL Colour 1", insert_after="do_no", allow_on_submit=1)
    _set("Sales Order", "ral_colour_2", fieldtype="Data", label="RAL Colour 2", insert_after="ral_colour_1", allow_on_submit=1)

    anchor = "column_break_ztxc" if frappe.get_meta("BOM").has_field("column_break_ztxc") else "item"
    _set("BOM", "delivery_frame_qty", fieldtype="Float", label="Delivery Qty - Frame", insert_after=anchor, allow_on_submit=1)
    _set("BOM", "delivery_shutter_qty", fieldtype="Float", label="Delivery Qty - Shutter", insert_after="delivery_frame_qty", allow_on_submit=1)
    _set("BOM", "delivery_glass_qty", fieldtype="Float", label="Delivery Qty - Glass", insert_after="delivery_shutter_qty", allow_on_submit=1)

    _set("Sales Order", "our_ref", fieldtype="Data", label="Our Ref", insert_after="po_no")
    frappe.make_property_setter({"doctype": "BOM", "fieldname": "project", "property": "hidden", "value": 1, "property_type": "Check"})

    frappe.clear_cache(doctype="Sales Order")
    frappe.clear_cache(doctype="BOM")
