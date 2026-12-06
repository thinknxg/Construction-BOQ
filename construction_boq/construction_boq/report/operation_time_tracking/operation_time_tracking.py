import frappe
from frappe import _
from frappe.utils import add_days, getdate, nowdate

from construction_boq.utils import op_time

COLUMNS = [
	{"fieldname": "group", "label": _("Group"), "fieldtype": "Data", "width": 170},
	{"fieldname": "cards", "label": _("Job Cards"), "fieldtype": "Int", "width": 80},
	{"fieldname": "qty", "label": _("Qty Done"), "fieldtype": "Float", "width": 90},
	{"fieldname": "actual_mins", "label": _("Actual (min)"), "fieldtype": "Float", "width": 100},
	{"fieldname": "planned_mins", "label": _("Planned (min)"), "fieldtype": "Float", "width": 105},
	{"fieldname": "variance_mins", "label": _("Over / Under (min)"), "fieldtype": "Float", "width": 120},
	{"fieldname": "mins_per_unit", "label": _("Min per Unit"), "fieldtype": "Float", "width": 100},
	{"fieldname": "efficiency_percent", "label": _("Efficiency %"), "fieldtype": "Percent", "width": 100},
]


def load_cards(f):
	cond = {"docstatus": ["<", 2]}
	for k in ("company", "operation", "workstation", "work_order"):
		if f.get(k):
			cond[k] = f[k]
	if f.product_design:
		cond["product_design"] = f.product_design
	cards = frappe.get_all("Job Card", filters=cond, fields=["name", "work_order", "operation", "workstation", "product_design", "for_quantity", "time_required"])
	by = {c.name: dict(c, logs=[]) for c in cards}
	if not by:
		return []
	start, end = getdate(f.from_date), getdate(f.to_date)
	for lg in frappe.get_all("Job Card Time Log", filters={"parent": ["in", list(by)], "parenttype": "Job Card"},
			fields=["parent", "employee", "from_time", "to_time", "time_in_mins", "completed_qty"]):
		if lg.from_time and not (start <= getdate(lg.from_time) <= end):
			continue
		by[lg.parent]["logs"].append(lg)
	return list(by.values())


def execute(filters=None):
	f = frappe._dict(filters or {})
	f.to_date = f.to_date or nowdate()
	f.from_date = f.from_date or add_days(f.to_date, -30)
	group_by = f.group_by or "Operation"
	cards = load_cards(f)
	timed = [c for c in cards if c["logs"]]
	rows = op_time.log_rows(timed)
	data = op_time.group(rows, group_by)
	s = op_time.summary(rows, cards)
	chart = None
	if data:
		top = data[:15]
		chart = {"data": {"labels": [d["group"] for d in top], "datasets": [{"name": _("Actual (min)"), "values": [d["actual_mins"] for d in top]},
			{"name": _("Planned (min)"), "values": [d["planned_mins"] for d in top]}]}, "type": "bar", "colors": ["#e2a03f", "#5e64ff"]}
	summary = [
		{"value": s["actual_hours"], "label": _("Actual Hours"), "datatype": "Float", "indicator": "Blue"},
		{"value": s["planned_hours"], "label": _("Planned Hours"), "datatype": "Float", "indicator": "Grey"},
		{"value": s["variance_hours"], "label": _("Over / Under (h)"), "datatype": "Float", "indicator": "Red" if s["variance_hours"] > 0 else "Green"},
		{"value": s["efficiency_percent"] if s["efficiency_percent"] is not None else 0, "label": _("Efficiency %"), "datatype": "Percent",
			"indicator": "Green" if (s["efficiency_percent"] or 0) >= 100 else "Orange"},
		{"value": s["open_cards"], "label": _("Job Cards with no time logged"), "datatype": "Int", "indicator": "Orange" if s["open_cards"] else "Grey"},
	]
	return COLUMNS, data, None, chart, summary
