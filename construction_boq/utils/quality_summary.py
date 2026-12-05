"""Fabrication quality aggregation (pure)."""


def summarise(inspections):
	"""inspections: [{"product_design","status","inspected_qty","rejected_qty"}] -> one row per design, plus a Total row."""
	acc = {}
	for i in inspections:
		a = acc.setdefault(i.get("product_design") or "", {"product_design": i.get("product_design") or "", "inspections": 0, "passed": 0, "failed": 0, "open": 0, "inspected_qty": 0.0, "rejected_qty": 0.0})
		a["inspections"] += 1
		a[{"Passed": "passed", "Failed": "failed"}.get(i["status"], "open")] += 1
		a["inspected_qty"] += i.get("inspected_qty") or 0
		a["rejected_qty"] += i.get("rejected_qty") or 0
	rows = sorted(acc.values(), key=lambda r: r["product_design"])
	total = {"product_design": "Total", **{k: sum(r[k] for r in rows) for k in ("inspections", "passed", "failed", "open", "inspected_qty", "rejected_qty")}}
	for r in rows + [total]:
		r["rejection_percent"] = round(r["rejected_qty"] / r["inspected_qty"] * 100, 2) if r["inspected_qty"] else 0
	return rows + ([total] if rows else [])
