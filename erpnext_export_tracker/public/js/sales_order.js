frappe.ui.form.on("Sales Order", {
	refresh(frm) {
		show_order_approval(frm);
		if (frm.doc.docstatus !== 1 || !frm.doc.custom_is_export) return;

		// No Create > Export Shipment: submitting an export order opens its shipment
		// (events/sales_order.py), so a second button only made duplicates.
		// A part-shipment is opened from the Export Shipment list.
		frm.add_custom_button(__("Export Indent"), () => {
			frappe.call({
				method:
					"erpnext_export_tracker.export_tracker.doctype.export_indent.export_indent.make_export_indent",
				args: { sales_order: frm.doc.name },
				freeze: true,
				callback(r) {
					if (r.message) frappe.set_route("Form", "Export Indent", r.message);
				},
			});
		}, __("Create"));

		show_export_status(frm);
	},

	custom_is_export(frm) {
		if (!frm.doc.custom_is_export) return;
		if (frm.doc.custom_consignee || frm.doc.custom_consignee_name) return;
		// the Customer fills the consignee's name, address and contact
		frm.set_value("custom_consignee", frm.doc.customer);
	},
});

// Any one of the approvers in Export Tracker Settings submits an export order;
// everyone else sends it to them (order_approval.py).
function show_order_approval(frm) {
	const approval = frm.doc.__onload && frm.doc.__onload.order_approval;
	if (frm.is_new() || frm.doc.docstatus !== 0 || !frm.doc.custom_is_export) return;
	if (!approval || !approval.required) return;

	// the standard "Submit this document to confirm" is not for everyone here
	const submit_hint = __("Submit this document to confirm");
	frm.layout.message
		.children()
		.filter((i, el) => $(el).text().trim() === submit_hint)
		.remove();
	const status = frm.doc.custom_approval_status;
	const call = (method, args) =>
		frappe.call({
			method: `erpnext_export_tracker.order_approval.${method}`,
			args: { sales_order: frm.doc.name, ...args },
			freeze: true,
			callback: () => frm.reload_doc(),
		});

	if (status === "Pending Approval") {
		frm.set_intro(
			approval.can_approve
				? __("This export order is waiting for approval. Submit it to approve.")
				: __("Waiting for approval by one of the export order approvers."),
			"orange"
		);
	} else if (status === "Sent Back") {
		frm.set_intro(__("Sent back by the approver. The reason is in the comments below."), "red");
	}

	if (approval.can_approve) {
		if (status === "Pending Approval") {
			frm.add_custom_button(__("Send Back"), () =>
				frappe.prompt(
					{ fieldname: "reason", fieldtype: "Small Text", label: __("Reason"), reqd: 1 },
					(values) => call("send_back", values),
					__("Send Back"),
					__("Send Back")
				)
			);
		}
	} else if (!frm.is_dirty()) {
		// takes the place of Submit, which would be refused
		frm.page.clear_primary_action();
		if (status !== "Pending Approval") {
			frm.page.set_primary_action(__("Send for Approval"), () => call("request_approval"));
		}
	}
}

function show_export_status(frm) {
	frappe.db
		.get_list("Export Shipment", {
			filters: { sales_order: frm.doc.name },
			fields: ["name", "status", "payment_status", "ebrc_no"],
			limit: 5,
		})
		.then((rows) => {
			(rows || []).forEach((row) => {
				const colour = row.ebrc_no ? "green" : row.status === "Shipped" ? "blue" : "orange";
				frm.dashboard.add_indicator(
					__("{0}: {1}", [row.name, __(row.status)]),
					colour
				);
			});
		});
}
