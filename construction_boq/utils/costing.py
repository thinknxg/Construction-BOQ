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


# --------------------------------------------------------------------------- cost split (Phase 2 leftovers)
BASES = ("Per Unit", "Per m2 Area", "Per m Perimeter", "Per Panel")
TIERS = ("Dealer", "Contractor", "Retail")


def pick_pricing_rule(rules, tier, material_type=None, product_category=None):
	"""rules: [{"name","price_tier","material_type","product_category","disabled"}].
	Most specific enabled rule for the tier wins: material + category > material > category > general."""
	best, best_score = None, -1
	for r in rules:
		if r.get("disabled") or r.get("price_tier") != tier:
			continue
		m, c = r.get("material_type") or None, r.get("product_category") or None
		if m and m != material_type or c and c != product_category:
			continue
		score = (2 if m else 0) + (1 if c else 0)
		if score > best_score:
			best, best_score = r, score
	return best


def fabrication_cost(rules, material_type, product_category, metrics):
	"""rules: [{"basis","rate","material_type","product_category","opening_type","rule_name","disabled"}].
	metrics: {"area_m2","perimeter_m","panels","panels_by_opening": {opening_type: n}} for ONE unit.
	Returns (total, [{"rule","basis","quantity","rate","amount"}])."""
	lines, total = [], 0.0
	for r in rules:
		if r.get("disabled"):
			continue
		if r.get("material_type") and r["material_type"] != material_type:
			continue
		if r.get("product_category") and r["product_category"] != product_category:
			continue
		basis = r.get("basis")
		if basis not in BASES:
			raise CostingError("Fabrication rule {0}: unknown basis {1}".format(r.get("rule_name"), basis))
		if basis == "Per Unit":
			q = 1.0
		elif basis == "Per m2 Area":
			q = metrics.get("area_m2") or 0.0
		elif basis == "Per m Perimeter":
			q = metrics.get("perimeter_m") or 0.0
		else:
			q = float((metrics.get("panels_by_opening") or {}).get(r["opening_type"], 0)) if r.get("opening_type") else float(metrics.get("panels") or 0)
		if not q:
			continue
		amount = rnd(q * (r.get("rate") or 0), 2)
		total += amount
		lines.append({"rule": r.get("rule_name"), "basis": basis, "quantity": rnd(q, 3), "rate": r.get("rate") or 0, "amount": amount})
	return rnd(total, 2), lines


def surcharges(records):
	"""Combine Colour / Surface Treatment records [{surcharge_type, surcharge_percent, surcharge_amount}] into (percent, amount per unit)."""
	pct = amt = 0.0
	for r in records:
		if not r:
			continue
		if (r.get("surcharge_type") or "Percent") == "Amount":
			amt += r.get("surcharge_amount") or 0
		else:
			pct += r.get("surcharge_percent") or 0
	return pct, amt


def breakdown(priced_rows, labour=0.0, fabrication=0.0, installation_rate_per_m2=0.0, installation_fixed=0.0, area_m2=0.0,
		colour_surcharge_percent=0.0, wastage_percent=0.0, overhead_percent=0.0, margin_percent=0.0,
		discount_percent=0.0, tax_percent=0.0, qty=1, coating_amount=0.0):
	"""Full cost and price of ONE unit and of `qty` units, split into:
	material, wastage (% of material), coating (colour surcharge % of profile rows), labour, fabrication, installation,
	overhead (% of the sum), margin (% of cost), discount (% of price) and tax (% of the discounted price).
	Percentages must be 0 or more; nothing is defaulted."""
	for name, v in (("colour surcharge", colour_surcharge_percent), ("wastage", wastage_percent), ("overhead", overhead_percent),
			("margin", margin_percent), ("discount", discount_percent), ("tax", tax_percent)):
		if v is None or v < 0:
			raise CostingError("{0} % cannot be negative".format(name.capitalize()))
	if discount_percent > 100:
		raise CostingError("Discount % cannot exceed 100")
	for name, v in (("labour", labour), ("fabrication", fabrication), ("installation rate", installation_rate_per_m2), ("installation", installation_fixed)):
		if (v or 0) < 0:
			raise CostingError("{0} cannot be negative".format(name.capitalize()))
	material = rnd(sum(r["amount"] for r in priced_rows), 2)
	profile = sum(r["amount"] for r in priced_rows if str(r.get("source", "")).startswith("Profile"))
	wastage = rnd(material * wastage_percent / 100.0, 2)
	if (coating_amount or 0) < 0:
		raise CostingError("Surcharge amount cannot be negative")
	coating = rnd(profile * colour_surcharge_percent / 100.0 + (coating_amount or 0), 2)
	installation = rnd((area_m2 or 0) * (installation_rate_per_m2 or 0) + (installation_fixed or 0), 2)
	subtotal = rnd(material + wastage + coating + (labour or 0) + (fabrication or 0) + installation, 2)
	overhead = rnd(subtotal * overhead_percent / 100.0, 2)
	cost = rnd(subtotal + overhead, 2)
	margin = rnd(cost * margin_percent / 100.0, 2)
	price_before = rnd(cost + margin, 2)
	discount = rnd(price_before * discount_percent / 100.0, 2)
	net = rnd(price_before - discount, 2)
	tax = rnd(net * tax_percent / 100.0, 2)
	unit_price = rnd(net + tax, 2)
	return {"material": material, "wastage": wastage, "coating": coating, "labour": rnd(labour or 0, 2), "fabrication": rnd(fabrication or 0, 2),
		"installation": installation, "subtotal": subtotal, "overhead": overhead, "unit_cost": cost, "margin": margin,
		"price_before_discount": price_before, "discount": discount, "net_price": net, "tax": tax, "unit_price": unit_price,
		"qty": qty, "total_cost": rnd(cost * qty, 2), "total_net": rnd(net * qty, 2), "total_tax": rnd(tax * qty, 2), "total_price": rnd(unit_price * qty, 2)}


def design_metrics(width_cm, height_cm, panel_openings):
	"""Metrics of ONE unit for fabrication / installation rules. panel_openings: opening type of each panel (None = unset)."""
	w, h = (width_cm or 0), (height_cm or 0)
	by = {}
	for o in panel_openings:
		if o:
			by[o] = by.get(o, 0) + 1
	return {"area_m2": rnd(w * h / 10000.0, 4), "perimeter_m": rnd(2 * (w + h) / 100.0, 3), "panels": len(list(panel_openings)), "panels_by_opening": by}
