frappe.ui.form.on("Project Revision", {
	refresh(frm) {
		if (frm.is_new()) return;

		frm.add_custom_button(__("BOQ"), () => {
			frappe.new_doc("BOQ", {
				project: frm.doc.project, project_revision: frm.doc.name,
				company: frm.doc.company, customer: frm.doc.customer,
			});
		}, __("Create"));

		frm.add_custom_button(__("Project Budget"), () => {
			frappe.new_doc("Project Budget", {
				project: frm.doc.project, project_revision: frm.doc.name, company: frm.doc.company,
			});
		}, __("Create"));

		frm.add_custom_button(__("Main Project"), () => {
			frappe.set_route("Form", "Project", frm.doc.project);
		}, __("View"));

		frm.dashboard.set_headline(__("Project Revision of main project {0}", [
			frappe.utils.get_form_link("Project", frm.doc.project, true)]));

		const next = { "Draft": "Approved", "Approved": "In Progress", "In Progress": "Completed", "Completed": "Closed" }[frm.doc.status];
		if (false) {
			frm.add_custom_button(__("Mark {0}", [__(next)]), () => {
				frm.set_value("status", next);
				frm.save();
			}).addClass("btn-primary");
		}
	},
});
