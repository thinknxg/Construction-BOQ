/* Estimate enhancements: Works Profile Templates, Work Title images, Item Group-wise rates,
 * Work Title-wise components, Total LM / Perimeter and automatic Fasteners & Gaskets / Silicone qty.
 *
 * The calculation functions below mirror construction_boq/utils/estimate_calc.py exactly
 * (ROUND_HALF_UP; Total LM / Perimeter to 2 dp, automatic quantities to 3 dp). The server remains
 * the source of truth on save.
 */
frappe.provide("construction_boq.estimate");

(function () {
	const E = construction_boq.estimate;

	// ------------------------------------------------------------------ calculations
	E.round = function (v, p) {
		v = Number(v) || 0;
		return Number(Math.round(Number(v + "e" + p)) + "e-" + p);
	};
	E.total_lm = (w, h, q) => E.round(((flt(w) * flt(q)) + (flt(h) * flt(q))) / 100, 2);
	E.perimeter = (w, h) => E.round((2 * (flt(w) + flt(h))) / 100, 2);
	E.perimeter_qty = (per, div) => E.round(flt(per) / (flt(div) || 4), 3);
	E.lm_qty = (lm) => E.round(lm, 3);

	E.work_dimensions = function (works) {
		const out = {};
		(works || []).forEach((w) => {
			if (!w.work_title) return;
			const d = out[w.work_title] || (out[w.work_title] = { total_lm: 0, perimeter: 0, area: 0, qty: 0 });
			d.total_lm = E.round(d.total_lm + E.total_lm(w.width, w.height, w.qty), 2);
			d.perimeter = E.round(d.perimeter + E.perimeter(w.width, w.height), 2);
			d.area = E.round(d.area + flt(w.width) * flt(w.height) * flt(w.qty) / 10000, 3);
			d.qty = E.round(d.qty + flt(w.qty), 3);
		});
		return out;
	};

	E.rule_qty = function (basis, dim, divisor, multiplier) {
		const key = { "Total LM": "total_lm", "Perimeter": "perimeter", "Area": "area", "Quantity": "qty" }[basis];
		if (!key) return null;
		return E.round(flt(dim[key]) / (flt(divisor) || 1) * (flt(multiplier) || 1), 3);
	};

	// rules: {item_group: {basis, divisor, multiplier}} from BOQ Settings > Estimate Quantity Rules
	E.auto_qty = function (row, dims, s) {
		const d = dims[row.work_title];
		const r = s && s.rules && s.rules[row.item_group];
		if (!d || !row.item_group || !r) return null;
		return E.rule_qty(r.basis, d, r.divisor, r.multiplier);
	};

	E.group_rates = function (frm) {
		const m = {};
		(frm.doc.item_group_rates || []).forEach((r) => { if (r.item_group) m[r.item_group] = flt(r.rate); });
		return m;
	};

	E.variant_rates = function (frm) {
		const m = {};
		(frm.doc.variant_rates || []).forEach((r) => { if (r.variant) m[r.variant] = flt(r.amount); });
		return m;
	};

	// Starting amount for a row's variant: this project's Variant Rate, else the Estimate Variant master.
	E.variant_default = function (frm, variant) {
		if (!variant) return 0;
		const pr = E.variant_rates(frm);
		if (pr[variant] !== undefined) return pr[variant];
		const v = (frm._boq_variants || []).find((x) => x.name === variant);
		return flt(v && v.amount);
	};

	// Programmatic edits must not look like hand-typed ones (those flag a row as manual).
	E.quietly = function (frm, fn) {
		const was = frm._boq_busy;
		frm._boq_busy = true;
		try { fn(); } finally { frm._boq_busy = was; }
	};

	// Single client-side pass, same order as works_profile.sync_estimate + Estimate.validate.
	E.recalc = function (frm) {
		if (frm._boq_busy) return;
		frm._boq_busy = true;
		try {
			const doc = frm.doc;
			(doc.works || []).forEach((w) => {
				w.area = flt(w.width) * flt(w.height) / 10000;
				w.total_lm = E.total_lm(w.width, w.height, w.qty);
				w.perimeter = E.perimeter(w.width, w.height);
			});
			const dims = E.work_dimensions(doc.works);
			const s = frm._boq_settings;
			const totals = {};
			(doc.components || []).forEach((c) => {
				const q = E.auto_qty(c, dims, s);
				if (q !== null) c.qty = q;
				const unit = flt(c.rate) + flt(c.variant ? c.variant_amount : 0);
				c.amount = flt(c.weight) ? flt(c.weight) * flt(c.qty) * unit : flt(c.qty) * unit;
				totals[c.work_title] = (totals[c.work_title] || 0) + c.amount;
			});
			let grand = 0;
			(doc.works || []).forEach((w) => {
				w.mat_price = totals[w.work_title] || 0;
				w.labour = flt(w.labour_qty) * flt(w.labour_rate);
				w.transport = flt(w.transport_qty) * flt(w.transport_rate);
				w.total_mat = w.mat_price + w.labour + w.transport + flt(w.misc);
				w.oh_amount = w.total_mat * flt(w.oh_percent) / 100;
				w.net_amount = w.total_mat + w.oh_amount + w.total_mat * flt(w.profit_percent) / 100;
				grand += w.net_amount;
			});
			doc.grand_total = grand;
		} finally {
			frm._boq_busy = false;
		}
		frm.refresh_field("works");
		frm.refresh_field("components");
		frm.refresh_field("grand_total");
		E.refresh_view(frm);
		E.decorate_images(frm);
	};

	// ------------------------------------------------------------------ images (thumbnail + hover preview)
	E.img_html = (url, cls) => url ? `<img class="${cls || "boq-thumb"}" src="${frappe.utils.escape_html(url)}" data-full="${frappe.utils.escape_html(url)}" alt="">` : "";

	E.decorate_images = function (frm) {
		const grid = frm.fields_dict.works && frm.fields_dict.works.grid;
		if (!grid) return;
		if (frm._boq_obs) frm._boq_obs.disconnect();
		(grid.grid_rows || []).forEach((gr) => {
			const cell = gr.wrapper && gr.wrapper.find('.grid-static-col[data-fieldname="profile_image"] .static-area');
			if (!cell || !cell.length) return;
			const url = gr.doc && gr.doc.profile_image;
			const cur = cell.find("img.boq-thumb").attr("src");
			if ((url || "") === (cur || "")) return;
			cell.html(E.img_html(url));
		});
		if (frm._boq_obs && grid.wrapper && grid.wrapper[0]) {
			frm._boq_obs.observe(grid.wrapper[0], { childList: true, subtree: true });
		}
	};

	E.bind_global = function () {
		if (window._boq_thumb_bound) return;
		window._boq_thumb_bound = true;
		const hide = () => $("#boq-img-popup").remove();
		$(document).on("mouseover.boqthumb", "img.boq-thumb", function (e) {
			hide();
			const src = $(this).attr("data-full");
			if (!src) return;
			const r = this.getBoundingClientRect();
			const pop = $('<div id="boq-img-popup"><img></div>').appendTo("body");
			pop.find("img").attr("src", src);
			const left = Math.min(r.right + 10, window.innerWidth - 340);
			const top = Math.max(8, Math.min(r.top - 20, window.innerHeight - 340));
			pop.css({ left: left + "px", top: top + "px" });
		});
		$(document).on("mouseout.boqthumb", "img.boq-thumb", hide);
		$(window).on("scroll.boqthumb", hide);
		$(document).on("page-change.boqthumb", hide);
	};

	E.inject_css = function () {
		if (document.getElementById("boq-estimate-css")) return;
		const css = `
		img.boq-thumb { width: 32px; height: 32px; object-fit: cover; border-radius: 4px; border: 1px solid var(--border-color); cursor: zoom-in; }
		#boq-img-popup { position: fixed; z-index: 2000; background: var(--card-bg, #fff); border: 1px solid var(--border-color); border-radius: 8px; padding: 6px; box-shadow: var(--shadow-lg, 0 8px 24px rgba(0,0,0,.2)); pointer-events: none; }
		#boq-img-popup img { display: block; max-width: 320px; max-height: 320px; border-radius: 4px; }
		.boq-cv-bar { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; margin-bottom: 10px; }
		.boq-cv-bar select { max-width: 320px; }
		.boq-cv-bulk { display: none; gap: 8px; align-items: center; flex-wrap: wrap; margin: 0 0 10px; padding: 6px 10px; border-radius: 6px; background: var(--bg-blue, #e8f1fb); }
		.boq-cv-bulk.boq-on { display: flex; }
		.boq-cv-table .boq-cv-sel { width: 28px; text-align: center; } .boq-cv-table tr.boq-selected td { background: var(--bg-blue, #eef5fd); }
		.boq-cv-section { border: 1px solid var(--border-color); border-radius: 8px; margin-bottom: 10px; overflow: hidden; }
		.boq-cv-section.boq-active { border-color: var(--primary); box-shadow: 0 0 0 2px var(--primary); }
		.boq-cv-head { display: flex; align-items: center; gap: 10px; padding: 8px 12px; cursor: pointer; background: var(--control-bg, #f4f5f6); }
		.boq-cv-section.boq-active .boq-cv-head { background: var(--primary); color: #fff; }
		.boq-cv-section.boq-active .boq-cv-head .text-muted { color: rgba(255,255,255,.85) !important; }
		.boq-cv-head .boq-cv-title { font-weight: 600; flex: 1; }
		.boq-cv-badge { font-size: 11px; padding: 1px 8px; border-radius: 10px; background: #fff; color: var(--primary); }
		.boq-cv-table { width: 100%; font-size: var(--text-sm, 12px); }
		.boq-cv-table th { font-weight: 500; color: var(--text-muted); padding: 4px 8px; border-bottom: 1px solid var(--border-color); }
		.boq-cv-table td { padding: 3px 8px; vertical-align: middle; border-bottom: 1px solid var(--border-color); }
		.boq-cv-table td.boq-cv-desc { max-width: 280px; white-space: normal; color: var(--text-muted); }
		.boq-cv-table input, .boq-cv-table select { width: 100%; min-width: 70px; height: 26px; font-size: 12px; }
		.boq-cv-table .num { text-align: right; }
		.boq-cv-collapsed .boq-cv-table, .boq-cv-collapsed .boq-cv-empty { display: none; }
		.boq-cv-empty { padding: 8px 12px; color: var(--text-muted); }`;
		$('<style id="boq-estimate-css">').text(css).appendTo("head");
	};

	// ------------------------------------------------------------------ components grouped by Work Title
	const esc = (v) => frappe.utils.escape_html(v == null ? "" : String(v));
	const fmt = (v) => format_currency(v, frappe.defaults.get_default("currency"));

	E.work_titles = function (frm) {
		const seen = [];
		(frm.doc.works || []).forEach((w) => { if (w.work_title && seen.indexOf(w.work_title) < 0) seen.push(w.work_title); });
		return seen;
	};

	E.work_label = function (frm, code) {
		const w = (frm.doc.works || []).find((x) => x.work_title === code);
		return (w && w.item_name) || code;
	};

	E.structure = (frm) => E.work_titles(frm).join("|") + "#" + (frm.doc.components || []).map((c) => c.name + ":" + c.work_title).join(",");

	E.set_active = function (frm, code) {
		frm._boq_active = code || null;
		const $w = frm.fields_dict.components_view && frm.fields_dict.components_view.$wrapper;
		if (!$w) return;
		$w.find(".boq-cv-section").each(function () {
			$(this).toggleClass("boq-active", $(this).attr("data-wt") === code);
		});
		$w.find(".boq-cv-select").val(code || "");
		$w.find(".boq-cv-add").prop("disabled", !code);
	};

	E.render_view = function (frm) {
		const fld = frm.fields_dict.components_view;
		if (!fld) return;
		const titles = E.work_titles(frm);
		const comps = frm.doc.components || [];
		const orphans = comps.filter((c) => titles.indexOf(c.work_title) < 0);
		if (!frm._boq_active || titles.indexOf(frm._boq_active) < 0) frm._boq_active = titles[0] || null;
		const s = frm._boq_settings || {};
		const variants = frm._boq_variants || [];
		const editable = frm.doc.docstatus === 0;

		const row_html = (c) => {
			const auto = E.auto_qty(c, E.work_dimensions(frm.doc.works), s) !== null;
			const vopts = ['<option value=""></option>'].concat(variants.map((v) =>
				`<option value="${esc(v.name)}" ${v.name === c.variant ? "selected" : ""}>${esc(v.name)}</option>`)).join("");
			const sel = frm._boq_sel && frm._boq_sel.has(c.name);
			return `<tr data-name="${esc(c.name)}" class="${sel ? "boq-selected" : ""}">
				${editable ? `<td class="boq-cv-sel"><input type="checkbox" class="boq-cv-chk" ${sel ? "checked" : ""}></td>` : ""}
				<td>${esc(c.item_group)}</td>
				<td>${esc(c.item_code)}</td>
				<td class="boq-cv-desc">${esc(c.item_name)}</td>
				<td class="num"><input type="number" step="any" class="form-control" data-f="qty" value="${flt(c.qty)}" ${auto || !editable ? "readonly" : ""} ${auto ? 'title="' + __("Calculated from the work dimensions") + '"' : ""}></td>
				<td class="num"><input type="number" step="any" class="form-control" data-f="rate" value="${flt(c.rate)}" ${editable ? "" : "readonly"}></td>
				<td><select class="form-control" data-f="variant" ${editable ? "" : "disabled"}>${vopts}</select></td>
				<td class="num"><input type="number" step="any" class="form-control" data-f="variant_amount" value="${flt(c.variant_amount)}" ${editable && c.variant ? "" : "readonly"}></td>
				<td class="num" data-c="amount">${fmt(c.amount)}</td>
				<td>${editable ? '<button class="btn btn-xs btn-default boq-cv-del" title="' + __("Remove") + '">&times;</button>' : ""}</td>
			</tr>`;
		};

		const section = (code, label, rows, work) => {
			const total = rows.reduce((a, c) => a + flt(c.amount), 0);
			const dim = work ? `${flt(work.width)} × ${flt(work.height)} cm · ${__("Qty")} ${flt(work.qty)} · ${__("LM")} ${flt(work.total_lm).toFixed(2)} · ${__("Perimeter")} ${flt(work.perimeter).toFixed(2)} m` : "";
			return `<div class="boq-cv-section ${code === frm._boq_active ? "boq-active" : ""}" data-wt="${esc(code)}">
				<div class="boq-cv-head">
					${work && work.profile_image ? E.img_html(work.profile_image) : ""}
					<span class="boq-cv-title">${esc(label)}</span>
					<span class="text-muted small">${esc(dim)}</span>
					<span class="boq-cv-badge" data-c="total">${fmt(total)}</span>
					<span class="boq-cv-toggle text-muted">&#9662;</span>
				</div>
				${rows.length ? `<table class="boq-cv-table"><thead><tr>
					${editable ? `<th class="boq-cv-sel"><input type="checkbox" class="boq-cv-chk-all" title="${__("Select all in this Work Title")}"></th>` : ""}
					<th>${__("Item Group")}</th><th>${__("Item")}</th><th>${__("Description")}</th><th class="num">${__("Qty")}</th><th class="num">${__("Rate")}</th>
					<th>${__("Variant")}</th><th class="num">${__("Variant Amount")}</th><th class="num">${__("Amount")}</th><th></th>
					</tr></thead><tbody>${rows.map(row_html).join("")}</tbody></table>`
					: `<div class="boq-cv-empty">${__("No components yet")}</div>`}
			</div>`;
		};

		let html = `<div class="boq-cv-bar">
			<label class="text-muted" style="margin:0">${__("Active Work Title")}</label>
			<select class="form-control input-sm boq-cv-select">${titles.map((t) =>
				`<option value="${esc(t)}" ${t === frm._boq_active ? "selected" : ""}>${esc(E.work_label(frm, t))}</option>`).join("")}</select>
			${editable ? `<button class="btn btn-xs btn-primary boq-cv-add" ${frm._boq_active ? "" : "disabled"}>${__("Add Component")}</button>` : ""}
			<span class="text-muted small">${__("New components are added only under the active Work Title.")}</span></div>`;
		if (editable && comps.length) {
			html += `<div class="boq-cv-bulk">
				<label style="margin:0"><input type="checkbox" class="boq-cv-all"> ${__("Select all")}</label>
				<b class="boq-cv-count"></b>
				<button class="btn btn-xs btn-default" data-bulk="variant">${__("Set Variant")}</button>
				<button class="btn btn-xs btn-default" data-bulk="qty">${__("Set Qty")}</button>
				<button class="btn btn-xs btn-default" data-bulk="move">${__("Move to Work Title")}</button>
				<button class="btn btn-xs btn-default" data-bulk="reset">${__("Reset to Project Rates")}</button>
				<button class="btn btn-xs btn-danger" data-bulk="delete">${__("Delete")}</button>
				<button class="btn btn-xs btn-link" data-bulk="clear">${__("Clear selection")}</button></div>`;
		}
		if (!titles.length) html += `<div class="boq-cv-empty">${__("Add Work Titles in the Works table (or pick a Works Profile Template) first.")}</div>`;
		titles.forEach((t) => {
			html += section(t, E.work_label(frm, t), comps.filter((c) => c.work_title === t), (frm.doc.works || []).find((w) => w.work_title === t));
		});
		if (orphans.length) html += section("", __("Unassigned"), orphans, null);
		fld.$wrapper.html(html);
		frm._boq_structure = E.structure(frm);
		E.bind_view(frm);
		E.update_bulk(frm);
	};

	// Cheap update: refresh computed numbers only, keep focus where the user is typing.
	E.refresh_view = function (frm) {
		const fld = frm.fields_dict.components_view;
		if (!fld) return;
		const $w = fld.$wrapper;
		if (E.structure(frm) !== frm._boq_structure) return E.render_view(frm);
		(frm.doc.components || []).forEach((c) => {
			const $tr = $w.find(`tr[data-name="${c.name}"]`);
			if (!$tr.length) return;
			$tr.find('[data-c="amount"]').text(fmt(c.amount));
			$tr.find('input[data-f="qty"]:not(:focus)').val(flt(c.qty));
			$tr.find('input[data-f="rate"]:not(:focus)').val(flt(c.rate));
			$tr.find('input[data-f="variant_amount"]:not(:focus)').val(flt(c.variant_amount)).prop("readonly", !c.variant || frm.doc.docstatus !== 0);
		});
		$w.find(".boq-cv-section").each(function () {
			const code = $(this).attr("data-wt");
			const total = (frm.doc.components || []).filter((c) => (c.work_title || "") === code).reduce((a, c) => a + flt(c.amount), 0);
			$(this).find('[data-c="total"]').text(fmt(total));
		});
	};

	E.bind_view = function (frm) {
		const $w = frm.fields_dict.components_view.$wrapper;
		$w.off(".boqcv");
		// Switching the active Work Title moves the highlight; no re-render needed.
		$w.on("click.boqcv", ".boq-cv-head", function (e) {
			const sec = $(this).closest(".boq-cv-section");
			if ($(e.target).hasClass("boq-cv-toggle")) sec.toggleClass("boq-cv-collapsed");
			const code = sec.attr("data-wt");
			if (code) E.set_active(frm, code);
		});
		$w.on("focusin.boqcv", ".boq-cv-section", function () {
			const code = $(this).attr("data-wt");
			if (code && code !== frm._boq_active) E.set_active(frm, code);
		});
		$w.on("change.boqcv", ".boq-cv-select", function () { E.set_active(frm, $(this).val()); });
		$w.on("click.boqcv", ".boq-cv-add", function () { E.add_component_dialog(frm); });

		$w.on("change.boqcv", "tr[data-name] [data-f]", function () {
			const $el = $(this);
			const name = $el.closest("tr").attr("data-name");
			const row = locals["Estimate Component"][name];
			if (!row) return;
			const f = $el.attr("data-f");
			let val = f === "variant" ? $el.val() : flt($el.val());
			// For "variant" the row's own handler sets the amount (project Variant Rate, else the master) and clears the manual flag.
			frappe.model.set_value(row.doctype, row.name, f, val);
		});

		// ---- bulk selection
		const sel = () => (frm._boq_sel = frm._boq_sel || new Set());
		$w.on("change.boqcv", ".boq-cv-chk", function () {
			const $tr = $(this).closest("tr"), name = $tr.attr("data-name");
			this.checked ? sel().add(name) : sel().delete(name);
			$tr.toggleClass("boq-selected", this.checked);
			E.update_bulk(frm);
		});
		$w.on("change.boqcv", ".boq-cv-chk-all", function () {
			const on = this.checked;
			$(this).closest("table").find("tbody tr[data-name]").each(function () {
				const n = $(this).attr("data-name");
				on ? sel().add(n) : sel().delete(n);
				$(this).toggleClass("boq-selected", on).find(".boq-cv-chk").prop("checked", on);
			});
			E.update_bulk(frm);
		});
		$w.on("change.boqcv", ".boq-cv-all", function () {
			const on = this.checked;
			$w.find("tbody tr[data-name]").each(function () {
				const n = $(this).attr("data-name");
				on ? sel().add(n) : sel().delete(n);
				$(this).toggleClass("boq-selected", on).find(".boq-cv-chk").prop("checked", on);
			});
			E.update_bulk(frm);
		});
		$w.on("click.boqcv", "[data-bulk]", function () { E.bulk_action(frm, $(this).attr("data-bulk")); });

		$w.on("click.boqcv", ".boq-cv-del", function () {
			const name = $(this).closest("tr").attr("data-name");
			const gr = frm.fields_dict.components.grid.grid_rows_by_docname[name];
			if (gr) gr.remove();
			else {
				frappe.model.clear_doc("Estimate Component", name);
				frm.doc.components = (frm.doc.components || []).filter((c) => c.name !== name);
				frm.dirty();
			}
			E.recalc(frm);
			E.render_view(frm);
		});
	};

	// ------------------------------------------------------------------ bulk selection
	E.selected = (frm) => (frm.doc.components || []).filter((c) => frm._boq_sel && frm._boq_sel.has(c.name));

	E.update_bulk = function (frm) {
		const fld = frm.fields_dict.components_view;
		if (!fld) return;
		const names = new Set((frm.doc.components || []).map((c) => c.name));
		if (frm._boq_sel) frm._boq_sel.forEach((n) => { if (!names.has(n)) frm._boq_sel.delete(n); });
		const n = frm._boq_sel ? frm._boq_sel.size : 0;
		const $b = fld.$wrapper.find(".boq-cv-bulk");
		$b.toggleClass("boq-on", n > 0);
		$b.find(".boq-cv-count").text(n ? __("{0} selected", [n]) : "");
		const total = (frm.doc.components || []).length;
		$b.find(".boq-cv-all").prop("checked", n > 0 && n === total);
		fld.$wrapper.find(".boq-cv-section").each(function () {
			const $rows = $(this).find("tbody tr[data-name]");
			const all = $rows.length && $rows.filter(function () { return frm._boq_sel && frm._boq_sel.has($(this).attr("data-name")); }).length === $rows.length;
			$(this).find(".boq-cv-chk-all").prop("checked", !!all);
		});
	};

	E.bulk_action = function (frm, action) {
		const rows = E.selected(frm);
		if (action === "clear") { frm._boq_sel = new Set(); E.render_view(frm); return; }
		if (!rows.length) return frappe.msgprint(__("Select at least one component."));
		const done = (msg) => {
			frm.dirty();
			E.recalc(frm);
			E.render_view(frm);
			if (msg) frappe.show_alert({ message: msg, indicator: "green" });
		};
		if (action === "variant") {
			frappe.prompt([{ fieldname: "variant", fieldtype: "Link", options: "Estimate Variant", label: __("Variant"), description: __("Leave empty to remove the variant"),
				get_query: () => ({ filters: { disabled: 0 } }) }], (v) => {
				E.quietly(frm, () => rows.forEach((c) => {
					c.variant = v.variant || null;
					c.variant_amount = E.variant_default(frm, v.variant);
					c.variant_amount_manual = 0;
				}));
				done(__("Variant set on {0} component(s)", [rows.length]));
			}, __("Set Variant on {0} component(s)", [rows.length]));
		} else if (action === "qty") {
			frappe.prompt([{ fieldname: "qty", fieldtype: "Float", label: __("Quantity"), reqd: 1 }], (v) => {
				if (flt(v.qty) < 0) return frappe.msgprint(__("Quantity cannot be negative"));
				const dims = E.work_dimensions(frm.doc.works), s = frm._boq_settings;
				const fixed = rows.filter((c) => E.auto_qty(c, dims, s) !== null);
				rows.filter((c) => !fixed.includes(c)).forEach((c) => { c.qty = flt(v.qty); });
				done();
				if (fixed.length) frappe.msgprint(__("{0} component(s) were skipped: their quantity is calculated from the work dimensions.", [fixed.length]));
			}, __("Set Quantity on {0} component(s)", [rows.length]));
		} else if (action === "move") {
			frappe.prompt([{ fieldname: "wt", fieldtype: "Select", label: __("Work Title"), options: E.work_titles(frm).join("\n"), reqd: 1 }], (v) => {
				rows.forEach((c) => { c.work_title = v.wt; });
				frm._boq_active = v.wt;
				done(__("Moved {0} component(s) to {1}", [rows.length, E.work_label(frm, v.wt)]));
			}, __("Move {0} component(s)", [rows.length]));
		} else if (action === "reset") {
			frappe.confirm(__("Reset the rate and variant amount of {0} component(s) to this project's Item Group and Variant rates?", [rows.length]), () => {
				const gr = E.group_rates(frm);
				E.quietly(frm, () => rows.forEach((c) => {
					c.rate_manual = 0;
					if (gr[c.item_group] !== undefined) c.rate = gr[c.item_group];
					c.variant_amount_manual = 0;
					c.variant_amount = E.variant_default(frm, c.variant);
				}));
				done(__("Rates reset"));
			});
		} else if (action === "delete") {
			frappe.confirm(__("Delete {0} selected component(s)?", [rows.length]), () => {
				const gone = new Set(rows.map((c) => c.name));
				rows.forEach((c) => frappe.model.clear_doc("Estimate Component", c.name));
				frm.doc.components = (frm.doc.components || []).filter((c) => !gone.has(c.name));
				frm.doc.components.forEach((c, i) => { c.idx = i + 1; });
				frm._boq_sel = new Set();
				frm.refresh_field("components");
				done(__("Deleted {0} component(s)", [rows.length]));
			});
		}
	};

	// Add Component dialog with bulk selection: searchable, sortable, paged item list with a
	// checkbox and Qty per row. Selections persist across pages and filters; all ticked items are
	// added in one go (one recalc, one re-render).
	E.add_component_dialog = function (frm) {
		const wt = frm._boq_active;
		if (!wt) return frappe.msgprint(__("Select a Work Title first."));
		const PAGE = 20;
		const picked = {};            // item_code -> qty
		const st = { page: 1, total: 0, sort: "name", dir: "asc", rows: [] };
		let timer;
		const d = new frappe.ui.Dialog({
			title: __("Select Items"),
			size: "extra-large",
			fields: [
				{ fieldname: "search", fieldtype: "Data", label: __("Search"), description: __("Use % for wildcard"), change: () => { clearTimeout(timer); timer = setTimeout(() => { st.page = 1; load(); }, 300); } },
				{ fieldname: "item_group", fieldtype: "Link", options: "Item Group", label: __("Item Group"), change: () => { st.page = 1; load(); } },
				{ fieldname: "col", fieldtype: "Column Break" },
				{ fieldname: "variant", fieldtype: "Link", options: "Estimate Variant", label: __("Variant (applied to all added)") },
				{ fieldname: "sec", fieldtype: "Section Break" },
				{ fieldname: "list", fieldtype: "HTML" },
			],
			primary_action_label: __("Add Selected"),
			primary_action: async (v) => {
				const codes = Object.keys(picked);
				if (!codes.length) return frappe.msgprint(__("Tick at least one item."));
				d.hide();
				await E.add_components(frm, wt, codes.map((c) => ({ item_code: c, qty: picked[c], variant: v.variant })));
			},
		});
		d.set_title(__("Select Items to add to {0}", [E.work_label(frm, wt)]));
		const $w = () => d.fields_dict.list.$wrapper;
		const esc = (x) => frappe.utils.escape_html(x == null ? "" : String(x));
		const pages = () => Math.max(1, Math.ceil(st.total / PAGE));

		const footer = () => {
			const codes = Object.keys(picked);
			const tq = codes.reduce((a, c) => a + flt(picked[c]), 0);
			$w().find(".boq-ad-sel").text(codes.length);
			$w().find(".boq-ad-tq").text(tq.toFixed(2));
			d.get_primary_btn().prop("disabled", !codes.length);
			const all = st.rows.length && st.rows.every((i) => picked[i.name] !== undefined);
			$w().find(".boq-ad-all").prop("checked", !!all);
		};
		const paint = () => {
			const arrow = (f) => (st.sort === f ? (st.dir === "asc" ? " ▲" : " ▼") : " ⇅");
			const from = st.total ? (st.page - 1) * PAGE + 1 : 0, to = Math.min(st.page * PAGE, st.total);
			const body = st.rows.map((i) => {
				const on = picked[i.name] !== undefined;
				return `<tr data-code="${esc(i.name)}">
					<td style="width:30px"><input type="checkbox" class="boq-ad-chk" ${on ? "checked" : ""}></td>
					<td style="width:90px"><input type="number" step="any" min="0" class="form-control input-xs boq-ad-qty" value="${on ? picked[i.name] : 0}"></td>
					<td style="width:48px">${i.image ? `<img src="${esc(i.image)}" style="height:28px;width:28px;object-fit:cover;border-radius:3px">` : ""}</td>
					<td>${esc(i.name)}</td><td>${esc(i.item_name)}</td><td class="text-muted">${esc(i.item_group)}</td><td class="text-muted">${esc(i.stock_uom)}</td></tr>`;
			}).join("");
			$w().html(`
				<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">
					<div class="text-muted">${__("{0} total", [st.total])}</div>
					<div style="display:flex;gap:6px;align-items:center">
						<span class="text-muted">${__("Page {0} of {1}", [st.page, pages()])} &nbsp;|&nbsp; ${from}-${to} ${__("of")} ${st.total}</span>
						<button class="btn btn-xs btn-default boq-ad-pg" data-p="first">&laquo;</button>
						<button class="btn btn-xs btn-default boq-ad-pg" data-p="prev">&lsaquo;</button>
						<input type="number" class="form-control input-xs boq-ad-pgno" style="width:60px" min="1" max="${pages()}" value="${st.page}">
						<button class="btn btn-xs btn-default boq-ad-pg" data-p="next">&rsaquo;</button>
						<button class="btn btn-xs btn-default boq-ad-pg" data-p="last">&raquo;</button>
					</div>
				</div>
				<div style="max-height:52vh;overflow:auto;border:1px solid var(--border-color)">
				<table class="table table-sm" style="margin:0"><thead style="position:sticky;top:0;background:var(--control-bg,#f3f3f3)"><tr>
					<th><input type="checkbox" class="boq-ad-all"></th><th>${__("Qty")}</th><th>${__("Img")}</th>
					<th class="boq-ad-sort" data-f="name" style="cursor:pointer">${__("Item Code")}${arrow("name")}</th>
					<th class="boq-ad-sort" data-f="item_name" style="cursor:pointer">${__("Description")}${arrow("item_name")}</th>
					<th>${__("Item Group")}</th><th>${__("UOM")}</th></tr></thead>
				<tbody>${body || `<tr><td colspan="7" class="text-muted">${__("No items found")}</td></tr>`}</tbody></table></div>
				<div style="margin-top:8px;padding:10px 14px;background:#1b1f3b;color:#fff;border-radius:6px">
					${__("Selected:")} <b class="boq-ad-sel">0</b> &nbsp;&nbsp; ${__("Total Qty:")} <b class="boq-ad-tq">0.00</b>
				</div>`);
			footer();
		};
		const load = async () => {
			const g = d.get_value("item_group");
			let q = (d.get_value("search") || "").trim();
			const filters = { disabled: 0 };
			if (g) filters.item_group = g;
			const base = { doctype: "Item", filters };
			if (q) {
				if (q.indexOf("%") < 0) q = `%${q}%`;
				base.or_filters = [["item_code", "like", q], ["item_name", "like", q]];
			}
			const [cnt, rows] = await Promise.all([
				frappe.call({ method: "frappe.client.get_list", args: Object.assign({ fields: ["count(name) as total"] }, base) }),
				frappe.call({ method: "frappe.client.get_list", args: Object.assign({
					fields: ["name", "item_name", "item_group", "stock_uom", "image"],
					order_by: `${st.sort} ${st.dir}`, limit_start: (st.page - 1) * PAGE, limit_page_length: PAGE }, base) }),
			]);
			st.total = ((cnt.message || [])[0] || {}).total || 0;
			st.rows = rows.message || [];
			paint();
		};
		const go = (p) => { st.page = Math.min(pages(), Math.max(1, cint(p) || 1)); load(); };

		d.$wrapper.off(".boqad")
			.on("change.boqad", ".boq-ad-chk", function () {
				const $tr = $(this).closest("tr"), code = $tr.attr("data-code"), $q = $tr.find(".boq-ad-qty");
				if (this.checked) { if (!flt($q.val())) $q.val(1); picked[code] = flt($q.val()); } else delete picked[code];
				footer();
			})
			.on("change.boqad", ".boq-ad-qty", function () {
				const $tr = $(this).closest("tr"), code = $tr.attr("data-code"), v = flt(this.value);
				if (v > 0) { picked[code] = v; $tr.find(".boq-ad-chk").prop("checked", true); }
				else { delete picked[code]; $tr.find(".boq-ad-chk").prop("checked", false); }
				footer();
			})
			.on("change.boqad", ".boq-ad-all", function () {
				const on = this.checked;
				st.rows.forEach((i) => {
					const $q = $w().find(`tr[data-code="${CSS.escape(i.name)}"] .boq-ad-qty`);
					if (on) { if (!flt($q.val())) $q.val(1); picked[i.name] = flt($q.val()); } else { delete picked[i.name]; $q.val(0); }
				});
				$w().find(".boq-ad-chk").prop("checked", on);
				footer();
			})
			.on("click.boqad", ".boq-ad-sort", function () {
				const f = $(this).attr("data-f");
				st.dir = st.sort === f && st.dir === "asc" ? "desc" : "asc"; st.sort = f; st.page = 1; load();
			})
			.on("click.boqad", ".boq-ad-pg", function () {
				const p = $(this).attr("data-p");
				go(p === "first" ? 1 : p === "last" ? pages() : p === "prev" ? st.page - 1 : st.page + 1);
			})
			.on("change.boqad", ".boq-ad-pgno", function () { go(this.value); });
		d.show();
		load();
	};

	// Add many components in one pass. One DB read for the items, one rate lookup per distinct
	// item that has no project Item Group rate, a single recalc and a single re-render.
	E.add_components = async function (frm, wt, lines) {
		const codes = lines.map((l) => l.item_code);
		const items = {};
		(await frappe.db.get_list("Item", {
			fields: ["name", "item_name", "item_group", "stock_uom", "weight_per_unit"],
			filters: { name: ["in", codes] }, limit: codes.length,
		}) || []).forEach((i) => { items[i.name] = i; });
		const rates = E.group_rates(frm);
		const fallback = {};
		await Promise.all(lines.map(async (l) => {
			const it = items[l.item_code];
			if (!it || rates[it.item_group] !== undefined) return;
			const rr = await frappe.call({ method: "construction_boq.utils.item_rate.get_item_rate", args: { item_code: l.item_code } });
			if (rr.message && rr.message.rate) fallback[l.item_code] = rr.message.rate;
		}));
		let added = 0;
		E.quietly(frm, () => lines.forEach((l) => {
			const it = items[l.item_code];
			if (!it) return;
			const row = frm.add_child("components", {
				work_title: wt, item_code: l.item_code, item_name: it.item_name, item_group: it.item_group, uom: it.stock_uom,
				weight: it.weight_per_unit, qty: flt(l.qty) || 1, variant: l.variant || null, variant_amount: 0,
				rate: rates[it.item_group] !== undefined ? rates[it.item_group] : (fallback[l.item_code] || 0),
			});
			if (l.variant) row.variant_amount = E.variant_default(frm, l.variant);
			added++;
		}));
		frm.dirty();
		E.recalc(frm);
		E.render_view(frm);
		frappe.show_alert({ message: __("Added {0} component(s)", [added]), indicator: "green" });
	};

	// Kept for callers that add a single component.
	E.add_component = function (frm, wt, v) { return E.add_components(frm, wt, [v]); };

	E.apply_project_rate = function (frm, field) {
		if (frm._boq_busy) return;
		const rate = flt(frm.doc[field]);
		if (rate < 0) { frappe.msgprint(__("Rate cannot be negative")); return; }
		(frm.doc.works || []).forEach((w) => { w[field] = rate; });
		E.recalc(frm);
	};

	// ------------------------------------------------------------------ template loading
	E.load_template = function (frm, template) {
		const run = () => frm.call({
			doc: frm.doc, method: "apply_template", args: { template: template, replace: 1 }, freeze: true,
			callback: () => { frm.dirty(); frm._boq_active = null; E.recalc(frm); E.render_view(frm); frappe.show_alert({ message: __("Template loaded. It is copied into this estimate; the template itself is unchanged."), indicator: "green" }); },
		});
		if ((frm.doc.works || []).length || (frm.doc.components || []).length) {
			frappe.confirm(__("Replace the current works, components and rates with the template?"), run, () => frm.set_value("works_profile_template", frm._boq_loaded_template || ""));
		} else run();
	};

	// ------------------------------------------------------------------ form events
	frappe.ui.form.on("Estimate", {
		setup: function (frm) {
			E.inject_css();
			E.bind_global();
			frm.set_query("works_profile_template", () => ({ filters: { disabled: 0 } }));
			frm.set_query("product_design", "works", () => ({ filters: { status: "Approved" } }));
			if (window.MutationObserver) {
				let t;
				frm._boq_obs = new MutationObserver(() => { clearTimeout(t); t = setTimeout(() => E.decorate_images(frm), 80); });
			}
		},
		onload: function (frm) {
			frappe.call({ method: "construction_boq.utils.works_profile.get_auto_qty_settings" }).then((r) => {
				frm._boq_settings = r.message || {};
				if (!frm.doc.__islocal || (frm.doc.components || []).length) E.recalc(frm);
			});
			frappe.db.get_list("Estimate Variant", { fields: ["name", "amount"], filters: { disabled: 0 }, limit: 500 }).then((rows) => {
				frm._boq_variants = rows || [];
				E.render_view(frm);
			});
		},
		refresh: function (frm) {
			frm._boq_loaded_template = frm.doc.works_profile_template;
			frm._boq_structure = null;
			E.render_view(frm);
			E.decorate_images(frm);
			const works = frm.fields_dict.works.grid;
			works.wrapper.off("click.boqworks").on("click.boqworks", ".grid-row", function () {
				const gr = works.grid_rows_by_docname && works.grid_rows_by_docname[$(this).attr("data-name")];
				if (gr && gr.doc && gr.doc.work_title) E.set_active(frm, gr.doc.work_title);
			});
			if (!frm.is_new() && (frm.doc.works || []).some((w) => w.product_design)) {
				["Profile Cutting List", "Glass Cutting List", "Hardware Schedule", "Profile Consumption"].forEach((r) => {
					frm.add_custom_button(__(r), () => frappe.set_route("query-report", r, { estimate: frm.doc.name }), __("Engineering"));
				});
				frm.add_custom_button(__("Create BOMs"), () => {
					frappe.call({
						method: "construction_boq.utils.production.make_boms_for_estimate",
						args: { estimate: frm.doc.name }, freeze: true,
						callback: (r) => frappe.msgprint((r.message || []).map((x) =>
							`${frappe.utils.escape_html(x.work_title)}: <a href="/app/bom/${encodeURIComponent(x.bom)}">${frappe.utils.escape_html(x.bom)}</a>`).join("<br>"), __("BOMs")),
					});
				}, __("Production"));
				frm.add_custom_button(__("Material Request for Shortage"), () => {
					frappe.call({ method: "construction_boq.utils.procurement.make_material_request", args: { source: "Estimate", name: frm.doc.name }, freeze: true })
						.then((r) => r.message && frappe.set_route("Form", "Material Request", r.message));
				}, __("Production"));
				frm.add_custom_button(__("New Cutting Plan"), () => frappe.new_doc("Cutting Plan", { estimate: frm.doc.name }), __("Production"));
				frm.add_custom_button(__("Production Status"), () => frappe.set_route("query-report", "Production Status"), __("Production"));
			}
			if (frm.doc.docstatus === 0 && !frm.is_new()) {
				frm.add_custom_button(__("Save as Works Profile Template"), () => {
					frappe.prompt({ fieldname: "n", fieldtype: "Data", label: __("Template Name"), reqd: 1 }, (v) => {
						frm.call({ doc: frm.doc, method: "save_as_template", args: { template_name: v.n }, callback: (r) => {
							if (r.message) frappe.set_route("Form", "Works Profile Template", r.message);
						} });
					}, __("Save as Template"));
				}, __("Create"));
			}
		},
		works_profile_template: function (frm) {
			if (frm.doc.works_profile_template) E.load_template(frm, frm.doc.works_profile_template);
		},
		works_add: (frm, cdt, cdn) => {
			const row = locals[cdt][cdn];
			["labour_rate", "transport_rate"].forEach((f) => { if (row && flt(frm.doc[f])) row[f] = flt(frm.doc[f]); });
			frm.refresh_field("works");
			E.render_view(frm);
		},
		works_remove: (frm) => { E.recalc(frm); E.render_view(frm); },
		components_add: (frm, cdt, cdn) => {
			// A component added from the grid goes under the active Work Title.
			const row = locals[cdt][cdn];
			if (row && !row.work_title && frm._boq_active) row.work_title = frm._boq_active;
			E.recalc(frm);
		},
		components_remove: (frm) => { E.recalc(frm); E.render_view(frm); },
		item_group_rates_remove: (frm) => E.recalc(frm),
		variant_rates_remove: (frm) => E.recalc(frm),
		// Project-wide Labour / Transport rate: every Works row of THIS estimate takes it.
		labour_rate: (frm) => E.apply_project_rate(frm, "labour_rate"),
		transport_rate: (frm) => E.apply_project_rate(frm, "transport_rate"),
	});

	frappe.ui.form.on("Estimate Work", {
		width: (frm) => E.recalc(frm),
		height: (frm) => E.recalc(frm),
		qty: (frm) => E.recalc(frm),
		work_title: (frm) => { E.recalc(frm); E.render_view(frm); },
		product_design: async function (frm, cdt, cdn) {
			const row = locals[cdt][cdn];
			if (!row.product_design) return;
			const r = await frappe.db.get_value("Product Design", row.product_design, ["width", "height", "product_category", "material_type", "profile_system"]);
			const d = r.message || {};
			if (!flt(row.width)) row.width = d.width;
			if (!flt(row.height)) row.height = d.height;
			["product_category", "material_type", "profile_system"].forEach((f) => { if (!row[f] && d[f]) row[f] = d[f]; });
			E.recalc(frm);
		},
		profile_image: (frm) => { E.decorate_images(frm); E.render_view(frm); },
		labour_qty: (frm) => E.recalc(frm),
		labour_rate: (frm) => E.recalc(frm),
		transport_qty: (frm) => E.recalc(frm),
		transport_rate: (frm) => E.recalc(frm),
		misc: (frm) => E.recalc(frm),
		oh_percent: (frm) => E.recalc(frm),
		profit_percent: (frm) => E.recalc(frm),
	});

	frappe.ui.form.on("Estimate Component", {
		item_code: async function (frm, cdt, cdn) {
			const row = locals[cdt][cdn];
			if (!row.item_code) return;
			const r = await frappe.db.get_value("Item", row.item_code, "item_group");
			row.item_group = r.message && r.message.item_group;
			const rates = E.group_rates(frm);
			if (rates[row.item_group] !== undefined) {
				row.rate = rates[row.item_group];
				row.rate_manual = 0;
			} else {
				const rr = await frappe.call({ method: "construction_boq.utils.item_rate.get_item_rate", args: { item_code: row.item_code } });
				if (rr.message && rr.message.rate) row.rate = rr.message.rate;
			}
			E.recalc(frm);
		},
		rate: function (frm, cdt, cdn) {
			if (frm._boq_busy) return;
			locals[cdt][cdn].rate_manual = 1; // fixed for this project from now on
			E.recalc(frm);
		},
		qty: (frm) => E.recalc(frm),
		variant: function (frm, cdt, cdn) {
			const row = locals[cdt][cdn];
			row.variant_amount_manual = 0;
			row.variant_amount = E.variant_default(frm, row.variant);
			E.recalc(frm);
		},
		variant_amount: function (frm, cdt, cdn) {
			if (frm._boq_busy) return;
			locals[cdt][cdn].variant_amount_manual = 1; // typed by the user: fixed for this project
			E.recalc(frm);
		},
		work_title: (frm) => { E.recalc(frm); E.render_view(frm); },
	});

	frappe.ui.form.on("Estimate Variant Rate", {
		variant: function (frm, cdt, cdn) { E.refresh_variant_rate(frm, locals[cdt][cdn]); },
		amount: function (frm, cdt, cdn) { E.refresh_variant_rate(frm, locals[cdt][cdn]); },
	});

	// A project Variant Rate reaches every row of that variant that was not hand-priced.
	E.refresh_variant_rate = function (frm, r) {
		if (!r.variant) return;
		E.quietly(frm, () => (frm.doc.components || []).forEach((c) => {
			if (c.variant === r.variant && !c.variant_amount_manual) c.variant_amount = flt(r.amount);
		}));
		E.recalc(frm);
	};

	frappe.ui.form.on("Estimate Item Group Rate", {
		rate: function (frm, cdt, cdn) {
			const g = locals[cdt][cdn];
			(frm.doc.components || []).forEach((c) => {
				if (c.item_group === g.item_group && !c.rate_manual) c.rate = flt(g.rate);
			});
			E.recalc(frm);
		},
	});
})();
