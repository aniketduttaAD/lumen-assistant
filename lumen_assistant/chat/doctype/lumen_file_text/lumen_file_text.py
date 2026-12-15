import frappe
from frappe.model.document import Document


class LumenFileText(Document):
    """The text read from one uploaded File; written by ``engine/file_extract``.

    Access to a file's text is always checked on the File itself, never on this record.
    """


def remove_for_file(doc, method=None) -> None:
    """File ``on_trash``: the text goes with the file."""
    frappe.db.delete("Lumen File Text", {"file": doc.name})
