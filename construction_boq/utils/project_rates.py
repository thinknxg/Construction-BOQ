"""Project-level rate rules (pure; no database).

Everything here is copy-by-value: a template supplies starting values, the Estimate owns its own copy, and
nothing in this module can reach another Estimate or the template.
"""


def _f(v):
	try:
		return float(v or 0)
	except (TypeError, ValueError):
		return 0.0


def project_rate_changed(new_rate, old_rate):
	"""old_rate None = no saved version yet. A first non-zero value counts as a change."""
	return _f(new_rate) != 0 if old_rate is None else _f(new_rate) != _f(old_rate)


def propagate_rate(rows, new_rate, old_rate):
	"""rows: [{"is_new": bool, "value": number}] (the Works rows' labour or transport rate).
	When the project rate changed, EVERY row takes it. Otherwise only brand-new rows without a value do,
	and every other row keeps what the user typed. Returns the new values in row order."""
	changed = project_rate_changed(new_rate, old_rate)
	out = []
	for r in rows:
		if changed:
			out.append(_f(new_rate))
		elif r.get("is_new") and not _f(r.get("value")) and _f(new_rate):
			out.append(_f(new_rate))
		else:
			out.append(r.get("value"))
	return out


def template_rate(template_value, current_value, replace):
	"""Rate an Estimate takes when a template is applied. A template value of 0 means 'no default' and changes nothing;
	with replace=False an Estimate that already has a rate keeps it."""
	if not _f(template_value):
		return current_value
	if replace or not _f(current_value):
		return _f(template_value)
	return current_value


def resolve_variant_amount(variant, amount, manual, old, project_rates, old_project_rates, master_amount):
	"""One component row. old: None (new row) or {"variant", "amount"} from the last save.
	project_rates / old_project_rates: {variant: amount}. Returns (amount, manual).
	A row is 'manual' when the user typed an amount that is neither the project rate nor what it already had."""
	if not variant:
		return 0.0, 0
	reset = old is not None and old.get("variant") != variant
	is_new = old is None or reset
	if reset:
		manual, amount = 0, 0.0
	pr = project_rates.get(variant)
	if not is_new and _f(amount) != _f(old.get("amount")) and (pr is None or _f(amount) != _f(pr)):
		return _f(amount), 1  # edited by the user
	if manual:
		return _f(amount), 1
	if pr is not None:
		if is_new:
			return _f(pr), 0  # a new / re-assigned row starts at the project rate
		if not _f(amount) or (variant in old_project_rates and _f(old_project_rates[variant]) != _f(pr)):
			return _f(pr), 0
		return _f(amount), 0
	if is_new and not _f(amount):
		return _f(master_amount), 0
	return _f(amount), 0


def rate_is_manual(rate, manual, old_rate, project_rate):
	"""Same rule for Item Group rates: a changed row rate is manual unless it simply equals the project rate."""
	if old_rate is None or manual:
		return 1 if manual else 0
	if _f(rate) != _f(old_rate) and (project_rate is None or _f(rate) != _f(project_rate)):
		return 1
	return 0
