import frappe
from frappe import _
from frappe.utils import escape_html, flt, formatdate, strip_html

PANELS = [("sandwich", "Sandwich Panel", "Sandwich panel"), ("louver", "Louver", "Louver"), ("kick", "Kick Plate", "Kick Plate"),
          ("full_glass", "Full Glass", "Full Glass"), ("half", "Half Glass & Half Panel", "Half Glass & Half Panel")]


def execute(filters=None):
    filters = frappe._dict(filters or {})
    columns = get_columns(filters)
    if not filters.project:
        return columns, []

    cond = " and so.name = %(sales_order)s" if filters.get("sales_order") else ""
    rows = frappe.db.sql("""
        select so.name as sales_order, so.customer_name, so.customer, so.job_no, so.starting_date, so.do_no,
               so.ral_colour_1, so.ral_colour_2, so.transaction_date as order_date,
               soi.idx, soi.item_code, soi.work_type, soi.item_name, soi.description, soi.opening_location, soi.size_width, soi.size_height,
               soi.qty, soi.panel_type, soi.delivery_date, soi.produced_qty, soi.delivered_qty,
               soi.delivered_frame_qty, soi.delivered_shutter_qty, soi.delivered_glass_qty,
               soi.installed_qty, soi.installation_finish_date, soi.installation_remarks
        from `tabSales Order Item` soi
        join `tabSales Order` so on so.name = soi.parent
        where so.docstatus = 1 and so.project = %(project)s {cond}
        order by so.transaction_date, so.name, soi.idx
    """.format(cond=cond), filters, as_dict=True)

    boms = {}
    for bm in frappe.db.sql("""
        select item, delivery_frame_qty, delivery_shutter_qty, delivery_glass_qty from `tabBOM`
        where bom_project = %(project)s and is_active = 1 and docstatus < 2 order by modified asc
    """, filters, as_dict=True):
        boms[bm.item] = bm

    data = []
    for r in rows:
        installed, qty = flt(r.installed_qty), flt(r.qty)
        status = "Completed" if qty and installed >= qty else ("In Progress" if installed > 0 else "Not Started")
        if filters.get("status") and filters.status != status:
            continue
        row = {
            "sno": len(data) + 1, "sales_order": r.sales_order, "work_type": r.work_type,
            "description": strip_html(r.description or "") or r.item_name, "location": r.opening_location,
            "width": r.size_width or None, "height": r.size_height or None, "qty": qty,
            "order_date": r.order_date, "delivery_date": r.delivery_date,
            "dq_frame": boms.get(r.item_code, {}).get("delivery_frame_qty") or r.delivered_frame_qty or None,
            "dq_shutter": boms.get(r.item_code, {}).get("delivery_shutter_qty") or r.delivered_shutter_qty or None,
            "dq_glass": boms.get(r.item_code, {}).get("delivery_glass_qty") or r.delivered_glass_qty or None,
            "finish_date": r.installation_finish_date,
            "customer_name": r.customer_name or r.customer, "ral_colour_1": r.ral_colour_1, "ral_colour_2": r.ral_colour_2,
            "job_no": r.job_no, "starting_date": r.starting_date, "do_no": r.do_no,
            "remarks": r.installation_remarks or ("COMPLETED" if status == "Completed" else ""),
            "produced_qty": r.produced_qty, "delivered_qty": r.delivered_qty, "installed_qty": installed, "status": status,
        }
        for key, value, _label in PANELS:
            row[key] = "X" if r.panel_type == value else ""
        row.update({"h_contractor": r.customer_name, "h_project": filters.project, "h_job_no": r.job_no,
                    "h_start": r.starting_date, "h_do": r.do_no, "h_ral1": r.ral_colour_1,
                    "h_ral2": r.ral_colour_2, "h_date": r.order_date})
        data.append(row)

    return columns, data, header_message(rows, filters)


def header_message(rows, filters):
    if not rows:
        return None

    def uniq(key):
        return ", ".join(dict.fromkeys(escape_html(str(r[key])) for r in rows if r.get(key)))

    dates = ", ".join(dict.fromkeys(formatdate(r.order_date, "dd.MM.yyyy") for r in rows if r.order_date))
    start = ", ".join(dict.fromkeys(formatdate(r.starting_date, "dd.MM.yyyy") for r in rows if r.starting_date))
    return (
        "<div style='font-weight:bold; line-height:1.6'>"
        "Contractor : {contractor}<br>"
        "Project: {project} &nbsp;|&nbsp; RAL Colour: {ral1} &nbsp;|&nbsp; RAL Colour: {ral2}<br>"
        "Job No. : {job} &nbsp;|&nbsp; Starting Date : {start} &nbsp;|&nbsp; D.O. No: {do} &nbsp;|&nbsp; Date: {date}"
        "</div>"
    ).format(contractor=uniq("customer_name"), project=escape_html(filters.project), ral1=uniq("ral_colour_1"),
             ral2=uniq("ral_colour_2"), job=uniq("job_no"), start=start, do=uniq("do_no"), date=dates)


def get_columns(filters):
    cols = [
        {"label": _("S.No"), "fieldname": "sno", "fieldtype": "Int", "width": 50},
        {"label": _("Type"), "fieldname": "work_type", "fieldtype": "Data", "width": 90},
        {"label": _("Description"), "fieldname": "description", "fieldtype": "Data", "width": 280},
        {"label": _("Location"), "fieldname": "location", "fieldtype": "Data", "width": 130},
        {"label": _("Width"), "fieldname": "width", "fieldtype": "Float", "width": 70},
        {"label": _("Height"), "fieldname": "height", "fieldtype": "Float", "width": 70},
        {"label": _("Qty (Nos.)"), "fieldname": "qty", "fieldtype": "Float", "width": 80},
    ]
    for key, _value, label in PANELS:
        cols.append({"label": _(label), "fieldname": key, "fieldtype": "Data", "width": 90})
    cols += [
        {"label": _("Order Date"), "fieldname": "order_date", "fieldtype": "Date", "width": 95},
        {"label": _("Delivery Date"), "fieldname": "delivery_date", "fieldtype": "Date", "width": 95},
        {"label": _("Delivery Quantity For Frame"), "fieldname": "dq_frame", "fieldtype": "Float", "width": 110},
        {"label": _("Delivery Quantity For Shutter"), "fieldname": "dq_shutter", "fieldtype": "Float", "width": 110},
        {"label": _("Delivery Quantity For Glass"), "fieldname": "dq_glass", "fieldtype": "Float", "width": 110},
        {"label": _("Installation Finish Date"), "fieldname": "finish_date", "fieldtype": "Date", "width": 115},
        {"label": _("Notes & Remarks"), "fieldname": "remarks", "fieldtype": "Data", "width": 150},
    ]
    if filters.get("show_progress"):
        cols += [
            {"label": _("Sales Order"), "fieldname": "sales_order", "fieldtype": "Link", "options": "Sales Order", "width": 130},
            {"label": _("Produced Qty"), "fieldname": "produced_qty", "fieldtype": "Float", "width": 95},
            {"label": _("Delivered Qty"), "fieldname": "delivered_qty", "fieldtype": "Float", "width": 95},
            {"label": _("Installed Qty"), "fieldname": "installed_qty", "fieldtype": "Float", "width": 95},
            {"label": _("Installation Status"), "fieldname": "status", "fieldtype": "Data", "width": 115},
        ]
    return cols
