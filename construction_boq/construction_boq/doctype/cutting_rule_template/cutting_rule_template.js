frappe.ui.form.on("Cutting Rule Template", {
	refresh: function (frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("Apply to Profile System"), () => {
			frappe.prompt([
				{ fieldname: "profile_system", fieldtype: "Link", options: "Profile System", label: __("Profile System"), reqd: 1,
					get_query: () => ({ filters: Object.assign({ disabled: 0 }, frm.doc.material_type ? { material_type: frm.doc.material_type } : {}) }) },
				{ fieldname: "replace", fieldtype: "Check", label: __("Replace the system's existing rules"), default: 0 },
			], (v) => frm.call({ doc: frm.doc, method: "apply_to_system", args: v, freeze: true })
				.then((r) => frappe.show_alert({ message: __("{0} rule(s) copied to {1}", [r.message, v.profile_system]), indicator: "green" })),
			__("Apply Cutting Rule Template"), __("Apply"));
		});
	},
});
