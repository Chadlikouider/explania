"""Regression tests for search and model-chat behavior."""
import unittest
from unittest.mock import MagicMock, patch

import httpx
from fastapi import HTTPException

from app.routers.papers import ask_paper
from app.schemas import PaperQuestion, SearchMode
from app.services import arxiv, llm


ATOM_FEED = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <id>http://arxiv.org/abs/2301.00001v2</id>
    <title>Graph Neural Networks for Molecules</title>
    <summary>A useful abstract.</summary>
    <published>2023-01-01T00:00:00Z</published>
    <author><name>Ada Researcher</name></author>
    <category term="cs.LG" />
    <link href="https://arxiv.org/pdf/2301.00001v2" type="application/pdf" />
  </entry>
</feed>"""


class SearchTests(unittest.TestCase):
    def test_plain_keywords_are_joined_with_and(self):
        self.assertEqual(
            arxiv.build_search_query("graph neural networks"),
            "all:graph AND all:neural AND all:networks",
        )

    def test_natural_language_filler_is_removed(self):
        self.assertEqual(
            arxiv.build_search_query("papers about diffusion models"),
            "all:diffusion AND all:models",
        )

    def test_advanced_arxiv_query_is_preserved(self):
        query = "cat:cs.AI AND all:agents"
        self.assertEqual(arxiv.build_search_query(query), query)

    @patch("app.services.arxiv.call_openrouter", side_effect=HTTPException(503, "offline"))
    def test_semantic_expansion_has_local_fallback(self, _call):
        self.assertEqual(arxiv.expand_query_semantic("papers about AI agents"), "papers about AI agents")

    @patch("app.services.arxiv._http_session")
    def test_search_parses_atom_and_sends_correct_query(self, session_factory):
        response = MagicMock(status_code=200, text=ATOM_FEED)
        response.raise_for_status.return_value = None
        session = session_factory.return_value.__enter__.return_value
        session.get.return_value = response

        results = arxiv.search("graph neural networks", max_results=1)

        self.assertEqual(results[0]["arxiv_id"], "2301.00001")
        self.assertEqual(results[0]["authors"], ["Ada Researcher"])
        sent_params = session.get.call_args.kwargs["params"]
        self.assertEqual(sent_params["search_query"], "all:graph AND all:neural AND all:networks")


class ChatTests(unittest.TestCase):
    @patch.object(llm.config, "OPENROUTER_API_KEY", "test-key")
    @patch("app.services.llm.httpx.Client")
    def test_selected_model_and_parameters_are_sent(self, client_class):
        response = httpx.Response(
            200,
            json={"choices": [{"message": {"content": "Answer"}}]},
            request=httpx.Request("POST", "https://openrouter.ai/api/v1/chat/completions"),
        )
        client = client_class.return_value.__enter__.return_value
        client.post.return_value = response

        answer = llm.call_openrouter(
            [{"role": "user", "content": "Question"}],
            model="openai/gpt-4o",
            temperature=0.1,
            max_tokens=50,
        )

        self.assertEqual(answer, "Answer")
        payload = client.post.call_args.kwargs["json"]
        self.assertEqual(payload["model"], "openai/gpt-4o")
        self.assertEqual(payload["temperature"], 0.1)
        self.assertEqual(payload["max_tokens"], 50)

    @patch.object(llm.config, "OPENROUTER_API_KEY", "bad-key")
    @patch("app.services.llm.httpx.Client")
    def test_bad_credentials_return_actionable_error(self, client_class):
        response = httpx.Response(
            401,
            json={"error": {"message": "User not found"}},
            request=httpx.Request("POST", "https://openrouter.ai/api/v1/chat/completions"),
        )
        client_class.return_value.__enter__.return_value.post.return_value = response

        with self.assertRaises(HTTPException) as raised:
            llm.call_openrouter([{"role": "user", "content": "Question"}])

        self.assertEqual(raised.exception.status_code, 503)
        self.assertIn("OPENROUTER_API_KEY", raised.exception.detail)

    @patch("app.routers.papers.call_openrouter", return_value="Second answer")
    def test_chat_passes_history_mode_and_selected_model(self, call):
        payload = PaperQuestion(
            question="Follow up",
            model="google/gemini-2.5-flash",
            mode="precise",
            history=[
                {"role": "user", "content": "First question"},
                {"role": "assistant", "content": "First answer"},
            ],
        )

        result = ask_paper(payload, db=MagicMock())

        self.assertEqual(result["model"], "google/gemini-2.5-flash")
        messages = call.call_args.args[0]
        self.assertEqual([message["role"] for message in messages], ["system", "user", "assistant", "user"])
        self.assertEqual(call.call_args.kwargs["temperature"], 0.1)


if __name__ == "__main__":
    unittest.main()
