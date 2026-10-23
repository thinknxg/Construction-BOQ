import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.utils import flt


def setup():
    """Runs after migrate: Length / Weight(kg/m) / Total Weight on BOM Item (same fields as the BOQ item)."""
    create_custom_fields({"BOM Item": [
        {"fieldname": "length", "label": "Length", "fieldtype": "Float", "insert_after": "qty", "in_list_view": 1},
        {"fieldname": "weightkgm", "label": "Weight(kg/m)", "fieldtype": "Float", "insert_after": "length", "in_list_view": 1},
        {"fieldname": "total_weight", "label": "Total Weight", "fieldtype": "Float", "insert_after": "weightkgm", "read_only": 1, "in_list_view": 1},
    ]}, update=True)
    # Weight(kg/m) comes from the Item's Weight Per Unit (Inventory tab); only fills when empty
    if frappe.get_meta("Item").has_field("weight_per_unit"):
        create_custom_fields({"BOM Item": [{
            "fieldname": "weightkgm", "label": "Weight(kg/m)", "fieldtype": "Float", "insert_after": "length",
            "fetch_from": "item_code.weight_per_unit", "fetch_if_empty": 1,
        }]}, update=True)


def set_total_weight(doc, method=None):
    for row in doc.get("items") or []:
        if flt(row.get("length")) and flt(row.get("weightkgm")):
            row.total_weight = flt(row.length) * flt(row.weightkgm) * flt(row.qty)
        else:
            row.total_weight = 0


def setup_size():
    """Width (mm) / Height (mm) on BOM Item: entry only, used in print formats, not in any calculation."""
    create_custom_fields({"BOM Item": [
        {"fieldname": "width", "label": "Width (mm)", "fieldtype": "Float", "insert_after": "total_weight", "in_list_view": 1},
        {"fieldname": "height", "label": "Height (mm)", "fieldtype": "Float", "insert_after": "width", "in_list_view": 1},
    ]}, update=True)
