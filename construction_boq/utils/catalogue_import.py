"""Profile catalogue import: parse and validate CSV rows (pure). The DB step lives in catalogue_import_db / the whitelisted importer."""
import csv
import io

REQUIRED = ["profile_code", "material_type", "profile_system", "stock_length"]
OPTIONAL = ["description", "item", "profile_category", "colour", "surface_treatment", "weight_per_metre", "cost_per_metre", "selling_rate_per_metre",
	"cutting_allowance_mm", "saw_kerf_mm", "waste_factor_percent"]
NUMERIC = ["stock_length", "weight_per_metre", "cost_per_metre", "selling_rate_per_metre", "cutting_allowance_mm", "saw_kerf_mm", "waste_factor_percent"]
ALIASES = {"code": "profile_code", "profile": "profile_code", "material": "material_type", "system": "profile_system", "length": "stock_length",
	"stock_length_m": "stock_length", "cost": "cost_per_metre", "kerf": "saw_kerf_mm", "waste": "waste_factor_percent", "waste_percent": "waste_factor_percent"}


def _key(h):
	k = (h or "").strip().lower().replace(" ", "_").replace("/", "_")
	return ALIASES.get(k, k)


def parse(text):
	"""CSV text -> (rows with canonical keys, errors). Unknown columns are reported, not ignored silently."""
	rdr = csv.reader(io.StringIO(text.lstrip("﻿")))
	try:
		header = next(rdr)
	except StopIteration:
		return [], ["The file is empty"]
	keys = [_key(h) for h in header]
	errors = ["Unknown column '{0}'".format(h) for h, k in zip(header, keys) if k and k not in REQUIRED + OPTIONAL]
	errors += ["Missing required column '{0}'".format(r) for r in REQUIRED if r not in keys]
	if errors:
		return [], errors
	rows = []
	for n, rec in enumerate(rdr, start=2):
		if not any((c or "").strip() for c in rec):
			continue
		rows.append(dict({k: (v or "").strip() for k, v in zip(keys, rec)}, _line=n))
	return rows, []


def validate(rows, material_types, systems_by_name, existing_codes=()):
	"""Returns (clean_rows, errors[{line, message}]). Duplicates inside the file are rejected."""
	errs, clean, seen = [], [], set()

	def bad(r, m):
		errs.append({"line": r["_line"], "message": m})

	for r in rows:
		code = r.get("profile_code")
		if not code:
			bad(r, "Profile code is empty")
			continue
		if code in seen:
			bad(r, "Profile code {0} appears more than once in the file".format(code))
			continue
		seen.add(code)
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
			out["_action"] = "update" if code in existing_codes else "create"
			clean.append(out)
	return clean, errs
