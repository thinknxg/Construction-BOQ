frappe.ui.form.on("Fabrication Inspection", {
	refresh(frm) {
		if (frm.doc.docstatus === 0 && !frm.is_new()) {
			frm.add_custom_button(__("Reload Checklist"), () => {
				frappe.confirm(__("Replace all readings with the checklist?"), () =>
					frm.call("load_checklist").then(() => frm.dirty()));
			});
		}
	},
});
frappe.ui.form.on("Fabrication Inspection Reading", {
	actual(frm, cdt, cdn) {
		const r = locals[cdt][cdn];
		if (r.check_type === "Measurement" && r.actual !== null && r.expected !== null) {
			frappe.model.set_value(cdt, cdn, "result", Math.abs(r.actual - r.expected) <= (r.tolerance_mm || 0) + 1e-9 ? "Pass" : "Fail");
		}
	},
});
