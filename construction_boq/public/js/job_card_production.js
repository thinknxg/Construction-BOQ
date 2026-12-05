frappe.ui.form.on("Job Card", {
	refresh(frm) {
		if (frm.is_new() || frm.doc.docstatus === 2) return;
		frm.add_custom_button(__("Create Inspection"), () => {
			frappe.call({
				method: "construction_boq.utils.production.make_inspection",
				args: { job_card: frm.doc.name },
				freeze: true,
				callback: (r) => r.message && frappe.set_route("Form", "Fabrication Inspection", r.message),
			});
		}, __("Quality"));
	},
});
