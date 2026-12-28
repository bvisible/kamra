# //// Neoffice — added file (no upstream equivalent)
"""The quotation of a banquet, as its customer reads it: the page of upstream (banquet_ops._quote_html), which is written in English, in the
language of the guests of the hotel. In English the two say the same, and a test holds them to it: a line upstream adds makes it red."""

import frappe
from frappe import _
from frappe.utils import escape_html, flt

from kamra.neoffice_guest_language import for_guests, guest_day


def _money(value) -> str:
	return frappe.format_value(flt(value), "Currency")


def _total_rows(payload: dict) -> str:
	totals = payload.get("totals") or {}
	discount, service, tax = (flt(totals.get(key)) for key in ("discount", "service_charge", "tax"))
	if not (discount or service or tax):
		return ""
	rows = [(_("Subtotal"), totals.get("subtotal"))]
	if discount:
		rows.append((_("Discount"), -discount))
	if service:
		rows.append((_("Service charge ({0}%)").format(f"{flt(totals.get('service_charge_percent')):g}"), service))
	if tax:
		label = _((payload.get("header") or {}).get("tax_label") or "Tax")
		rate = "{0} @ {1:g}%" if frappe.local.lang == "en" else "{0} {1:g}\u00a0%"
		rows.append((_("Taxable"), totals.get("taxable")))
		rows += [(rate.format(label, line["gst_rate"]), line["tax"]) for line in totals.get("tax_summary") or [] if flt(line.get("tax"))]
	rule = " style='border-top:1px solid #d4d4d8'"
	return "".join(
		f"<tr{'' if place else rule}><td colspan='2'>{escape_html(name)}</td><td style='text-align:right'>{_money(value)}</td></tr>"
		for place, (name, value) in enumerate(rows))


@for_guests
def quote_page(doc, payload: dict) -> str:
	hotel = payload.get("property") or {}
	hotel = escape_html(str(hotel.get("property_name") or hotel.get("legal_name") or doc.property))
	lines = "".join(
		f"<tr><td>{escape_html(str(line.get('item_name') or line.get('description') or ''))}</td>"
		f"<td style='text-align:right'>{line.get('qty') or 1}</td>"
		f"<td style='text-align:right'>{_money(line.get('amount') or line.get('line_total'))}</td></tr>"
		for line in payload.get("lines") or payload.get("items") or [])
	about = _("Please find our quotation for <strong>{0}</strong> on <strong>{1}</strong> at <strong>{2}</strong>.").format(
		escape_html(doc.event_name or doc.event_type or _("your event")), guest_day(doc.property, doc.event_date),
		# the name of the hall: upstream shows the key of its record, « Hotel-Hall »
		escape_html(str(frappe.db.get_value("Venue", doc.venue, "venue_name") or doc.venue)))
	till = " · " + _("valid till {0}").format(guest_day(doc.property, doc.quote_valid_till)) if doc.quote_valid_till else ""
	answer = _("Please reply to this email, call us, or message on WhatsApp to confirm or request changes. "
	           "Our sales desk will record your response.")
	return f"""
	<div style="font-family:sans-serif;font-size:14px;color:#18181b">
	  <p>{hotel}</p>
	  <h2>{_("Quotation")} {escape_html(str(doc.quote_number or ""))} v{int(doc.quote_version or 0)}</h2>
	  <p>{_("Dear {0},").format(escape_html(doc.customer_name or _("Guest")))}</p>
	  <p>{about}</p>
	  <table style="border-collapse:collapse;width:100%;max-width:560px" cellpadding="6">
	    <thead><tr style="background:#f4f4f5;text-align:left">
	      <th>{_("Item")}</th><th style="text-align:right">{_("Qty")}</th>
	      <th style="text-align:right">{_("Amount")}</th>
	    </tr></thead>
	    <tbody>{lines}{_total_rows(payload)}</tbody>
	  </table>
	  <p><strong>{_("Total: {0}").format(_money(doc.grand_total))}</strong> {till}</p>
	  <p>{answer}</p>
	  <p>{_("Thank you,")}<br/>{hotel}</p>
	</div>
	"""
