"""Which costing source prices a quotation line (pure).

The source of truth can be an Estimate or a Product Costing sheet. Whichever exists drives the quotation:
* a line the user set to use its cost sheet price (and that has one) quotes that price,
* otherwise the Estimate's own material price,
* otherwise, when the Estimate has no price for the line but a cost sheet does, the cost sheet price,
* otherwise 0 (the user must price it).
Returns (rate, source) with source "Product Costing", "Estimate" or "".
"""


def quote_rate(use_costing_rate, costing_price, mat_price):
	costing, mat = costing_price or 0, mat_price or 0
	if use_costing_rate and costing > 0:
		return costing, "Product Costing"
	if mat > 0:
		return mat, "Estimate"
	if costing > 0:
		return costing, "Product Costing"
	return 0.0, ""


def sheet_ready(net_price, qty):
	"""A Product Costing sheet can start a quotation only once calculated, with a quantity."""
	problems = []
	if not (net_price or 0) > 0:
		problems.append("Calculate the cost sheet first: it has no Net Price")
	if (qty or 0) < 1:
		problems.append("Quantity must be at least 1")
	return problems
