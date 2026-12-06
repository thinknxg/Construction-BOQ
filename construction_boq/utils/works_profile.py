"""Works Profile Template + Estimate synchronisation (server side).

Flow: template -> (copy by value) -> Estimate works / components / item group rates.
Nothing in an Estimate points back at live template data for pricing, so editing a template later
never changes an existing project.
"""
import frappe
from frappe import _
from frappe.utils import flt

from construction_boq.utils import estimate_calc as calc
from construction_boq.utils import project_rates as pr



# --------------------------------------------------------------------------- settings
@frappe.whitelist()
def get_auto_qty_settings():
	"""Automatic quantity rules per Item Group (BOQ Settings > Estimate Quantity Rules).
	Nothing is matched by Item Group id; the rule table is the single source for server and browser."""
	rules = {}
	if frappe.db.exists("DocType", "BOQ Settings"):
		for r in frappe.get_cached_doc("BOQ Settings").get("estimate_quantity_rules") or []:
			if r.item_group and r.basis:
				rules[r.item_group] = {"basis": r.basis, "divisor": flt(r.divisor) or 1, "multiplier": flt(r.multiplier) or 1}
	return {"rules": rules}


# --------------------------------------------------------------------------- template validation
def validate_template(doc):
	titles = [w.work_title for w in doc.works if w.work_title]
	if not titles:
		frappe.throw(_("A Works Profile Template needs at least one Work Title"))
	dup = {t for t in titles if titles.count(t) > 1}
	if dup:
		frappe.throw(_("Work Title {0} is listed more than once").format(", ".join(sorted(dup))))
	groups = [r.item_group for r in doc.item_group_rates]
	dupg = {g for g in groups if groups.count(g) > 1}
	if dupg:
		frappe.throw(_("Item Group {0} has more than one rate").format(", ".join(sorted(dupg))))
	for r in doc.item_group_rates:
		if flt(r.rate) < 0:
			frappe.throw(_("Row {0}: Rate cannot be negative").format(r.idx))
	if flt(doc.get("labour_rate")) < 0 or flt(doc.get("transport_rate")) < 0:
		frappe.throw(_("Labour Rate and Transport Rate cannot be negative"))
	_check_variant_rates(doc.get("variant_rates") or [])
	for c in doc.components:
		if c.work_title not in titles:
			frappe.throw(_("Row {0}: Work Title {1} is not part of this template").format(c.idx, c.work_title))
		if c.item_code:
			ig = frappe.db.get_value("Item", c.item_code, "item_group")
			if not c.item_group:
				c.item_group = ig
			elif ig and c.item_group != ig:
				frappe.throw(_("Row {0}: Item {1} belongs to Item Group {2}, not {3}").format(c.idx, c.item_code, ig, c.item_group))
		if flt(c.qty) < 0 or flt(c.variant_amount) < 0:
			frappe.throw(_("Row {0}: Qty and Variant Amount cannot be negative").format(c.idx))
		if c.variant and frappe.db.get_value("Estimate Variant", c.variant, "disabled"):
			frappe.throw(_("Row {0}: Variant {1} is disabled").format(c.idx, c.variant))
		if c.variant and not flt(c.variant_amount):
			c.variant_amount = flt(frappe.db.get_value("Estimate Variant", c.variant, "amount"))
	for w in doc.works:
		if flt(w.width) < 0 or flt(w.height) < 0 or flt(w.qty) < 0:
			frappe.throw(_("Row {0}: Width, Height and Quantity cannot be negative").format(w.idx))
	missing = sorted({c.item_group for c in doc.components if c.item_group} - set(groups))
	if missing:
		frappe.msgprint(_("No rate configured for Item Group(s): {0}. Components of these groups will start at rate 0.").format(", ".join(missing)),
			indicator="orange", alert=True)


def _check_variant_rates(rows):
	names = [r.variant for r in rows]
	dup = {v for v in names if names.count(v) > 1}
	if dup:
		frappe.throw(_("Variant {0} has more than one rate").format(", ".join(sorted(dup))))
	for r in rows:
		if flt(r.amount) < 0:
			frappe.throw(_("Row {0}: Variant Amount cannot be negative").format(r.idx))
		if r.variant and frappe.db.get_value("Estimate Variant", r.variant, "disabled"):
			frappe.throw(_("Row {0}: Variant {1} is disabled").format(r.idx, r.variant))


# --------------------------------------------------------------------------- template -> estimate
@frappe.whitelist()
def get_template(template):
	"""Plain copy of a template (works, components, group rates). Read-only helper for the UI."""
	t = frappe.get_doc("Works Profile Template", template)
	if t.disabled:
		frappe.throw(_("Works Profile Template {0} is disabled").format(template))
	return {
		"works": [{k: w.get(k) for k in ("work_title", "item_name", "description", "profile_image", "product_category", "material_type", "profile_system", "product_design", "width", "height", "qty")} for w in t.works],
		"components": [{k: c.get(k) for k in ("work_title", "item_code", "item_name", "item_group", "qty", "variant", "variant_amount")} for c in t.components],
		"item_group_rates": [{"item_group": r.item_group, "rate": flt(r.rate)} for r in t.item_group_rates],
		"variant_rates": [{"variant": r.variant, "amount": flt(r.amount)} for r in t.get("variant_rates") or []],
		"labour_rate": flt(t.get("labour_rate")),
		"transport_rate": flt(t.get("transport_rate")),
	}


def apply_template(est, template, replace=True):
	"""Copy template content into an Estimate document (by value)."""
	data = get_template(template)
	if replace:
		est.set("works", [])
		est.set("components", [])
		est.set("item_group_rates", [])
		est.set("variant_rates", [])
	have_titles = {w.work_title for w in est.works}
	rates = {r.item_group: flt(r.rate) for r in est.item_group_rates}
	for r in data["item_group_rates"]:
		if r["item_group"] not in rates:
			est.append("item_group_rates", r)
			rates[r["item_group"]] = r["rate"]
	vrates = {r.variant: flt(r.amount) for r in est.get("variant_rates") or []}
	for r in data["variant_rates"]:
		if r["variant"] not in vrates:
			est.append("variant_rates", r)
			vrates[r["variant"]] = r["amount"]
	# Copy by value: the Estimate gets its own labour / transport rate (0 in the template = no default).
	est.labour_rate = pr.template_rate(data["labour_rate"], est.get("labour_rate"), replace)
	est.transport_rate = pr.template_rate(data["transport_rate"], est.get("transport_rate"), replace)
	for w in data["works"]:
		if w["work_title"] in have_titles:
			continue
		est.append("works", {**w, "item_name": None})
	for c in data["components"]:
		item = frappe.db.get_value("Item", c["item_code"], ["item_name", "item_group", "stock_uom", "weight_per_unit"], as_dict=True) or {}
		group = c.get("item_group") or item.get("item_group")
		est.append("components", {
			"work_title": c["work_title"], "item_code": c["item_code"], "item_name": item.get("item_name"),
			"item_group": group, "uom": item.get("stock_uom"), "weight": item.get("weight_per_unit"),
			"qty": flt(c.get("qty")), "rate": rates.get(group, 0), "variant": c.get("variant"),
			"variant_amount": vrates.get(c.get("variant"), flt(c.get("variant_amount"))) if c.get("variant") else 0,
		})
	est.works_profile_template = template
	return est


def template_from_estimate(est, template_name):
	"""Save an Estimate's structure (not its dimensions/quantities of this project) as a reusable template."""
	t = frappe.new_doc("Works Profile Template")
	t.template_name = template_name
	t.labour_rate, t.transport_rate = flt(est.get("labour_rate")), flt(est.get("transport_rate"))
	for r in est.get("variant_rates") or []:
		t.append("variant_rates", {"variant": r.variant, "amount": r.amount})
	for r in est.item_group_rates:
		t.append("item_group_rates", {"item_group": r.item_group, "rate": r.rate})
	for w in est.works:
		t.append("works", {"work_title": w.work_title, "description": w.get("description"), "profile_image": w.get("profile_image"),
			"product_category": w.get("product_category"), "material_type": w.get("material_type"), "profile_system": w.get("profile_system"), "product_design": w.get("product_design"),
			"width": w.width, "height": w.height, "qty": w.qty})
	for c in est.components:
		t.append("components", {"work_title": c.work_title, "item_code": c.item_code, "item_group": c.item_group,
			"qty": c.qty, "variant": c.variant, "variant_amount": c.variant_amount})
	return t.insert()


# --------------------------------------------------------------------------- estimate synchronisation
def _item_groups(codes):
	codes = [c for c in set(codes) if c]
	if not codes:
		return {}
	return dict(frappe.get_all("Item", filters={"name": ["in", codes]}, fields=["name", "item_group"], as_list=True))


def sync_estimate(est):
	"""Single entry point used by Estimate.validate. Order matters:
	item groups -> project rates -> work rates -> work dimensions -> automatic quantities -> variant amounts."""
	_fill_item_groups(est)
	_apply_group_rates(est)
	_apply_work_rates(est)
	dims = _apply_work_dimensions(est)
	_apply_auto_quantities(est, dims)
	_apply_variant_rates(est)
	_validate_values(est)


def _fill_item_groups(est):
	groups = _item_groups([c.item_code for c in est.components if not c.get("item_group")])
	for c in est.components:
		if not c.get("item_group") and c.item_code:
			c.item_group = groups.get(c.item_code)


def _apply_group_rates(est):
	"""Project rates are fixed per row. A row takes the project's Item Group rate only when it has no rate
	yet, or when that group's project rate was edited and the row was never manually priced.
	Valuation Rate is not consulted anywhere."""
	rates = {r.item_group: flt(r.rate) for r in est.item_group_rates if r.item_group}
	before = est.get_doc_before_save()
	old_rates = {r.item_group: flt(r.rate) for r in before.item_group_rates} if before else {}
	old_rows = {c.name: c for c in before.components} if before else {}
	for c in est.components:
		old = old_rows.get(c.name) if c.name else None
		g = c.get("item_group")
		if old is not None:
			# Manual = typed by the user. A value that merely equals the project rate was propagated by the form.
			c.rate_manual = pr.rate_is_manual(c.rate, c.get("rate_manual"), old.rate, rates.get(g))
		if g not in rates or c.get("rate_manual"):
			continue
		if old is None:
			if not flt(c.rate):
				c.rate = rates[g]
		elif not flt(c.rate) or (g in old_rates and old_rates[g] != rates[g]):
			c.rate = rates[g]


def _apply_product_designs(est):
	"""A Work linked to a Product Design takes its size and classification from the design
	(manually entered width/height are kept when the design link is only informational, i.e. already set)."""
	for w in est.works:
		if not w.get("product_design"):
			continue
		d = frappe.db.get_value("Product Design", w.product_design,
			["width", "height", "product_category", "material_type", "profile_system", "status"], as_dict=True)
		if not d:
			continue
		if d.status == "Obsolete":
			frappe.msgprint(_("Works row {0}: Product Design {1} is obsolete; use its latest revision").format(w.idx, w.product_design), indicator="orange", alert=True)
		if not flt(w.width):
			w.width = d.width
		if not flt(w.height):
			w.height = d.height
		for f in ("product_category", "material_type", "profile_system"):
			if not w.get(f) and d.get(f):
				w.set(f, d.get(f))


def _apply_work_dimensions(est):
	_apply_product_designs(est)
	for w in est.works:
		w.area = flt(w.width) * flt(w.height) / 10000
		w.total_lm = calc.total_lm(w.width, w.height, w.qty)
		w.perimeter = calc.perimeter(w.width, w.height)
	return calc.work_dimensions([{"work_title": w.work_title, "width": w.width, "height": w.height, "qty": w.qty} for w in est.works])


def _apply_auto_quantities(est, dims):
	rules = get_auto_qty_settings()["rules"]
	for c in est.components:
		if c.get("engineering_qty"):                 # the quantity came from the Product Design's engineering
			continue
		q = calc.auto_component_qty(c.get("item_group"), c.work_title, dims, rules)
		if q is not None:
			c.qty = q


def _apply_work_rates(est):
	"""Project Labour / Transport rate -> every Works row (see project_rates.propagate_rate).
	Only this Estimate is touched; the template and other projects keep their own values."""
	before = est.get_doc_before_save()
	old_rows = {w.name for w in before.works} if before else set()
	for field in ("labour_rate", "transport_rate"):
		new = est.get(field)
		old = before.get(field) if before else None
		if new is None:
			continue
		rows = [{"is_new": not (w.name and w.name in old_rows), "value": w.get(field)} for w in est.works]
		for w, v in zip(est.works, pr.propagate_rate(rows, new, old)):
			w.set(field, v)


def _apply_variant_rates(est):
	"""Variant amount per row: project Variant Rate > Estimate Variant master (once, for new rows) > stored value.
	A hand-typed amount is flagged and never overwritten; saved rows keep their stored amount, including an intentional 0."""
	before = est.get_doc_before_save()
	rates = {r.variant: flt(r.amount) for r in est.get("variant_rates") or [] if r.variant}
	old_rates = {r.variant: flt(r.amount) for r in before.get("variant_rates") or []} if before else {}
	old_rows = {c.name: c for c in before.components} if before else {}
	masters = {}
	for c in est.components:
		if c.variant and c.variant not in masters:
			masters[c.variant] = flt(frappe.db.get_value("Estimate Variant", c.variant, "amount"))
		old = old_rows.get(c.name) if c.name else None
		c.variant_amount, c.variant_amount_manual = pr.resolve_variant_amount(
			c.variant, c.variant_amount, c.get("variant_amount_manual"),
			{"variant": old.variant, "amount": old.variant_amount} if old is not None else None,
			rates, old_rates, masters.get(c.variant, 0))


def _validate_values(est):
	for w in est.works:
		if flt(w.width) < 0 or flt(w.height) < 0 or flt(w.qty) < 0:
			frappe.throw(_("Works row {0}: Width, Height and Quantity cannot be negative").format(w.idx))
	for c in est.components:
		if flt(c.qty) < 0 or flt(c.rate) < 0 or flt(c.variant_amount) < 0:
			frappe.throw(_("Components row {0}: Qty, Rate and Variant Amount cannot be negative").format(c.idx))
	groups = [r.item_group for r in est.item_group_rates]
	dup = {g for g in groups if groups.count(g) > 1}
	if dup:
		frappe.throw(_("Item Group {0} has more than one project rate").format(", ".join(sorted(dup))))
	if flt(est.get("labour_rate")) < 0 or flt(est.get("transport_rate")) < 0:
		frappe.throw(_("Labour Rate and Transport Rate cannot be negative"))
	_check_variant_rates(est.get("variant_rates") or [])
