// The export desk works one shipment at a time through thirteen states. The
// panel at the top of the form is the whole point of this file: it says where
// the shipment is, what the next button is called, and exactly what is still
// missing -- so nobody has to press an action to find out why it is refused.

// every charge that makes up a quote's landed total; mirrors quote_total()
const QUOTE_CHARGES = ["freight_amount", "local_charges", "thc", "documentation_charges",
	"haulage_charges", "other_charges", "destination_charges", "special_country_charges"];

// "2 x 40 FT, 1 x 20 FT" or "LCL 12.5 CBM / 3400 KGS"; mirrors quote_containers()
const QUOTE_SIZES = [["containers_20ft", "20 FT"], ["containers_32ft", "32 FT"],
	["containers_40ft", "40 FT"], ["containers_40hc", "40 FT HC"]];
function containers_text(q) {
	if (q.is_lcl) return `LCL ${flt(q.lcl_cbm)} CBM / ${flt(q.lcl_weight)} KGS`;
	return QUOTE_SIZES.filter(([f]) => cint(q[f]))
		.map(([f, label]) => `${cint(q[f])} x ${label}`)
		.join(", ") || "-";
}

frappe.ui.form.on("Export Shipment", {
	refresh(frm) {
		if (!frm.is_new()) {
			frm.add_custom_button(__("Load Document Checklist"), () => load_checklist(frm), __("Documents"));
			frm.add_custom_button(__("Reload from Template (overwrite)"), () => {
				frappe.confirm(
					__("This clears both document tables and reloads them from the template. Continue?"),
					() => load_checklist(frm, true)
				);
			}, __("Documents"));
			frm.add_custom_button(__("Download Document Pack"), () => document_pack(frm), __("Documents"));

			frm.add_custom_button(__("Compare Freight Quotes"), () => compare_quotes(frm), __("Freight"));
			frm.add_custom_button(__("Add Weekly Update"), () => production_update(frm), __("Production"));
			frm.add_custom_button(__("Fetch Payments"), () => fetch_payments(frm), __("Payment"));
		}

		set_indicators(frm);
		refresh_panels(frm);
	},

	onload_post_render(frm) {
		render_country_note(frm);
	},

	payment_route(frm) {
		frm.set_df_property(
			"management_signed",
			"reqd",
			frm.doc.payment_route !== "Direct through Client"
		);
	},

	destination_country(frm) {
		frappe.call({
			method: "erpnext_export_tracker.export_tracker.doctype.export_shipment.export_shipment.get_country_note",
			args: { country: frm.doc.destination_country || "" },
		}).then((r) => render_country_note(frm, r.message.lines));
	},

	// choosing a template is choosing its documents
	document_template(frm) {
		if (!frm.doc.document_template || frm.is_new()) return;
		const started = (frm.doc.pre_shipment_documents || []).length
			|| (frm.doc.post_shipment_documents || []).length;
		if (!started) {
			load_checklist(frm);
			return;
		}
		frappe.confirm(
			__("Replace both document lists with the documents of {0}?", [
				frappe.utils.escape_html(frm.doc.document_template).bold(),
			]),
			() => load_checklist(frm, true)
		);
	},

	// documents go to the CHA the day the container is loaded
	loading_date(frm) {
		if (frm.doc.loading_date && !frm.doc.cha_docs_sent_on) {
			frm.set_value("cha_docs_sent_on", frm.doc.loading_date);
		}
	},
});

// ---------------------------------------------------------------------------
// guidance panel
// ---------------------------------------------------------------------------
// One round trip feeds both the next-step panel and the closure checklist --
// they answer the same question and the shipment is a big document to post.
function refresh_panels(frm) {
	const guidance = panel_host(frm);

	if (frm.is_new()) {
		guidance.html(blank_state(__("Save the shipment to see what the export desk owes next.")));
		return;
	}

	frm.call({ doc: frm.doc, method: "get_next_step" }).then((r) => {
		const d = r && r.message;
		if (!d) return;
		guidance.html(guidance_html(d));
		bind_goto(frm, guidance);
		paint(frm, frm.get_field("closure_checklist_html"), closure_html(frm, d));
	});
}

// The panel belongs to the whole shipment, not to one tab, so it is injected
// between the tab bar and the tab content rather than living in a field. A field
// can only sit inside a tab, and would vanish the moment you left it.
function panel_host(frm) {
	let $host = frm.$wrapper.find(".et-panel-host").first();
	if ($host.length) return $host;

	$host = $('<div class="et-panel-host"></div>');
	const $tabs = frm.$wrapper.find(".form-tabs-list").first();
	if ($tabs.length) {
		$tabs.after($host);
	} else {
		frm.$wrapper.find(".form-layout").first().prepend($host);
	}
	return $host;
}

function bind_goto(frm, $el) {
	$el.find("[data-goto]").on("click", function () {
		frm.scroll_to_field($(this).attr("data-goto"));
	});
}

function paint(frm, field, html) {
	if (!field) return;
	field.$wrapper.html(html);
	bind_goto(frm, field.$wrapper);
}

// ---------------------------------------------------------------------------
// payments
// ---------------------------------------------------------------------------
function fetch_payments(frm) {
	frm.call({
		doc: frm.doc,
		method: "fetch_payments",
		freeze: true,
		freeze_message: __("Looking for receipts against the order and invoice..."),
	}).then((r) => {
		if (!r || !r.message) return;
		const { added, updated, found } = r.message;
		frm.refresh_field("payments");
		// the rows are only on the form until it is saved; without this the form
		// looked saved and the next action reloaded it, dropping them
		if (added || updated) frm.dirty();
		if (!found) {
			frappe.msgprint(__("No submitted receipts are booked against this shipment's order or invoice yet."));
			return;
		}
		frappe.show_alert({
			message: added
				? __("{0} payment(s) added. Enter the XAR against each, then save.", [added])
				: __("Nothing new -- all {0} receipt(s) are already listed.", [found]),
			indicator: added ? "green" : "blue",
		});
		if (added) frm.scroll_to_field("payments");
	});
}

function guidance_html(d) {
	const pct = Math.round((d.current_index / (d.total_stages - 1)) * 100);
	const steps = d.stages
		.map((s) => {
			const cls = s.current ? "current" : s.done ? "done" : "todo";
			return `<span class="et-step et-${cls}" title="${frappe.utils.escape_html(s.state)}"></span>`;
		})
		.join("");

	let body = "";
	if (!d.next_state) {
		body = `<div class="et-done-msg">${__("Every stage is complete. This shipment is closed.")}</div>`;
	} else {
		const heading = d.next_action
			? __("Next: {0} &rarr; {1}", [
					`<b>${frappe.utils.escape_html(d.next_action)}</b>`,
					frappe.utils.escape_html(d.next_state),
			  ])
			: __("Next: {0}", [frappe.utils.escape_html(d.next_state)]);

		const blockers = d.blockers.length
			? `<div class="et-group">
					<div class="et-group-title et-red">${__("Blocking ({0})", [d.blockers.length])}</div>
					${d.blockers.map((b) => item(b, "et-red")).join("")}
			   </div>`
			: `<div class="et-group"><div class="et-group-title et-green">${__(
					"Nothing blocking &mdash; you can run this action now."
			  )}</div></div>`;

		const todos = d.todos.length
			? `<div class="et-group">
					<div class="et-group-title et-amber">${__("Recommended ({0})", [d.todos.length])}</div>
					${d.todos.map((t) => item(t, "et-amber")).join("")}
			   </div>`
			: "";

		body = `<div class="et-next">${heading}</div>${blockers}${todos}`;
	}

	const note = d.country_note
		? `<div class="et-note">${frappe.utils.escape_html(d.country_note)}</div>`
		: "";

	return `${STYLE}
		<div class="et-panel">
			<div class="et-head">
				<div class="et-stage">${frappe.utils.escape_html(d.current_state)}</div>
				<div class="et-count">${__("Stage {0} of {1}", [d.current_index + 1, d.total_stages])} &middot; ${pct}%</div>
			</div>
			<div class="et-steps">${steps}</div>
			${note}
			${body}
		</div>`;
}

function item(req, colour) {
	const hint = req.hint ? `<span class="et-hint">${frappe.utils.escape_html(req.hint)}</span>` : "";
	const label = frappe.utils.escape_html(req.label);
	const goto = req.fieldname
		? `<a class="et-goto" data-goto="${frappe.utils.escape_html(req.fieldname)}">${__("go")}</a>`
		: "";
	return `<div class="et-item"><span class="et-dot ${colour}"></span><span class="et-label">${label}${hint}</span>${goto}</div>`;
}

function blank_state(msg) {
	return `${STYLE}<div class="et-panel"><div class="et-blank">${msg}</div></div>`;
}

// ---------------------------------------------------------------------------
// closure checklist
// ---------------------------------------------------------------------------
function closure_html(frm, d) {
	const currency = frm.doc.currency === "INR" ? "INR" : __("foreign currency");
	const rows = d.closure.map((c) => item(c, c.ok ? "et-green" : "et-red")).join("");
	return `${STYLE}<div class="et-panel">
			<div class="et-group-title">${__("Mandatory to close a {0} shipment", [currency])}</div>
			${rows}
		</div>`;
}

function render_country_note(frm, lines) {
	const field = frm.get_field("country_requirement_html");
	if (!field) return;
	// worked out on the server: Accounts may open the shipment but not the profiles
	lines = lines === undefined ? frm.doc.__onload?.country_note : lines;
	if (!lines) {
		field.$wrapper.html(
			`${STYLE}<div class="et-blank">${__(
				"No country profile for this destination. Add one under Export Country Profile to drive its checklist and compliance flags."
			)}</div>`
		);
		return;
	}
	field.$wrapper.html(
		`${STYLE}<div class="et-note">${lines.map((l) => frappe.utils.escape_html(l)).join("<br>")}</div>`
	);
}

// ---------------------------------------------------------------------------
// freight comparison
// ---------------------------------------------------------------------------
function compare_quotes(frm) {
	const quotes = frm.doc.cha_quotes || [];
	if (!quotes.length) {
		frappe.msgprint(__("Add the forwarder quotes first, then compare them here."));
		return;
	}

	const money = (v, c) => format_currency(flt(v), c || frm.doc.currency);
	const cheapest = Math.min(...quotes.map((q) => flt(q.total_amount) || Infinity));
	const fastest = Math.min(...quotes.map((q) => cint(q.transit_days) || Infinity));

	const rows = quotes
		.map((q) => {
			const best = flt(q.total_amount) === cheapest ? ' <span class="et-tag">cheapest</span>' : "";
			const quick = cint(q.transit_days) === fastest ? ' <span class="et-tag">fastest</span>' : "";
			return `<tr>
				<td><b>${frappe.utils.escape_html(q.cha || "-")}</b>${best}${quick}</td>
				<td class="text-right">${money(q.freight_amount, q.currency)}</td>
				<td class="text-right">${money(flt(q.local_charges) + flt(q.thc), q.currency)}</td>
				<td class="text-right">${money(flt(q.documentation_charges) + flt(q.haulage_charges) + flt(q.other_charges), q.currency)}</td>
				<td class="text-right">${money(flt(q.destination_charges) + flt(q.special_country_charges), q.currency)}</td>
				<td>${frappe.utils.escape_html(containers_text(q))}</td>
				<td class="text-right"><b>${money(q.total_amount, q.currency)}</b></td>
				<td class="text-right">${cint(q.transit_days) || "-"}</td>
				<td class="text-right">${cint(q.free_days) || "-"}</td>
				<td>${q.etd ? frappe.datetime.str_to_user(q.etd) : "-"}</td>
				<td><button class="btn btn-xs btn-default et-pick" data-row="${q.name}">${
					q.is_selected ? __("Selected") : __("Select")
				}</button></td>
			</tr>`;
		})
		.join("");

	const dialog = new frappe.ui.Dialog({
		title: __("Freight Comparison"),
		size: "extra-large",
		fields: [{ fieldtype: "HTML", fieldname: "grid" }],
	});

	dialog.fields_dict.grid.$wrapper.html(`${STYLE}
		<table class="table table-bordered et-compare">
			<thead><tr>
				<th>${__("Forwarder")}</th>
				<th class="text-right">${__("Freight")}</th>
				<th class="text-right">${__("Local + THC")}</th>
				<th class="text-right">${__("Doc + Haulage + Other")}</th>
				<th class="text-right">${__("Destination + Special")}</th>
				<th>${__("Containers")}</th>
				<th class="text-right">${__("Landed Total")}</th>
				<th class="text-right">${__("Transit")}</th>
				<th class="text-right">${__("Free Days")}</th>
				<th>${__("ETD")}</th>
				<th></th>
			</tr></thead>
			<tbody>${rows}</tbody>
		</table>`);

	dialog.$wrapper.find(".et-pick").on("click", function () {
		const picked = $(this).attr("data-row");
		(frm.doc.cha_quotes || []).forEach((r) => {
			frappe.model.set_value(r.doctype, r.name, "is_selected", r.name === picked ? 1 : 0);
		});
		dialog.hide();
		frm.refresh_field("cha_quotes");
		frappe.show_alert({ message: __("Forwarder selected. Save to finalise freight."), indicator: "green" });
	});

	dialog.show();
}

// ---------------------------------------------------------------------------
// weekly production update
// ---------------------------------------------------------------------------
function production_update(frm) {
	const dialog = new frappe.ui.Dialog({
		title: __("Weekly Production Update"),
		fields: [
			{ fieldtype: "Date", fieldname: "week_ending", label: __("Week Ending"), reqd: 1,
			  default: frappe.datetime.get_today() },
			{ fieldtype: "Select", fieldname: "production_status", label: __("Production Status"), reqd: 1,
			  options: ["Not Started", "In Production", "Partially Ready", "Ready", "Dispatch Planning"],
			  default: frm.doc.production_status || "In Production" },
			{ fieldtype: "Column Break" },
			{ fieldtype: "Select", fieldname: "packing_status", label: __("Packing Status"),
			  options: ["", "Not Started", "In Progress", "Completed"], default: frm.doc.packing_status },
			{ fieldtype: "Date", fieldname: "expected_completion_date", label: __("Expected Completion"),
			  default: frm.doc.expected_completion_date },
			{ fieldtype: "Section Break" },
			{ fieldtype: "Float", fieldname: "qty_completed", label: __("Qty Completed"),
			  default: frm.doc.qty_completed },
			{ fieldtype: "Column Break" },
			{ fieldtype: "Float", fieldname: "qty_pending", label: __("Qty Pending"),
			  default: frm.doc.qty_pending },
			{ fieldtype: "Section Break" },
			{ fieldtype: "Small Text", fieldname: "remarks", label: __("Remarks") },
		],
		primary_action_label: __("Add Update"),
		primary_action(values) {
			frm.add_child("production_updates", values);
			frm.refresh_field("production_updates");
			dialog.hide();
			frm.save().then(() =>
				frappe.show_alert({ message: __("Production update recorded."), indicator: "green" })
			);
		},
	});
	dialog.show();
}

// ---------------------------------------------------------------------------
// document pack
// ---------------------------------------------------------------------------
function document_pack(frm) {
	frm.call({
		doc: frm.doc,
		method: "build_document_pack",
		freeze: true,
		freeze_message: __("Packing the shipment documents..."),
	}).then((r) => {
		if (!r || !r.message) return;
		const { file_url, packed, skipped } = r.message;
		frappe.show_alert(
			{ message: __("{0} document(s) packed.", [packed]), indicator: "green" },
			7
		);
		if (skipped && skipped.length) {
			frappe.msgprint({
				title: __("Some files could not be read"),
				message: skipped.map((s) => "&bull; " + frappe.utils.escape_html(s)).join("<br>"),
				indicator: "orange",
			});
		}
		window.open(file_url, "_blank");
	});
}

// ---------------------------------------------------------------------------
// checklist + child table behaviour
// ---------------------------------------------------------------------------
frappe.ui.form.on("Export CHA Quote", {
	is_selected(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!row.is_selected) return;
		// only one quote may win
		(frm.doc.cha_quotes || []).forEach((r) => {
			if (r.name !== row.name && r.is_selected) {
				frappe.model.set_value(r.doctype, r.name, "is_selected", 0);
			}
		});
	},
});

QUOTE_CHARGES.forEach(
	(fieldname) => {
		frappe.ui.form.on("Export CHA Quote", {
			[fieldname]: (frm, cdt, cdn) => recalc_quote(cdt, cdn),
		});
	}
);

function recalc_quote(cdt, cdn) {
	const row = locals[cdt][cdn];
	const total = QUOTE_CHARGES.reduce((sum, f) => sum + flt(row[f]), 0);
	frappe.model.set_value(cdt, cdn, "total_amount", total);
}

function load_checklist(frm, overwrite) {
	frm.call({
		doc: frm.doc,
		method: "load_document_checklist",
		args: { overwrite: overwrite ? 1 : 0 },
		freeze: true,
		freeze_message: __("Loading document checklist..."),
	}).then((r) => {
		if (!r || !r.message) return;
		frm.refresh_field("pre_shipment_documents");
		frm.refresh_field("post_shipment_documents");
		frappe.show_alert({
			message: __("{0} document(s) added from template {1}", [
				r.message.added,
				r.message.template,
			]),
			indicator: r.message.added ? "green" : "orange",
		});
	});
}

function set_indicators(frm) {
	if (frm.is_new()) return;

	const pending = (table) =>
		(frm.doc[table] || []).filter((r) => r.is_required && !r.prepared).length;

	const pre = pending("pre_shipment_documents");
	const post = pending("post_shipment_documents");

	if (pre) {
		frm.dashboard.add_indicator(__("Pre-Shipment docs pending: {0}", [pre]), "orange");
	}
	if (post) {
		frm.dashboard.add_indicator(__("Post-Shipment docs pending: {0}", [post]), "orange");
	}
	if (frm.doc.payment_status) {
		frm.dashboard.add_indicator(
			__("Payment: {0}", [__(frm.doc.payment_status)]),
			frm.doc.payment_status === "Fully Paid" ? "green" : "red"
		);
	}
	if (frm.doc.ebrc_no) {
		frm.dashboard.add_indicator(__("EBRC {0}", [frm.doc.ebrc_no]), "green");
	}
	for (const [label, value] of [
		[__("SI cut-off"), frm.doc.si_cutoff],
		[__("Doc cut-off"), frm.doc.doc_cutoff],
	]) {
		if (!value || frm.doc.stage_index >= 6) continue;
		const days = frappe.datetime.get_day_diff(value.split(" ")[0], frappe.datetime.get_today());
		if (days >= 0 && days <= 3) {
			frm.dashboard.add_indicator(
				__("{0} in {1} day(s)", [label, days]),
				days <= 1 ? "red" : "orange"
			);
		}
	}
}

// Desk colour variables, so the panel follows the user's theme.
const STYLE = `<style>
.et-panel-host { margin: 10px 0 4px; }
.et-panel { border: 1px solid var(--border-color); border-radius: var(--border-radius-md, 6px);
	padding: 12px 14px; background: var(--fg-color, #fff); }
.et-head { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; }
.et-stage { font-size: var(--text-lg, 15px); font-weight: 600; color: var(--text-color); }
.et-count { font-size: var(--text-sm, 12px); color: var(--text-muted); white-space: nowrap; }
.et-steps { display: flex; gap: 3px; margin: 10px 0 12px; }
.et-step { flex: 1; height: 5px; border-radius: 3px; background: var(--gray-200, #e2e2e2); }
.et-done { background: var(--green-400, #48bb74); }
.et-current { background: var(--blue-500, #2490ef); }
.et-next { font-size: var(--text-md, 13px); margin-bottom: 8px; color: var(--text-color); }
.et-group { margin-top: 8px; }
.et-group-title { font-size: var(--text-sm, 12px); font-weight: 600; text-transform: uppercase;
	letter-spacing: .4px; color: var(--text-muted); margin-bottom: 4px; }
.et-item { display: flex; align-items: baseline; gap: 8px; padding: 3px 0;
	font-size: var(--text-md, 13px); color: var(--text-color); }
.et-dot { width: 7px; height: 7px; border-radius: 50%; flex: 0 0 7px; }
.et-label { flex: 1; }
.et-hint { display: block; font-size: var(--text-sm, 12px); color: var(--text-muted); }
.et-goto { font-size: var(--text-sm, 12px); cursor: pointer; color: var(--text-muted);
	text-decoration: underline; }
.et-red { background: var(--red-500, #e24c4c); color: var(--red-600, #c53030); }
.et-amber { background: var(--orange-500, #ed8936); color: var(--orange-600, #dd6b20); }
.et-green { background: var(--green-500, #38a169); color: var(--green-600, #2f855a); }
.et-group-title.et-red, .et-group-title.et-amber, .et-group-title.et-green { background: none; }
.et-note { font-size: var(--text-sm, 12px); color: var(--text-color);
	background: var(--bg-blue, #f0f7ff); border-radius: 4px; padding: 6px 9px; margin-bottom: 8px; }
.et-blank, .et-done-msg { font-size: var(--text-md, 13px); color: var(--text-muted); }
.et-tag { font-size: 10px; text-transform: uppercase; letter-spacing: .4px;
	background: var(--bg-green, #e8f5e9); color: var(--green-600, #2f855a);
	border-radius: 3px; padding: 1px 5px; margin-left: 4px; }
.et-compare th { font-size: var(--text-sm, 12px); color: var(--text-muted); font-weight: 600; }
</style>`;
