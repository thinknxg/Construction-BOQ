"""Catalogue import for hardware, gaskets, accessories, Hardware Sets and cutting rules (pure; no database).

Three kinds:
* Component Item   one row per Item: code, name, component type (Hardware / Gasket / Accessory / Consumable) ...
* Hardware Set     one row per set item; rows with the same set_name form one Hardware Set
* Cutting Rules    one row per rule; rows with the same template_name form one Cutting Rule Template
Duplicates follow construction_boq.utils.catalogue_core (exact / similar spelling / inside the file).
"""
from construction_boq.utils import catalogue_core as core
from construction_boq.utils import engineering_core as ec
from construction_boq.utils import formula

COMPONENT_TYPES = ["Hardware", "Gasket", "Accessory", "Consumable"]
SCOPES = ["Product", "Mullion", "Transom", "Panel"]
RULE_COMPONENTS = ["Outer Frame", "Sash", "Mullion", "Transom", "Interlock", "Meeting Stile", "Beading", "Coupler", "Reinforcement", "Threshold", "Track", "Other"]
JOINTS = ["Mitre", "Butt", "Mechanical", "Welded"]
SHAPES = ["Rectangle", "Arch Top", "Gable Top", "Raked Top", "Round"]

ITEM = {"required": ["item_code", "item_name", "component_type"], "optional": ["item_group", "stock_uom", "description"],
	"aliases": {"code": "item_code", "item": "item_code", "name": "item_name", "type": "component_type", "component": "component_type",
		"group": "item_group", "uom": "stock_uom", "unit": "stock_uom"}}
HARDWARE_SET = {"required": ["set_name", "profile_system", "opening_type", "item_code"], "optional": ["qty_formula"],
	"aliases": {"set": "set_name", "system": "profile_system", "opening": "opening_type", "item": "item_code", "code": "item_code", "qty": "qty_formula", "quantity": "qty_formula"}}
CUTTING = {"required": ["template_name", "scope", "piece", "profile", "length_formula"],
	"optional": ["material_type", "opening_type", "component_type", "qty_formula", "angle_1", "angle_2", "joint_type", "frame_shape"],
	"aliases": {"template": "template_name", "length": "length_formula", "qty": "qty_formula", "quantity": "qty_formula", "joint": "joint_type", "material": "material_type", "opening": "opening_type", "component": "component_type"}}
SPECS = {"Component Item": ITEM, "Hardware Set": HARDWARE_SET, "Cutting Rules": CUTTING}


def parse(kind, text):
	s = SPECS[kind]
	return core.parse_text(text, s["required"], s["optional"], s["aliases"])


def _match(value, options):
	return next((o for o in options if o.lower() == (value or "").strip().lower()), None)


def validate_items(rows, item_groups, uoms, existing_items, on_duplicate="update"):
	"""Component Items. A NEW item also needs item_group and stock_uom (both must exist). Existing items only get
	their name, description, type (and group when given) updated. Returns (clean_rows, errors)."""
	errs, clean, seen = [], [], core.Seen()
	existing = set(existing_items)

	def bad(r, m):
		errs.append({"line": r["_line"], "message": m})

	for r in rows:
		code = r.get("item_code")
		if not code:
			bad(r, "Item code is empty")
			continue
		dup = seen.check(code, r["_line"])
		if dup:
			bad(r, "Item " + dup)
			continue
		action, msg = core.classify(code, existing, on_duplicate)
		if action == "error":
			bad(r, "Item " + msg)
			continue
		problems, out = 0, dict(r)
		if not r.get("item_name"):
			bad(r, "Item name is empty")
			problems += 1
		ctype = _match(r.get("component_type"), COMPONENT_TYPES)
		if ctype is None:
			bad(r, "Unknown component type '{0}' (use: {1})".format(r.get("component_type"), ", ".join(COMPONENT_TYPES)))
			problems += 1
		out["component_type"] = ctype
		group, uom = r.get("item_group"), r.get("stock_uom")
		if action == "create":
			if not group:
				bad(r, "Item group is required for a new item")
				problems += 1
			if not uom:
				bad(r, "Stock UOM is required for a new item")
				problems += 1
		if group and group not in item_groups:
			bad(r, "Unknown Item Group '{0}'".format(group))
			problems += 1
		if uom and uom not in uoms:
			bad(r, "Unknown UOM '{0}'".format(uom))
			problems += 1
		if not problems:
			out["_action"] = action
			clean.append(out)
	return clean, errs


def _group(rows, key):
	groups = {}
	for r in rows:
		groups.setdefault(r.get(key), []).append(r)
	return groups


def validate_hardware_sets(rows, systems, opening_types, items, existing_sets, covered, on_duplicate="update"):
	"""systems: {profile_system: set(parameter names)}; items: set of existing item codes;
	existing_sets: iterable of Hardware Set names; covered: {(profile_system, opening_type): set_name} of ENABLED sets.
	Returns (clean_sets, errors); a clean set is {"set_name","profile_system","opening_type","items":[...],"_action","_line"}."""
	errs, clean, seen = [], [], core.Seen()
	existing = set(existing_sets)

	def bad(line, m):
		errs.append({"line": line, "message": m})

	for name, grp in _group(rows, "set_name").items():
		first = grp[0]
		if not name:
			bad(first["_line"], "Set name is empty")
			continue
		dup = seen.check(name, first["_line"])
		if dup:
			bad(first["_line"], "Hardware Set " + dup)
			continue
		# rows of one set must agree on system and opening type
		sysn, opn = first.get("profile_system"), first.get("opening_type")
		problems = 0
		for r in grp[1:]:
			if r.get("profile_system") != sysn or r.get("opening_type") != opn:
				bad(r["_line"], "Set {0}: every row must have the same profile system and opening type as line {1}".format(name, first["_line"]))
				problems += 1
		if sysn not in systems:
			bad(first["_line"], "Unknown Profile System '{0}'".format(sysn))
			problems += 1
		canon_open = _match(opn, opening_types)
		if canon_open is None:
			bad(first["_line"], "Unknown Opening Type '{0}'".format(opn))
			problems += 1
		opn = canon_open or opn
		action, msg = core.classify(name, existing, on_duplicate)
		if action == "error":
			bad(first["_line"], "Hardware Set " + msg)
			problems += 1
		other = covered.get((sysn, opn))
		if other and other != name and action != "skip":
			bad(first["_line"], "Hardware Set {0} already covers {1} for {2}".format(other, opn, sysn))
			problems += 1
		allowed = ec.allowed_names("Panel", systems.get(sysn) or set())
		rows_out, seen_items = [], set()
		for r in grp:
			code = r.get("item_code")
			if code not in items:
				bad(r["_line"], "Item '{0}' does not exist".format(code))
				problems += 1
				continue
			if code in seen_items:
				bad(r["_line"], "Item {0} appears twice in set {1}".format(code, name))
				problems += 1
				continue
			seen_items.add(code)
			f = r.get("qty_formula") or "1"
			try:
				formula.validate(f, allowed)
			except formula.FormulaError as e:
				bad(r["_line"], "Quantity formula '{0}': {1}".format(f, e))
				problems += 1
				continue
			rows_out.append({"item_code": code, "qty_formula": f})
		if not problems:
			clean.append({"set_name": name, "profile_system": sysn, "opening_type": opn, "items": rows_out, "_action": action, "_line": first["_line"]})
	return clean, errs


def _num(v, allow_blank=True):
	if v in (None, ""):
		return 0.0 if allow_blank else None
	return float(str(v).replace(",", ""))


def validate_cutting_rules(rows, profiles, opening_types, material_types, existing_templates, on_duplicate="update"):
	"""Rows -> Cutting Rule Templates. Formulas are checked for syntax only (a template does not know a system's own
	parameters; the Profile System checks them in full when the template is applied).
	Returns (clean_templates, errors); a clean template is {"template_name","material_type","rules":[...],"_action","_line"}."""
	errs, clean, seen = [], [], core.Seen()
	existing = set(existing_templates)

	def bad(line, m):
		errs.append({"line": line, "message": m})

	for name, grp in _group(rows, "template_name").items():
		first = grp[0]
		if not name:
			bad(first["_line"], "Template name is empty")
			continue
		dup = seen.check(name, first["_line"])
		if dup:
			bad(first["_line"], "Cutting Rule Template " + dup)
			continue
		action, msg = core.classify(name, existing, on_duplicate)
		problems = 0
		if action == "error":
			bad(first["_line"], "Cutting Rule Template " + msg)
			problems += 1
		mats = {r.get("material_type") for r in grp if r.get("material_type")}
		if len(mats) > 1:
			bad(first["_line"], "Template {0} mixes material types: {1}".format(name, ", ".join(sorted(mats))))
			problems += 1
		mat = next(iter(mats), None)
		if mat:
			canon = _match(mat, material_types)
			if canon is None:
				bad(first["_line"], "Unknown Material Type '{0}'".format(mat))
				problems += 1
			mat = canon
		rules = []
		for r in grp:
			n0 = problems
			line = r["_line"]
			scope = _match(r.get("scope"), SCOPES)
			if scope is None:
				bad(line, "Unknown scope '{0}' (use: {1})".format(r.get("scope"), ", ".join(SCOPES)))
				problems += 1
			if not r.get("piece"):
				bad(line, "Piece name is empty")
				problems += 1
			if r.get("profile") not in profiles:
				bad(line, "Unknown Profile '{0}'".format(r.get("profile")))
				problems += 1
			ctype = None
			if r.get("component_type"):
				ctype = _match(r["component_type"], RULE_COMPONENTS)
				if ctype is None:
					bad(line, "Unknown component type '{0}'".format(r["component_type"]))
					problems += 1
			joint = None
			if r.get("joint_type"):
				joint = _match(r["joint_type"], JOINTS)
				if joint is None:
					bad(line, "Unknown joint type '{0}' (use: {1})".format(r["joint_type"], ", ".join(JOINTS)))
					problems += 1
			shape = None
			if r.get("frame_shape"):
				shape = _match(r["frame_shape"], SHAPES)
				if shape is None:
					bad(line, "Unknown frame shape '{0}' (use: {1})".format(r["frame_shape"], ", ".join(SHAPES)))
					problems += 1
			opening = r.get("opening_type") or None
			if opening:
				canon = _match(opening, opening_types)
				if canon is None:
					bad(line, "Unknown Opening Type '{0}'".format(opening))
					problems += 1
				opening = canon
			if opening and scope and scope != "Panel":
				bad(line, "An opening type only applies to Panel rules")
				problems += 1
			angles = []
			for k in ("angle_1", "angle_2"):
				try:
					v = _num(r.get(k))
				except ValueError:
					bad(line, "{0} '{1}' is not a number".format(k, r.get(k)))
					problems += 1
					continue
				if not 0 <= v <= 180:
					bad(line, "{0} must be between 0 and 180".format(k))
					problems += 1
				angles.append(v)
			for k, default in (("qty_formula", "1"), ("length_formula", None)):
				expr = r.get(k) or default
				if not expr:
					bad(line, "Length formula is empty")
					problems += 1
					continue
				try:
					formula.validate(expr, formula.names_used(expr))
				except formula.FormulaError as e:
					bad(line, "{0} '{1}': {2}".format(k.replace("_", " "), expr, e))
					problems += 1
			if problems == n0:
				rules.append({"scope": scope, "opening_type": opening, "component_type": ctype, "piece": r["piece"], "profile": r["profile"],
					"qty_formula": r.get("qty_formula") or "1", "length_formula": r["length_formula"], "angle_1": angles[0], "angle_2": angles[1], "joint_type": joint, "frame_shape": shape})
		if not problems:
			clean.append({"template_name": name, "material_type": mat, "rules": rules, "_action": action, "_line": first["_line"]})
	return clean, errs
