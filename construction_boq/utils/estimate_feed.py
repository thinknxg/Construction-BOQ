"""Feed engineering quantities back into Estimate components (pure).

Each Work linked to a Product Design has a bill of materials per unit (profiles, glass, hardware, spacers, film, gaskets,
edge service items). The Estimate component rows of that Work become that quantity x the Work quantity. A component row
that took its quantity from engineering carries engineering_qty = 1: later runs update or remove it, while rows typed by
hand (even for the same item) are never touched.
"""


def plan(components, work_title, bom_rows, work_qty, replace=True):
	"""components: existing rows [{"name","item_code","work_title","qty","engineering_qty"}] (any work);
	bom_rows: [{"item_code","qty","uom"}] for ONE unit. Returns
		{"update": [(name, qty)], "add": [{"item_code","qty","uom"}], "remove": [name], "kept_manual": [item_code]}"""
	wanted = {}
	for r in bom_rows:
		wanted[r["item_code"]] = {"item_code": r["item_code"], "qty": round(r["qty"] * work_qty, 3), "uom": r.get("uom")}
	mine = [c for c in components if c.get("work_title") == work_title]
	out = {"update": [], "add": [], "remove": [], "kept_manual": []}
	seen = set()
	for c in mine:
		code = c.get("item_code")
		if c.get("engineering_qty"):
			if code in wanted and code not in seen:
				out["update"].append((c["name"], wanted[code]["qty"]))
				seen.add(code)
			elif replace:
				out["remove"].append(c["name"])
		elif code in wanted:
			out["kept_manual"].append(code)
			seen.add(code)
	for code, w in wanted.items():
		if code not in seen:
			out["add"].append(w)
	return out
