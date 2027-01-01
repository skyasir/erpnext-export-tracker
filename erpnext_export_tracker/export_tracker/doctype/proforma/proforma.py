import frappe
from frappe import _
from frappe.model.mapper import get_mapped_doc
from frappe.utils import flt, now_datetime, nowdate

from erpnext.controllers.selling_controller import SellingController

from erpnext_export_tracker.notifications import notify, role_users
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
		self.set_terms_of_payment()
		self.set_bank_details()
		self.validate_export_details()
		# ERPNext builds the schedule on save only for its own order types; a
		# proforma got one only when the template was picked in the browser, so
		# a duplicated or scripted one had none
		built = not self.get("payment_schedule")
		self.validate_non_invoice_documents_schedule()
		if built:
			mark_advance_rows(self.payment_schedule)
		self.set_advance_percent()
		self.update_advance(save=False)

	def on_submit(self):
		self.set_status(update=True)

	def on_cancel(self):
		self.set_status(update=True)

	def on_update_after_submit(self):
		# validate() does not run on a submitted document, so the mirroring the
		# checkbox does has to be repeated before the order is updated
		fill_parties(self)
		self.sync_buyer()
		# the advance percentage can change on a submitted proforma
		self.update_advance()
		self.push_to_sales_order()

	# ------------------------------------------------------------------
	# advance before the order
	# ------------------------------------------------------------------
	def set_advance_percent(self):
		"""The advance before the order: the shares of the schedule rows ticked
		Is Advance. Worked out while the proforma is a draft; once submitted
		the percentage can be changed by hand."""
		if self.docstatus == 0:
			self.advance_percent = sum(
				flt(row.invoice_portion) for row in self.get("payment_schedule") or []
				if row.get("custom_is_advance")
			)

	def onload(self):
		super().onload()
		# the banner and the order button read this; Advance Paid is in the
		# debtors account's currency, the requirement in the proforma's
		self.set_onload("advance_pending", self.advance_pending())

	def update_advance(self, save=True):
		"""Required and paid advance, and the status the order gate reads.

		Advance Paid is set as ERPNext sets it on a Sales Order: the receipts'
		total in the debtors account's currency, which also becomes the party
		account currency. The gate compares in the proforma's own currency.
		"""
		total = flt(self.get("rounded_total") or self.grand_total)
		self.advance_amount = flt(total * flt(self.advance_percent) / 100, 2)
		self.advance_paid, account_currency = (0, None) if self.is_new() else advance_paid(self.name)
		if account_currency:
			self.party_account_currency = account_currency
		received = self.received_in_own_currency()

		if received and received >= self.advance_amount - 0.01:
			status = "Fully Paid"
		elif received:
			status = "Partially Paid"
		elif self.advance_payment_status == "Requested":
			status = "Requested"
		else:
			status = "Not Requested"
		self.advance_payment_status = status

		if save:
			self.db_set(
				{
					"advance_amount": self.advance_amount,
					"advance_paid": self.advance_paid,
					"party_account_currency": self.party_account_currency,
					"advance_payment_status": status,
				},
				update_modified=False,
			)

	def received_in_own_currency(self):
		return 0 if self.is_new() else advance_received(self.name)

	def advance_pending(self):
		"""What is still owed before the order may be raised; 0 when nothing is."""
		if not flt(self.advance_percent):
			return 0
		return max(flt(self.advance_amount) - self.received_in_own_currency(), 0)

	@frappe.whitelist()
	def mark_payment_requested(self):
		"""The payment reminder went to the client."""
		self.check_permission("write")
		if self.advance_payment_status == "Not Requested":
			self.db_set("advance_payment_status", "Requested", update_modified=False)
		return self.advance_payment_status

	@frappe.whitelist()
	def notify_accounts(self, swift_copy, amount=None, remarks=None):
		"""Export tells Accounts the money has arrived, with the SWIFT copy."""
		self.check_permission("write")
		if self.docstatus != 1:
			frappe.throw(_("Submit the proforma first."))
		if not swift_copy:
			frappe.throw(_("Attach the SWIFT copy."))

		self.db_set(
			{
				"swift_copy": swift_copy,
				"payment_advice_amount": flt(amount) or None,
				"payment_advised_on": now_datetime(),
				"payment_advised_by": frappe.session.user,
			},
			update_modified=False,
		)

		amount_text = frappe.utils.fmt_money(flt(amount), currency=self.currency) if amount else ""
		users = role_users(
			frappe.db.get_single_value("Export Tracker Settings", "accounts_notification_role")
			or "Accounts User"
		)
		notify(
			users,
			"Proforma",
			self.name,
			_("Payment received against {0} ({1}) {2}").format(self.name, self.customer_name, amount_text),
			_("Please book the inward remittance and update the FYN screenshot and XAR No on the "
			  "Payment Entry. SWIFT copy: {0}{1}").format(
				frappe.utils.get_url(swift_copy),
				("<br>" + frappe.utils.escape_html(remarks)) if remarks else "",
			),
		)
		return len(users)

	@frappe.whitelist()
	def make_payment_entry(self):
		"""Accounts books the advance against this proforma."""
		frappe.has_permission("Payment Entry", "create", throw=True)
		if self.docstatus != 1:
			frappe.throw(_("Submit the proforma first."))
		return make_advance_payment_entry(self)

	def set_status(self, update=False):
		status = {0: "Draft", 1: "Submitted", 2: "Cancelled"}[self.docstatus]
		if self.docstatus == 1:
			status = self.get_ordered_status() or status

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

	def set_terms_of_payment(self):
		"""Terms of Payment (printed on the export papers) follows the payment
		terms template picked on the Terms tab, or the quotation's. Only a blank,
		or the previous template's name, is replaced: wording somebody typed
		stays. Mirrors payment_terms_template() in proforma.js."""
		if not (self.is_export and self.payment_terms_template):
			return
		before = self.get_doc_before_save()
		previous = before.payment_terms_template if before else None
		if not self.terms_of_payment or self.terms_of_payment == previous:
			self.terms_of_payment = self.payment_terms_template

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

	def get_ordered_status(self):
		"""Partially Ordered / Ordered, read from the rows the way a Quotation
		reads its own; None while nothing has been ordered."""
		rows = self.get("items") or []
		if not any(flt(row.ordered_qty) for row in rows):
			return None
		if all(flt(row.ordered_qty) >= flt(row.stock_qty) for row in rows):
			return "Ordered"
		return "Partially Ordered"

	def sales_orders(self, docstatus=None):
		filters = {"custom_proforma_invoice": self.name}
		if docstatus is not None:
			filters["docstatus"] = docstatus
		return frappe.get_all("Sales Order", filters=filters, pluck="name", order_by="creation")

	def push_to_sales_order(self):
		"""Keep the orders' export block in step with the proforma.

		Only orders still in draft. Once one is submitted its fields are the
		order's own record of what was agreed, and a proforma corrected
		afterwards must not rewrite it silently.
		"""
		if not self.is_export:
			return

		submitted = self.sales_orders(docstatus=1)
		if submitted:
			frappe.msgprint(
				_("Sales Order {0} is already submitted, so its export details were left "
				  "as they are. Amend the order if they have to change.").format(
					", ".join(frappe.utils.get_link_to_form("Sales Order", n) for n in submitted)
				),
				indicator="orange",
			)

		for name in self.sales_orders(docstatus=0):
			so = frappe.get_doc("Sales Order", name)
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
		if self.status == "Ordered":
			frappe.throw(_("Every item on this proforma is already ordered."))
		return make_sales_order(self.name)


@frappe.whitelist()
def make_payment_entry(source_name):
	"""Create > Payment Entry on the proforma.

	Called with the name rather than the form's copy of the document: Accounts
	may only read a submitted proforma, and a submitted document posted back from
	the form is checked for submit rights, so the button failed for Accounts."""
	proforma = frappe.get_doc("Proforma", source_name)
	proforma.check_permission("read")
	return proforma.make_payment_entry()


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

	check_advance_received(source_name)

	# a proforma can be ordered in parts, as a quotation can: each order takes
	# what is still unordered on each row
	def update_item(source, target, source_parent):
		balance = flt(source.stock_qty) - flt(source.ordered_qty)
		target.stock_qty = balance if balance > 0 else 0
		target.qty = flt(target.stock_qty) / (flt(source.conversion_factor) or 1)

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
				"field_map": {"name": "custom_proforma_item"},
				"field_no_map": ["delivery_date"],
				"postprocess": update_item,
				"condition": lambda row: flt(row.stock_qty) > flt(row.ordered_qty),
			},
			"Sales Taxes and Charges": {"doctype": "Sales Taxes and Charges"},
		},
		target_doc,
		postprocess,
	)

	return target


def advance_paid(proforma):
	"""Advance Paid as ERPNext keeps it on an order: the receipts in the
	debtors account's currency, and that currency."""
	if not frappe.db.has_column("Payment Entry", "custom_proforma"):
		return 0, None
	rows = frappe.get_all(
		"Payment Entry",
		filters={"custom_proforma": proforma, "docstatus": 1, "payment_type": "Receive"},
		fields=["paid_amount", "paid_from_account_currency"],
	)
	if not rows:
		return 0, None
	return flt(sum(flt(r.paid_amount) for r in rows), 2), rows[0].paid_from_account_currency


def mark_advance_rows(rows):
	"""Tick the schedule rows whose payment term is an advance, as the form
	does when a term or template is picked."""
	terms = {row.payment_term for row in rows if row.payment_term}
	if not terms or not frappe.db.has_column("Payment Term", "custom_is_advance"):
		return
	advance = set(frappe.get_all(
		"Payment Term", filters={"name": ["in", list(terms)], "custom_is_advance": 1}, pluck="name"
	))
	for row in rows:
		row.custom_is_advance = int(row.payment_term in advance)


def advance_received(proforma):
	"""Advance booked against a proforma, in the proforma's currency.

	A receipt in the proforma's own currency counts as it is; one booked in
	another currency is brought across through the company currency at the
	proforma's rate.
	"""
	if not frappe.db.has_column("Payment Entry", "custom_proforma"):
		return 0
	currency, rate = frappe.db.get_value("Proforma", proforma, ["currency", "conversion_rate"])
	total = 0
	for pe in frappe.get_all(
		"Payment Entry",
		filters={"custom_proforma": proforma, "docstatus": 1, "payment_type": "Receive"},
		fields=["paid_amount", "paid_from_account_currency", "base_paid_amount"],
	):
		if pe.paid_from_account_currency == currency:
			total += flt(pe.paid_amount)
		else:
			total += flt(pe.base_paid_amount) / (flt(rate) or 1)
	return flt(total, 2)


def update_ordered_qty(sales_order):
	"""Ordered Qty on the proforma rows an order took, from every submitted
	order -- the bookkeeping ERPNext's status updater does for a quotation's
	rows, recomputed rather than added to, so a cancel or an Update Items
	lands right too."""
	rows = {row.custom_proforma_item for row in sales_order.items if row.get("custom_proforma_item")}
	# rows Update Items removed from a submitted order still have to come down
	before = sales_order.get_doc_before_save()
	if before:
		rows |= {row.custom_proforma_item for row in before.items if row.get("custom_proforma_item")}
	if not rows or not sales_order.get("custom_proforma_invoice"):
		return
	ordered = dict(
		frappe.db.sql(
			"""
			select soi.custom_proforma_item, sum(soi.stock_qty)
			from `tabSales Order Item` soi
			where soi.custom_proforma_item in %(rows)s and soi.docstatus = 1
			group by soi.custom_proforma_item
			""",
			{"rows": tuple(rows)},
		)
	)
	for row in rows:
		frappe.db.set_value("Proforma Item", row, "ordered_qty", flt(ordered.get(row)),
		                    update_modified=False)

	proforma = frappe.get_doc("Proforma", sales_order.custom_proforma_invoice)
	proforma.set_status(update=True)
	proforma.notify_update()


def validate_order_qty(sales_order):
	"""No proforma row ordered beyond its quantity across all its orders."""
	rows = [row for row in sales_order.items if row.get("custom_proforma_item")]
	if not rows:
		return
	for row in rows:
		limit = frappe.db.get_value("Proforma Item", row.custom_proforma_item, "stock_qty")
		if limit is None:
			continue
		elsewhere = frappe.db.sql(
			"""
			select coalesce(sum(stock_qty), 0) from `tabSales Order Item`
			where custom_proforma_item = %s and docstatus = 1 and parent != %s
			""",
			(row.custom_proforma_item, sales_order.name or ""),
		)[0][0]
		if flt(row.stock_qty) + flt(elsewhere) > flt(limit) + 0.0001:
			frappe.throw(
				_("Row {0}: {1} is on Proforma {2} for {3}, and {4} of it is already ordered. "
				  "This order can take at most {5}.").format(
					row.idx, row.item_code, sales_order.custom_proforma_invoice,
					f"{flt(limit):g}", f"{flt(elsewhere):g}", f"{max(flt(limit) - flt(elsewhere), 0):g}",
				),
				title=_("Ordered more than the proforma"),
			)


def check_advance_received(proforma):
	"""No order before the advance the payment terms ask for."""
	doc = frappe.get_doc("Proforma", proforma)
	doc.update_advance()
	pending = doc.advance_pending()
	if pending > 0:
		frappe.throw(
			_("The payment terms ask for a {0}% advance ({1}) before the order. {2} has been "
			  "received, so {3} is still pending. Accounts has to book the payment against this "
			  "proforma first.").format(
				f"{flt(doc.advance_percent):g}",
				frappe.utils.fmt_money(doc.advance_amount, currency=doc.currency),
				frappe.utils.fmt_money(doc.received_in_own_currency(), currency=doc.currency),
				frappe.utils.fmt_money(pending, currency=doc.currency),
			),
			title=_("Advance not received"),
		)


def unbooked_advice(pi):
	"""The amount on Export's last Notify Accounts, until a receipt books it.

	A client may pay the advance in instalments; each one is advised with its
	own SWIFT copy and booked as its own receipt, so the receipt starts from
	the instalment rather than from the whole balance.
	"""
	if not (flt(pi.payment_advice_amount) and pi.payment_advised_on):
		return 0
	booked_since = frappe.db.exists(
		"Payment Entry",
		{
			"custom_proforma": pi.name,
			"docstatus": 1,
			"creation": [">", pi.payment_advised_on],
		},
	)
	return 0 if booked_since else flt(pi.payment_advice_amount)


def make_advance_payment_entry(pi):
	"""An unallocated receipt from the customer, tied to the proforma.

	There is no order to allocate it to yet, so the receipt stays an advance
	on the customer's account. Submitting the Sales Order raised from the
	proforma links it to that order (events.sales_order.link_proforma_advances).
	"""
	from erpnext.accounts.doctype.payment_entry.payment_entry import (
		get_bank_cash_account,
		set_paid_amount_and_received_amount,
	)
	from erpnext.accounts.party import get_party_account
	from erpnext.accounts.utils import get_account_currency

	customer = pi.customer or _convert_party_to_customer(pi)
	if pi.customer != customer:
		pi.db_set("customer", customer, update_modified=False)

	party_account = get_party_account("Customer", customer, pi.company)
	party_currency = get_account_currency(party_account)
	# the instalment Export advised, while no receipt has been booked since;
	# otherwise whatever is still pending
	pending = unbooked_advice(pi) or pi.advance_pending() or flt(pi.grand_total)
	# the pending amount is in the proforma's currency; the receipt is booked in
	# the party account's
	if party_currency != pi.currency:
		pending = flt(pending * flt(pi.conversion_rate), 2)

	bank = get_bank_cash_account(pi, None)

	pe = frappe.new_doc("Payment Entry")
	pe.payment_type = "Receive"
	pe.company = pi.company
	pe.posting_date = nowdate()
	pe.reference_date = nowdate()
	pe.party_type = "Customer"
	pe.party = customer
	pe.paid_from = party_account
	pe.paid_from_account_currency = party_currency
	pe.custom_proforma = pi.name
	pe.custom_swift_copy = pi.swift_copy
	pe.remarks = _("Advance against Proforma {0}").format(pi.name)
	if bank:
		pe.paid_to = bank.account
		pe.paid_to_account_currency = bank.account_currency
		pe.paid_amount, pe.received_amount = set_paid_amount_and_received_amount(
			"Sales Order", party_currency, bank, pending, "Receive", None, pi
		)
	else:
		pe.paid_amount = pending

	pe.setup_party_account_field()
	pe.set_missing_values()
	if bank:
		pe.set_exchange_rate()
		pe.set_amounts()
	return pe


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
