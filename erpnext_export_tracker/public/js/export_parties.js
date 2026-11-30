// Consignee, Buyer and Notify Party on every export document: pick a Customer,
// then one of its Addresses and Contacts, and the address text and contact
// details fill in. See erpnext_export_tracker/parties.py.
//
// Loaded through doctype_js for each doctype below, so it can be evaluated more
// than once in a session; the guard keeps the handlers from registering twice.

if (!window.__export_parties_loaded) {
	window.__export_parties_loaded = true;

	const PARTY_DOCTYPES = {
		"Quotation": "custom_",
		"Sales Order": "custom_",
		"Sales Invoice": "custom_",
		"Proforma": "",
		"Export Shipment": "",
	};
	const PARTIES = ["consignee", "buyer", "notify"];
	const METHOD = "erpnext_export_tracker.parties.get_party_details";

	const field = (prefix, party, suffix = "") => `${prefix}${party}${suffix}`;

	const apply = (frm, prefix, party, details) => {
		const map = {
			name: "_name",
			address_name: "_address_name",
			address: "_address",
			contact: "_contact",
			contact_person: "_contact_person",
			phone: "_phone",
			email: "_email",
		};
		const values = {};
		for (const [key, suffix] of Object.entries(map)) {
			const fieldname = field(prefix, party, suffix);
			if (key in details && frm.fields_dict[fieldname]) values[fieldname] = details[key] || "";
		}
		return set_quietly(frm, values);
	};

	// set the fields without their own change handlers fetching again: a filled
	// Address or Contact link would otherwise be re-read, and a copied Customer
	// would pull its defaults over the address and contact copied with it
	const set_quietly = (frm, values) => {
		frm.__filling_party = true;
		return Promise.resolve(frm.set_value(values)).finally(() => {
			frm.__filling_party = false;
		});
	};

	const fetch = (frm, prefix, party, args) =>
		frappe.call({ method: METHOD, args }).then((r) => apply(frm, prefix, party, r.message || {}));

	for (const [doctype, prefix] of Object.entries(PARTY_DOCTYPES)) {
		const handlers = {
			setup(frm) {
				for (const party of PARTIES) {
					// Export Shipment carries the parties as text, without links
					if (!frm.fields_dict[field(prefix, party)]) continue;
					const customer = () => frm.doc[field(prefix, party)];
					frm.set_query(field(prefix, party, "_address_name"), () =>
						customer()
							? {
									query: "frappe.contacts.doctype.address.address.address_query",
									filters: { link_doctype: "Customer", link_name: customer() },
								}
							: {}
					);
					frm.set_query(field(prefix, party, "_contact"), () =>
						customer()
							? {
									query: "frappe.contacts.doctype.contact.contact.contact_query",
									filters: { link_doctype: "Customer", link_name: customer() },
								}
							: {}
					);
				}
			},
		};

		for (const party of PARTIES) {
			handlers[field(prefix, party)] = (frm) => {
				if (frm.__filling_party) return;
				const customer = frm.doc[field(prefix, party)];
				if (!customer) {
					return apply(frm, prefix, party, { address_name: "", contact: "" });
				}
				return fetch(frm, prefix, party, { customer });
			};

			handlers[field(prefix, party, "_address_name")] = (frm) => {
				if (frm.__filling_party) return;
				const address = frm.doc[field(prefix, party, "_address_name")];
				if (!address) return;
				return fetch(frm, prefix, party, { address });
			};

			handlers[field(prefix, party, "_contact")] = (frm) => {
				if (frm.__filling_party) return;
				const contact = frm.doc[field(prefix, party, "_contact")];
				if (!contact) {
					return apply(frm, prefix, party, { contact_person: "", phone: "", email: "" });
				}
				return fetch(frm, prefix, party, { contact });
			};
		}

		// "Buyer Same as Consignee" exists on the proforma and the shipment only;
		// the server copies the consignee across on save as well
		if (!prefix) {
			handlers.buyer_same_as_consignee = (frm) => {
				if (!frm.doc.buyer_same_as_consignee) return;
				const values = {};
				for (const suffix of ["", "_name", "_address_name", "_address", "_contact",
					"_contact_person", "_phone", "_email"]) {
					if (frm.fields_dict[`buyer${suffix}`]) values[`buyer${suffix}`] = frm.doc[`consignee${suffix}`];
				}
				set_quietly(frm, values);
			};
		}

		frappe.ui.form.on(doctype, handlers);
	}
}
