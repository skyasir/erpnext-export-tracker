"""Bank details on the proforma were first added on sites as Custom Fields.

The doctype carries them now under the same fieldnames, so the Custom Field
records are removed to avoid a duplicate field. Only the records go: the columns,
and whatever was typed into them, stay.
"""

import frappe

FIELDS = (
	"custom_tab_bank_details",
	"custom_bank_name",
	"custom_bank_address",
	"custom_column_break_bank",
	"custom_bank_account_no",
	"custom_ifsc_code",
	"custom_swift_code",
)


def execute():
	frappe.db.delete("Custom Field", {"dt": "Proforma", "fieldname": ("in", FIELDS)})
	frappe.clear_cache(doctype="Proforma")
