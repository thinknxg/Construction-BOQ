"""Dispatch and installation gate rules (pure)."""


def dispatch_blockers(work_orders, inspections):
	"""work_orders: [names] for the delivered lines; inspections: [{"work_order","status"}].
	A Work Order may ship only with at least one Passed inspection and no Failed one."""
	out = []
	for wo in work_orders:
		st = [i["status"] for i in inspections if i["work_order"] == wo]
		if "Failed" in st:
			out.append("{0}: has a Failed inspection".format(wo))
		elif "Passed" not in st:
			out.append("{0}: no Passed inspection".format(wo))
	return out


def signoff_problems(checks, signoff_by, signoff_date):
	"""checks: [{"check_name","result"}]. Installation may be submitted when every check is Pass / Not Applicable and signed off."""
	out = ["{0}: {1}".format(c["check_name"], c.get("result") or "not recorded") for c in checks if c.get("result") not in ("Pass", "Not Applicable")]
	if not signoff_by:
		out.append("Customer sign-off name is missing")
	if not signoff_date:
		out.append("Sign-off date is missing")
	return out
