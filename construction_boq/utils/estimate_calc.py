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


# ---- cost sheet link: a work row can take its price from a Product Costing sheet ----

def costing_net(built_net, qty, costing_price, use_costing):
	"""Net amount of a work row: the cost-sheet price x qty when the row uses it (and has one), else the built-up amount."""
	if use_costing and _num(costing_price) > 0:
		return round_half_up(_num(costing_price) * _num(qty), 3)
	return _num(built_net)


def costing_variance(built_net, qty, costing_price):
	"""How far the built-up unit rate is from the cost sheet price, in % of the cost sheet price (None when it cannot be compared)."""
	q, p = _num(qty), _num(costing_price)
	if not q or p <= 0:
		return None
	return round_half_up((_num(built_net) / q - p) / p * 100, 2)


def exceeds_threshold(variance, threshold):
	"""True when |variance| is above the threshold %. A threshold of 0 (or less) switches the warning off."""
	return variance is not None and _num(threshold) > 0 and abs(variance) > _num(threshold)


def pick_sheet(sheets, revision, tier):
	"""sheets: [{name, price_tier, design_revision, calculated_on, net_price}] of ONE design.
	Returns (sheet or None, stale). Prefers the newest sheet of the tier calculated on the current design revision;
	otherwise falls back to the newest sheet of the tier and marks it stale."""
	ok = sorted((s for s in sheets if s.get("price_tier") == tier and _num(s.get("net_price")) > 0), key=lambda s: str(s.get("calculated_on") or ""), reverse=True)
	for s in ok:
		if s.get("design_revision") == revision:
			return s, False
	return (ok[0], True) if ok else (None, False)
