"""The advance before the order was read off the payment terms' names: a row
whose term or description said "advance" counted. It is now a tick, Is
Advance, on the payment term and on the proforma's schedule rows. The terms
and rows the old rule counted are ticked, so nothing changes for them."""

import frappe

from erpnext_export_tracker.install import make_custom_fields


def execute():
	make_custom_fields()

	for term in frappe.get_all("Payment Term", fields=["name", "description"]):
		if "advance" in f"{term.name} {term.description or ''}".lower():
			frappe.db.set_value("Payment Term", term.name, "custom_is_advance", 1,
			                    update_modified=False)

	for row in frappe.get_all(
		"Payment Schedule",
		filters={"parenttype": "Proforma"},
		fields=["name", "payment_term", "description"],
	):
		if "advance" in f"{row.payment_term or ''} {row.description or ''}".lower():
			frappe.db.set_value("Payment Schedule", row.name, "custom_is_advance", 1,
			                    update_modified=False)
