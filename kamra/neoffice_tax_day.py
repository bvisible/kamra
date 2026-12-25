# //// Neoffice — added file (no upstream equivalent)
# Why: upstream asks a pack for a tax rate with no date, so a pack whose rates change on a date (Switzerland) could only answer for the day
# the question was asked: a night quoted today for after the change took today's rate (neoffice-maintenance#3513). While the block lasts,
# `frappe.flags.tax_day` is the night being priced or posted; a pack that dates its rates reads it, every other pack ignores it.
# A file of its own, and frappe read inside: several unit tests of upstream put a stub in the place of kamra.localization (and of frappe)
# before they import kamra.pricing, and a name their stub does not hold broke them and every test after them.
# Remove when upstream passes the date of the night to the pack.
from contextlib import contextmanager


@contextmanager
def tax_day(day):
	import frappe

	before = frappe.flags.get("tax_day")
	frappe.flags.tax_day = str(day)
	try:
		yield
	finally:
		frappe.flags.tax_day = before
