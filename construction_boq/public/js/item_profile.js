// Item form: "Is Profile?" shows the Profile details; saving the Item creates / updates the Profile with the same code.
frappe.ui.form.on("Item", {
	refresh(frm) {
		frm.toggle_display("pf_section", !!frm.doc.is_profile);
		if (frm.doc.is_profile && frm.doc.profile) {
			frm.add_custom_button(__("Open Profile"), () => frappe.set_route("Form", "Profile", frm.doc.profile), __("View"));
		}
		if (frm.doc.is_profile && !frm.is_new() && frm.doc.profile && frm.doc.profile !== frm.doc.item_code) {
			frm.dashboard.set_headline_alert(__("Profile {0} does not match the Item Code.", [frm.doc.profile]), "orange");
		}
	},
	is_profile(frm) {
		if (frm.doc.is_profile && !flt(frm.doc.pf_stock_length)) frm.set_value("pf_stock_length", 6000);
		frm.toggle_display("pf_section", !!frm.doc.is_profile);
		if (frm.doc.is_profile && frm.doc.profile && frm.doc.profile !== frm.doc.item_code) {
			frappe.show_alert({ message: __("This Item is linked to Profile {0}. Clear the Profile field before making it a Profile Item.", [frm.doc.profile]), indicator: "orange" });
		}
	},
});
