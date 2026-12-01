import json
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.core import signing
from django.test import Client, RequestFactory, SimpleTestCase, override_settings
from google.genai import errors

from knowledge_base.services.definitions import DefinitionReply, UNAVAILABLE, define_term
from knowledge_base.views import DEFINITION_SALT, ask, define_selected_term


class DefinitionServiceTests(SimpleTestCase):
    @override_settings(GEMINI_CHAT_MODEL="test-model")
    def test_generates_short_definition_with_answer_context(self):
        client = Mock()
        client.models.generate_content.return_value = SimpleNamespace(
            parsed=DefinitionReply(can_define=True, definition="  A drop in blood pressure when standing.  "),
            text=None,
        )
        result = define_term("postural hypotension", "Postural hypotension can cause dizziness.", client=client)
        self.assertEqual(result, "A drop in blood pressure when standing.")
        kwargs = client.models.generate_content.call_args.kwargs
        self.assertEqual(kwargs["model"], "test-model")
        self.assertIn("postural hypotension", kwargs["contents"])
        self.assertIn("Postural hypotension can cause dizziness.", kwargs["contents"])
        self.assertIn("Do not diagnose", kwargs["config"].system_instruction)

    def test_unclear_or_malformed_definition(self):
        client = Mock()
        client.models.generate_content.return_value = SimpleNamespace(
            parsed=DefinitionReply(can_define=False, definition=""), text=None,
        )
        self.assertEqual(define_term("term", "answer", client=client), UNAVAILABLE)
        client.models.generate_content.return_value = SimpleNamespace(parsed=None, text="not json")
        with self.assertRaisesRegex(RuntimeError, "expected format"):
            define_term("term", "answer", client=client)

    @patch("knowledge_base.services.definitions.time.sleep")
    def test_retries_rate_limit_but_not_rejected_request(self, sleep):
        client = Mock()
        client.models.generate_content.side_effect = [
            errors.APIError(429, {}),
            SimpleNamespace(parsed=DefinitionReply(can_define=True, definition="A simple definition."), text=None),
        ]
        self.assertEqual(define_term("term", "answer", client=client), "A simple definition.")
        sleep.assert_called_once_with(1)
        client.models.generate_content.reset_mock()
        client.models.generate_content.side_effect = errors.APIError(400, {})
        with self.assertRaisesRegex(RuntimeError, "rejected"):
            define_term("term", "answer", client=client)
        self.assertEqual(client.models.generate_content.call_count, 1)


class DefinitionViewTests(SimpleTestCase):
    def setUp(self):
        self.answer = "Postural hypotension can cause dizziness [1]."
        self.token = signing.dumps({"answer": self.answer}, salt=DEFINITION_SALT)
        self.factory = RequestFactory()

    def request(self, term="hypotension", token=None):
        body = json.dumps({"term": term, "token": token or self.token})
        return self.factory.post("/api/define/", body, content_type="application/json")

    @patch("knowledge_base.views.define_term", return_value="A blood pressure drop when standing.")
    def test_accepts_only_text_from_signed_answer(self, define):
        response = define_selected_term(self.request(term="hypotension"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(json.loads(response.content)["definition"], "A blood pressure drop when standing.")
        define.assert_called_once_with("hypotension", self.answer)
        for term in ("unknown term", "x" * 101, "1", " "):
            self.assertEqual(define_selected_term(self.request(term=term)).status_code, 400)
        self.assertEqual(define.call_count, 1)

    def test_rejects_tampered_or_expired_token(self):
        self.assertEqual(define_selected_term(self.request(token=self.token + "bad")).status_code, 400)
        with patch("knowledge_base.views.signing.loads", side_effect=signing.SignatureExpired("old")):
            self.assertEqual(define_selected_term(self.request()).status_code, 400)

    @patch("knowledge_base.views.define_term", side_effect=RuntimeError("secret provider detail"))
    def test_provider_error_is_generic(self, _):
        with self.assertLogs("knowledge_base.views", "ERROR"):
            response = define_selected_term(self.request())
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("secret provider detail", response.content.decode())

    def test_csrf_is_enforced(self):
        client = Client(enforce_csrf_checks=True)
        response = client.post("/api/define/", json.dumps({"term": "hypotension", "token": self.token}),
                               content_type="application/json")
        self.assertEqual(response.status_code, 403)

    @patch("knowledge_base.views.UsageLog.objects.create")
    @patch("knowledge_base.views.answer_question")
    def test_ask_page_exposes_selection_control_only_for_answer(self, answer, _):
        answer.return_value = {"answer": self.answer, "answered": True, "sources": []}
        request = self.factory.post("/", {"question": "What is postural hypotension?"})
        request.user = SimpleNamespace(is_authenticated=False, is_staff=False)
        response = ask(request)
        self.assertContains(response, "Define selected text")
        self.assertContains(response, 'data-definition-url="/api/define/"')
        self.assertContains(response, "knowledge_base/definitions.js")
        answer.return_value = {"answer": "No answer found.", "answered": False, "sources": []}
        self.assertNotContains(ask(request), "Define selected text")
