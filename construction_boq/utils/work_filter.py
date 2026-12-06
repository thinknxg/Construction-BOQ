"""Which Items are NOT suitable for a Work (pure, no frappe).

A Work can carry a Product Category, a Material Type and a Profile System. Components of that work are
restricted to items that fit:

* Profile System: a system's Material Type must match the work's, and if the system names a Product
  Category it must match the work's. A work with its own Profile System allows only that system.
* Profile stock items are excluded when none of the profiles that use the item belongs to an allowed system.
* Hardware items are excluded when every Hardware Set that lists them belongs to a system that is not allowed.
* Items that are not part of any profile or hardware set (glass, gaskets, silicone, fasteners...) are always allowed.
* A work with no category, material or system restricts nothing.
"""


def allowed_systems(systems, material_type=None, product_category=None, profile_system=None):
	"""systems: [{"name", "material_type", "product_category"}] -> set of system names that suit the work."""
	if profile_system:
		return {profile_system}
	out = set()
	for s in systems:
		if material_type and s.get("material_type") and s["material_type"] != material_type:
			continue
		if product_category and s.get("product_category") and s["product_category"] != product_category:
			continue
		out.add(s["name"])
	return out


def excluded_items(profiles, hardware_sets, systems, material_type=None, product_category=None, profile_system=None):
	"""profiles: [{"item", "material_type", "profile_system"}]; hardware_sets: [{"profile_system", "items": [item_code]}].
	Returns a sorted list of item codes that must not be offered for the work."""
	if not (material_type or product_category or profile_system):
		return []
	ok = allowed_systems(systems, material_type, product_category, profile_system)
	by_name = {s["name"]: s for s in systems}
	used, fits = set(), set()
	for p in profiles:
		item = p.get("item")
		if not item:
			continue
		used.add(item)
		system = p.get("profile_system")
		if system:
			good = system in ok
		else:
			good = not material_type or not p.get("material_type") or p["material_type"] == material_type
		if good and system and system in by_name and material_type and by_name[system].get("material_type") not in (None, "", material_type):
			good = False
		if good:
			fits.add(item)
	for h in hardware_sets:
		system = h.get("profile_system")
		for item in h.get("items") or []:
			used.add(item)
			if not system or system in ok:
				fits.add(item)
	return sorted(used - fits)
