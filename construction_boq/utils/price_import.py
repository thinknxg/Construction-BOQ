"""Supplier / selling price import into standard Item Price records (pure; no database).

The Price List is chosen when importing, not stored in the file. One row per price:
item_code, rate (required); uom, valid_from, valid_upto, supplier, min_qty (optional).
A price is identified by item + UOM + valid-from date: the same triple already in the Price List follows the
duplicate policy (update the rate / skip / stop with an error). Dates: YYYY-MM-DD, DD/MM/YYYY or DD-MM-YYYY
(Excel date cells are read as dates); day comes before month.
"""
import datetime
import re

from construction_boq.utils import catalogue_core as core

REQUIRED = ["item_code", "rate"]
OPTIONAL = ["uom", "valid_from", "valid_upto", "supplier", "min_qty"]
ALIASES = {"item": "item_code", "code": "item_code", "price": "rate", "price_list_rate": "rate", "unit": "uom", "stock_uom": "uom",
	"from": "valid_from", "valid_from_date": "valid_from", "to": "valid_upto", "valid_to": "valid_upto", "valid_until": "valid_upto",
	"minimum_qty": "min_qty", "min_quantity": "min_qty"}


def parse(text):
	return core.parse_text(text, REQUIRED, OPTIONAL, ALIASES)


def parse_date(value):
	"""'' -> None; returns an ISO date string or raises ValueError."""
	v = (value or "").strip()
	if not v:
		return None
	m = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})(?:[ T].*)?", v)
	if m:
		y, mo, d = map(int, m.groups())
	else:
		m = re.fullmatch(r"(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{4})", v)
		if not m:
			raise ValueError(v)
		d, mo, y = map(int, m.groups())
	return datetime.date(y, mo, d).isoformat()


def validate(rows, items, uoms, suppliers, existing, on_duplicate="update"):
	"""items: {item_code: stock_uom}; existing: {(item_code, uom, valid_from or ''): Item Price name}.
	Returns (clean_rows, errors). Each clean row has item_code, rate, uom, valid_from, valid_upto, supplier, min_qty,
	_action (create / update / skip) and, for update / skip, _name."""
	if on_duplicate not in core.POLICIES:
		raise ValueError("Unknown duplicate policy {0}".format(on_duplicate))
	errs, clean, seen = [], [], {}

	def bad(r, m):
		errs.append({"line": r["_line"], "message": m})

	for r in rows:
		code = r.get("item_code")
		problems = 0
		if code not in items:
			bad(r, "Item '{0}' does not exist".format(code))
			continue
		try:
			rate = float((r.get("rate") or "").replace(",", ""))
			if rate < 0:
				raise ValueError
		except ValueError:
			bad(r, "Rate '{0}' must be a number, zero or more".format(r.get("rate")))
			problems += 1
			rate = None
		uom = r.get("uom") or items[code]
		if uom not in uoms:
			bad(r, "Unknown UOM '{0}'".format(uom))
			problems += 1
		dates = {}
		for k in ("valid_from", "valid_upto"):
			try:
				dates[k] = parse_date(r.get(k))
			except ValueError:
				bad(r, "{0} '{1}' is not a date (use YYYY-MM-DD or DD/MM/YYYY)".format(k, r.get(k)))
				problems += 1
				dates[k] = None
		if dates["valid_from"] and dates["valid_upto"] and dates["valid_upto"] < dates["valid_from"]:
			bad(r, "valid_upto is before valid_from")
			problems += 1
		sup = r.get("supplier") or None
		if sup and sup not in suppliers:
			bad(r, "Unknown Supplier '{0}'".format(sup))
			problems += 1
		qty = None
		if r.get("min_qty"):
			try:
				qty = float(r["min_qty"].replace(",", ""))
				if qty < 0:
					raise ValueError
			except ValueError:
				bad(r, "min_qty '{0}' must be a number, zero or more".format(r["min_qty"]))
				problems += 1
		if problems:
			continue
		key = (code, uom, dates["valid_from"] or "")
		if key in seen:
			bad(r, "{0} ({1}{2}) appears more than once in the file (first on line {3})".format(code, uom, ", from " + key[2] if key[2] else "", seen[key]))
			continue
		seen[key] = r["_line"]
		name = existing.get(key)
		action = "create"
		if name:
			if on_duplicate == "error":
				bad(r, "A price for {0} ({1}) already exists in this Price List".format(code, uom))
				problems += 1
			action = on_duplicate
		if not problems:
			out = {"item_code": code, "rate": rate, "uom": uom, "valid_from": dates["valid_from"], "valid_upto": dates["valid_upto"],
				"supplier": sup, "min_qty": qty, "_action": action, "_line": r["_line"]}
			if name:
				out["_name"] = name
			clean.append(out)
	return clean, errs
