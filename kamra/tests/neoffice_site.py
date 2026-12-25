# //// Neoffice — added file (no upstream equivalent)
# Why: upstream's property.json gives every new hotel India and INR, and its tests count on both without saying so (UPI, CGST and SGST,
# "Rupees", the place of supply). Our fork removed the two defaults: a new hotel takes the country and the currency of the instance
# (property.py, before_insert), and since v2.8.13 a hotel with no country is no longer read as an Indian one. So the site the tests run
# on is the one that is Indian (hooks.py, before_tests; no other site runs this). Remove when upstream no longer gives the two defaults.
import frappe


def before_tests():
	frappe.db.set_single_value("System Settings", "country", "India")
	for key, value in (("country", "India"), ("currency", "INR")):
		frappe.db.set_default(key, value)
	frappe.clear_cache()
	frappe.db.commit()  # nosemgrep: frappe-manual-commit -- test site only: the tests roll back to here
