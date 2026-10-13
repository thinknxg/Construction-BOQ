import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

FIELDS = [("loi", "L.O.I.", "Data"), ("consultant", "Consultant", "Data"),
          ("project_duration", "Project Duration", "Data"), ("project_location", "Project Location", "Data"),
          ]


def setup():
    """Runs after migrate: header fields the Job Order print format uses (skips any that already exist)."""
    meta = frappe.get_meta("Sales Order")
    todo = [{"fieldname": f, "label": l, "fieldtype": t, "insert_after": "po_no"} for f, l, t in FIELDS if not meta.has_field(f)]
    if todo:
        create_custom_fields({"Sales Order": todo}, update=True)
