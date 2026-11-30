"""Move our proforma out of ERPNext's way: "Proforma Invoice" becomes "Proforma".

ERPNext 16.60 ships a core "Proforma Invoice" (Selling) with its own item table
and print format. Two apps defining one doctype take turns overwriting it on
every migrate, and the table ends up carrying both sets of columns. Ours is
renamed before the model sync, so the sync that follows creates ERPNext's
doctype fresh beside it.

rename_doc carries the records, their item rows, links from other doctypes
(Sales Order's custom_proforma_invoice), custom fields, property setters,
versions and comments with it. A site whose Proforma Invoice is ERPNext's own,
and holds none of our proformas, is left alone.
"""

import frappe

MODULE = "Export Tracker"

PARENT = "Proforma Invoice"
RENAMES = (
	# the item table first, so the parent's Table field follows it
	("DocType", "Proforma Invoice Item", "Proforma Item"),
	("DocType", PARENT, "Proforma"),
	("Print Format", "Proforma Invoice", "Proforma"),
)


def execute():
	ours = holds_our_proformas()
	for doctype, old, new in RENAMES:
		if not frappe.db.exists(doctype, old) or frappe.db.exists(doctype, new):
			continue
		# the print format is only ours by its module; the doctypes are ours too
		# when ERPNext's sync happened to write their record last but the table
		# still holds our proformas
		if frappe.db.get_value(doctype, old, "module") != MODULE and not (
			doctype == "DocType" and ours
		):
			continue
		# frappe.rename_doc takes no ignore_permissions on v16; a migrate runs as
		# Administrator, so it is not needed
		frappe.rename_doc(doctype, old, new, force=True)

	frappe.db.commit()


def holds_our_proformas():
	"""Whether the Proforma Invoice table carries this app's records.

	Two apps writing one doctype leave the record with whichever synced last, so
	the module alone cannot say whose data the table holds. Only our proforma
	sets proforma_to (Customer / Lead / Prospect).
	"""
	if frappe.db.get_value("DocType", PARENT, "module") == MODULE:
		return True
	if not frappe.db.table_exists(PARENT) or not frappe.db.has_column(PARENT, "proforma_to"):
		return False
	return bool(frappe.db.sql(
		f"select name from `tab{PARENT}` where ifnull(proforma_to, '') != '' limit 1"
	))
