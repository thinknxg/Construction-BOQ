frappe.ui.form.on("Cutting Plan", {
	refresh(frm) {
		if (frm.is_new()) return;
		if (frm.doc.status === "Draft") {
			frm.add_custom_button(__("Generate Plan"), () => frm.call("generate").then(() => frm.reload_doc()));
			if ((frm.doc.bars || []).length) {
				frm.add_custom_button(__("Release"), () => frappe.confirm(
					__("Release this plan? Remnants it uses are consumed and its reusable offcuts become new remnants."),
					() => frm.call("release").then(() => frm.reload_doc())), __("Actions"));
			}
		}
		if (frm.doc.status === "Released") {
			frm.add_custom_button(__("Cancel Plan"), () => frappe.confirm(
				__("Cancel this plan and restore its remnants?"), () => frm.call("cancel_plan").then(() => frm.reload_doc())), __("Actions"));
		}
		if ((frm.doc.bars || []).length) {
			frappe.call({ method: "construction_boq.utils.cutting_plan.export_formats" }).then((r) => {
				(r.message || []).forEach((fmt) => frm.add_custom_button(fmt, () => {
					frm.call("export", { fmt }).then((res) => {
						const m = res.message;
						const blob = new Blob([m.content], { type: "text/plain;charset=utf-8" });
						const a = document.createElement("a");
						a.href = URL.createObjectURL(blob);
						a.download = m.filename;
						a.click();
						URL.revokeObjectURL(a.href);
					});
				}, __("Export")));
			});
		}
	},
});
