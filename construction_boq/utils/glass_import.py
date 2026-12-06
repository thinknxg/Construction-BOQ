"""Glass Type catalogue import: parse and validate rows (pure)."""
from construction_boq.utils import catalogue_core as core

REQUIRED = ["glass_type_name", "thickness_mm"]
OPTIONAL = ["glass_category", "cost_per_sqm", "selling_rate_per_sqm", "wastage_percent", "processing_charge_per_sqm", "item", "supplier"]
NUMERIC = ["thickness_mm", "cost_per_sqm", "selling_rate_per_sqm", "wastage_percent", "processing_charge_per_sqm"]
CATEGORIES = ["Float", "Toughened", "Laminated", "Double Glazed (IGU)", "Reflective", "Low-E", "Frosted", "Tinted", "Decorative"]
ALIASES = {"name": "glass_type_name", "glass": "glass_type_name", "glass_type": "glass_type_name", "thickness": "thickness_mm",
	"category": "glass_category", "cost": "cost_per_sqm", "selling_rate": "selling_rate_per_sqm", "rate": "selling_rate_per_sqm",
	"wastage": "wastage_percent", "processing": "processing_charge_per_sqm"}


def parse(text):
	return core.parse_text(text, REQUIRED, OPTIONAL, ALIASES)


def validate(rows, existing_names=(), on_duplicate="update"):
	"""Returns (clean_rows, errors[{line, message}])."""
	errs, clean, seen = [], [], core.Seen()
	existing = set(existing_names)

	def bad(r, m):
		errs.append({"line": r["_line"], "message": m})

	for r in rows:
		name = r.get("glass_type_name")
		if not name:
			bad(r, "Glass type name is empty")
			continue
		dup = seen.check(name, r["_line"])
		if dup:
			bad(r, "Glass type " + dup)
			continue
		action, msg = core.classify(name, existing, on_duplicate)
		if action == "error":
			bad(r, "Glass type " + msg)
			continue
		problems, out = 0, dict(r)
		for k in NUMERIC:
			if r.get(k, "") == "":
				out.pop(k, None)
				continue
			try:
				out[k] = float(r[k].replace(",", ""))
			except ValueError:
				bad(r, "{0} '{1}' is not a number".format(k, r[k]))
				problems += 1
				continue
			if out[k] < 0 or (k == "thickness_mm" and out[k] <= 0):
				bad(r, "{0} must be {1}".format(k, "greater than zero" if k == "thickness_mm" else "zero or more"))
				problems += 1
		if out.get("wastage_percent", 0) > 100:
			bad(r, "wastage_percent cannot exceed 100")
			problems += 1
		cat = r.get("glass_category")
		if cat:
			match = next((c for c in CATEGORIES if c.lower() == cat.lower()), None)
			if match is None:
				bad(r, "Unknown glass category '{0}' (use: {1})".format(cat, ", ".join(CATEGORIES)))
				problems += 1
			else:
				out["glass_category"] = match
		if not problems:
			out["_action"] = action
			clean.append(out)
	return clean, errs
