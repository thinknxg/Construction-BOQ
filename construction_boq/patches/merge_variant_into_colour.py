"""Merge Estimate Variant into Colour (idempotent; copies, never deletes the old data).

* each Estimate Variant maps to a Colour: an existing Colour with the same name (case-insensitive) is reused, otherwise a Colour
  of that name is created. The variant's amount becomes the Colour's Default Estimate Amount (only where that is still 0);
* Estimate Variant Rate / Works Profile Template Variant Rate rows are copied to the Colour Rate tables (one row per colour and parent);
* Estimate Component and Works Profile Template Component rows get their colour, colour amount and manual flag from the variant columns;
  amounts are copied unchanged, so every saved Estimate keeps its totals.

The old tables are copied to `__bak_*` tables before the doctypes are removed by migrate, and the old columns stay in the database."""
import frappe
from frappe.utils import flt, now

OLD_TABLES = {"Estimate Variant": "__bak_estimate_variant", "Estimate Variant Rate": "__bak_estimate_variant_rate",
	"Works Profile Template Variant Rate": "__bak_wpt_variant_rate"}


def _has_table(name):
	return bool(frappe.db.sql("show tables like %s", ("tab" + name,)))


def _has_column(table, col):
	return bool(frappe.db.sql("show columns from `tab{0}` like %s".format(table), (col,)))


def mapping(variants, colours):
	"""Pure. variants: [{name, amount, disabled}]; colours: [names]. Returns ({variant: colour}, [variants needing a new Colour])."""
	lower = {c.lower(): c for c in colours}
	out, create = {}, []
	for v in variants:
		hit = lower.get(v["name"].lower())
		if hit:
			out[v["name"]] = hit
		else:
			out[v["name"]] = v["name"]
			create.append(v)
	return out, create


def execute():
	for dt in ("colour", "estimate_colour_rate", "works_profile_template_colour_rate", "estimate_component", "works_profile_template_component", "estimate", "works_profile_template"):
		frappe.reload_doc("Construction BOQ", "doctype", dt)
	if not _has_table("Estimate Variant"):
		return
	for dt, bak in OLD_TABLES.items():
		if _has_table(dt):
			frappe.db.sql_ddl("create table if not exists `{0}` as select * from `tab{1}`".format(bak, dt))
	variants = frappe.db.sql("select name, ifnull(amount, 0) as amount, ifnull(disabled, 0) as disabled from `tabEstimate Variant`", as_dict=True)
	colours = frappe.get_all("Colour", pluck="name")
	vmap, create = mapping(variants, colours)
	for v in create:
		frappe.get_doc({"doctype": "Colour", "colour_name": v["name"], "estimate_amount": v["amount"], "disabled": v["disabled"]}).insert(ignore_permissions=True)
	for v in variants:                                                # a matched Colour takes the amount only if it has none yet
		if flt(v["amount"]) and not flt(frappe.db.get_value("Colour", vmap[v["name"]], "estimate_amount")):
			frappe.db.set_value("Colour", vmap[v["name"]], "estimate_amount", v["amount"], update_modified=False)

	for old, new, parentfield in (("Estimate Variant Rate", "Estimate Colour Rate", "colour_rates"), ("Works Profile Template Variant Rate", "Works Profile Template Colour Rate", "colour_rates")):
		if not _has_table(old):
			continue
		seen = {(r.parent, r.colour) for r in frappe.get_all(new, fields=["parent", "colour"])}
		for r in frappe.db.sql("select name, parent, parenttype, idx, variant, amount from `tab{0}` order by parent, idx".format(old), as_dict=True):
			col = vmap.get(r.variant)
			if not col or (r.parent, col) in seen:                    # no valid mapping, or this colour already has a rate here
				continue
			seen.add((r.parent, col))
			frappe.get_doc({"doctype": new, "parent": r.parent, "parenttype": r.parenttype, "parentfield": parentfield, "idx": r.idx,
				"colour": col, "amount": r.amount}).db_insert()

	if _has_column("Estimate Component", "variant"):
		# Estimates saved before project Variant Rates existed have no manual flag: freeze their amounts (manual = 1) so nothing re-prices
		manual = "ifnull(variant_amount_manual, 0)" if _has_column("Estimate Component", "variant_amount_manual") else "1"
		for old_name, col in vmap.items():
			frappe.db.sql("""update `tabEstimate Component` set colour = %s, colour_amount = ifnull(variant_amount, 0), colour_amount_manual = {0}
				where variant = %s""".format(manual), (col, old_name))
	if _has_column("Works Profile Template Component", "variant"):
		for old_name, col in vmap.items():
			frappe.db.sql("update `tabWorks Profile Template Component` set colour = %s, colour_amount = ifnull(variant_amount, 0) where variant = %s", (col, old_name))
