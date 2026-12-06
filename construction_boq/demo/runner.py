"""Run the demo seed / validation / reset from the desk (BOQ Settings buttons) as a background job."""
import json

import frappe
from frappe import _

KEY = "boq_demo_job"
ACTIONS = {"load": "construction_boq.demo.seed.run", "validate": "construction_boq.demo.validate.run", "reset": "construction_boq.demo.reset.run"}


def _state():
	return frappe.cache.get_value(KEY) or {}


def _set(**kw):
	st = dict(_state(), **kw)
	frappe.cache.set_value(KEY, st)
	return st


def _blockers():
	"""The demo creates a Company and switches site-wide settings, so it is for test / demo sites. Refuse a site that already holds
	real submitted sales or stock postings of another Company, unless the site config sets allow_demo_data."""
	if frappe.conf.get("allow_demo_data"):
		return None
	from construction_boq.demo import data as D
	demo = frappe.db.get_value("Company", {"company_name": D.COMPANY}) or ""
	for dt in ("Sales Invoice", "Sales Order", "Delivery Note", "Purchase Invoice", "Stock Ledger Entry"):
		if frappe.db.count(dt, {"company": ["!=", demo]} if dt == "Stock Ledger Entry" else {"docstatus": 1, "company": ["!=", demo]}):
			return _("This site already has {0} records of another company. Demo data is meant for a test or demo site. "
				"To load it anyway, set allow_demo_data to 1 in the site config.").format(dt)
	return None


@frappe.whitelist()
def status():
	frappe.only_for("System Manager")
	return _state()


@frappe.whitelist()
def start(action, masters=0):
	"""action: load | validate | reset. Returns at once; progress arrives as the realtime event boq_demo_progress and through status()."""
	frappe.only_for("System Manager")
	if action not in ACTIONS:
		frappe.throw(_("Unknown action {0}").format(action))
	if _state().get("running"):
		frappe.throw(_("A demo job is already running ({0}). Wait for it to finish.").format(_state().get("action")))
	if action in ("load", "reset"):
		msg = _blockers()
		if msg:
			frappe.throw(msg, title=_("Not a demo site"))
	_set(running=1, action=action, user=frappe.session.user, started=str(frappe.utils.now_datetime()), lines=[], result=None, error=None)
	frappe.enqueue("construction_boq.demo.runner.job", queue="long", timeout=3600, action=action, masters=int(masters), user=frappe.session.user, enqueue_after_commit=True)
	return _state()


def _progress(msg):
	st = _state()
	lines = (st.get("lines") or []) + [str(msg)[:300]]
	_set(lines=lines[-200:])
	frappe.publish_realtime("boq_demo_progress", {"line": str(msg)[:300]}, user=st.get("user"))


def job(action, masters=0, user=None):
	frappe.set_user(user or "Administrator")
	frappe.flags.demo_progress = _progress
	try:
		fn = frappe.get_attr(ACTIONS[action])
		out = fn(masters=masters) if action == "reset" else fn()
		if action == "validate":
			result = "{0} passed, {1} failed".format(out["passed"], out["failed"])
			_set(lines=[("PASS " if ok else "FAIL ") + n + (" - " + d if d else "") for n, ok, d in out["results"]][-200:])
		elif action == "reset":
			result = "removed: " + (", ".join("{0} {1}".format(v, k) for k, v in out["removed"].items()) or "nothing")
			if out["kept"]:
				result += "; kept {0} still linked".format(len(out["kept"]))
		else:
			result = "Demo data loaded. Run Validate to check it."
		frappe.db.commit()
		_set(running=0, result=result)
		frappe.publish_realtime("boq_demo_done", {"action": action, "result": result, "ok": 1}, user=user)
	except Exception as e:
		frappe.db.rollback()
		frappe.log_error(title="Demo data " + action)
		_set(running=0, error=str(e)[:500])
		frappe.publish_realtime("boq_demo_done", {"action": action, "result": str(e)[:500], "ok": 0}, user=user)
