import json
from types import SimpleNamespace
from unittest.mock import patch

from django.test import Client, RequestFactory, SimpleTestCase

from knowledge_base.views import ask


SOURCE = {
    "number": 1, "document_id": 3, "title": "Dehydration", "publisher": "MedlinePlus",
    "source_url": "https://medlineplus.gov/dehydration.html", "source_kind": "web",
    "page_start": 1, "page_end": 1, "chunk_id": 9, "text": "Drink fluids often.", "similarity_score": 0.81,
}


@patch("knowledge_base.views.UsageLog.objects.create")
@patch("knowledge_base.views.answer_question")
class SaveAnswerOnAskPageTests(SimpleTestCase):
    def ask(self):
        request = RequestFactory().post("/", {"question": "How do I stay hydrated?"})
        request.user = SimpleNamespace(is_authenticated=False, is_staff=False)
        return ask(request)

    def test_answered_question_can_be_saved_with_its_sources(self, answer, _):
        answer.return_value = {"question": "How do I stay hydrated?", "answer": "Drink fluids often [1].",
                               "answered": True, "sources": [SOURCE]}
        response = self.ask()
        self.assertContains(response, 'id="save-answer"')
        self.assertContains(response, "knowledge_base/saved_answers.js")
        html = response.content.decode()
        start = html.index('<script id="answer-data" type="application/json">') + len('<script id="answer-data" type="application/json">')
        embedded = json.loads(html[start:html.index("</script>", start)])
        self.assertEqual(embedded["question"], "How do I stay hydrated?")
        self.assertEqual(embedded["answer"], "Drink fluids often [1].")
        self.assertEqual(embedded["sources"], [SOURCE])

    def test_not_found_answer_cannot_be_saved(self, answer, _):
        answer.return_value = {"question": "q", "answer": "No answer found.", "answered": False, "sources": []}
        response = self.ask()
        self.assertNotContains(response, 'id="save-answer"')
        self.assertNotContains(response, "answer-data")
        self.assertNotContains(response, "saved_answers.js")

    def test_embedded_answer_cannot_break_out_of_its_script_tag(self, answer, _):
        answer.return_value = {"question": "q", "answer": "</script><script>alert(1)</script> [1]",
                               "answered": True, "sources": [SOURCE]}
        self.assertNotContains(self.ask(), "<script>alert(1)")


class SavedAnswersPageTests(SimpleTestCase):
    def test_page_is_public_and_explains_where_answers_are_kept(self):
        response = Client().get("/saved/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "<h1>Saved answers</h1>", html=True)
        self.assertContains(response, "kept only in this web browser on this device")
        self.assertContains(response, 'id="saved-list"')
        self.assertContains(response, "knowledge_base/saved_answers.js")

    def test_only_get_is_allowed(self):
        self.assertEqual(Client().post("/saved/").status_code, 405)

    def test_header_links_to_saved_answers(self):
        self.assertContains(Client().get("/saved/"), '<a href="/saved/">Saved answers</a>', html=True)
