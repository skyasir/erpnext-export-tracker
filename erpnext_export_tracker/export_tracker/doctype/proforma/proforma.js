// A proforma behaves exactly like a Sales Order because it is one, minus the
// commitment: extending erpnext's SellingController gives item fetching, price
// lists, pricing rules, tax templates and live totals without reimplementing any
// of it. Export is a flag on the document, not its purpose.

frappe.provide("erpnext.selling");

frappe.ui.form.on("Proforma", {
	setup(frm) {
		frm.custom_make_buttons = { "Sales Order": "Sales Order" };
	},

	refresh(frm) {
		// India Compliance 16.11.1+ sends its virtual GST fields (GST breakup,
		// e-commerce supply type) in __onload and fills them only on its own
		// doctypes; older releases set them on the document and send nothing here.
		const ic_values = frm.doc.__onload?.ic_virtual_fields;
		if (ic_values) {
			for (const [fieldname, value] of Object.entries(ic_values)) {
				frm.doc[fieldname] = value;
				frm.refresh_field(fieldname);
			}
		}

		// ordered in parts like a quotation: orders can be raised until every
		// row is ordered, and they are listed under Connections
		if (frm.doc.docstatus === 1 && frm.doc.status !== "Ordered") {
			const pending = advance_pending(frm);
			if (pending > 0) {
				frm.dashboard.add_comment(
					__("Advance of {0} pending. The Sales Order can be raised once Accounts books it.",
						[format_currency(pending, frm.doc.currency)]),
					"orange", true);
				// the export desk's actions; Accounts only reads the proforma
				if (frm.perm[0]?.write) {
					frm.add_custom_button(__("Payment Reminder"), () => send_payment_reminder(frm, pending),
						__("Payment"));
					frm.add_custom_button(__("Notify Accounts (SWIFT)"), () => notify_accounts(frm),
						__("Payment"));
				}
			} else {
				frm.add_custom_button(__("Sales Order"), () => make_sales_order(frm), __("Create"));
				frm.page.set_inner_btn_group_as_primary(__("Create"));
			}
			if (frappe.model.can_create("Payment Entry")) {
				frm.add_custom_button(__("Payment Entry"), () => make_payment_entry(frm), __("Create"));
			}
		}
	},

	onload(frm) {
		frm.__destination = frm.doc.destination_country;
		frm.__terms_template = frm.doc.payment_terms_template;
	},

	// Terms of Payment follows the template on the Terms tab; mirrors
	// set_terms_of_payment() in the controller
	payment_terms_template(frm) {
		const previous = frm.__terms_template;
		frm.__terms_template = frm.doc.payment_terms_template;
		if (!frm.doc.is_export || !frm.doc.payment_terms_template) return;
		if (!frm.doc.terms_of_payment || frm.doc.terms_of_payment === previous) {
			frm.set_value("terms_of_payment", frm.doc.payment_terms_template);
		}
	},

	// Show the default bank details on a new proforma; any of them can be changed
	onload_post_render(frm) {
		if (!frm.is_new()) return;
		frappe.call({
			method: "erpnext_export_tracker.export_tracker.doctype.proforma"
				+ ".proforma.get_default_bank_details",
		}).then((r) => {
			for (const [fieldname, value] of Object.entries(r.message || {})) {
				if (value && !frm.doc[fieldname]) frm.set_value(fieldname, value);
			}
		});
	},

	// Final Destination and Country of Final Destination follow the destination
	// country. Mirrors set_final_destination() in the
	// controller: a blank, or the previous country's name, is replaced; a
	// destination somebody narrowed to a city is left alone.
	destination_country(frm) {
		const country = (frm.doc.destination_country || "").toUpperCase();
		const previous = (frm.__destination || "").toUpperCase();
		frm.__destination = frm.doc.destination_country;
		if (!country) return;
		for (const field of ["final_destination", "country_of_final_destination"]) {
			const current = (frm.doc[field] || "").toUpperCase();
			if (!current || current === previous) frm.set_value(field, country);
		}
	},
});

// Proforma.advance_pending(), sent with the form: the order waits for the
// advance the payment terms ask for
function advance_pending(frm) {
	return flt(frm.doc.__onload?.advance_pending);
}

// 2.1.2: remind the client before the order, by email from the proforma
function send_payment_reminder(frm, pending) {
	frm.call("mark_payment_requested").then(() => {
		new frappe.views.CommunicationComposer({
			doc: frm.doc,
			frm: frm,
			recipients: frm.doc.contact_email || "",
			subject: __("Advance payment for Proforma {0}", [frm.doc.name]),
			message: __("Dear Sir / Madam,<br><br>Please arrange the advance payment of {0} "
				+ "against our Proforma Invoice {1} dated {2}, so that we can confirm your order "
				+ "and take it into production.<br><br>Kindly share the SWIFT copy once the "
				+ "remittance is made.<br><br>Regards",
				[format_currency(pending, frm.doc.currency), frm.doc.name,
					frappe.datetime.str_to_user(frm.doc.transaction_date)]),
			attach_document_print: true,
		});
	});
}

// 2.2.1: Export tells Accounts the money has arrived, with the SWIFT copy
function notify_accounts(frm) {
	const d = new frappe.ui.Dialog({
		title: __("Payment received - notify Accounts"),
		fields: [
			{ fieldname: "swift_copy", fieldtype: "Attach", label: __("SWIFT Copy"), reqd: 1,
				default: frm.doc.swift_copy },
			{ fieldname: "amount", fieldtype: "Currency", label: __("Amount Received"),
				options: frm.doc.currency, default: advance_pending(frm) },
			{ fieldname: "remarks", fieldtype: "Small Text", label: __("Remarks") },
		],
		primary_action_label: __("Notify Accounts"),
		primary_action(values) {
			frm.call("notify_accounts", values).then((r) => {
				d.hide();
				frappe.show_alert({
					message: __("Accounts notified ({0} users)", [r.message || 0]),
					indicator: "green",
				});
				frm.reload_doc();
			});
		},
	});
	d.show();
}

// 2.2.2: Accounts books the inward remittance against the proforma
function make_payment_entry(frm) {
	frappe.call({
		method: "erpnext_export_tracker.export_tracker.doctype.proforma.proforma.make_payment_entry",
		args: { source_name: frm.doc.name },
		freeze: true,
	}).then((r) => {
		const doc = frappe.model.sync(r.message)[0];
		frappe.set_route("Form", doc.doctype, doc.name);
	});
}

function make_sales_order(frm) {
	frappe.model.open_mapped_doc({
		method: "erpnext_export_tracker.export_tracker.doctype.proforma"
			+ ".proforma.make_sales_order",
		frm: frm,
		freeze_message: __("Raising the sales order..."),
	});
}

// ERPNext's calculation engine, borrowed rather than reimplemented: item
// fetching, price lists, pricing rules, tax templates, discounts and live
// totals all come from it.
//
// `erpnext.selling.SellingController` is only defined on pages ERPNext loads its
// selling bundle for, which a custom doctype is not -- `erpnext.TransactionController`
// is the base that is always there. Preferring the richer one when it happens to
// be loaded, and falling back, means the form works either way; and if neither
// exists the document still saves, because the same calculations run server-side
// in the Python controller.
(function attach_controller() {
	const Base =
		(window.erpnext && erpnext.selling && erpnext.selling.SellingController) ||
		(window.erpnext && erpnext.TransactionController);

	if (!Base) return;

	erpnext.selling = erpnext.selling || {};
	erpnext.selling.ProformaController = class ProformaController extends Base {
		company() {
			super.company && super.company();
		}

		// ERPNext calls this once a template or a term has filled the schedule.
		// Rows straight from the server carry no Is Advance yet; rows already
		// ticked or unticked are left as they are.
		update_payment_schedule_grid_labels(company_currency) {
			super.update_payment_schedule_grid_labels(company_currency);
			const fresh = (this.frm.doc.payment_schedule || [])
				.filter((row) => row.custom_is_advance == null);
			if (fresh.length) mark_advance_rows(this.frm, fresh);
		}
	};

	if (typeof cur_frm !== "undefined" && cur_frm && typeof extend_cscript === "function") {
		extend_cscript(cur_frm.cscript, new erpnext.selling.ProformaController({ frm: cur_frm }));
	}
})();

// The advance before the order is the share of the schedule rows ticked Is
// Advance; a term ticked Is Advance ticks its rows. The server does the same on
// save (Proforma.set_advance_percent, mark_advance_rows).
function set_advance_percent(frm) {
	if (frm.doc.docstatus !== 0) return;
	const percent = (frm.doc.payment_schedule || [])
		.filter((row) => row.custom_is_advance)
		.reduce((total, row) => total + flt(row.invoice_portion), 0);
	frm.set_value("advance_percent", percent);
}

async function mark_advance_rows(frm, rows) {
	const terms = [...new Set(rows.map((row) => row.payment_term).filter(Boolean))];
	const advance = terms.length
		? await frappe.db.get_list("Payment Term", {
			filters: { name: ["in", terms], custom_is_advance: 1 }, pluck: "name",
		})
		: [];
	for (const row of rows) row.custom_is_advance = advance.includes(row.payment_term) ? 1 : 0;
	frm.refresh_field("payment_schedule");
	set_advance_percent(frm);
}

frappe.ui.form.on("Payment Schedule", {
	payment_term(frm, cdt, cdn) {
		if (frm.doctype === "Proforma") mark_advance_rows(frm, [locals[cdt][cdn]]);
	},
	custom_is_advance(frm) {
		if (frm.doctype === "Proforma") set_advance_percent(frm);
	},
	invoice_portion(frm) {
		if (frm.doctype === "Proforma") set_advance_percent(frm);
	},
	payment_schedule_remove(frm) {
		if (frm.doctype === "Proforma") set_advance_percent(frm);
	},
});
