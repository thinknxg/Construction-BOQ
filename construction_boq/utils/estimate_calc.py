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


def work_dimensions(works):
	"""works: iterable of dict-likes with work_title/width/height/qty.
	Returns {work_title: {"total_lm": x, "perimeter": y}}. Rows sharing a work title are summed
	so quantities are never mixed between different work titles."""
	out = {}
	for w in works:
		title = w.get("work_title")
		if not title:
			continue
		d = out.setdefault(title, {"total_lm": 0.0, "perimeter": 0.0})
		d["total_lm"] = round_half_up(d["total_lm"] + total_lm(w.get("width"), w.get("height"), w.get("qty")), LM_PRECISION)
		d["perimeter"] = round_half_up(d["perimeter"] + perimeter(w.get("width"), w.get("height")), PERIMETER_PRECISION)
	return out


def auto_component_qty(item_group, work_title, dims, lm_group, perimeter_group, divisor=DEFAULT_PERIMETER_DIVISOR):
	"""Return the automatic qty for a component, or None when the component is not auto-driven."""
	d = dims.get(work_title)
	if d is None or not item_group:
		return None
	if lm_group and item_group == lm_group:
		return lm_qty(d["total_lm"])
	if perimeter_group and item_group == perimeter_group:
		return perimeter_qty(d["perimeter"], divisor)
	return None
