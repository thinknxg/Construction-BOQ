"""Cost and selling price of ONE unit of a Product Design (pure; no database).

Rates are never read from Valuation Rate. price_rows() takes explicit rates (from a Price List, or a Profile's own
cost per metre) and reports every item that has none, instead of guessing.
"""
from construction_boq.utils.estimate_calc import round_half_up as rnd


class CostingError(ValueError):
	pass


def price_rows(rows, list_prices, fallback_prices=None):
	"""rows: [{"item_code","qty","uom","source"}]; list_prices/fallback_prices: {item_code: rate}.
	Returns (priced_rows, missing_item_codes). A Price List rate wins over the fallback."""
	fb = fallback_prices or {}
	out, missing = [], []
	for r in rows:
		code = r["item_code"]
		if list_prices.get(code) is not None:
			rate, src = list_prices[code], "Price List"
		elif fb.get(code) is not None:
			rate, src = fb[code], "Profile Cost"
		else:
			missing.append(code)
			continue
		out.append(dict(r, rate=rate, rate_source=src, amount=rnd(r["qty"] * rate, 2)))
	return out, missing


def labour_cost(operations):
	"""operations: [{"time_in_mins","hour_rate"}] -> cost per unit."""
	return rnd(sum((o.get("time_in_mins") or 0) / 60.0 * (o.get("hour_rate") or 0) for o in operations), 2)


def cost_sheet(priced_rows, labour=0.0, colour_surcharge_percent=0.0, overhead_percent=0.0, margin_percent=0.0, qty=1):
	"""Totals for one unit and for `qty` units. Colour surcharge applies to profile rows only."""
	for name, v in (("colour surcharge", colour_surcharge_percent), ("overhead", overhead_percent), ("margin", margin_percent)):
		if v is None or v < 0:
			raise CostingError("{0} % cannot be negative".format(name.capitalize()))
	material = rnd(sum(r["amount"] for r in priced_rows), 2)
	profile = sum(r["amount"] for r in priced_rows if str(r.get("source", "")).startswith("Profile"))
	surcharge = rnd(profile * colour_surcharge_percent / 100.0, 2)
	subtotal = rnd(material + surcharge + labour, 2)
	overhead = rnd(subtotal * overhead_percent / 100.0, 2)
	cost = rnd(subtotal + overhead, 2)
	margin = rnd(cost * margin_percent / 100.0, 2)
	unit_price = rnd(cost + margin, 2)
	return {"material": material, "colour_surcharge": surcharge, "labour": rnd(labour, 2), "subtotal": subtotal, "overhead": overhead,
		"unit_cost": cost, "margin": margin, "unit_price": unit_price, "qty": qty, "total_cost": rnd(cost * qty, 2), "total_price": rnd(unit_price * qty, 2)}
