frappe.listview_settings["Profile"] = {
	onload(list) {
		list.page.add_menu_item(__("Import Catalogue (CSV)"), () => {
			const run = (file_url, dry) => frappe.call({ method: "construction_boq.utils.catalogue_importer.import_profiles", args: { file_url, dry_run: dry ? 1 : 0 }, freeze: true });
			const show = (r, file_url, dry) => {
				const m = r.message, e = frappe.utils.escape_html;
				let html = `<p>${__("Create")}: <b>${m.created}</b> &nbsp; ${__("Update")}: <b>${m.updated}</b></p>`;
				if (m.errors.length) html += `<div class="text-danger">` + m.errors.map((x) => `${__("Line")} ${x.line}: ${e(x.message)}`).join("<br>") + `</div>`;
				const d = new frappe.ui.Dialog({
					title: dry ? __("Catalogue check") : __("Catalogue imported"), fields: [{ fieldtype: "HTML", options: html }],
					primary_action_label: dry && m.ok ? __("Import") : __("Close"),
					primary_action: () => { d.hide(); if (dry && m.ok) run(file_url, false).then((r2) => { show(r2, file_url, false); list.refresh(); }); },
				});
				d.show();
			};
			new frappe.ui.FileUploader({
				restrictions: { allowed_file_types: [".csv"] },
				on_success: (f) => run(f.file_url, true).then((r) => show(r, f.file_url, true)),
			});
		});
		list.page.add_menu_item(__("Download Catalogue Template"), () => {
			frappe.call("construction_boq.utils.catalogue_importer.template").then((r) => {
				const a = document.createElement("a");
				a.href = URL.createObjectURL(new Blob([r.message], { type: "text/csv" }));
				a.download = "profile_catalogue_template.csv";
				a.click();
				URL.revokeObjectURL(a.href);
			});
		});
	},
};
