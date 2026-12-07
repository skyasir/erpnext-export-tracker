import frappe
from frappe import _
from frappe.model.mapper import get_mapped_doc

from erpnext.controllers.selling_controller import SellingController

from erpnext_export_tracker.parties import copy_party, field_pairs, fill_parties
from erpnext_export_tracker.selling_doctype import register as register_selling_doctype

# harmless if app load already did it; this module is also imported on its own
# by scripts and tests that never go through the app's __init__
register_selling_doctype()


# The export block only. Items, taxes and totals reach the order through the
# mapper; these are the fields the proforma keeps agreeing with it afterwards.
EXPORT_FIELDS = {
	# Consignee, Buyer and Notify Party: Customer, Address, Contact and their text
	**dict(field_pairs("", "custom_")),
	"port_of_discharge": "custom_port_of_discharge",
	"final_destination": "custom_final_destination",
	"country_of_final_destination": "custom_country_of_final_destination",
	"terms_of_payment": "custom_terms_of_payment",
}


# Proforma field -> Export Tracker Settings field that supplies its default
BANK_FIELDS = {
	"custom_bank_name": "banker_name",
	"custom_bank_address": "banker_address",
	"custom_bank_account_no": "bank_account_no",
	"custom_ifsc_code": "ifsc_code",
	"custom_swift_code": "swift_code",
}


def _default_bank_details():
	return {
		field: frappe.db.get_single_value("Export Tracker Settings", source)
		for field, source in BANK_FIELDS.items()
	}


@frappe.whitelist()
def get_default_bank_details():
	"""For a new form. Sales users raise proformas but cannot open the settings."""
	frappe.has_permission("Proforma", "create", throw=True)
	return _default_bank_details()


class Proforma(SellingController):
	"""A proforma is a Sales Order that has not been agreed yet.

	It extends SellingController rather than reimplementing anything, so pricing
	rules, tax templates, discounts, rounding and the amount in words all behave
	exactly as they do on an order -- and it uses the Sales Order's own item and
	tax tables, which makes raising the order a straight copy.

	Export is a flag on it, not its purpose: a domestic proforma is the same
	document with the export block hidden.
	"""

	def calculate_taxes_and_totals(self):
		"""Total up as a selling document.

		ERPNext decides whether a document is bought or sold by matching its name
		against a list written into taxes_and_totals.py -- Quotation, Sales Order,
		Delivery Note, Sales Invoice, POS Invoice. That one is a literal, so
		registering the doctype elsewhere does not reach it, and anything else
		falls to the purchase branch which reads `category` off each tax row: a
		Purchase Taxes and Charges field a sales row does not have.
		"""
		actual = self.doctype
		self.doctype = "Sales Order"
		try:
			super().calculate_taxes_and_totals()
		finally:
			self.doctype = actual

	def set_party(self):
		"""A proforma may be addressed to a Customer, a Lead or a Prospect, the
		same three a Quotation accepts. `customer` is only meaningful for the
		first; for the others it stays empty until the Sales Order converts the
		party. Everything downstream reads `customer_name`, which is always set.
		"""
		if not self.party_name:
			return

		if self.proforma_to == "Customer":
			self.customer = self.party_name
			self.customer_name = frappe.db.get_value("Customer", self.party_name, "customer_name")
		else:
			self.customer = None
			name_field = "lead_name" if self.proforma_to == "Lead" else "company_name"
			self.customer_name = (
				frappe.db.get_value(self.proforma_to, self.party_name, "company_name")
				or frappe.db.get_value(self.proforma_to, self.party_name, name_field)
			)

	def validate(self):
		self.set_party()
		super().validate()
		self.set_status()
		fill_parties(self)
		self.sync_buyer()
		self.set_final_destination()
		self.set_bank_details()
		self.validate_export_details()

	def on_submit(self):
		self.set_status(update=True)

	def on_cancel(self):
		self.set_status(update=True)

	def on_update_after_submit(self):
		# validate() does not run on a submitted document, so the mirroring the
		# checkbox does has to be repeated before the order is updated
		fill_parties(self)
		self.sync_buyer()
		self.push_to_sales_order()

	def set_status(self, update=False):
		status = {0: "Draft", 1: "Submitted", 2: "Cancelled"}[self.docstatus]
		if self.docstatus == 1 and self.sales_order:
			status = "Ordered"

		self.status = status
		if update:
			self.db_set("status", status, update_modified=False)

	def set_final_destination(self):
		"""Final Destination and Country of Final Destination follow the destination
		country. A destination somebody narrowed to a city
		is left alone; only a blank, or the previous country's name, is replaced.
		"""
		if not (self.is_export and self.destination_country):
			return
		country = self.destination_country.upper()
		before = self.get_doc_before_save()
		previous = ((before and before.destination_country) or "").upper()
		for field in ("final_destination", "country_of_final_destination"):
			if not self.get(field) or self.get(field).upper() == previous:
				self.set(field, country)

	def set_bank_details(self):
		"""Fill any blank bank field from the settings; typed values are kept."""
		for field, value in _default_bank_details().items():
			if not self.get(field):
				self.set(field, value)

	def sync_buyer(self):
		if self.is_export and self.buyer_same_as_consignee:
			copy_party(self, "consignee", "buyer")

	def validate_export_details(self):
		if not self.is_export:
			return
		if not self.consignee_name:
			frappe.throw(_("An export proforma needs a consignee."))

	def push_to_sales_order(self):
		"""Keep the linked order's export block in step with the proforma.

		Only while the order is still a draft. Once it is submitted its fields are
		the order's own record of what was agreed, and a proforma corrected
		afterwards must not rewrite it silently.
		"""
		if not (self.sales_order and self.is_export):
			return

		if frappe.db.get_value("Sales Order", self.sales_order, "docstatus") != 0:
			frappe.msgprint(
				_("Sales Order {0} is already submitted, so its export details were left "
				  "as they are. Amend the order if they have to change.").format(
					frappe.utils.get_link_to_form("Sales Order", self.sales_order)
				),
				indicator="orange",
			)
			return

		so = frappe.get_doc("Sales Order", self.sales_order)
		for source, target in EXPORT_FIELDS.items():
			so.set(target, self.get(source))
		so.incoterm = self.incoterm
		so.named_place = self.named_place
		so.custom_is_export = 1
		so.save(ignore_permissions=True)

	@frappe.whitelist()
	def make_sales_order(self):
		if self.docstatus != 1:
			frappe.throw(_("Submit the proforma invoice before raising the order."))
		if self.sales_order and frappe.db.exists("Sales Order", self.sales_order):
			frappe.throw(
				_("Sales Order {0} already exists for this proforma.").format(
					frappe.utils.get_link_to_form("Sales Order", self.sales_order)
				)
			)
		return make_sales_order(self.name)


@frappe.whitelist()
def make_sales_order(source_name, target_doc=None):
	"""The order the proforma turned into.

	Proforma Item is a copy of Sales Order Item field for field, and both
	documents share Sales Taxes and Charges, so items, taxes, discount and totals
	copy across untouched. Returned unsaved: delivery date and warehouse are the
	order's business, not the proforma's.

	This is where a Lead or Prospect becomes a Customer. A proforma may be
	addressed to one, but a Sales Order cannot be: it books revenue.
	"""

	def postprocess(source, target):
		target.custom_proforma_invoice = source.name
		target.customer = source.customer or _convert_party_to_customer(source)
		if source.is_export:
			target.custom_is_export = 1
			for field, custom in EXPORT_FIELDS.items():
				target.set(custom, source.get(field))
		target.run_method("set_missing_values")
		target.run_method("calculate_taxes_and_totals")

	target = get_mapped_doc(
		"Proforma",
		source_name,
		{
			"Proforma": {
				"doctype": "Sales Order",
				"field_map": {"transaction_date": "transaction_date"},
				"field_no_map": ["naming_series", "status", "valid_till", "amended_from"],
				"validation": {"docstatus": ["=", 1]},
			},
			"Proforma Item": {
				"doctype": "Sales Order Item",
				"field_no_map": ["delivery_date"],
			},
			"Sales Taxes and Charges": {"doctype": "Sales Taxes and Charges"},
		},
		target_doc,
		postprocess,
	)

	return target


def _convert_party_to_customer(proforma):
	"""Turn the proforma's Lead or Prospect into a Customer, reusing one that
	already exists for that party rather than making a second."""
	if proforma.proforma_to == "Customer":
		return proforma.party_name

	link_field = "lead_name" if proforma.proforma_to == "Lead" else "prospect_name"
	existing = frappe.db.get_value("Customer", {link_field: proforma.party_name}, "name")
	if existing:
		return existing

	from erpnext.selling.doctype.quotation.quotation import _make_customer

	if proforma.quotation:
		# reuse erpnext's own conversion so the lead is marked Converted and
		# its contact and address come across exactly as a Quotation would do it
		return _make_customer(proforma.quotation, ignore_permissions=True).name

	customer = frappe.get_doc({
		"doctype": "Customer",
		"customer_name": proforma.customer_name or proforma.party_name,
		"customer_type": "Company",
		link_field: proforma.party_name,
	})
	customer.flags.ignore_permissions = True
	customer.insert()
	return customer.name


@frappe.whitelist()
def make_proforma_invoice(source_name, target_doc=None):
	"""The proforma a quotation turned into.

	Quotation -> Proforma -> Sales Order is the whole selling chain here,
	and each step is a straight copy: the proforma carries the order's structure
	and the quotation's own item and tax tables map onto it field for field.

	The proforma is addressed to whoever the quotation was: Customer, Lead or
	Prospect. A Lead is not converted here - that happens when the Sales Order
	is raised, because an order genuinely needs a Customer and a proforma does
	not.
	"""

	def postprocess(source, target):
		target.proforma_to = source.quotation_to
		target.party_name = source.party_name
		target.opportunity = source.opportunity
		target.quotation = source.name
		# an export quotation's block carries over: parties, ports and terms
		if source.get("custom_is_export"):
			target.is_export = 1
			for field, custom in EXPORT_FIELDS.items():
				if source.get(custom):
					target.set(field, source.get(custom))
			if source.get("custom_buyer") or source.get("custom_buyer_name"):
				target.buyer_same_as_consignee = 0
		target.run_method("set_missing_values")
		target.run_method("calculate_taxes_and_totals")

	return get_mapped_doc(
		"Quotation",
		source_name,
		{
			"Quotation": {
				"doctype": "Proforma",
				"field_map": {
					"transaction_date": "transaction_date",
					"quotation_to": "proforma_to",
					"party_name": "party_name",
				},
				"field_no_map": ["naming_series", "status", "amended_from", "valid_till",
				                 "title"],
				"validation": {"docstatus": ["=", 1]},
			},
			"Quotation Item": {
				"doctype": "Proforma Item",
				"field_no_map": ["delivery_date"],
			},
			"Sales Taxes and Charges": {"doctype": "Sales Taxes and Charges"},
		},
		target_doc,
		postprocess,
	)
