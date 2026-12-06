frappe.ui.form.on("Glass Cutting Plan", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("Generate Layout"), () => frm.call("generate").then(() => frm.reload_doc()));
		if ((frm.doc.sheets || []).length) {
			frm.add_custom_button(__("Show Sheets"), () => {
				frm.call("sheet_images").then((r) => {
					const html = (r.message || []).map((s) => `<div style="margin-bottom:14px"><b>${frappe.utils.escape_html(s.title)}</b><br>${s.svg}</div>`).join("");
					frappe.msgprint({ title: __("Sheet layouts"), message: html, wide: true });
				});
			});
			frm.add_custom_button(__("Download CSV"), () => {
				frm.call("export").then((res) => {
					const m = res.message;
					const a = document.createElement("a");
					a.href = URL.createObjectURL(new Blob([m.content], { type: "text/csv;charset=utf-8" }));
					a.download = m.filename;
					a.click();
					URL.revokeObjectURL(a.href);
				});
			});
		}
	},
});
