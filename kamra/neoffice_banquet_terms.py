# //// Neoffice — added file (no upstream equivalent)
# Why: upstream settles a milestone of a banquet's payment schedule only when somebody picks it on the receipt, and never looks at the money
# again. A banquet paid in full, closed and invoiced went on asking for its three milestones over a balance of 0; a deposit against damage
# could settle one; money given back left the milestone settled. The schedule now follows the money received.
# It is worked out each time a banquet is read as well as when it is saved: one paid before this reads right too, and no closed banquet has
# to be saved again for it (that would send its invoice through the accounts once more).
# Remove when upstream spreads the receipts over the schedule.
import frappe
from frappe import _
from frappe.utils import flt, formatdate, getdate, nowdate

FOR_THE_PRICE = ("Advance", "Payment")


def close_to_the_cent(doc, worked_out) -> None:
	"""A schedule of percentages that make the whole asks for the whole: the last milestone worked out just now takes the cents the roundings
	left. Upstream rounds each on its own, and a quarter, a half and a quarter of 972.90 ask for 972.89: the banquet stayed one cent short,
	« Scheduled 972.89 of 972.90 ». An amount somebody typed is never touched."""
	from kamra.ledger import calc_digits

	terms = doc.payment_terms
	if not worked_out or not all(t.percent for t in terms) or abs(sum(flt(t.percent) for t in terms) - 100) > 0.005:
		return
	digits = calc_digits(doc.property)
	left = flt(flt(doc.grand_total) - sum(flt(t.amount) for t in terms), digits)
	if left and abs(left) <= len(terms) * 10**-digits:  # more than the roundings: one of them has an amount of its own
		worked_out[-1].amount = flt(flt(worked_out[-1].amount) + left, digits)


def settle(doc) -> None:
	"""Spread the money received for the price over the milestones: the one picked on a receipt first, then by due date, in part when it
	is not enough. A bill with nothing left to pay settles them all. Each milestone keeps what it got in `flags.received`; nothing is saved.
	A milestone the hotel let go (Waived) takes no money."""
	from kamra.ledger import calc_digits, settle_tolerance

	for term in doc.payment_terms:
		if term.flags is None:  # a plain row, as the tests of upstream make them, has no flags of its own
			term.flags = frappe._dict()
		term.flags.received = 0.0
	terms = [t for t in doc.payment_terms if t.status != "Waived"]
	if not terms or not (flt(doc.advance_received) or any(r.kind in FOR_THE_PRICE for r in doc.receipts or ())):
		return  # no money for the price was ever entered here: a tick made by hand is somebody's word
	digits, enough = calc_digits(doc.property), settle_tolerance(doc.property)
	# without the deposit against damage: what the hotel kept of it pays the damage, not the price
	money = max(0.0, flt(doc.advance_received) - doc.kept_from_deposit())
	paid = money > enough and flt(doc.grand_total) > 0 and flt(doc.balance_due) <= enough

	picked = {}
	for receipt in doc.receipts:
		if receipt.kind in FOR_THE_PRICE and receipt.get("payment_term"):
			picked[receipt.payment_term] = picked.get(receipt.payment_term, 0.0) + flt(receipt.amount)

	def give(term, most):
		nonlocal money
		part = flt(min(money, most, max(0.0, flt(term.amount) - term.flags.received)), digits)
		if part > 0:
			term.flags.received = flt(term.flags.received + part, digits)
			money = flt(money - part, digits)

	terms.sort(key=lambda t: (not t.due_date, str(t.due_date or ""), t.idx or 0))  # one without a date comes last
	for term in terms:
		give(term, picked.get(term.name, 0.0))
	# one that was settled already stays so before another takes the money (a receipt taken before this did not say which one was picked)
	for term in sorted(terms, key=lambda t: t.status != "Received"):
		give(term, money)

	for term in terms:
		if paid or 0 < flt(term.amount) <= term.flags.received + enough:
			term.flags.received = flt(term.amount)
			if term.status != "Received" or not term.received_on:
				term.status, term.received_on = "Received", _last_receipt(doc)
		elif term.status == "Received" and flt(term.amount) > 0:
			term.status = "Overdue" if term.due_date and getdate(term.due_date) < getdate(nowdate()) else "Pending"
			term.received_on = term.reference = None


def _last_receipt(doc):
	return max((getdate(r.receipt_date) for r in doc.receipts if r.kind in FOR_THE_PRICE and r.receipt_date), default=None)


def still_due(doc, term) -> float:
	"""What a milestone still asks for, once `settle` has spread the money."""
	from kamra.ledger import calc_digits

	return max(0.0, flt(flt(term.amount) - flt((term.flags or {}).get("received")), calc_digits(doc.property)))


def pick(doc, term) -> None:
	"""The last receipt pays this milestone. Said on the receipt and not on the milestone: only the money settles it, and the choice stays
	when the money was not enough for the whole of it."""
	if doc.receipts[-1].kind not in FOR_THE_PRICE:
		frappe.throw(_("Only an advance or a payment settles a milestone."))
	doc.receipts[-1].payment_term = term.name
	if term.status == "Waived":
		term.status = "Pending"  # somebody pays it after all


def due_line(doc, term) -> str:
	"""« Booking advance: 243.22 due 27.12.2026. » The names of the usual schedule are stored in the language of whoever made it, so they
	are translated where they are read."""
	due, day = frappe.format_value(still_due(doc, term), "Currency"), formatdate(term.due_date)
	if flt(term.flags.received):
		return _("{0}: {1} still due {2} ({3} received).").format(
			_(term.milestone), due, day, frappe.format_value(term.flags.received, "Currency"))
	return _("{0}: {1} due {2}.").format(_(term.milestone), due, day)
