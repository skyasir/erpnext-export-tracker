"""Form M is in hand when its copy is attached; the number is on the copy. The
pending counter follows, unless someone has already changed it."""

import json

import frappe

CARD = "Export Form M Pending"


def execute():
	raw = frappe.db.get_value("Number Card", CARD, "filters_json")
	if not raw:
		return
	filters = json.loads(raw)
	for row in filters:
		if row[1] == "form_m_no" and row[2] == "is":
			row[1] = "form_m_attachment"
	frappe.db.set_value("Number Card", CARD, "filters_json", json.dumps(filters))
