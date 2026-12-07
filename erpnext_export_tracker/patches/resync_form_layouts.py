"""Let the app's layout through on a site that has customised its forms.

Customize Form writes a `field_order` Property Setter, and frappe's meta gives
that property priority over the DocType's own order (see Meta.sort_fields).
On this site somebody had opened Customize Form on six of the app's doctypes --
Export Shipment and five of its child tables -- so every layout the app ships was
being overridden by a frozen list. Fields added by a release dropped to the
bottom, and on Export CHA Quote the section breaks ended up *after* the fields
they were supposed to introduce, which rendered the row editor as a jumble.

This rebuilds each property setter from the DocType's own order and splices the
site's custom fields back in after whatever they were anchored to, so the layout
lands without discarding anyone's customisation.

It runs on every migrate, not once: a property setter written before a release
freezes *that* release's layout, so a one-time patch fixes the site it ran on and
then quietly breaks again the next time the app moves a field. The cost is that a
deliberate reordering done in Customize Form does not survive a migrate -- the
app owns the arrangement, the site owns the fields.
"""

import json

import frappe

MODULE = "Export Tracker"

# doctypes we only add custom fields to -- the form belongs to ERPNext, so only
# our own fields are repositioned there, never anybody else's
HOSTS = ("Quotation", "Sales Order", "Sales Invoice", "Delivery Note", "Payment Entry")


def execute():
	resync_all()


def resync_all():
	for doctype in frappe.get_all("DocType", filters={"module": MODULE}, pluck="name"):
		resync(doctype)

	for doctype in HOSTS:
		if frappe.db.exists("DocType", doctype):
			reposition(doctype)

	frappe.db.commit()


def reposition(doctype):
	"""Put our custom fields where their `insert_after` says, inside somebody
	else's field_order.

	Same property setter, different remedy: on a host doctype we have no business
	rewriting the whole order, so our fields are lifted out and threaded back in
	along their anchor chain. Everything else keeps the position it had.

	Without this an Export Details tab anchored at the end of the form arrives
	empty, because the frozen order still holds its sections halfway up the form.
	"""
	name = frappe.db.exists("Property Setter", {"doc_type": doctype, "property": "field_order"})
	if not name:
		return

	try:
		order = json.loads(frappe.db.get_value("Property Setter", name, "value") or "[]")
	except ValueError:
		return

	ours = {
		f.fieldname: f.insert_after
		for f in frappe.get_all("Custom Field", filters={"dt": doctype, "module": MODULE},
		                        fields=["fieldname", "insert_after"], order_by="idx asc, creation asc")
	}
	if not ours:
		return

	# fields another app or the site added after Customize Form froze the order
	# are not in it; frappe would append them after everything, which puts them
	# inside our Export tab, and one of them may be the very field our tab
	# anchors to. Thread them in first, by their own anchors.
	others = [
		(f.fieldname, f.insert_after)
		for f in frappe.get_all("Custom Field", filters={"dt": doctype},
		                        fields=["fieldname", "insert_after"],
		                        order_by="idx asc, creation asc")
		if f.fieldname not in ours and f.fieldname not in order
	]

	rest = thread([f for f in order if f not in ours], others)
	rest = thread(rest, list(ours.items()))

	if rest != order:
		frappe.db.set_value("Property Setter", name, "value", json.dumps(rest))
		frappe.clear_cache(doctype=doctype)


def thread(order, fields):
	"""`order` with each (fieldname, insert_after) placed after its anchor.

	A field can anchor to another one being placed, so it goes round until
	nothing moves. A field whose anchor is nowhere in the form goes at the end,
	and the fields chained after it follow it there in their own order -- not
	parked one by one in whatever order the database returned them, which is
	what scattered the Export tab across the end of the Quotation.
	"""
	order = list(order)
	pending = dict(fields)
	while pending:
		placed = [f for f, anchor in pending.items() if anchor in order]
		for fieldname in placed:
			anchor = pending.pop(fieldname)
			order.insert(order.index(anchor) + 1, fieldname)
		if placed:
			continue
		# stuck: start a chain at the end from a field whose anchor is not
		# itself waiting to be placed
		head = next((f for f, anchor in pending.items() if anchor not in pending), None)
		if head is None:  # anchors that only point at each other
			order += list(pending)
			break
		del pending[head]
		order.append(head)
	return order


def resync(doctype):
	name = frappe.db.exists("Property Setter", {"doc_type": doctype, "property": "field_order"})
	if not name:
		return

	# read the order fresh: during a migrate the doctype has just been re-synced
	# from disk, and a cached meta here would rebuild the property setter from
	# the layout we have only just replaced
	frappe.clear_cache(doctype=doctype)

	standard = frappe.get_all(
		"DocField",
		filters={"parent": doctype},
		fields=["fieldname"],
		order_by="idx asc",
		pluck="fieldname",
	)
	if not standard:
		return

	order = list(standard)
	pending = [
		cf
		for cf in frappe.get_all(
			"Custom Field",
			filters={"dt": doctype},
			fields=["fieldname", "insert_after"],
			order_by="idx asc",
		)
		if cf.fieldname not in order
	]

	# a custom field can anchor to another custom field, so one pass is not
	# enough: place everything whose anchor is known, then go round again for the
	# ones that were waiting on it
	while pending:
		placed = []
		for cf in pending:
			if cf.insert_after not in order:
				continue
			order.insert(order.index(cf.insert_after) + 1, cf.fieldname)
			placed.append(cf)

		if not placed:
			# whatever is left anchors to something this doctype does not have;
			# append rather than prepend, where a stray break would split the
			# first section
			for cf in pending:
				order.append(cf.fieldname)
			break

		pending = [cf for cf in pending if cf not in placed]

	frappe.db.set_value("Property Setter", name, "value", json.dumps(order))
	frappe.clear_cache(doctype=doctype)
