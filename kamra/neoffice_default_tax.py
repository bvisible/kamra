# //// Neoffice — added file (no upstream equivalent)
# Why: upstream wrote India's rates where nobody said one. A hall, a service of a banquet and an extra of a stay were born at 18 %, a
# menu and a till at 5 % (the `default` of their doctypes), and a line without a rate took 18 %: in a Swiss hotel a hall let for 900
# was quoted 1,062, at a rate the country does not have. The rate nobody said is now the one of the hotel's country pack, on the day of
# the function where there is one. India's own pack answers 5 and 18: there only a soft drink of the catalogue moves, from 18 to the 5 of food.
# `kamra.localization` is read inside, as in neoffice_tax_day.py: several unit tests of upstream put a stub in its place.
# Remove when upstream reads the rate of a banquet and of an extra from the pack.
from contextlib import nullcontext

FOOD_TYPES = ("Menu", "Food & Beverage")


def default_rate(property, item_type=None, is_alcohol=0, on=None) -> float:
	"""The tax rate of something the hotel sells when nobody said it: food at the rate of the restaurant, a drink with alcohol at its own
	where the pack has one, everything else at the rate of a service. `on` is the day it is served. A hotel that charges no tax at all
	(its "No tax" switch, v2.8.16) gets 0 from each of the accessors."""
	from kamra.localization import alcohol_default_tax_rate, fnb_tax_rate, pack_for, services_tax_rate
	from kamra.neoffice_tax_day import tax_day

	pack = pack_for(property)
	with tax_day(on) if on else nullcontext():
		if is_alcohol or item_type == "Alcohol":
			rate = alcohol_default_tax_rate(pack, property)
			if rate is not None:
				return rate
		elif item_type in FOOD_TYPES:
			return fnb_tax_rate(pack, property)
		return services_tax_rate(pack, property)


def buys_with_credit(property, sold_at: list[float]) -> bool:
	"""Whether the tax paid on the cost of a function is given back, read off the rates it is sold at. India keeps it from a caterer billing
	at 5 % and gives it from 12 %; elsewhere what is sold with tax gives it (upstream asked for 12 % everywhere: at the Swiss 8.1 % the VAT
	of every purchase stayed in the cost and the margin came out too low)."""
	if not sold_at:
		return False
	if _is_india(property):
		return min(sold_at) >= 12
	return min(sold_at) > 0


def taxes_a_damage(property) -> bool:
	"""Whether what a customer pays for something broken carries tax: India's rates go on every line of a function, as upstream does;
	elsewhere it is an indemnity, not the price of a service (in Switzerland LTVA art. 18 al. 2 let. i)."""
	return _is_india(property)


def _is_india(property) -> bool:
	from kamra.localization import pack_for

	return getattr(pack_for(property), "__name__", "").startswith("kamra.localization.india")


def catalogue_rates(property) -> dict:
	"""What the banquet catalogue shows for a menu or a service that names no rate of its own."""
	return {
		"food": default_rate(property, "Menu"),
		"service": default_rate(property),
		"alcohol": default_rate(property, "Alcohol"),
	}


def fill_blank(doc, field="gst_rate", item_type=None) -> None:
	"""A new record that says no rate takes the country's; a 0 that was typed stays a 0."""
	if doc.get(field) is None and doc.get("property"):
		doc.set(field, default_rate(doc.property, item_type))
