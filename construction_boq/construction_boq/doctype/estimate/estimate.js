frappe.ui.form.on('Estimate', {
	refresh: function(frm) {
		update_work_title_options(frm);

		if (!frm.is_new()) {
			frm.add_custom_button(__('Quotation'), function() {
				frappe.model.open_mapped_doc({ method: 'construction_boq.utils.estimate_quotation.make_quotation', frm: frm });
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
	// components work title is now a link to Item
}

frappe.ui.form.on('Estimate Component', {
	variant: function(frm, cdt, cdn) {
		var row = locals[cdt][cdn];
		if (!row.variant) {
			frappe.model.set_value(cdt, cdn, 'variant_amount', 0);
			return;
		}
		frappe.db.get_value('Estimate Variant', row.variant, 'amount').then(function(r) {
			frappe.model.set_value(cdt, cdn, 'variant_amount', (r.message && r.message.amount) || 0);
		});
	}
});


frappe.ui.form.on('Estimate', {
	setup: function(frm) {
		frm.set_query('work_title', 'works', function() {
			return { query: 'construction_boq.utils.estimate_quotation.work_item_query' };
		});
	}
});


frappe.ui.form.on('Estimate', {
	setup: function(frm) {
		frm.set_query('work_title', 'components', function() {
			var codes = (frm.doc.works || []).map(function(w) { return w.work_title; }).filter(Boolean);
			return { query: 'construction_boq.utils.estimate_quotation.work_item_query', filters: { codes: codes } };
		});
	}
});
