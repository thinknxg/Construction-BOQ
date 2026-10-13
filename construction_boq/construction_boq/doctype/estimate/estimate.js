frappe.ui.form.on('Estimate', {
	refresh: function(frm) {
		update_work_title_options(frm);

		if (!frm.is_new()) {
			frm.add_custom_button(__('Quotation'), function() {
				frappe.new_doc('Quotation', { estimate: frm.doc.name });
			}, __('Create'));
		}
	}
});

frappe.ui.form.on('Estimate Work', {
	work_title: function(frm) {
		update_work_title_options(frm);
	},
	profit_percent: function(frm, cdt, cdn) {
		let row = locals[cdt][cdn];
		let new_value = row.profit_percent;

		(frm.doc.works || []).forEach(function(w) {
			w.profit_percent = new_value;
		});

		frm.refresh_field('works');
		frm.dirty();
	},
	works_add: function(frm) {
		update_work_title_options(frm);
	},
	works_remove: function(frm) {
		update_work_title_options(frm);
	}
});

function update_work_title_options(frm) {
	let titles = (frm.doc.works || [])
		.map(w => w.work_title)
		.filter(Boolean);

	frm.fields_dict.components.grid.update_docfield_property(
		'work_title', 'options', titles.join('\n')
	);
	frm.fields_dict.components.grid.refresh();
}
