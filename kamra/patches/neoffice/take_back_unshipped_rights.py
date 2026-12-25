# //// Neoffice — added file (no upstream equivalent)
"""Take back the "read" and "export" our Frappe 15 copy of the rights gave by mistake (compat_v15.take_back_unshipped).

Safe to run again. Remove once every site has run it."""

from kamra.compat_v15 import take_back_unshipped


def execute():
	print(f"take_back_unshipped_rights: {take_back_unshipped()} right(s) taken back")
