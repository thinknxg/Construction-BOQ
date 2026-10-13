// Live budget alert on Material Request / Purchase Order (loaded via doctype_js in hooks.py)
(() => {
	const DEBOUNCE_MS = 800;
	let timer = null;

	function preview(frm) {
		if (frm.doc.docstatus === 2) return;
		if (frm.doctype === "Material Request" && frm.doc.material_request_type !== "Purchase") return;
		clearTimeout(timer);
		timer = setTimeout(() => {
			frappe.call({
				method: "construction_boq.utils.budget.get_budget_preview",
				args: { doc: frm.doc },
				callback: (r) => render(frm, r.message || []),
			});
		}, DEBOUNCE_MS);
	}

	function render(frm, rows) {
		frm.dashboard.clear_headline();
		const flagged = rows.filter((r) => r.status !== "Within Budget");
		if (!flagged.length) {
			if (rows.length) {
				const top = rows.reduce((a, b) => (a.percent > b.percent ? a : b));
				frm.dashboard.set_headline_alert(
					__("Budget OK: {0} at {1}% after this document", [top.budget_head, top.percent]), "green");
			}
			return;
		}
		const overrun = flagged.some((r) => r.status === "Overrun");
		const text = flagged.map((r) => r.budgeted
			? __("{0}: {1}% of target", [r.budget_head, r.percent])
			: __("{0}: not budgeted", [r.budget_head])).join(" · ");
		frm.dashboard.set_headline_alert(
			(overrun ? __("Budget overrun") : __("Budget warning")) + " — " + text, overrun ? "red" : "orange");
	}

	const handlers = { refresh: preview, after_save: preview };
	frappe.ui.form.on("Material Request", handlers);
	frappe.ui.form.on("Purchase Order", handlers);

	const row = { qty: (frm) => preview(frm), rate: (frm) => preview(frm), budget_head: (frm) => preview(frm),
		project: (frm) => preview(frm), items_remove: (frm) => preview(frm) };
	frappe.ui.form.on("Material Request Item", row);
	frappe.ui.form.on("Purchase Order Item", row);
})();
