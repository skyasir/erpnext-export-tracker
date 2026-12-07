"""The proforma's own Advance Received field gave way to the standard Advance
Paid every order carries. It is filled from the receipts, the way ERPNext fills
an order's: in the debtors account's currency. The old column stays."""

import frappe


def execute():
	if not frappe.db.has_column("Payment Entry", "custom_proforma"):
		return
	for name in frappe.get_all("Proforma", filters={"docstatus": 1}, pluck="name"):
		frappe.get_doc("Proforma", name).update_advance()
