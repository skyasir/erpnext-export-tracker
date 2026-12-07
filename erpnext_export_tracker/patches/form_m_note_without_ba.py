"""The BA copy is no longer asked for: the BA number is printed on the Form M.
The Nigeria note shipped with the app still asked for both; it is reworded
only where nobody has edited it since."""

import frappe

OLD = (
	"The buyer opens Form M and the BA number before shipment. "
	"SONCAP inspection applies; the CCVO goes with the post-shipment set."
)
NEW = (
	"The buyer opens Form M (it carries the BA number) before shipment. "
	"SONCAP inspection applies; the CCVO goes with the post-shipment set."
)


def execute():
	for name in frappe.get_all(
		"Export Country Profile", filters={"special_requirement": OLD}, pluck="name"
	):
		frappe.db.set_value("Export Country Profile", name, "special_requirement", NEW,
		                    update_modified=False)
