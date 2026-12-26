# //// Neoffice — added file (no upstream equivalent)
"""Take off the rates a hotel outside India was given by the doctypes and never chose (18 % on a hall, a service or an extra, 5 % on a
menu or a till): see kamra/neoffice_default_tax.py. Only the exact old default goes, and only where the country of the hotel has no such
rate; a quotation or a bill already made is not touched.

Safe to run again. Remove once every site has run it."""

import frappe

from kamra.localization import pack_for
from kamra.neoffice_default_tax import default_rate

# doctype, field, the default it had, the kind of thing it sells; None: an empty rate already asks the country, line by line
WERE = (
	("Venue", "gst_rate", 18, None),
	("Banquet Menu", "gst_rate", 5, None),
	("Banquet Service Item", "gst_rate", 18, None),
	("Banquet Service Item", "cost_gst_rate", 18, "Other"),
	("Experience", "gst_rate", 18, "Other"),
	("POS Outlet", "gst_rate", 5, "Food & Beverage"),
)


def execute():
	for property in frappe.get_all("Property", pluck="name"):
		offered = {float(r) for r in pack_for(property).tax_rate_options(property)}
		for doctype, field, old, sells in WERE:
			if float(old) in offered:
				continue
			rate = default_rate(property, sells) if sells else 0
			names = frappe.get_all(doctype, filters={"property": property, field: old}, pluck="name")
			for name in names:
				frappe.db.set_value(doctype, name, field, rate, update_modified=False)
			if names:
				print(f"drop_the_indian_default_rates: {property}: {len(names)} {doctype}.{field} from {old} to {rate or 'the rate of the country'}")
		# the lines a package or a template kept of a function
		for doctype in ("Banquet Package", "Banquet Event Template"):
			parents = frappe.get_all(doctype, filters={"property": property}, pluck="name")
			gone = [r for r in (5, 18) if float(r) not in offered]
			if parents and gone:
				lines = {"parenttype": doctype, "parent": ("in", parents), "gst_rate": ("in", gone)}
				frappe.db.set_value("Banquet Function Item", lines, "gst_rate", 0, update_modified=False)
