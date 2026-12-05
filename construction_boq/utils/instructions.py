"""Plain-text shop-floor instructions for a Job Card (pure)."""


def _a(r):
	if r.get("angle_1") or r.get("angle_2"):
		return "{:g}/{:g}".format(r.get("angle_1") or 0, r.get("angle_2") or 0)
	return "-"


def format_instructions(kind, eng, factor=1):
	"""kind: 'Cutting List' | 'Glass List' | 'Hardware List'; factor = quantity of units this card covers."""
	f = factor or 1
	lines = []
	if kind == "Cutting List":
		lines.append("PROFILE | PIECE | LENGTH (mm) | QTY | ANGLES | JOINT")
		for r in eng.get("cutting") or []:
			lines.append("{} | {} | {:g} | {:g} | {} | {}".format(r["profile"], r["piece"], r["length_mm"], r["qty"] * f, _a(r), r.get("joint_type") or "-"))
	elif kind == "Glass List":
		lines.append("PANEL | GLASS | WIDTH (mm) | HEIGHT (mm) | QTY")
		for r in eng.get("glass") or []:
			lines.append("{} | {} | {:g} | {:g} | {:g}".format(r["ref"], r.get("glass_type") or "-", r["width_mm"], r["height_mm"], r["qty"] * f))
	elif kind == "Hardware List":
		lines.append("ITEM | QTY | PANELS")
		for r in eng.get("hardware") or []:
			lines.append("{} | {:g} | {}".format(r["item_code"], r["qty"] * f, r.get("refs") or ""))
	return "\n".join(lines) if len(lines) > 1 else ""
