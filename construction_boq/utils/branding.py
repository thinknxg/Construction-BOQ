"""thinkNXG branding of the login page and navbar: fills Website Settings / Navbar Settings only where they are still blank or hold the
stock "Frappe" / "ERPNext" defaults (never overwrites a site's own choices)."""
LOGO = "/assets/construction_boq/images/thinknxg-estimate-logo.svg"
DEFAULTS = {"app_name": "thinkNXG Estimate", "app_logo": LOGO, "splash_image": LOGO, "favicon": LOGO, "footer_powered": "Powered by thinkNXG"}
STOCK = ("frappe", "erpnext", "frappe framework")


def missing(current):
	"""Pure: the defaults for fields that are empty or still hold a stock Frappe / ERPNext value."""
	out = {}
	for k, v in DEFAULTS.items():
		cur = (current.get(k) or "").strip()
		if not cur or cur.lower() in STOCK or (k in ("app_logo", "splash_image", "favicon") and "/assets/frappe/" in cur) \
				or (k in ("app_logo", "splash_image", "favicon") and "/assets/erpnext/" in cur):
			out[k] = v
	return out


def setup():
	import frappe

	meta = frappe.get_meta("Website Settings")
	cur = {k: frappe.db.get_single_value("Website Settings", k) for k in DEFAULTS if meta.has_field(k)}
	for k, v in missing(cur).items():
		frappe.db.set_single_value("Website Settings", k, v)
	nav = frappe.get_meta("Navbar Settings")
	if nav.has_field("app_logo") and "app_logo" in missing({"app_logo": frappe.db.get_single_value("Navbar Settings", "app_logo")}):
		frappe.db.set_single_value("Navbar Settings", "app_logo", LOGO)
	frappe.clear_cache()
