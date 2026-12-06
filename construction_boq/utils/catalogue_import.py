"""Profile catalogue import: parse and validate CSV rows (pure). The DB step lives in catalogue_import_db / the whitelisted importer."""
from construction_boq.utils import catalogue_core as core

REQUIRED = ["profile_code", "material_type", "profile_system", "stock_length"]
OPTIONAL = ["description", "item", "profile_category", "colour", "surface_treatment", "weight_per_metre", "cost_per_metre", "selling_rate_per_metre",
	"cutting_allowance_mm", "saw_kerf_mm", "waste_factor_percent"]
NUMERIC = ["stock_length", "weight_per_metre", "cost_per_metre", "selling_rate_per_metre", "cutting_allowance_mm", "saw_kerf_mm", "waste_factor_percent"]
ALIASES = {"code": "profile_code", "profile": "profile_code", "material": "material_type", "system": "profile_system", "length": "stock_length",
	"stock_length_m": "stock_length", "cost": "cost_per_metre", "kerf": "saw_kerf_mm", "waste": "waste_factor_percent", "waste_percent": "waste_factor_percent"}


def parse(text):
	"""Profile CSV text -> (rows with canonical keys, errors)."""
	return core.parse_text(text, REQUIRED, OPTIONAL, ALIASES)


def validate(rows, material_types, systems_by_name, existing_codes=(), on_duplicate="update"):
	"""Returns (clean_rows, errors[{line, message}]). Repeats inside the file and near-duplicates of existing codes are
	rejected; a code that already exists follows on_duplicate (update / skip / error)."""
	errs, clean, seen = [], [], core.Seen()
	existing_codes = set(existing_codes)

	def bad(r, m):
		errs.append({"line": r["_line"], "message": m})

	for r in rows:
		code = r.get("profile_code")
		if not code:
			bad(r, "Profile code is empty")
			continue
		dup = seen.check(code, r["_line"])
		if dup:
			bad(r, "Profile code " + dup)
			continue
		action, msg = core.classify(code, existing_codes, on_duplicate)
		if action == "error":
			bad(r, "Profile code " + msg)
			continue
		problems = 0
		if r["material_type"] not in material_types:
			bad(r, "Unknown Material Type '{0}'".format(r["material_type"]))
			problems += 1
		sysrec = systems_by_name.get(r["profile_system"])
		if sysrec is None:
			bad(r, "Unknown Profile System '{0}'".format(r["profile_system"]))
			problems += 1
		elif sysrec != r["material_type"]:
			bad(r, "Profile System {0} belongs to {1}, not {2}".format(r["profile_system"], sysrec, r["material_type"]))
			problems += 1
		out = dict(r)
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
			if out[k] < 0 or (k == "stock_length" and out[k] <= 0):
				bad(r, "{0} must be {1}".format(k, "greater than zero" if k == "stock_length" else "zero or more"))
				problems += 1
		if not problems:
			out["_action"] = action
			clean.append(out)
	return clean, errs
