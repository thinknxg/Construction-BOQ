const PR_DOCS = {
	"Purchase Order": "Purchase Order Item", "Purchase Receipt": "Purchase Receipt Item",
	"Purchase Invoice": "Purchase Invoice Item", "Stock Entry": "Stock Entry Detail",
	"Sales Order": "Sales Order Item", "Sales Invoice": "Sales Invoice Item",
	"Delivery Note": "Delivery Note Item", "Payment Entry": null,
	"Material Request": "Material Request Item", "Journal Entry": "Journal Entry Account",
};

function pr_main_project(revision) {
	return frappe.db.get_value("Project Revision", revision, "project").then((r) => r.message && r.message.project);
}

Object.keys(PR_DOCS).forEach((dt) => {
	// header: picking a revision fills the main project and the rows
	frappe.ui.form.on(dt, {
		project_revision(frm) {
			if (!frm.doc.project_revision) return;
			pr_main_project(frm.doc.project_revision).then((main) => {
				if (!main) return;
				if (frm.fields_dict.project) frm.set_value("project", main);
				(frm.doc.items || frm.doc.accounts || []).forEach((row) => {
					frappe.model.set_value(row.doctype, row.name, "project_revision", frm.doc.project_revision);
					frappe.model.set_value(row.doctype, row.name, "project", main);
				});
			});
		},
	});
	// row: picking a revision on a line fills that line's main project
	if (PR_DOCS[dt]) {
		frappe.ui.form.on(PR_DOCS[dt], {
			project_revision(frm, cdt, cdn) {
				const row = locals[cdt][cdn];
				if (!row.project_revision) return;
				pr_main_project(row.project_revision).then((main) => {
					if (main) frappe.model.set_value(cdt, cdn, "project", main);
				});
			},
		});
	}
});
