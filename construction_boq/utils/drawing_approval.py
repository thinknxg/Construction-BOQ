"""Customer drawing approval / sign-off rules (pure; no database)."""

DECISIONS = ("Approved", "Changes Requested")


def check_decision(decision, signed_name, comments=""):
	"""Returns a list of problems; empty means the sign-off may be recorded."""
	out = []
	if decision not in DECISIONS:
		out.append("Choose Approve or Request Changes")
	if not (signed_name or "").strip():
		out.append("Type your full name to sign")
	if decision == "Changes Requested" and not (comments or "").strip():
		out.append("Say what needs to change")
	return out


def state(approvals, design_stamp):
	"""approvals: records newest first [{decision, design_modified}]. Only the latest counts, and only for the drawing version it was signed on.
	Returns 'Not yet reviewed' | 'Approved' | 'Changes requested' | 'Drawing revised, please review again'."""
	if not approvals:
		return "Not yet reviewed"
	last = approvals[0]
	if str(last.get("design_modified")) != str(design_stamp):
		return "Drawing revised, please review again"
	return "Approved" if last["decision"] == "Approved" else "Changes requested"
