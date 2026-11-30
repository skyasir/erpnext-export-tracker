"""Move our proforma out of ERPNext's way: "Proforma Invoice" becomes "Proforma".

ERPNext 16.60 ships a core "Proforma Invoice" (Selling) with its own item table
and print format. Two apps defining one doctype take turns overwriting it on
every migrate, and the table ends up carrying both sets of columns. Ours is
renamed before the model sync, so the sync that follows creates ERPNext's
doctype fresh beside it.

rename_doc carries the records, their item rows, links from other doctypes
(Sales Order's custom_proforma_invoice), custom fields, property setters,
versions and comments with it. Only a site where the doctype is still ours is
touched.
"""

import frappe

MODULE = "Export Tracker"

RENAMES = (
	# the item table first, so the parent's Table field follows it
	("DocType", "Proforma Invoice Item", "Proforma Item"),
	("DocType", "Proforma Invoice", "Proforma"),
	("Print Format", "Proforma Invoice", "Proforma"),
)


def execute():
	for doctype, old, new in RENAMES:
		if frappe.db.get_value(doctype, old, "module") != MODULE:
			continue
		if frappe.db.exists(doctype, new):
			continue
		frappe.rename_doc(doctype, old, new, force=True, ignore_permissions=True)

	frappe.db.commit()
