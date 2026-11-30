"""Consignee, Buyer and Notify Party: a Customer, one of its Addresses and one
of its Contacts, with the address text and contact details copied onto the
document.

The copied text is what prints and what the next document in the chain
receives, so a document keeps the party exactly as it was agreed even when the
Address or Contact record is edited later. Name and address stay editable for a
party that is not a Customer yet (a proforma raised to a Lead or Prospect).

The same field set sits on Quotation, Sales Order and Sales Invoice as custom
fields (prefix "custom_") and on Proforma and Export Shipment as their
own fields (no prefix). Export Shipment carries only the copied text, no
links: its table is close to MariaDB's 64 KB row limit, and the party is chosen
on the proforma or the order before it.
"""

import re

import frappe
from frappe.contacts.doctype.address.address import get_default_address, render_address
from frappe.contacts.doctype.contact.contact import get_default_contact
from frappe.utils import strip_html

PARTIES = ("consignee", "buyer", "notify")

# every field a party has, by suffix; the Customer link has none
LINK, NAME, ADDRESS_LINK, ADDRESS, CONTACT, CONTACT_PERSON, PHONE, EMAIL = (
	"", "_name", "_address_name", "_address", "_contact", "_contact_person", "_phone", "_email",
)
SUFFIXES = (LINK, NAME, ADDRESS_LINK, ADDRESS, CONTACT, CONTACT_PERSON, PHONE, EMAIL)


def party_fields(party, prefix=""):
	return [f"{prefix}{party}{suffix}" for suffix in SUFFIXES]


def field_pairs(source_prefix, target_prefix, parties=PARTIES):
	"""(source, target) fieldname pairs for copying parties between documents."""
	return [
		(f"{source_prefix}{party}{suffix}", f"{target_prefix}{party}{suffix}")
		for party in parties
		for suffix in SUFFIXES
	]


@frappe.whitelist()
def get_party_details(
	customer: str | None = None, address: str | None = None, contact: str | None = None
) -> dict:
	"""What the form fills in when a party's Customer, Address or Contact is picked.

	With only a customer, its primary address and contact are suggested. Each
	record is read with the caller's own permissions.
	"""
	out = {}
	if customer:
		frappe.has_permission("Customer", "read", customer, throw=True)
		out["name"] = frappe.db.get_value("Customer", customer, "customer_name")
		if not address:
			address = out["address_name"] = get_default_address("Customer", customer)
		if not contact:
			contact = out["contact"] = get_default_contact("Customer", customer)

	if address:
		out["address"] = address_text(address, check_permissions=True)

	if contact:
		frappe.has_permission("Contact", "read", contact, throw=True)
		out.update(contact_details(contact))

	return out


def fill_parties(doc, prefix=""):
	"""Fill a party's blank name, address and contact fields from its links.

	For documents that never went through the form: mapped, imported or made
	through the API. Text already on the document is left alone.
	"""
	for party in PARTIES:
		field = lambda suffix: f"{prefix}{party}{suffix}"  # noqa: E731
		customer, address, contact = doc.get(field(LINK)), doc.get(field(ADDRESS_LINK)), doc.get(field(CONTACT))
		if not (customer or address or contact):
			continue

		values = {}
		if customer:
			values[NAME] = frappe.db.get_value("Customer", customer, "customer_name")
		if address:
			values[ADDRESS] = address_text(address)
		if contact:
			details = contact_details(contact)
			values.update({CONTACT_PERSON: details["contact_person"], PHONE: details["phone"], EMAIL: details["email"]})

		for suffix, value in values.items():
			if value and not doc.get(field(suffix)) and doc.meta.has_field(field(suffix)):
				doc.set(field(suffix), value)


def copy_party(doc, source, target, prefix=""):
	"""Make one party a copy of another, e.g. Buyer = Consignee."""
	for suffix in SUFFIXES:
		if doc.meta.has_field(f"{prefix}{target}{suffix}"):
			doc.set(f"{prefix}{target}{suffix}", doc.get(f"{prefix}{source}{suffix}"))


def address_text(address, check_permissions=False):
	"""The address as plain lines, the way the address fields have always held it."""
	html = render_address(address, check_permissions=check_permissions) or ""
	lines = strip_html(re.sub(r"<br\s*/?>", "\n", html)).splitlines()
	return "\n".join(line.strip() for line in lines if line.strip())


def contact_details(contact):
	row = frappe.db.get_value(
		"Contact", contact, ["full_name", "first_name", "last_name", "email_id", "mobile_no", "phone"], as_dict=True
	) or {}
	return {
		"contact_person": row.get("full_name") or " ".join(filter(None, (row.get("first_name"), row.get("last_name")))),
		"phone": row.get("mobile_no") or row.get("phone"),
		"email": row.get("email_id"),
	}


def fill_custom_parties(doc, method=None):
	"""doc_events hook for Quotation, Sales Order and Sales Invoice."""
	if doc.get("custom_is_export"):
		fill_parties(doc, prefix="custom_")
