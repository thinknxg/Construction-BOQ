"""Default finished Item of a Product Design (pure, no frappe)."""


def resolve_item(explicit, design_finished_item):
	"""The Item to use: one chosen by hand wins, else the design's default finished Item, else None."""
	return (explicit or "").strip() or (design_finished_item or "").strip() or None
