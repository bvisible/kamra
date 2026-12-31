from kamra.compat_v15 import keep_empty_times  # //// Neoffice: Frappe 15 fills empty Time fields (compat_v15.py)
keep_empty_times()
app_name = "kamra"
# //// Neoffice: upstream's TRADEMARK.md asks a changed fork offered as a service to carry its own name and say what it is
# //// based on. The technical name stays `kamra` (frontend/src/lib/neoffice.ts).
app_title = "NeoHôtel"
app_publisher = "HeyKoala"
app_description = (
	# //// Neoffice: the product, and what it is built on
	"NeoHôtel, the hotel application of Neoffice, based on Kamra PMS (Apache-2.0): front desk, direct booking, "
	"housekeeping, folios and billing."
)
app_email = "hello@kamrapms.com"
app_license = "apache-2.0"

# Branding shown in the Desk navbar, app switcher and marketplace listing.
app_logo_url = "/assets/kamra/frontend/neoffice-icon.svg"  # //// Neoffice: the product's mark
app_icon = "octicon octicon-home"
app_color = "#1E7B4F"

# //// Neoffice: no `website_context` (upstream: Kamra's favicon and splash screen on every site where it is installed). Kamra
# //// is on every instance: each customer's site and desk would have worn the mark of a hotel engine. The hotel's own pages
# //// carry their icon in their HTML.

# The product UI is the React SPA at /kamra; surface it in the Apps launcher
# (and the /apps grid) so users land on it instead of the Desk.
add_to_apps_screen = [
	{
		"name": "kamra",
		"logo": "/assets/kamra/frontend/neoffice-icon.svg",  # //// Neoffice: the product's mark and name
		"title": "NeoHôtel",
		"route": "/kamra",
		# //// Neoffice: upstream gives the tile to every person with a desk, and the page refuses who has no role of the hotel
		"has_permission": "kamra.neoffice_app_door.has_app_permission",
	}
]

# Automated end-of-day: post room charges, flag no-shows, per property.
scheduler_events = {
	"cron": {
		"0 * * * *": [
			"kamra.channel_manager.push_all_ari",
			# custom reports with Daily/Weekly email schedule
			"kamra.custom_reports.run_scheduled_custom_reports",
			# online exchange rates for the business date (off unless a
			# property turns on fx_auto_fetch; only fills missing rates)
			"kamra.ledger.auto_fetch_exchange_rates",
			# built-in engines (#555): recommend, and act as far as each
			# property's mode allows (every engine is off until turned on)
			"kamra.engines.run_all",
		],
		# 09:00 - send self check-in links to upcoming arrivals, for properties
		# that turned the setting on (a plain automation, not an agent)
		# (and company payment reminders, off unless a property turns them on)
		# (and post-stay / win-back messages, off unless a property turns them on)
		"0 9 * * *": ["kamra.prearrival.run_prearrival_outreach",
		              "kamra.statements.run_payment_reminders",
		              "kamra.guest_outreach.run_guest_outreach",
		              # recreation members whose membership ends soon (#877)
		              "kamra.recreation.send_expiry_notices",
		              # room enquiries whose arrival date has passed
		              "kamra.enquiries.expire_past_enquiries",
		              # reads by assistants on the booking page, kept 180 days
		              "kamra.agent_ready.clear_old_reads"],
		# every 15 min - escalate overdue housekeeping tasks up the ladder;
		# also release expired Held / Pending Payment reservations (ADR-006)
		# and, past the property's release time, today's non-guaranteed
		# arrivals (no-show policy, off unless a release time is set)
		# also close the day: the night audit runs per property at its own
		# night_audit_time on its own clock (default 03:00), one date a tick
		"*/15 * * * *": [
			"kamra.folio.nightly_audit_all_properties",
			"kamra.housekeeping.escalate_overdue_tasks",
			# arrivals of today whose booking asks for an extra bed
			"kamra.extra_bed.request_todays_beds",
			"kamra.reservation_state.expire_holds",
			# group blocks past their cutoff give unpicked rooms back to sale
			"kamra.group_blocks.release_expired_blocks",
			"kamra.no_show.release_non_guaranteed_arrivals",
			# iCal calendars from Airbnb, Vrbo, Booking.com (kamra.ical)
			"kamra.ical.sync_all",
			# guest reviews and channel messages (#537), in case a webhook was lost
			"kamra.guest_inbox.pull_all_inbox",
			# Marketplace integration requests that didn't reach the hub yet,
			# and the votes and status of those that did
			"kamra.marketplace.sync_requests",
			# properties that check arrivals in / departures out by themselves
			# (off unless a property turns it on)
			"kamra.auto_stay.run_auto_stays",
			# day-use past planned ETD → front-desk bell once per stay
			"kamra.day_use.alert_overdue_day_use",
			# check-in welcome and check-out thank-you to guests (off unless
			# a property turns them on)
			"kamra.guest_messages.run_stay_messages",
		],
		# 08:30 - the banquet team's morning list: follow-ups gone quiet,
		# tentative holds about to lapse, payments due, event orders missing
		"30 8 * * *": ["kamra.banquet.run_banquet_reminders"],
		# 04:15 - wipe the public demo so it cannot be used as a live PMS
		# (no-op unless kamra_demo_mode is on and the site is a playground)
		"15 4 * * *": ["kamra.scripts.reset_demo.scheduled"],
		# 03:20 - Rate calendar prices of nights long past
		"20 3 * * *": ["kamra.rates.expire_past_night_prices"],
		# 03:30 - storage limitation (DPDP s.8(7)): erase guests idle past
		# their property's retention period
		"30 3 * * *": ["kamra.privacy.apply_retention",
		               # recreation memberships past their last day (#632)
		               "kamra.recreation.expire_memberships"],
		# 03:40 - the same for conversations: WhatsApp message text and AI
		# assistant chats past the property's message retention period
		"40 3 * * *": ["kamra.privacy.apply_message_retention"],
		# 03:50 - finished kitchen print jobs (guest names on the ticket)
		# are kept a week for reprints, then dropped
		"50 3 * * *": ["kamra.printing.purge_old_jobs"],
		# 03:55 - bell notifications are kept 30 days, then dropped
		"55 3 * * *": ["kamra.notifications.purge_old"],
		# 04:45 - drop old kamrapms.com Hosting Enquiry leads (default 24 months;
		# Won / converted stays; site_config hosting_enquiry_retention_months)
		"45 4 * * *": ["kamra.hosting_enquiry_retention.purge_expired_hosting_enquiries"],
		# 06:00 and 18:00 - warm the GitHub latest-release cache for the update nag
		"0 6,18 * * *": ["kamra.health.poll_github_releases"],
		# 05:35 - the anonymous install heartbeat (#657); off in Settings,
		# or with KAMRA_TELEMETRY=0 / DO_NOT_TRACK=1 / kamra_telemetry: 0
		# ponytail: one fixed minute for every install; add jitter if the endpoint sees bursts
		"35 5 * * *": ["kamra.telemetry.send_heartbeat"],
		# every minute - outbound webhook retries that are due (backoff), and
		# the ARI outbox: what waited for its batch window, pause or retry
		# room checks and new kitchen orders still ringing (off unless a property
		# turns it on; a scheduler_tick_interval of 60 makes "every minute" true)
		"* * * * *": ["kamra.webhooks.retry_due", "kamra.channel_ari.enqueue_ari_flushes",
		              "kamra.room_alerts.ring_due", "kamra.kitchen_alerts.ring_due",
		              # wake-up calls that are due, at each property's clock (kamra.pbx)
		              "kamra.pbx.run_due_wakeups"],
		# every 5 min - unacknowledged OTA bookings, in case a webhook was lost
		# //// Neoffice: without upstream's kamra.api.sync_plan_modules, there is no plan here (kamra.api.plan_modules)
		"*/5 * * * *": ["kamra.channel_manager.pull_all_bookings"],
		# every 10 min - a phone system that restarted gets every extension again (kamra.pbx)
		"*/10 * * * *": ["kamra.pbx.reconcile"],
		# 06:20 - the ARI outbox's nightly sweep: only differences (the day
		# entering the 500-day horizon, what a trigger missed); never a full
		# sync on a timer
		"20 6 * * *": ["kamra.channel_ari.nightly_sweep"],
	},
}

# DPDP Rules: keep logs of access to personal data for at least one year
# (Frappe's own defaults are 30 and 90 days).
default_log_clearing_doctypes = {
	"Access Log": [365],
	"Activity Log": [365],
}

# Apps
# ------------------

required_apps = ["payments"]

# Localization packs by country (regional_overrides style). A future
# kamra_uae APP declares its own to claim "United Arab Emirates".
kamra_localization = {
	"India": "kamra.localization.india",
	"Argentina": "kamra.localization.argentina",
	"United States": "kamra.localization.united_states",
	"Indonesia": "kamra.localization.indonesia",
	"Thailand": "kamra.localization.thailand",
	"Vietnam": "kamra.localization.vietnam",
	"Viet Nam": "kamra.localization.vietnam",
	"Malaysia": "kamra.localization.malaysia",
	"Singapore": "kamra.localization.singapore",
	"United Arab Emirates": "kamra.localization.uae",
	"Saudi Arabia": "kamra.localization.saudi",
	"Brazil": "kamra.localization.brazil",
	"Brasil": "kamra.localization.brazil",
	"Nicaragua": "kamra.localization.nicaragua",
	"Germany": "kamra.localization.germany",
	"Philippines": "kamra.localization.philippines",
	# Frappe's Country record is "Lao Peoples Democratic Republic"
	"Lao Peoples Democratic Republic": "kamra.localization.laos",
	"Laos": "kamra.localization.laos",
	"Samoa": "kamra.localization.samoa",
	"China": "kamra.localization.china",
}

# Served single-page app
# -----------------------
# The React front-end mounts at /kamra and owns all client-side routes
# (front desk, booking engine, housekeeping, self check-in). The `kamra` www
# page (kamra/www/kamra.py) serves the built shell with the CSRF token
# injected; every deep link falls through to it so browser refresh works.
website_route_rules = [
	{"from_route": "/kamra/<path:app_path>", "to_route": "kamra"},
]

# //// Neoffice: no redirect. Kamra is installed on every Neoffice instance and these rules would send /book, /stay,
# //// /hk, /checkin/... and Frappe's own /update-password (the password-reset link) into /kamra, which a site where
# //// hotel use is switched off refuses: a customer's own /book page and every password reset would break.
# //// The guest pages stay reachable under /kamra/book, /kamra/stay, /kamra/hk and /kamra/checkin/...
website_redirects = []

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "kamra",
# 		"logo": "/assets/kamra/logo.png",
# 		"title": "Kamra",
# 		"route": "/kamra",
# 		"has_permission": "kamra.api.permission.has_app_permission"
# 	}
# ]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/kamra/css/kamra.css"
# app_include_js = "/assets/kamra/js/kamra.js"

# include js, css files in header of web template
# web_include_css = "/assets/kamra/css/kamra.css"
# web_include_js = "/assets/kamra/js/kamra.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "kamra/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "kamra/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# automatically load and sync documents of this doctype from downstream apps
# importable_doctypes = [doctype_1]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "kamra.utils.jinja_methods",
# 	"filters": "kamra.utils.jinja_filters"
# }

# Installation
# ------------

# //// Neoffice: Frappe 15 custom-right columns (compat_v15.py)
before_install = "kamra.compat_v15.ensure_columns"
before_migrate = ["kamra.compat_v15.ensure_columns"]
after_install = "kamra.install.after_install"
# //// Neoffice: the agent account is no person; without this it marks frappe's setup wizard done on a new site (maintenance#3490)
service_users = ["agent@kamra.local"]
after_migrate = ["kamra.install.after_migrate"]

# Uninstallation
# ------------

# before_uninstall = "kamra.uninstall.before_uninstall"
# after_uninstall = "kamra.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "kamra.utils.before_app_install"
# after_app_install = "kamra.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "kamra.utils.before_app_uninstall"
# after_app_uninstall = "kamra.utils.after_app_uninstall"

# Build
# ------------------
# To hook into the build process

# after_build = "kamra.build.after_build"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "kamra.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

# Guest has no property link, so Property User Permissions can't limit it;
# these apply Kamra's stay-history rule to Frappe's own REST, Desk and
# private file downloads too (see kamra.authz.guest_query_conditions).
# Every Kamra DocType linking a Property fails closed under the opt-in
# kamra_strict_property_scope site setting; with it off these add nothing.
_PROPERTY_SCOPED = (
	"Agent Action Log", "Agent Decision", "AI Assistant Settings", "Allowance Request", "Banquet Checklist Template",
	"Banquet Dish", "Banquet Function Task", "Banquet Menu",
	"Banquet Service Item", "Cancelled Invoice", "Cash Transfer", "Cashier", "Cashier Session", "Cashier Terminal",
	"Cashier Transaction", "Channel ARI Outbox", "Channel Manager Connection", "Cleaning Checklist",
	"Channel Provider Connection", "City Ledger Account", "City Ledger Entry",
	"Copilot Conversation", "Credit Note", "Discount Voucher", "ERPNext Sync Log", "Exchange Rate",
	"Exchange Transaction", "Experience", "Experience Booking", "Experience Session", "External POS Charge", "Fiscal Event", "Floor", "Folio", "Folio Ledger Entry",
	"Folio Reprint", "Group Booking", "Holiday Package", "Housekeeping Task", "Hurdle Rate",
	"Ingredient", "Ingredient Ledger Entry", "Ingredient Stock", "Kamra Custom Report", "Kamra Notification", "Kitchen Printer",
	"Laundry Order", "Laundry Rate", "Lost And Found Item",
	"Guest Loyalty Point Entry",  # //// Neoffice — « Loyalty Point Entry » upstream, the name of ERPNext's own record (neoffice-maintenance#4299)
	"MCP OAuth Grant",
	"Meal Plan", "Menu Item", "Menu Modifier Group", "Menu Modifier Option", "Night Audit Log", "Night Audit Run", "Outbound Webhook",
	"Outbound Webhook Delivery", "Payment Gateway Settings", "Phone Call", "Phone Emergency Call", "Phone Extension",
	"Phone Rate", "Phone System",
	"Petty Cash Voucher", "POS Order", "POS Outlet", "POS Refund", "POS Table Reservation",
	"Print Job",
	"Proforma Folio", "Property Setting", "Rate Guardrail", "Rate Plan", "Rate Restriction",
	"Recreation Booking", "Recreation Customer", "Recreation Facility", "Room Enquiry",
	"Recreation Membership", "Recreation Plan", "Recreation Therapist",
	"Recreation Treatment", "Recreation Visit",
	"Reservation",
	"Booking Window Discount", "Long Stay Discount", "Night Occupancy Price", "Revenue Budget", "Room", "Room Block", "Room Discrepancy", "Room Type", "Season", "Stay Message",
	"Security Deposit", "Sellable Unit", "Service Ticket", "Shift Handover", "SOP Template", "Ticket Event",
	"Tax Withheld", "Transaction Code", "Turnaway", "Turnover Profile", "Vendor", "Vendor Bill", "Venue", "Venue Booking",
	"Wake-up Call",
	"WhatsApp Message", "ZATCA Invoice", "ZATCA Settings",
)

# These hang from a channel connection and have no property field: they are
# scoped through their connection's property, with the strict scope off too
# (kamra.authz.connection_query_conditions).
_CONNECTION_SCOPED = ("Channel ARI State", "Channel Room Mapping")

permission_query_conditions = {
	"Guest": "kamra.authz.guest_query_conditions",
	"Itinerary": "kamra.authz.itinerary_query_conditions",
	**{dt: "kamra.authz.property_query_conditions" for dt in _PROPERTY_SCOPED},
	**{dt: "kamra.authz.connection_query_conditions" for dt in _CONNECTION_SCOPED},
	# both apply (Frappe ANDs a doctype's conditions): chats stay their owner's
	"Copilot Conversation": ["kamra.authz.property_query_conditions",
	                         "kamra.authz.copilot_query_conditions"],
}

has_permission = {
	"Guest": "kamra.authz.guest_has_permission",
	"Itinerary": "kamra.authz.itinerary_has_permission",
	**{dt: "kamra.authz.property_has_permission" for dt in _PROPERTY_SCOPED},
	**{dt: "kamra.authz.connection_has_permission" for dt in _CONNECTION_SCOPED},
}

# Document Events
# ---------------
# Hook on document methods and events

doc_events = {
	doctype: {
		"on_update": "kamra.realtime.notify",
		"after_insert": "kamra.realtime.notify",
		"on_trash": "kamra.realtime.notify",
	}
	for doctype in ("Reservation", "Folio", "Room", "Room Block", "Housekeeping Task",
	                "Venue Booking", "Group Booking", "POS Order",
	                "Service Ticket", "Laundry Order", "Agent Action Log",
	                "Phone Extension", "Wake-up Call", "Phone Call", "Phone Emergency Call")
}

# The notification bell (kamra.notifications): a short line for the module
# that should know, written next to the realtime ping. The bell itself
# re-fetches when a new Kamra Notification is pinged.
for _dt, _events in {
	"Folio": {"on_update": "on_folio_update"},
	"Housekeeping Task": {"after_insert": "on_housekeeping_task_insert",
	                      "on_update": "on_housekeeping_task_update"},
	"Ingredient Ledger Entry": {"after_insert": "on_ingredient_ledger_insert"},
	"Laundry Order": {"after_insert": "on_laundry_order_insert"},
	"POS Order": {"after_insert": "on_pos_order_insert",
	              "on_update": "on_pos_order_update"},
	"Rate Plan": {"on_update": "on_rate_plan_update"},
	"Room Type": {"on_update": "on_room_type_update"},
	"Season": {"after_insert": "on_season_change", "on_update": "on_season_change"},
	"Service Ticket": {"after_insert": "on_service_ticket_insert",
	                   "on_update": "on_service_ticket_update"},
	"Venue Booking": {"after_insert": "on_venue_booking_insert",
	                  "on_update": "on_venue_booking_update"},
}.items():
	for _event, _fn in _events.items():
		_have = doc_events.setdefault(_dt, {}).get(_event)
		doc_events[_dt][_event] = ([_have] if _have else []) + [f"kamra.notifications.{_fn}"]
doc_events["Kamra Notification"] = {"after_insert": "kamra.realtime.notify"}
# companion IDs and personal details must not stay in the change history
doc_events["Version"] = {"before_insert": "kamra.version_privacy.scrub_new_version"}
# switching an account off ends all its sessions, from any path (bench, jobs, import)
_user = doc_events.setdefault("User", {})
for _event, _fn in (("on_update", "end_sessions_if_disabled"), ("on_trash", "end_sessions_of_deleted_user")):
	_current = _user.get(_event) or []
	_user[_event] = ([_current] if isinstance(_current, str) else list(_current)) + [f"kamra.session_guard.{_fn}"]
del _user, _event, _fn, _current
# a masked guest phone or email saved back keeps the stored one
doc_events["*"] = {"before_validate": "kamra.guest_contact.keep_hidden_contact",
                   # setup, price and profile edits reach the activity log
                   "on_update": "kamra.activity.on_update", "on_trash": "kamra.activity.on_trash"}
# a password change or reset ends the user's API secret and MCP sign-ins
_user = doc_events.setdefault("User", {})
for _event in ("before_validate", "validate_reset_password"):
	_current = _user.get(_event) or []
	_user[_event] = ([_current] if isinstance(_current, str) else list(_current)) + [
		"kamra.demo_guard.keep_demo_login", "kamra.mcp_oauth.revoke_on_password_change"]
del _user, _event, _current
# a phone signed up for alerts must not stop its user being deleted
# (added to the User hooks, never assigned: the session guard lives there too)
_user = doc_events.setdefault("User", {})
_current = _user.get("on_trash") or []
_user["on_trash"] = ([_current] if isinstance(_current, str) else list(_current)) + ["kamra.push.forget_user"]
del _user, _current
# //// Neoffice: no `kamra.sso.no_sign_ups` on Social Login Key (upstream: no sign-in key of the site may let a visitor make an
# //// account). Kamra is on every instance: a shop or a portal that lets its customers sign up with Google would have been closed.
# //// No `on_social_login` nor `kamra.sso_groups.check_key` either: a group of the provider would rewrite the roles of an account of
# //// the ERP and empty its role profiles, and who may do what there is the ERP's to say (its fields: install.py).

# A reservation booked/modified/cancelled moves availability, so fan the new
# numbers out to the channel manager (Pipeline 1). Runs alongside the realtime
# notify; best-effort and after-commit so it never affects the booking itself.
# The same changes are offered to integrators as outbound webhooks
# (reservation.*, guest.checked_in/out): queued in the transaction, sent
# after commit (kamra.webhooks).
doc_events["Reservation"] = {
	"after_insert": ["kamra.realtime.notify",
	                 "kamra.channel_manager.on_reservation_change",
	                 "kamra.webhooks.on_reservation_insert",
	                 "kamra.notifications.on_reservation_insert",
	                 # an open enquiry for the room it took: Room given away
	                 "kamra.enquiries.on_reservation_change"],
	"on_update": ["kamra.realtime.notify",
	              "kamra.channel_manager.on_reservation_change",
	              "kamra.webhooks.on_reservation_update",
	              "kamra.notifications.on_reservation_update",
	              "kamra.enquiries.on_reservation_change",
	              # a stay arriving, leaving or moving reaches the room's phone (kamra.pbx)
	              "kamra.pbx.on_reservation_update"],
	"on_trash": "kamra.realtime.notify",
}

# What moves availability or price queues an ARI change for the connections
# with an outbox (kamra.channel_ari: only changes, in ranges, under the
# provider's rate limit). Reservations go through on_reservation_change.
for _doctype in ("Season", "Rate Restriction", "Night Occupancy Price", "Rate Plan", "Room Type", "Hurdle Rate", "Rate Guardrail",
                 "Room", "Room Block", "Channel Room Mapping"):
	_events = doc_events.setdefault(_doctype, {})
	for _event in ("on_update", "after_insert", "on_trash"):
		_current = _events.get(_event) or []
		_events[_event] = ([_current] if isinstance(_current, str) else list(_current)) + [
			"kamra.channel_ari.on_ari_source_change"]
del _doctype, _events, _event, _current

# a Season, night occupancy price or room type written inside a priced call
# (kamra.pricing.price_cache) is read fresh by the rest of that call
for _doctype in ("Season", "Night Occupancy Price", "Room Type"):
	_events = doc_events.setdefault(_doctype, {})
	for _event in ("on_update", "after_insert", "on_trash"):
		_current = _events.get(_event) or []
		_events[_event] = ([_current] if isinstance(_current, str) else list(_current)) + [
			"kamra.pricing.forget_prices"]
del _doctype, _events, _event, _current

# a unit added to (or moved between) unit types an owner holds joins
# that owner's scope at once (#639)
_room = doc_events.setdefault("Room", {})
for _event in ("after_insert", "on_update"):
	_current = _room.get(_event) or []
	_room[_event] = ([_current] if isinstance(_current, str) else list(_current)) + [
		"kamra.owners.on_room_change"]
del _room, _event, _current

# a guest email fetched into a property's mailbox is tied to the guest and
# their stay (kamra.guest_email)
_comm = doc_events.setdefault("Communication", {})
_current = _comm.get("before_insert") or []
_comm["before_insert"] = ([_current] if isinstance(_current, str) else list(_current)) + [
	"kamra.guest_email.link_inbound"]
del _comm, _current

# Scheduled Tasks
# ---------------

# scheduler_events = {
# 	"all": [
# 		"kamra.tasks.all"
# 	],
# 	"daily": [
# 		"kamra.tasks.daily"
# 	],
# 	"hourly": [
# 		"kamra.tasks.hourly"
# 	],
# 	"weekly": [
# 		"kamra.tasks.weekly"
# 	],
# 	"monthly": [
# 		"kamra.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "kamra.install.before_tests"
# //// Neoffice — added: a test calls Kamra without a request nor a job, so what compat_v15 changes in Frappe 15 is set here. Remove
# //// with compat_v15.py (Frappe 16). The second one: tests/neoffice_site.py says why.
before_tests = ["kamra.compat_v15.prepare_process", "kamra.tests.neoffice_site.before_tests"]

# Extend DocType Class
# ------------------------------
#
# Specify custom mixins to extend the standard doctype controller.
# //// Neoffice: Frappe 16 only. Frappe 15 has no such hook: kamra.compat_v15.guard_guest_files does it there
extend_doctype_class = {"File": "kamra.authz.GuestFile"}

# Overriding Methods
# ------------------------------
#
# Frappe's setup wizard writes settings and a System Manager user; on a Kamra
# site only a System Manager may call it (see kamra.setup_guard).
override_whitelisted_methods = {
	"frappe.desk.page.setup_wizard.setup_wizard.setup_complete":
		"kamra.setup_guard.setup_complete",
	"frappe.desk.page.setup_wizard.setup_wizard.initialize_system_settings_and_user":
		"kamra.setup_guard.initialize_system_settings_and_user",
	# Frappe's zip doesn't ask File.is_downloadable (its current and old name)
	"frappe.core.api.file.zip_files": "kamra.authz.zip_files",
	"frappe.core.doctype.file.file.zip_files": "kamra.authz.zip_files",
	# //// Neoffice: none of upstream's `kamra.sso` overrides (update_password, reset_password, the ways back from a sign-in
	# //// provider). They hold the sign-in of the whole site to a setting of the hotel, and the sign-in of an instance is the
	# //// ERP's.
}
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "kamra.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Door lock connectors (kamra.door_lock). A vendor app adds its own:
# kamra_door_lock_adapters = {"acme": "acme_kamra.locks.AcmeAdapter"}
kamra_door_lock_adapters = {"manual": "kamra.door_lock.ManualAdapter"}

# Phone system connectors (kamra.pbx); "none" and "asterisk" are built in. A vendor app adds its own:
# kamra_pbx_adapters = {"acme": "acme_kamra.pbx.AcmeAdapter"}

# Guest messaging providers (kamra.messaging); "meta" WhatsApp is built in. A gateway app adds its own:
# kamra_messaging_providers = {"acme": "acme_kamra.messaging.AcmeWhatsApp"}

# Remote MCP + OAuth live at /mcp and /mcp/oauth/* (not the SPA).
# //// Neoffice: without upstream's kamra.agent_ready.AgentPageRenderer, which answers /robots.txt, /llms.txt and
# //// /hotel-sitemap.xml at the root of the site while a booking page is live. The root is the customer's own site, as for
# //// website_redirects above: with a shop on it, its robots.txt (private pages closed, its sitemap) would be replaced by one
# //// that knows the hotel only, and a site where hotel use is switched off would still answer. The hotel's data for search
# //// engines stays in the booking page itself (www/kamra.py), and its read-only MCP endpoint at /mcp/guest.
page_renderer = ["kamra.mcp_http.MCPPageRenderer"]

# Request Events
# ----------------
# Preserve AioSell's Basic-auth header for the channel webhook before Frappe's
# own api-key auth rejects it (see kamra.channels.aiosell.preserve_webhook_auth).
before_request = [
	"kamra.compat_v15.prepare_process",  # //// Neoffice: what Frappe 15 lacks, in this process (compat_v15.py)
	"kamra.channels.aiosell.preserve_webhook_auth",
	# the public demo shows the maintenance page while it rebuilds
	"kamra.demo_guard.block_while_rebuilding",
	# a masked guest phone or email sent back means "unchanged"
	"kamra.guest_contact.drop_masked_input",
]
after_request = [
	"kamra.mcp_http.after_request",
	# guest phone and email masked for roles without Guest: View Contact
	"kamra.guest_contact.mask_response",
	# every service account call goes in the Agent Action Log
	"kamra.service_accounts.after_request",
	"kamra.compat_v15.send_response_headers",  # //// Neoffice: the headers Frappe 15 has no place for (compat_v15.py)
	"kamra.neoffice_phrases.after_request",  # //// Neoffice: what upstream says without `_()`, in the reader's language
]

# Job Events
# ----------
# a job queued by a user who has since been switched off doesn't run
before_job = [
	"kamra.compat_v15.prepare_process",  # //// Neoffice: what Frappe 15 lacks, in this process (compat_v15.py)
	"kamra.session_guard.skip_job_of_disabled_user",
]
# after_job = ["kamra.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

auth_hooks = [
	"kamra.mcp_http.authenticate",
	# a service account key reaches only its scoped endpoints (after the
	# key has been resolved to its user, before the endpoint runs)
	"kamra.service_accounts.enforce_scope",
	# a switched-off account is refused and signed out on its next request
	"kamra.session_guard.refuse_disabled_user",
	# a personal MCP connector key works on /mcp and nowhere else
	"kamra.mcp_http.connector_key_only_on_mcp",
]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []

