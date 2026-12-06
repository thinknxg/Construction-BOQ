"""Is Profile? on the Item form.

An Item with **Is Profile?** ticked carries the Profile details itself. Saving the Item creates (or updates) the Profile with the
same code as the Item Code, links Profile.item back to the Item and fills Item.profile. Unticking it never creates a Profile.
All of it runs inside the Item's own save, so a failure leaves neither record behind (the desk and the API roll the request back,
and the Profile is also validated before the Item is written).
"""
import frappe
from frappe import _
from frappe.utils import flt

# Item field -> Profile field
FIELD_MAP = (
	("pf_material_type", "material_type"), ("pf_system", "profile_system"), ("pf_category", "profile_category"),
	("pf_stock_length", "stock_length"), ("pf_weight_per_metre", "weight_per_metre"), ("pf_cost_per_metre", "cost_per_metre"),
	("pf_selling_rate", "selling_rate_per_metre"), ("pf_cutting_allowance_mm", "cutting_allowance_mm"), ("pf_saw_kerf_mm", "saw_kerf_mm"),
	("pf_waste_percent", "waste_factor_percent"), ("pf_colour", "colour"), ("pf_surface_treatment", "surface_treatment"),
	("pf_cross_section_image", "cross_section_image"),
)
REQUIRED = ("pf_material_type", "pf_system", "pf_stock_length")


def profile_values(item):
	"""Profile field values from an Item (dict or Document). Pure."""
	g = item.get if hasattr(item, "get") else (lambda k: getattr(item, k, None))
	vals = {p: g(i) for i, p in FIELD_MAP}
	vals["profile_code"] = (g("item_code") or g("name") or "").strip()
	vals["description"] = g("item_name")
	vals["image"] = g("image")
	vals["item"] = g("name") or g("item_code")
	return vals


def item_values(profile):
	"""Item field values from a Profile (dict or Document). Pure."""
	g = profile.get if hasattr(profile, "get") else (lambda k: getattr(profile, k, None))
	return {i: g(p) for i, p in FIELD_MAP}


def missing_fields(item):
	g = item.get if hasattr(item, "get") else (lambda k: getattr(item, k, None))
	return [f for f in REQUIRED if not g(f) or (f == "pf_stock_length" and flt(g(f)) <= 0)]


def custom_field_defs():
	"""Custom Field definitions for the Item form (used by install.add_custom_fields)."""
	T = {"Link": "Link", "Float": "Float", "Currency": "Currency", "Percent": "Percent", "Select": "Select", "Image": "Attach Image"}
	spec = [
		("pf_material_type", "Material Type", "Link", "Material Type", 1), ("pf_system", "Profile System", "Link", "Profile System", 1),
		("pf_category", "Profile Category", "Select", "\nOuter Frame\nSash\nMullion\nTransom\nInterlock\nMeeting Stile\nBeading\nCoupler\nReinforcement\nThreshold\nTrack\nOther", 0),
		("pf_stock_length", "Standard Stock Length (mm)", "Float", "", 1), ("pf_weight_per_metre", "Weight per Metre (kg)", "Float", "", 0),
		("pf_cost_per_metre", "Cost per Metre", "Currency", "", 0), ("pf_selling_rate", "Selling Rate per Metre", "Currency", "", 0),
		("pf_cutting_allowance_mm", "Cutting Allowance (mm)", "Float", "", 0), ("pf_saw_kerf_mm", "Saw Kerf (mm)", "Float", "", 0),
		("pf_waste_percent", "Waste Factor %", "Percent", "", 0), ("pf_colour", "Colour", "Link", "Colour", 0),
		("pf_surface_treatment", "Surface Treatment", "Link", "Surface Treatment", 0), ("pf_cross_section_image", "Cross Section Image", "Image", "", 0),
	]
	defs = [
		dict(fieldname="is_profile", label="Is Profile?", fieldtype="Check", insert_after="boq_profile_section", no_copy=1, print_hide=1,
			description="Tick to define this Item as a Profile. Saving creates the Profile with the same code as this Item Code."),
		dict(fieldname="profile", label="Profile", fieldtype="Link", options="Profile", insert_after="is_profile", in_standard_filter=1, search_index=1,
			print_hide=1, read_only_depends_on="eval:doc.is_profile && doc.profile && doc.profile==doc.item_code",
			description="Aluminium / uPVC / steel profile this item is (or is made from). Many items can share one Profile. Filled in automatically for a Profile Item."),
		dict(fieldname="pf_section", label="Profile Details", fieldtype="Section Break", insert_after="profile", depends_on="eval:doc.is_profile", collapsible=0),
	]
	prev = "pf_section"
	for k, (fn, label, ft, opts, req) in enumerate(spec):
		if k == 7:
			defs.append(dict(fieldname="pf_col", fieldtype="Column Break", insert_after=prev))
			prev = "pf_col"
		d = dict(fieldname=fn, label=label, fieldtype=T[ft], insert_after=prev, no_copy=1, print_hide=1, depends_on="eval:doc.is_profile")
		if opts:
			d["options"] = opts
		if req:
			d["mandatory_depends_on"] = "eval:doc.is_profile"
		defs.append(d)
		prev = fn
	return defs


# ------------------------------------------------------------------ hooks
def _draft_profile(item):
	prof = frappe.new_doc("Profile")
	prof.update(profile_values(item))
	return prof


def validate_item(doc, method=None):
	"""Item validate: check the Profile before the Item is written, so a bad Profile never leaves an Item behind."""
	if not doc.get("is_profile"):
		return
	miss = missing_fields(doc)
	if miss:
		frappe.throw(_("Profile details are required: {0}").format(", ".join(_(frappe.get_meta("Item").get_label(f)) for f in miss)))
	code = (doc.item_code or "").strip()
	if doc.get("profile") and doc.profile != code:
		frappe.throw(_("This Item is a Profile, so its Profile must be {0}. Clear the Profile field or untick Is Profile?.").format(code))
	existing = frappe.db.get_value("Profile", code, ["name", "item"], as_dict=True) if code else None
	if existing and existing.item and existing.item != doc.name:
		frappe.throw(_("Profile {0} already belongs to Item {1}").format(existing.name, existing.item))
	prof = frappe.get_doc("Profile", code) if existing else _draft_profile(doc)
	if existing:
		prof.update({k: v for k, v in profile_values(doc).items() if k not in ("item", "profile_code")})
	prof.validate()


def save_profile(doc, method=None):
	"""Item on_update: create or update the linked Profile with the Item's Profile details. Unticked Items are left alone."""
	if not doc.get("is_profile"):
		return
	code = (doc.item_code or "").strip()
	vals = profile_values(doc)
	vals["item"] = doc.name
	if frappe.db.exists("Profile", code):
		prof = frappe.get_doc("Profile", code)
		prof.update({k: v for k, v in vals.items() if k != "profile_code"})
		prof.save()
	else:
		prof = frappe.get_doc(dict(vals, doctype="Profile"))
		prof.insert()
	if doc.get("profile") != prof.name:
		doc.db_set("profile", prof.name, update_modified=False)
		doc.profile = prof.name


def load_profile(doc, method=None):
	"""Item onload: show the existing Profile's details on the Item form instead of blank fields."""
	if not doc.get("is_profile") or not doc.get("profile") or not frappe.db.exists("Profile", doc.profile):
		return
	doc.update(item_values(frappe.get_doc("Profile", doc.profile)))


def item_trash(doc, method=None):
	"""Item on_trash: a Profile Item takes its own Profile with it, unless other Items still use that Profile."""
	if not doc.get("is_profile") or not doc.get("profile") or not frappe.db.exists("Profile", doc.profile):
		return
	if frappe.db.count("Item", {"profile": doc.profile, "name": ["!=", doc.name]}):
		frappe.throw(_("Profile {0} is also used by other Items; remove it from them first.").format(doc.profile))
	frappe.db.set_value("Profile", doc.profile, "item", None, update_modified=False)
	frappe.db.set_value("Item", doc.name, "profile", None, update_modified=False)
	frappe.delete_doc("Profile", doc.profile, ignore_permissions=True)
