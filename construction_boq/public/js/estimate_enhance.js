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
	E.unit_rate = (net, qty) => (flt(qty) ? E.round(flt(net) / flt(qty), 3) : 0);
	// Cost sheet link (mirrors estimate_calc.costing_net / costing_variance / exceeds_threshold)
	E.costing_net = (built, qty, price, use) => (use && flt(price) > 0 ? E.round(flt(price) * flt(qty), 3) : flt(built));
	E.costing_variance = (built, qty, price) => (!flt(qty) || flt(price) <= 0 ? null : E.round((flt(built) / flt(qty) - flt(price)) / flt(price) * 100, 2));
	E.exceeds = (v, limit) => v !== null && v !== undefined && flt(limit) > 0 && Math.abs(v) > flt(limit);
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

	E.colour_rates = function (frm) {
		const m = {};
		(frm.doc.colour_rates || []).forEach((r) => { if (r.colour) m[r.colour] = flt(r.amount); });
		return m;
	};

	// Starting amount for a row's colour: this project's Colour Rate, else the Colour master's Default Estimate Amount.
	E.colour_default = function (frm, colour) {
		if (!colour) return 0;
		const pr = E.colour_rates(frm);
		if (pr[colour] !== undefined) return pr[colour];
		const v = (frm._boq_colours || []).find((x) => x.name === colour);
		return flt(v && v.estimate_amount);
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
				const unit = flt(c.rate) + flt(c.colour ? c.colour_amount : 0);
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
				const built = w.total_mat + w.oh_amount + w.total_mat * flt(w.profit_percent) / 100;
				const v = E.costing_variance(built, w.qty, w.costing_price);
				w.costing_variance = v === null ? 0 : v;
				w.net_amount = E.costing_net(built, w.qty, w.costing_price, w.use_costing_rate);
				w.amount = w.net_amount;
				w.unit_rate = E.unit_rate(w.net_amount, w.qty);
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

	// A work row shows its Product Design drawing when it has one, otherwise its profile image.
	E.row_image = function (frm, w) {
		if (!w) return "";
		const d = w.product_design && frm._boq_draw && frm._boq_draw[w.product_design];
		return d || w.profile_image || "";
	};

	// Load the drawings of every design used in the works table (one call per design, cached per form load).
	E.load_drawings = async function (frm) {
		frm._boq_draw = frm._boq_draw || {};
		const need = [...new Set((frm.doc.works || []).map((w) => w.product_design).filter((d) => d && frm._boq_draw[d] === undefined))];
		if (!need.length) return;
		await Promise.all(need.map(async (name) => {
			frm._boq_draw[name] = "";
			try {
				const r = await frappe.call({ method: "construction_boq.utils.product_design.drawing_svg", args: { design: name }, silent: true });
				if (r.message) frm._boq_draw[name] = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(r.message);
			} catch (e) { /* keep the profile image as fallback */ }
		}));
		E.decorate_images(frm);
		E.render_view(frm);
	};

	// Take the selling price (Net Price per unit) of the newest cost sheet of a tier for every work that has a Product Design.
	E.apply_engineering = function (frm) {
		frappe.prompt([
			{ fieldname: "price_list", label: __("Price List for new rows (optional)"), fieldtype: "Link", options: "Price List",
				description: __("Fills the rate of added rows. Without it, rows take their Item Group rate or stay at 0.") },
			{ fieldname: "replace", label: __("Remove rows from an earlier run that are no longer needed"), fieldtype: "Check", default: 1 },
		], (v) => {
			frm.call({ doc: frm.doc, method: "apply_engineering", args: { price_list: v.price_list, replace: v.replace ? 1 : 0 } }).then((r) => {
				const m = r.message || {};
				frm.dirty();
				frm.refresh_field("components");
				let html = __("Added {0}, updated {1}, removed {2} component rows. Save to recalculate the amounts.", [m.added, m.updated, m.removed]);
				if ((m.kept_manual || []).length) html += "<br><br>" + __("Left alone (you typed these):") + "<br>" + m.kept_manual.join("<br>");
				if ((m.no_rate || []).length) html += "<br><br>" + __("No price in the Price List:") + "<br>" + m.no_rate.join("<br>");
				frappe.msgprint({ title: __("Engineering Quantities"), message: html, indicator: (m.no_rate || []).length ? "orange" : "green" });
			});
		}, __("Apply Engineering Quantities"), __("Apply"));
	};

	E.costing_prices = function (frm) {
		const d = new frappe.ui.Dialog({
			title: __("Costing Prices"),
			fields: [
				{ fieldname: "tier", fieldtype: "Select", label: __("Price Tier"), options: "Dealer\nContractor\nRetail", default: "Contractor", reqd: 1 },
				{ fieldname: "use", fieldtype: "Check", label: __("Use as the unit rate"), default: 1,
					description: __("Untick to only compare: the rates stay as they are and rows that differ by more than the warning % are listed.") },
			],
			primary_action_label: __("Get Prices"),
			primary_action: async (v) => {
				const rows = (frm.doc.works || []).filter((w) => w.product_design);
				const designs = [...new Set(rows.map((w) => w.product_design))];
				const r = await frappe.call({ method: "construction_boq.utils.costing_link.find_costing", args: { designs, tier: v.tier }, freeze: true });
				const m = r.message || { found: {}, missing: [] };
				const off = [], stale = [];
				rows.forEach((w) => {
					const f = m.found[w.product_design];
					if (!f) return;
					w.price_tier = v.tier; w.costing = f.costing; w.costing_price = f.price;
					if (v.use) w.use_costing_rate = 1;
					if (f.stale) stale.push(w.work_title || w.idx);
				});
				E.recalc(frm);
				(frm.doc.works || []).forEach((w) => { if (!w.use_costing_rate && E.exceeds(w.costing_variance, m.threshold)) off.push(`${frappe.utils.escape_html(w.work_title || w.idx)}: ${w.costing_variance}%`); });
				frm.dirty();
				d.hide();
				const parts = [__("{0} work(s) priced from cost sheets.", [Object.keys(m.found).length ? rows.filter((w) => m.found[w.product_design]).length : 0])];
				if (m.missing.length) parts.push(__("No {0} cost sheet for: {1}", [v.tier, m.missing.map(frappe.utils.escape_html).join(", ")]));
				if (stale.length) parts.push(__("Cost sheet is for an older design revision: {0}. Recalculate it.", [stale.map(frappe.utils.escape_html).join(", ")]));
				if (off.length) parts.push(__("Built-up rate differs by more than {0}% from the cost sheet:", [m.threshold]) + "<br>" + off.join("<br>"));
				frappe.msgprint({ title: __("Costing Prices"), message: parts.join("<br><br>"), indicator: m.missing.length || stale.length || off.length ? "orange" : "green" });
			},
		});
		d.show();
	};

	E.decorate_images = function (frm) {
		const grid = frm.fields_dict.works && frm.fields_dict.works.grid;
		if (!grid) return;
		if (frm._boq_obs) frm._boq_obs.disconnect();
		(grid.grid_rows || []).forEach((gr) => {
			const cell = gr.wrapper && gr.wrapper.find('.grid-static-col[data-fieldname="profile_image"] .static-area');
			if (!cell || !cell.length) return;
			const url = E.row_image(frm, gr.doc);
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
		#boq-img-popup img { display: block; width: 320px; max-width: 320px; max-height: 320px; object-fit: contain; border-radius: 4px; background: #fff; }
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
		const colours = frm._boq_colours || [];
		const editable = frm.doc.docstatus === 0;

		const row_html = (c) => {
			const auto = E.auto_qty(c, E.work_dimensions(frm.doc.works), s) !== null;
			const vopts = ['<option value=""></option>'].concat(colours.map((v) =>
				`<option value="${esc(v.name)}" ${v.name === c.colour ? "selected" : ""}>${esc(v.name)}</option>`)).join("");
			const sel = frm._boq_sel && frm._boq_sel.has(c.name);
			return `<tr data-name="${esc(c.name)}" class="${sel ? "boq-selected" : ""}">
				${editable ? `<td class="boq-cv-sel"><input type="checkbox" class="boq-cv-chk" ${sel ? "checked" : ""}></td>` : ""}
				<td>${esc(c.item_group)}</td>
				<td>${esc(c.item_code)}</td>
				<td class="boq-cv-desc">${esc(c.item_name)}</td>
				<td class="num"><input type="number" step="any" class="form-control" data-f="qty" value="${flt(c.qty)}" ${auto || !editable ? "readonly" : ""} ${auto ? 'title="' + __("Calculated from the work dimensions") + '"' : ""}></td>
				<td class="num"><input type="number" step="any" class="form-control" data-f="rate" value="${flt(c.rate)}" ${editable ? "" : "readonly"}></td>
				<td><select class="form-control" data-f="colour" ${editable ? "" : "disabled"}>${vopts}</select></td>
				<td class="num"><input type="number" step="any" class="form-control" data-f="colour_amount" value="${flt(c.colour_amount)}" ${editable && c.colour ? "" : "readonly"}></td>
				<td class="num" data-c="amount">${fmt(c.amount)}</td>
				<td>${editable ? '<button class="btn btn-xs btn-default boq-cv-del" title="' + __("Remove") + '">&times;</button>' : ""}</td>
			</tr>`;
		};

		const section = (code, label, rows, work) => {
			const total = rows.reduce((a, c) => a + flt(c.amount), 0);
			const dim = work ? `${flt(work.width)} × ${flt(work.height)} cm · ${__("Qty")} ${flt(work.qty)} · ${__("LM")} ${flt(work.total_lm).toFixed(2)} · ${__("Perimeter")} ${flt(work.perimeter).toFixed(2)} m` : "";
			return `<div class="boq-cv-section ${code === frm._boq_active ? "boq-active" : ""}" data-wt="${esc(code)}">
				<div class="boq-cv-head">
					${work && E.row_image(frm, work) ? E.img_html(E.row_image(frm, work)) : ""}
					<span class="boq-cv-title">${esc(label)}</span>
					<span class="text-muted small">${esc(dim)}</span>
					<span class="boq-cv-badge" data-c="total">${fmt(total)}</span>
					<span class="boq-cv-toggle text-muted">&#9662;</span>
				</div>
				${rows.length ? `<table class="boq-cv-table"><thead><tr>
					${editable ? `<th class="boq-cv-sel"><input type="checkbox" class="boq-cv-chk-all" title="${__("Select all in this Work Title")}"></th>` : ""}
					<th>${__("Item Group")}</th><th>${__("Item")}</th><th>${__("Description")}</th><th class="num">${__("Qty")}</th><th class="num">${__("Rate")}</th>
					<th>${__("Colour")}</th><th class="num">${__("Colour Amount")}</th><th class="num">${__("Amount")}</th><th></th>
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
				<button class="btn btn-xs btn-default" data-bulk="colour">${__("Set Colour")}</button>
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
			$tr.find('input[data-f="colour_amount"]:not(:focus)').val(flt(c.colour_amount)).prop("readonly", !c.colour || frm.doc.docstatus !== 0);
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
			let val = f === "colour" ? $el.val() : flt($el.val());
			// For "colour" the row's own handler sets the amount (project Colour Rate, else the master) and clears the manual flag.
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
		if (action === "colour") {
			frappe.prompt([{ fieldname: "colour", fieldtype: "Link", options: "Colour", label: __("Colour / Finish"), description: __("Leave empty to remove the colour"),
				get_query: () => ({ filters: { disabled: 0 } }) }], (v) => {
				E.quietly(frm, () => rows.forEach((c) => {
					c.colour = v.colour || null;
					c.colour_amount = E.colour_default(frm, v.colour);
					c.colour_amount_manual = 0;
				}));
				done(__("Colour set on {0} component(s)", [rows.length]));
			}, __("Set Colour on {0} component(s)", [rows.length]));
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
			frappe.confirm(__("Reset the rate and colour amount of {0} component(s) to this project's Item Group and Colour rates?", [rows.length]), () => {
				const gr = E.group_rates(frm);
				E.quietly(frm, () => rows.forEach((c) => {
					c.rate_manual = 0;
					if (gr[c.item_group] !== undefined) c.rate = gr[c.item_group];
					c.colour_amount_manual = 0;
					c.colour_amount = E.colour_default(frm, c.colour);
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

	// The category / material / system a Work Title was given; components are restricted to items that fit it.
	E.work_filter = function (frm, wt) {
		const w = (frm.doc.works || []).find((r) => r.work_title === wt && (r.material_type || r.product_category || r.profile_system))
			|| (frm.doc.works || []).find((r) => r.work_title === wt) || {};
		const f = { material_type: w.material_type || "", product_category: w.product_category || "", profile_system: w.profile_system || "" };
		f.active = !!(f.material_type || f.product_category || f.profile_system);
		f.label = [f.product_category, f.material_type, f.profile_system].filter(Boolean).join(" / ");
		f.key = [f.material_type, f.product_category, f.profile_system].join("|");
		return f;
	};

	// Unsuitable item codes per filter key, cached for the form (used by the components grid Item query).
	E.load_exclusions = function (frm) {
		frm._boq_excl = frm._boq_excl || {};
		(frm.doc.works || []).forEach((w) => {
			const f = E.work_filter(frm, w.work_title);
			if (!f.active || frm._boq_excl[f.key] !== undefined) return;
			frm._boq_excl[f.key] = [];
			frappe.call({ method: "construction_boq.utils.item_picker.unsuitable_items", args: { material_type: f.material_type, product_category: f.product_category, profile_system: f.profile_system }, silent: true })
				.then((r) => { frm._boq_excl[f.key] = r.message || []; });
		});
	};

	// Add Component dialog: shared bulk item picker, added to the active Work Title.
	E.add_component_dialog = function (frm) {
		const wt = frm._boq_active;
		if (!wt) return frappe.msgprint(__("Select a Work Title first."));
		const wf = E.work_filter(frm, wt);
		construction_boq.item_picker.open({
			title: __("Select Items to add to {0}", [E.work_label(frm, wt)]),
			restrict: wf.active ? wf : null,
			on_add: (lines) => E.add_components(frm, wt, lines),
		});
	};

	// Add many components in one pass. One DB read for the items, one rate lookup per distinct
	// item that has no project Item Group rate, a single recalc and a single re-render.
	E.add_components = async function (frm, wt, lines) {
		const codes = lines.map((l) => l.item_code);
		const items = {};
		(await frappe.db.get_list("Item", {
			fields: ["name", "item_name", "item_group", "stock_uom", "weight_per_unit", "profile"],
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
				work_title: wt, item_code: l.item_code, item_name: it.item_name, item_group: it.item_group, profile: it.profile || null, uom: it.stock_uom,
				weight: it.weight_per_unit, qty: flt(l.qty) || 1, colour: l.colour || null, colour_amount: 0,
				rate: rates[it.item_group] !== undefined ? rates[it.item_group] : (fallback[l.item_code] || 0),
			});
			if (l.colour) row.colour_amount = E.colour_default(frm, l.colour);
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
			callback: () => { frm.dirty(); frm._boq_active = null; E.recalc(frm); E.render_view(frm); E.load_drawings(frm); frappe.show_alert({ message: __("Template loaded. It is copied into this estimate; the template itself is unchanged."), indicator: "green" }); },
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
			frm.set_query("item_code", "components", (doc, cdt, cdn) => {
				const f = E.work_filter(frm, locals[cdt][cdn].work_title);
				const out = f.active && frm._boq_excl && frm._boq_excl[f.key];
				return { filters: Object.assign({ disabled: 0 }, out && out.length ? { name: ["not in", out] } : {}) };
			});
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
			frappe.db.get_list("Colour", { fields: ["name", "estimate_amount"], filters: { disabled: 0 }, limit: 500 }).then((rows) => {
				frm._boq_colours = rows || [];
				E.render_view(frm);
			});
		},
		refresh: function (frm) {
			frm._boq_draw = {};
			frm._boq_excl = {};
			E.load_exclusions(frm);
			E.load_drawings(frm);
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
				frm.add_custom_button(__("Glazing Schedule"), () => frappe.set_route("query-report", "Glazing Schedule", { estimate: frm.doc.name }), __("Engineering"));
				frm.add_custom_button(__("Apply Engineering Quantities"), () => E.apply_engineering(frm), __("Engineering"));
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
			if (frm.doc.docstatus === 0 && (frm.doc.works || []).some((w) => w.product_design)) {
				frm.add_custom_button(__("Costing Prices"), () => E.costing_prices(frm), __("Create"));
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
		colour_rates_remove: (frm) => E.recalc(frm),
		// Project-wide Labour / Transport rate: every Works row of THIS estimate takes it.
		labour_rate: (frm) => E.apply_project_rate(frm, "labour_rate"),
		transport_rate: (frm) => E.apply_project_rate(frm, "transport_rate"),
	});

	frappe.ui.form.on("Estimate Work", {
		width: (frm) => E.recalc(frm),
		height: (frm) => E.recalc(frm),
		work_title: (frm) => { E.recalc(frm); E.render_view(frm); E.load_exclusions(frm); },
		product_category: (frm) => E.load_exclusions(frm),
		material_type: (frm) => E.load_exclusions(frm),
		profile_system: (frm) => E.load_exclusions(frm),
		product_design: async function (frm, cdt, cdn) {
			const row = locals[cdt][cdn];
			if (!row.product_design) { E.decorate_images(frm); E.render_view(frm); return; }
			E.load_drawings(frm);
			const r = await frappe.db.get_value("Product Design", row.product_design, ["width", "height", "product_category", "material_type", "profile_system", "finished_item"]);
			const d = r.message || {};
			if (!row.work_title && d.finished_item) frappe.model.set_value(cdt, cdn, "work_title", d.finished_item);
			if (!flt(row.width)) row.width = d.width;
			if (!flt(row.height)) row.height = d.height;
			["product_category", "material_type", "profile_system"].forEach((f) => { if (!row[f] && d[f]) row[f] = d[f]; });
			E.load_exclusions(frm);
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
		colour: function (frm, cdt, cdn) {
			const row = locals[cdt][cdn];
			row.colour_amount_manual = 0;
			row.colour_amount = E.colour_default(frm, row.colour);
			E.recalc(frm);
		},
		colour_amount: function (frm, cdt, cdn) {
			if (frm._boq_busy) return;
			locals[cdt][cdn].colour_amount_manual = 1; // typed by the user: fixed for this project
			E.recalc(frm);
		},
		work_title: (frm) => { E.recalc(frm); E.render_view(frm); },
	});

	frappe.ui.form.on("Estimate Colour Rate", {
		colour: function (frm, cdt, cdn) { E.refresh_colour_rate(frm, locals[cdt][cdn]); },
		amount: function (frm, cdt, cdn) { E.refresh_colour_rate(frm, locals[cdt][cdn]); },
	});

	// A project Colour Rate reaches every row of that colour that was not hand-priced.
	E.refresh_colour_rate = function (frm, r) {
		if (!r.colour) return;
		E.quietly(frm, () => (frm.doc.components || []).forEach((c) => {
			if (c.colour === r.colour && !c.colour_amount_manual) c.colour_amount = flt(r.amount);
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
