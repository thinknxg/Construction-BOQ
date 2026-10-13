frappe.ui.form.on("Engineering Document", {
	setup(frm) {
		frm.set_query("boq", () => ({ filters: frm.doc.project ? { project: frm.doc.project } : {} }));
	},

	refresh(frm) {
		const locked = ["Approved", "Issued"].includes(frm.doc.status);
		frm.toggle_enable(["current_file", "title", "document_type"], !locked);

		if (locked && frappe.user.has_role(["Document Controller", "System Manager"])) {
			frm.add_custom_button(__("New Revision"), () => new_revision_dialog(frm));
		}

		frm.dashboard.add_indicator(__("Rev {0}", [frm.doc.current_revision || "A"]), "blue");
		const count = (frm.doc.revisions || []).length;
		if (count > 1) frm.dashboard.add_indicator(__("{0} revisions", [count]), "grey");

		if (frm.doc.document_type === "RFI" && frm.doc.response_due_date && !frm.doc.rfi_response) {
			const overdue = frappe.datetime.get_diff(frappe.datetime.get_today(), frm.doc.response_due_date) > 0;
			if (overdue) frm.dashboard.set_headline_alert(__("RFI response overdue since {0}",
				[frappe.datetime.str_to_user(frm.doc.response_due_date)]), "red");
		}
		if (locked) {
			frm.set_intro(__("This revision is locked. Use New Revision to issue changes."), "blue");
		}
	},
});

function new_revision_dialog(frm) {
	const d = new frappe.ui.Dialog({
		title: __("Create Revision after {0}", [frm.doc.current_revision]),
		fields: [
			{ fieldname: "description", fieldtype: "Small Text", label: __("What changed"), reqd: 1 },
			{ fieldname: "file", fieldtype: "Attach", label: __("Revised File") },
		],
		primary_action_label: __("Create Revision"),
		primary_action(v) {
			frm.call("create_new_revision", { description: v.description, file: v.file }).then((r) => {
				d.hide();
				frappe.show_alert({ message: __("Revision {0} created in Draft", [r.message]), indicator: "green" });
				frm.reload_doc();
			});
		},
	});
	d.show();
}
