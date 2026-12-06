"""Per-operation time tracking (pure): actual time on Job Cards against the planned time of the Fabrication Route.

Work is measured from the time logs, so a Job Card worked by several people is split correctly. Planned time of a log is the card's
planned minutes per unit x the quantity that log completed. Efficiency = planned / actual (100% = on plan, above is faster).
Cards with no time log yet are counted as open and contribute nothing to the times.
"""
from datetime import datetime

GROUPS = ("Operation", "Workstation", "Employee", "Work Order", "Product Design", "Day", "Month")


def _num(v):
	try:
		return float(v or 0)
	except (TypeError, ValueError):
		return 0.0


def _minutes(log):
	m = _num(log.get("time_in_mins"))
	if m:
		return m
	a, b = log.get("from_time"), log.get("to_time")
	if a and b:
		a = a if isinstance(a, datetime) else datetime.fromisoformat(str(a))
		b = b if isinstance(b, datetime) else datetime.fromisoformat(str(b))
		return max((b - a).total_seconds() / 60.0, 0.0)
	return 0.0


def log_rows(cards):
	"""cards: [{name, work_order, operation, workstation, product_design, for_quantity, time_required, logs: [{employee, from_time, to_time, time_in_mins, completed_qty}]}]
	-> one row per log with its planned minutes."""
	rows = []
	for c in cards:
		qty = _num(c.get("for_quantity"))
		per_unit = _num(c.get("time_required")) / qty if qty else 0.0
		for lg in c.get("logs") or []:
			done = _num(lg.get("completed_qty"))
			start = lg.get("from_time")
			day = str(start)[:10] if start else ""
			rows.append({"card": c["name"], "work_order": c.get("work_order"), "operation": c.get("operation"), "workstation": c.get("workstation"),
				"product_design": c.get("product_design"), "employee": lg.get("employee") or c.get("employee") or "", "day": day, "month": day[:7],
				"actual_mins": _minutes(lg), "qty": done, "planned_mins": per_unit * done})
	return rows


def group(rows, by):
	key = {"Operation": "operation", "Workstation": "workstation", "Employee": "employee", "Work Order": "work_order", "Product Design": "product_design",
		"Day": "day", "Month": "month"}.get(by)
	if key is None:
		raise ValueError("Group by one of: " + ", ".join(GROUPS))
	acc = {}
	for r in rows:
		k = r.get(key) or "(none)"
		a = acc.setdefault(k, {"group": k, "cards": set(), "actual_mins": 0.0, "planned_mins": 0.0, "qty": 0.0, "logs": 0})
		a["cards"].add(r["card"])
		a["actual_mins"] += r["actual_mins"]
		a["planned_mins"] += r["planned_mins"]
		a["qty"] += r["qty"]
		a["logs"] += 1
	out = []
	for a in acc.values():
		out.append(dict(a, cards=len(a["cards"]), actual_mins=round(a["actual_mins"], 1), planned_mins=round(a["planned_mins"], 1), qty=round(a["qty"], 3),
			variance_mins=round(a["actual_mins"] - a["planned_mins"], 1), mins_per_unit=round(a["actual_mins"] / a["qty"], 2) if a["qty"] else None,
			efficiency_percent=round(a["planned_mins"] / a["actual_mins"] * 100, 1) if a["actual_mins"] and a["planned_mins"] else None))
	return sorted(out, key=(lambda x: x["group"]) if by in ("Day", "Month") else (lambda x: -x["actual_mins"]))


def summary(rows, cards):
	actual = sum(r["actual_mins"] for r in rows)
	planned = sum(r["planned_mins"] for r in rows)
	open_cards = sum(1 for c in cards if not c.get("logs"))
	return {"actual_hours": round(actual / 60.0, 2), "planned_hours": round(planned / 60.0, 2), "variance_hours": round((actual - planned) / 60.0, 2),
		"efficiency_percent": round(planned / actual * 100, 1) if actual and planned else None, "cards": len(cards), "open_cards": open_cards}
