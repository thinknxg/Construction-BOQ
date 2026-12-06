/* Catalogue import menu for list views (Profile, Glass Type): upload a CSV or Excel file, check it first,
 * choose what to do with codes that already exist, then import. Usage: construction_boq.catalogue.attach(listview, "Profile") */
frappe.provide("construction_boq.catalogue");

construction_boq.catalogue.attach = function (list, kind, opts) {
	opts = opts || {};
	const method = opts.method || "construction_boq.utils.catalogue_importer.import_catalogue";
	const template_method = opts.template_method || "construction_boq.utils.catalogue_importer.template";
	const label = opts.menu_label || __("Import Catalogue (CSV / Excel)");
	const e = frappe.utils.escape_html;
	const run = (file_url, dry, on_duplicate) => frappe.call({
		method, args: Object.assign({ file_url, kind, dry_run: dry ? 1 : 0, on_duplicate }, opts.extra_args || {}), freeze: true });
	const show = (r, file_url, dry, on_duplicate) => {
		const m = r.message;
		let html = `<p>${__("Create")}: <b>${m.created}</b> &nbsp; ${__("Update")}: <b>${m.updated}</b> &nbsp; ${__("Skip")}: <b>${m.skipped || 0}</b></p>`;
		if (m.errors.length) html += `<div class="text-danger">` + m.errors.slice(0, 100).map((x) => `${__("Line")} ${x.line}: ${e(x.message)}`).join("<br>")
			+ (m.errors.length > 100 ? `<br>${__("and {0} more", [m.errors.length - 100])}` : "") + `</div>`;
		const d = new frappe.ui.Dialog({
			title: dry ? __("Catalogue check") : __("Catalogue imported"), fields: [{ fieldtype: "HTML", options: html }],
			primary_action_label: dry && m.ok ? __("Import") : __("Close"),
			primary_action: () => { d.hide(); if (dry && m.ok) run(file_url, false, on_duplicate).then((r2) => { show(r2, file_url, false, on_duplicate); list.refresh(); }); },
		});
		d.show();
	};
	list.page.add_menu_item(label, () => {
		const ask = new frappe.ui.Dialog({
			title: __("Import {0} catalogue", [__(kind)]),
			fields: (opts.ask_fields || []).concat([
				{ fieldname: "on_duplicate", fieldtype: "Select", label: __("If the code already exists"), default: "update",
					options: [{ value: "update", label: __("Update it") }, { value: "skip", label: __("Skip it") }, { value: "error", label: __("Stop with an error") }],
					description: __("Codes that differ only by spacing or punctuation (FR-1 / fr 1) are always rejected as duplicates.") },
			]),
			primary_action_label: __("Choose file"),
			primary_action: (v) => {
				ask.hide();
				if (opts.collect) opts.collect(v);
				new frappe.ui.FileUploader({
					restrictions: { allowed_file_types: [".csv", ".xlsx"] },
					on_success: (f) => run(f.file_url, true, v.on_duplicate).then((r) => show(r, f.file_url, true, v.on_duplicate)),
				});
			},
		});
		ask.show();
	});
	list.page.add_menu_item(__("Download Catalogue Template"), () => {
		frappe.call(template_method, { kind }).then((r) => {
			const a = document.createElement("a");
			a.href = URL.createObjectURL(new Blob([r.message], { type: "text/csv" }));
			a.download = kind.toLowerCase().replace(/ /g, "_") + "_catalogue_template.csv";
			a.click();
			URL.revokeObjectURL(a.href);
		});
	});
};
