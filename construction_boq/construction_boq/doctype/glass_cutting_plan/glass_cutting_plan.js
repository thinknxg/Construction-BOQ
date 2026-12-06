frappe.ui.form.on("Glass Cutting Plan", {
	refresh(frm) {
		if (frm.is_new()) return;
		const has = (frm.doc.sheets || []).length;
		if (frm.doc.status === "Draft") {
			frm.add_custom_button(__("Generate Layout"), () => frm.call("generate").then(() => frm.reload_doc()));
			if (has) {
				frm.add_custom_button(__("Release"), () => frappe.confirm(
					__("Release this plan? Remnants it uses are consumed and its reusable offcuts become new Glass Remnants."),
					() => frm.call("release").then(() => frm.reload_doc())), __("Actions"));
			}
		}
		if (frm.doc.status === "Released") {
			frm.add_custom_button(__("Cancel Plan"), () => frappe.confirm(
				__("Cancel this plan and restore its remnants?"), () => frm.call("cancel_plan").then(() => frm.reload_doc())), __("Actions"));
		}
		if (has) {
			frm.add_custom_button(__("Show Sheets"), () => {
				frm.call("sheet_images").then((r) => {
					const html = (r.message || []).map((s) => `<div style="margin-bottom:14px"><b>${frappe.utils.escape_html(s.title)}</b><br>${s.svg}</div>`).join("");
					frappe.msgprint({ title: __("Sheet layouts"), message: html, wide: true });
				});
			});
			frm.call("export_formats").then((r) => {
				(r.message || []).forEach((fmt) => frm.add_custom_button(fmt, () => {
					frm.call("export", { fmt }).then((res) => {
						const m = res.message;
						const a = document.createElement("a");
						a.href = URL.createObjectURL(new Blob([m.content], { type: "text/plain;charset=utf-8" }));
						a.download = m.filename;
						a.click();
						URL.revokeObjectURL(a.href);
					});
				}, __("Export")));
			});
		}
	},
});
