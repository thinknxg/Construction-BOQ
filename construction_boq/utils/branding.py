"""thinkNXG branding of the login page: fills Website Settings only where they are still blank (never overwrites a site's own choices)."""
LOGO = "/assets/construction_boq/images/thinknxg-estimate-logo.svg"
DEFAULTS = {"app_name": "thinkNXG Estimate", "splash_image": LOGO, "favicon": LOGO, "footer_powered": "Powered by thinkNXG"}


def missing(current):
	"""Pure: the defaults for fields that are empty."""
	return {k: v for k, v in DEFAULTS.items() if not (current.get(k) or "").strip()}


def setup():
	import frappe

	if not frappe.db.exists("DocType", "Website Settings"):
		return
	meta = frappe.get_meta("Website Settings")
	cur = {k: frappe.db.get_single_value("Website Settings", k) for k in DEFAULTS if meta.has_field(k)}
	for k, v in missing(cur).items():
		frappe.db.set_single_value("Website Settings", k, v)
