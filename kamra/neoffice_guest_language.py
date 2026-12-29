# //// Neoffice — added file (no upstream equivalent)
"""What leaves for a guest, a company or the person who orders a banquet is written in the language of the guests of the hotel: the language of
its booking pages, else the language of the site. Upstream sends its default texts in English, writes the others in the language of whoever
presses the button, and a task of the scheduler speaks English. A text the hotel wrote itself leaves as it was written."""

import re
from functools import partial, wraps

import frappe
from babel.dates import format_datetime
from frappe import _
from frappe.translate import print_language
from frappe.utils import get_datetime

from kamra.neoffice_phrases import CONTEXT, line_in

A_TEXT_FOR_GUESTS = re.compile(r"(msg_\w+|rec_expiry)_(subject|text)")


def site_language() -> str:
	return frappe.db.get_default("lang") or "en"


def guest_language(property: str) -> str:
	return frappe.get_cached_value("Property", property, "booking_language") or site_language()


def guest_day(property: str, day, hour: bool = False) -> str:
	"""« 28 décembre 2026 », « 1er janvier 2027 », « 28 décembre 2026, 18:30 »; in English, as upstream writes it: 2026-12-28."""
	language = guest_language(property)
	if not day or language == "en":
		return str(day or "")
	said = format_datetime(get_datetime(day), "d MMMM yyyy, HH:mm" if hour else "d MMMM yyyy", locale=language.replace("-", "_"))
	return said.replace("1 ", "1er ", 1) if language == "fr" and said.startswith("1 ") else said


def guest_table(property: str, table: dict, charges=()) -> dict:
	"""The lines of a bill as a guest reads them: the day written out, the kind of a charge or of a payment by its word, not its key, and what
	the hotel wrote itself on the line (`charges`: the lines of the bill, in the order of the table)."""
	for row, charge in zip(table["rows"], charges, strict=False):  # the table ends with its total
		if charge.description:
			row["description"] = line_in(guest_language(property), charge)
	kinds = frappe.get_meta("Folio Charge").get_options("charge_type").split("\n")
	for row in table["rows"]:
		row["date"] = guest_day(property, row.get("date"))
		for name in ("mode", "description"):
			if row.get(name) and (name == "mode" or row[name] in kinds):
				row[name] = _(row[name], context=CONTEXT)
	return table


def _guest_text(text: str, property: str) -> str:
	return _(text, lang=guest_language(property))


def default_texts(settings: dict) -> dict:
	"""The settings whose default is a text for guests, each with the function that gives it for a hotel (settings.PROPERTY_DEFAULTS)."""
	return {key: partial(_guest_text, spec.default) for key, (_module, spec) in settings.items() if A_TEXT_FOR_GUESTS.fullmatch(key)}


def for_guests(send):
	"""A function that writes to a guest, given the hotel or a document of the hotel first."""

	@wraps(send)
	def in_their_language(about, *args, **kwargs):
		with print_language(guest_language(about if isinstance(about, str) else about.property)):
			return send(about, *args, **kwargs)

	return in_their_language
