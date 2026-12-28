# Lumen Assistant - files attached in a chat conversation
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""A file attached to one message stays visible to the model for the rest of the conversation.

The model read a receipt on the turn it was attached, but the extracted text rode on a one-turn
system prompt addendum and it was never told which File doc the receipt was. Asked two turns
later to attach the receipt to a Purchase Invoice, it searched the File list and attached some
other file.
"""

import base64
import inspect
import io
from unittest.mock import patch

import frappe

from lumen_assistant.chat.api.chat import conversation_files, live_turn, messages
from lumen_assistant.chat.api.chat.conversation_files import conversation_files_addendum
from lumen_assistant.chat.api.chat.helpers import _attach_files_to_message
from lumen_assistant.chat.api.chat.relay import _relay_lumen_interrupt_resume, _relay_lumen_stream
from lumen_assistant.chat.api.settings.uploads import upload_message_file
from lumen_assistant.chat.doctype.lumen_chat_message.lumen_chat_message import LumenChatMessage
from lumen_assistant.chat.engine import file_extract
from lumen_assistant.tests.base_test import BaseAssistantTest


def _unique(body: str) -> str:
    # Frappe content-addresses uploads: identical bytes share one file_url across tests.
    return f"{body}\n{frappe.generate_hash(length=8)}"


class ConversationFilesTestCase(BaseAssistantTest):
    def setUp(self):
        super().setUp()
        # The rollback runs per class, so each test gets a conversation of its own.
        self.session = f"conversation-files-{frappe.generate_hash(length=8)}"
        self.addCleanup(live_turn.clear, self.session)

    def _upload(self, file_name: str, body: str | bytes, content_type: str = "text/plain") -> dict:
        data = body if isinstance(body, bytes) else body.encode()
        allowed = patch(
            "lumen_assistant.chat.api.settings.access.can_use_lumen",
            return_value={"can_use": True},
        )
        with allowed, patch.object(file_extract, "queue"):
            uploaded = upload_message_file(
                file_data=base64.b64encode(data).decode(),
                file_name=file_name,
                content_type=content_type,
            )
        return uploaded["file"]

    def _user_message(
        self, text: str, attach: tuple[str, str] | None = None, session: str | None = None
    ) -> str:
        """A user turn as send_message persists it, with a file uploaded and linked the same way."""
        msg = LumenChatMessage.create_message(session_id=session or self.session, role="user", content=text)
        if attach:
            file_name, body = attach
            self.file = self._upload(file_name, body)
            _attach_files_to_message([self.file["file_url"]], msg.name)
        return msg.name

    def _relayed(self, endpoint, relay, **kwargs):
        with (
            patch.object(messages._relay_pool, "submit") as submit,
            patch("lumen_assistant.chat.api.settings.can_use_lumen", return_value={"can_use": True}),
            patch.object(messages, "_is_processing_restricted", return_value=False),
        ):
            endpoint(session_id=self.session, **kwargs)
        bound = inspect.signature(relay).bind(*submit.call_args[0][1:], **submit.call_args[1])
        return bound.arguments.get("system_prompt_addendum") or ""


class TestFilesStayInTheConversation(ConversationFilesTestCase):
    def setUp(self):
        super().setUp()
        self._user_message(
            "Can you summarize this receipt?", attach=("receipt.txt", _unique("Invoice ZX-4417"))
        )

    def _files(self) -> str:
        return conversation_files_addendum(self.session, frappe.session.user)

    def test_the_latest_message_carries_the_receipt_and_its_file_id(self):
        addendum = self._files()

        self.assertIn(f"File: {self.file['file_name']}", addendum)
        self.assertIn(f"File ID: {self.file['name']}", addendum)
        self.assertIn(f"File URL: {self.file['file_url']}", addendum)
        self.assertIn("ZX-4417", addendum)

    def test_a_later_turn_lists_the_receipt_without_repeating_its_text(self):
        self._user_message("Attach this receipt to PINV-26-00050")

        addendum = self._files()

        self.assertIn(f"File ID: {self.file['name']}", addendum)
        self.assertNotIn("ZX-4417", addendum)

    def test_read_file_returns_the_text_of_an_older_attachment(self):
        self._user_message("And what was the number?")

        answer = conversation_files.read_file(
            self.session, frappe.session.user, {"file_id": self.file["name"]}
        )

        self.assertIn("ZX-4417", answer)

    def test_the_file_text_is_read_once_for_the_whole_conversation(self):
        with patch.object(file_extract, "_read", wraps=file_extract._read) as read:
            self._files()
            self._files()

        self.assertEqual(read.call_count, 1)

    def test_the_send_itself_does_not_put_files_in_the_system_prompt(self):
        addendum = self._relayed(messages.send_message, _relay_lumen_stream, message="thanks")

        self.assertNotIn(self.file["name"], addendum)


class TestReadingRanges(ConversationFilesTestCase):
    def test_rows_far_down_a_long_sheet_can_be_read(self):
        rows = "\n".join(f"ITEM-{n},{n}" for n in range(1, 10_001))
        self._user_message("Total these", attach=("stock.csv", _unique(rows)))

        answer = conversation_files.read_file(
            self.session,
            frappe.session.user,
            {"file_id": self.file["name"], "from_row": 9990, "count": 5},
        )

        self.assertIn("ITEM-9990,9990", answer)
        self.assertNotIn("ITEM-9996,", answer)

    def test_a_late_page_of_a_long_pdf_can_be_read(self):
        try:
            import fitz
        except ImportError:
            self.skipTest("PDF fixtures need the optional ocr extra")

        doc = fitz.open()
        for n in range(1, 101):
            doc.new_page().insert_text((72, 72), f"Ledger page number {n} balance carried forward")
        content = doc.tobytes()
        doc.close()
        msg = LumenChatMessage.create_message(session_id=self.session, role="user", content="Check")
        uploaded = self._upload("ledger.pdf", content, content_type="application/pdf")
        _attach_files_to_message([uploaded["file_url"]], msg.name)

        answer = conversation_files.read_file(
            self.session, frappe.session.user, {"file_id": uploaded["name"], "from_page": 97, "count": 1}
        )

        self.assertIn("Ledger page number 97 ", answer)
        self.assertIn("of 100", answer)

    def test_a_word_file_can_be_attached_and_read(self):
        from docx import Document

        document = Document()
        document.add_paragraph("Purchase terms DX-7781")
        table = document.add_table(rows=1, cols=2)
        table.rows[0].cells[0].text, table.rows[0].cells[1].text = "Widget", "12"
        buffer = io.BytesIO()
        document.save(buffer)
        msg = LumenChatMessage.create_message(session_id=self.session, role="user", content="Read")
        uploaded = self._upload(
            "terms.docx",
            buffer.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
        _attach_files_to_message([uploaded["file_url"]], msg.name)

        addendum = conversation_files_addendum(self.session, frappe.session.user)

        self.assertIn("DX-7781", addendum)
        self.assertIn("Widget | 12", addendum)

    def test_read_file_refuses_a_file_the_user_cannot_read(self):
        owner = self.make_throwaway_user("conv-reader")
        self._user_message("Summarize", attach=("mine.txt", _unique("private numbers")))

        answer = conversation_files.read_file(self.session, owner, {"file_id": self.file["name"]})

        self.assertIn("cannot read", answer)
        self.assertNotIn("private numbers", answer)


class TestConversationFilesScope(ConversationFilesTestCase):
    def test_no_files_means_no_section(self):
        self._user_message("hello")

        self.assertEqual(conversation_files_addendum(self.session, frappe.session.user), "")

    def test_another_user_never_sees_the_conversations_files(self):
        self._user_message("Summarize", attach=("mine.txt", _unique("private numbers")))

        self.assertEqual(conversation_files_addendum(self.session, "someone.else@example.com"), "")

    def test_a_file_someone_else_linked_to_the_users_message_is_not_listed(self):
        # Only reachable by inserting a File directly: Frappe lets a user with File create
        # permission attach a File to a document. The owner filter keeps it out of the prompt.
        message = self._user_message("Summarize")
        foreign = frappe.get_doc(
            {
                "doctype": "File",
                "file_name": "theirs.txt",
                "content": _unique("their numbers").encode(),
                "is_private": 1,
                "attached_to_doctype": "Lumen Chat Message",
                "attached_to_name": message,
            }
        ).insert(ignore_permissions=True)
        frappe.db.set_value("File", foreign.name, "owner", "someone.else@example.com", update_modified=False)

        self.assertEqual(conversation_files_addendum(self.session, frappe.session.user), "")

    def test_a_file_sent_twice_in_one_conversation_is_listed_once(self):
        body = _unique("Receipt ST-88231")
        self._user_message("Summarize this", attach=("receipt.txt", body))
        first = self.file["name"]
        self._user_message("Here it is again", attach=("receipt.txt", body))

        addendum = conversation_files_addendum(self.session, frappe.session.user)

        self.assertEqual(addendum.count("File ID: "), 1)
        self.assertIn(f"File ID: {first}", addendum)


class TestTheSizeBudget(ConversationFilesTestCase):
    def setUp(self):
        super().setUp()
        for name, value in (("_char_budgets", lambda: (300, 700)), ("MIN_TEXT_CHARS", 100)):
            limit = patch.object(conversation_files, name, value)
            limit.start()
            self.addCleanup(limit.stop)

    def test_a_large_file_is_cut_and_says_how_to_read_the_rest(self):
        self._user_message("Read this", attach=("big.txt", _unique("x" * 500)))

        addendum = conversation_files_addendum(self.session, frappe.session.user)

        self.assertIn(f"File ID: {self.file['name']}", addendum)
        self.assertIn("[Cut off", addendum)
        self.assertIn("read_file", addendum)
        self.assertNotIn("x" * 301, addendum)

    def test_files_past_the_budget_are_listed_without_text(self):
        msg = LumenChatMessage.create_message(session_id=self.session, role="user", content="Read these")
        ids = []
        for name in ("a.txt", "b.txt", "c.txt"):
            uploaded = self._upload(name, _unique(name[0] * 400))
            _attach_files_to_message([uploaded["file_url"]], msg.name)
            ids.append(uploaded["name"])

        addendum = conversation_files_addendum(self.session, frappe.session.user)

        for file_id in ids:
            self.assertIn(f"File ID: {file_id}", addendum)
        self.assertIn("a" * 300, addendum)
        self.assertIn("not included, over the size limit", addendum)
        self.assertNotIn("c" * 50, addendum)


class TestTheSameFileInTwoConversations(ConversationFilesTestCase):
    def test_sending_it_again_leaves_the_first_conversation_its_copy(self):
        # Re-sending a receipt is common, and identical bytes get the same file_url.
        body = _unique("Receipt ST-88231")
        first_message = self._user_message("Summarize this", attach=("receipt.txt", body))
        first_file = self.file["name"]
        other_session = f"conversation-files-{frappe.generate_hash(length=8)}"
        second_message = self._user_message(
            "And this one", attach=("receipt.txt", body), session=other_session
        )

        self.assertEqual(frappe.db.get_value("File", first_file, "attached_to_name"), first_message)
        self.assertEqual(
            frappe.get_all(
                "File",
                filters={"attached_to_doctype": "Lumen Chat Message", "attached_to_name": second_message},
                pluck="name",
            ),
            [self.file["name"]],
        )
        self.assertIn(
            f"File ID: {first_file}", conversation_files_addendum(self.session, frappe.session.user)
        )

    def test_another_users_copy_of_the_same_bytes_does_not_hide_the_text(self):
        # Two users of one site attach the same supplier PDF; Frappe gives both Files one URL.
        owner = self.make_throwaway_user("conv-owner")
        other = self.make_throwaway_user("conv-other")
        body = _unique("Invoice ZX-4417")
        frappe.set_user(owner)  # nosemgrep: frappe-setuser — act as the conversation's user
        self._user_message("Summarize this", attach=("supplier.txt", body))
        frappe.set_user(other)  # nosemgrep: frappe-setuser — the second user sends the same bytes
        self._user_message("Mine too", attach=("supplier.txt", body), session=f"other-{self.session}")
        frappe.set_user(owner)  # nosemgrep: frappe-setuser

        addendum = conversation_files_addendum(self.session, owner)
        frappe.set_user("Administrator")  # nosemgrep: frappe-setuser

        self.assertIn("ZX-4417", addendum)


class TestFilesWithoutText(ConversationFilesTestCase):
    def _photo(self):
        from PIL import Image

        buffer = io.BytesIO()
        # A random shade: Frappe content-addresses identical uploads.
        shade = int(frappe.generate_hash(length=6), 16)
        Image.new("RGB", (64, 64), (shade >> 16, (shade >> 8) & 255, shade & 255)).save(buffer, "PNG")
        msg = LumenChatMessage.create_message(session_id=self.session, role="user", content="What is this?")
        self.file = self._upload("photo.png", buffer.getvalue(), content_type="image/png")
        _attach_files_to_message([self.file["file_url"]], msg.name)

    def test_a_photo_with_no_words_is_sent_as_a_picture(self):
        self._photo()

        addendum = conversation_files_addendum(self.session, frappe.session.user)
        images = conversation_files.latest_images(self.session, frappe.session.user)

        self.assertIn(f"File ID: {self.file['name']}", addendum)
        self.assertIn("Call view_file", addendum)
        self.assertEqual([i["mime_type"] for i in images], ["image/jpeg"])

    def test_an_earlier_photo_can_be_looked_at_again(self):
        self._photo()
        self._user_message("And the colour?")

        self.assertEqual(conversation_files.latest_images(self.session, frappe.session.user), [])
        _note, parts = conversation_files.view_file(
            self.session, frappe.session.user, {"file_id": self.file["name"]}
        )
        self.assertEqual(len(parts), 1)

    def test_a_file_that_cannot_be_read_is_retried_only_so_often(self):
        self._user_message("Read", attach=("broken.txt", _unique("x")))

        with patch.object(file_extract, "_read", side_effect=ValueError("boom")) as read:
            for _attempt in range(6):
                conversation_files_addendum(self.session, frappe.session.user)

        self.assertEqual(read.call_count, file_extract.MAX_ATTEMPTS)
