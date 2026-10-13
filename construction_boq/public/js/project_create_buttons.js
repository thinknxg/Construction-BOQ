frappe.ui.form.on("Project", {
	refresh(frm) {
		if (frm.is_new()) return;

		// BOQ and Project Budget of the main project's own (base) scope
		frm.add_custom_button(__("BOQ"), () => {
			frappe.new_doc("BOQ", { project: frm.doc.name, company: frm.doc.company, customer: frm.doc.customer });
		}, __("Create"));

		frm.add_custom_button(__("Project Budget"), () => {
			const opts = { project: frm.doc.name, company: frm.doc.company };
			frappe.model.with_doctype("Project Budget", () => {
				// If the project has exactly one submitted base BOQ and the budget has a BOQ field, pre-fill it
				frappe.db.get_list("BOQ", { filters: { project: frm.doc.name, docstatus: 1 }, fields: ["name", "project_revision"], limit: 20 })
					.then((rows) => {
						const base = rows.filter((r) => !r.project_revision);
						if (base.length === 1 && frappe.meta.has_field("Project Budget", "boq")) {
							opts.boq = base[0].name;
						}
						frappe.new_doc("Project Budget", opts);
					});
			});
		}, __("Create"));

		// Project Revisions (addon scopes) stay on this project: they are not separate projects
		frm.add_custom_button(__("Project Revision"), () => {
			frappe.new_doc("Project Revision", { project: frm.doc.name });
		}, __("Create"));

		frm.add_custom_button(__("Project Revisions"), () => {
			frappe.set_route("List", "Project Revision", { project: frm.doc.name });
		}, __("View"));

		frappe.db.get_list("Project Revision", {
			filters: { project: frm.doc.name },
			fields: ["name", "revision_title", "status"],
			order_by: "creation asc",
			limit: 50,
		}).then((rows) => {
			if (frm.__revisions_section) {
				frm.__revisions_section.remove();
				frm.__revisions_section = null;
			}
			if (!rows.length) return;
			const esc = frappe.utils.escape_html;
			const lines = rows.map((r) =>
				`<div style="padding:3px 0">${frappe.utils.get_form_link("Project Revision", r.name, true)}`
				+ ` &nbsp; ${esc(r.revision_title || "")} &nbsp; <span class="text-muted">${esc(r.status || "")}</span></div>`
			).join("");
			frm.__revisions_section = frm.dashboard.add_section(lines, __("Project Revisions ({0})", [rows.length]));
			if (frm.dashboard.show) frm.dashboard.show();
		});
	},
});
