function boq_sub_field() {
	const f = (frappe.get_meta("BOQ").fields || []).find((d) => d.label === "Sub Project" && d.options === "Project");
	return f && f.fieldname;
}

frappe.ui.form.on("BOQ", {
	setup(frm) {
		// Project = main projects only; Sub Project = the sub projects of the chosen project
		frm.set_query("project", () => ({ filters: { parent_project: ["is", "not set"] } }));
		const sub = boq_sub_field();
		if (sub) {
			frm.set_query(sub, () => ({ filters: { parent_project: frm.doc.project || "__none__" } }));
		}
	},

	project(frm) {
		const sub = boq_sub_field();
		if (!sub) return;
		if (!frm.doc.project) {
			frm.set_value(sub, null);
			return;
		}
		frappe.db.get_value("Project", frm.doc.project, "parent_project").then((r) => {
			const main = r.message && r.message.parent_project;
			if (main) {
				// a sub project was picked as the Project: move it to Sub Project
				const picked = frm.doc.project;
				frm.set_value(sub, picked);
				frm.set_value("project", main);
				return;
			}
			const current = frm.doc[sub];
			if (!current) return;
			frappe.db.get_value("Project", current, "parent_project").then((s) => {
				if (!s.message || s.message.parent_project !== frm.doc.project) frm.set_value(sub, null);
			});
		});
	},
});
