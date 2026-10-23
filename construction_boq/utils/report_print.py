import frappe


def set_default():
    """The report's PDF opens with the sheet layout by default (a migrate resets the report, so it is set again here)."""
    if not frappe.get_meta("Report").has_field("default_print_format"):
        return
    if frappe.db.exists("Report", "Door Window Schedule") and frappe.db.exists("Print Format", "Door Window Schedule Sheet"):
        frappe.db.set_value("Report", "Door Window Schedule", "default_print_format", "Door Window Schedule Sheet")
