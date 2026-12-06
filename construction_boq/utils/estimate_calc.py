"""Centralised Estimate calculations.

Pure functions (no database, no frappe import) so they can be unit-tested anywhere and so the
formulas can be mirrored 1:1 by public/js/estimate_enhance.js.

Rounding: ROUND_HALF_UP, applied explicitly to the derived values (Total LM and Perimeter to
2 decimals, auto quantities to 3 decimals). The JS mirror uses the same rule.

Formulas (Width/Height in cm, results in metres):
	Total LM  = ((Width x Qty) + (Height x Qty)) / 100
	Perimeter = (2 x (Width + Height)) / 100            (per item, never multiplied by Qty)
	Fasteners & Gaskets component qty = Total LM of its work title
	Silicone component qty            = Perimeter / 4  (divisor configurable in BOQ Settings)
"""
from decimal import ROUND_HALF_UP, Decimal

LM_PRECISION = 2
PERIMETER_PRECISION = 2
QTY_PRECISION = 3
DEFAULT_PERIMETER_DIVISOR = 4.0


def _num(v):
	try:
		return float(v or 0)
	except (TypeError, ValueError):
		return 0.0


def round_half_up(value, precision):
	q = Decimal(1).scaleb(-precision)
	return float(Decimal(repr(_num(value))).quantize(q, rounding=ROUND_HALF_UP))


def total_lm(width, height, qty):
	return round_half_up(((_num(width) * _num(qty)) + (_num(height) * _num(qty))) / 100, LM_PRECISION)


def perimeter(width, height):
	return round_half_up((2 * (_num(width) + _num(height))) / 100, PERIMETER_PRECISION)


def perimeter_qty(perimeter_m, divisor=DEFAULT_PERIMETER_DIVISOR):
	divisor = _num(divisor) or DEFAULT_PERIMETER_DIVISOR
	return round_half_up(_num(perimeter_m) / divisor, QTY_PRECISION)


def lm_qty(total_lm_m):
	return round_half_up(total_lm_m, QTY_PRECISION)


def component_amount(weight, qty, rate, variant_amount):
	"""Existing Estimate pricing rule: (weight or 1) x qty x (rate + variant_amount)."""
	unit = _num(rate) + _num(variant_amount)
	return (_num(weight) * _num(qty) * unit) if _num(weight) else (_num(qty) * unit)


def unit_rate(net_amount, qty):
	"""Selling rate per item: Net Amount / Qty (0 when there is no quantity)."""
	q = _num(qty)
	return round_half_up(_num(net_amount) / q, 3) if q else 0.0


BASES = ("Total LM", "Perimeter", "Area", "Quantity")


def work_dimensions(works):
	"""works: iterable of dict-likes with work_title/width/height/qty.
	Returns {work_title: {"total_lm", "perimeter", "area", "qty"}}. Rows sharing a work title are summed
	so quantities are never mixed between different work titles. Area is total m2 (W x H x Qty)."""
	out = {}
	for w in works:
		title = w.get("work_title")
		if not title:
			continue
		d = out.setdefault(title, {"total_lm": 0.0, "perimeter": 0.0, "area": 0.0, "qty": 0.0})
		d["total_lm"] = round_half_up(d["total_lm"] + total_lm(w.get("width"), w.get("height"), w.get("qty")), LM_PRECISION)
		d["perimeter"] = round_half_up(d["perimeter"] + perimeter(w.get("width"), w.get("height")), PERIMETER_PRECISION)
		d["area"] = round_half_up(d["area"] + _num(w.get("width")) * _num(w.get("height")) * _num(w.get("qty")) / 10000, 3)
		d["qty"] = round_half_up(d["qty"] + _num(w.get("qty")), QTY_PRECISION)
	return out


def rule_qty(basis, dim, divisor=1, multiplier=1):
	"""Qty = basis value / divisor x multiplier. dim is one entry of work_dimensions()."""
	key = {"Total LM": "total_lm", "Perimeter": "perimeter", "Area": "area", "Quantity": "qty"}.get(basis)
	if key is None:
		return None
	return round_half_up(_num(dim.get(key)) / (_num(divisor) or 1) * (_num(multiplier) or 1), QTY_PRECISION)


def auto_component_qty(item_group, work_title, dims, rules):
	"""rules: {item_group: {"basis", "divisor", "multiplier"}} (Estimate Quantity Rule rows from BOQ Settings).
	Returns the automatic qty for a component, or None when its Item Group has no rule."""
	d = dims.get(work_title)
	r = (rules or {}).get(item_group)
	if d is None or not item_group or not r:
		return None
	return rule_qty(r.get("basis"), d, r.get("divisor"), r.get("multiplier"))
