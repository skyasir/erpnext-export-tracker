"""Show the proforma in the Connections of the documents either side of it.

Quotation -> Proforma -> Sales Order. Neither erpnext doctype knows the
proforma exists, and their `links` live in erpnext's own JSON, which a migrate
would overwrite. Extending the dashboard through this hook leaves erpnext alone.
"""

DOCTYPE = "Proforma"


def quotation_dashboard(data=None):
	"""Proformas raised from a quotation -- they carry its `quotation` field."""
	return add_link(data, fieldname="quotation", label="Selling")


def sales_order_dashboard(data=None):
	"""The proforma an order came from. The order holds the link, as it does
	for its quotation, so it is an internal link rather than a back-reference."""
	data = data or {}
	data.setdefault("transactions", [])
	data.setdefault("internal_links", {})
	data["internal_links"][DOCTYPE] = "custom_proforma_invoice"
	for group in data["transactions"]:
		if group.get("label") == "Selling":
			if DOCTYPE not in group["items"]:
				group["items"].append(DOCTYPE)
			return data
	data["transactions"].append({"label": "Selling", "items": [DOCTYPE]})
	return data


def add_link(data, fieldname, label):
	data = data or {}
	data.setdefault("transactions", [])
	data.setdefault("non_standard_fieldnames", {})

	# the proforma points at the other document, so the link is not on the
	# standard <doctype>_name field and has to be named
	data["non_standard_fieldnames"][DOCTYPE] = fieldname

	for group in data["transactions"]:
		if group.get("label") == label:
			if DOCTYPE not in group["items"]:
				group["items"].append(DOCTYPE)
			return data

	data["transactions"].append({"label": label, "items": [DOCTYPE]})
	return data
