
from html import unescape
from unittest.mock import patch

from django.test import Client, SimpleTestCase

from .views import (
    meaningful_words,
    has_keyword_overlap,
    prepare_production_matches,
    prepare_offline_matches,
)


def make_production_result(
    content="The campus library closes at 8 PM.",
    similarity=0.85,
    document_id=1,
    title="sample_handbook.txt",
):
    return {
        "chunk_id": 1,
        "document_id": document_id,
        "document_title": title,
        "page_number": 1,
        "content": content,
        "distance": 1.0 - similarity,
        "similarity": similarity,
    }


class KeywordMatchingTests(SimpleTestCase):
    """Test keyword-based relevance checks."""

    def test_removes_common_stop_words(self):
        words = meaningful_words(
            "What is the campus library?"
        )

        self.assertIn("campu", words)
        self.assertIn("library", words)
        self.assertNotIn("what", words)
        self.assertNotIn("the", words)

    def test_detects_matching_keywords(self):
        self.assertTrue(
            has_keyword_overlap(
                "What time does the library close?",
                "The campus library closes at 8 PM.",
            )
        )

    def test_rejects_unrelated_keywords(self):
        self.assertFalse(
            has_keyword_overlap(
                "What is the weather in London?",
                "The campus library closes at 8 PM.",
            )
        )


class ProductionRetrievalTests(SimpleTestCase):
    """Test filtering and deduplication of Supabase results."""

    def test_accepts_relevant_production_result(self):
        results = [make_production_result()]

        matches = prepare_production_matches(results)

        self.assertEqual(len(matches), 1)
        self.assertEqual(
            matches[0]["text"],
            "The campus library closes at 8 PM.",
        )

    def test_rejects_low_similarity_result(self):
        results = [
            make_production_result(similarity=0.20)
        ]

        matches = prepare_production_matches(results)

        self.assertEqual(matches, [])

    def test_removes_duplicate_passages(self):
        results = [
            make_production_result(
                content="The campus library closes at 8 PM.",
                document_id=1,
            ),
            make_production_result(
                content="  The campus library closes at 8 PM.  ",
                document_id=2,
                title="duplicate.txt",
            ),
        ]

        matches = prepare_production_matches(results)

        self.assertEqual(len(matches), 1)

    def test_preserves_source_information(self):
        results = [make_production_result()]

        matches = prepare_production_matches(results)

        self.assertEqual(
            matches[0]["document_title"],
            "sample_handbook.txt",
        )
        self.assertEqual(
            matches[0]["page_number"],
            1,
        )


class OfflineRetrievalTests(SimpleTestCase):
    """Test local fallback retrieval filtering."""

    def test_accepts_matching_passage(self):
        results = [
            {
                "text": "The campus library closes at 8 PM.",
                "similarity": 0.80,
            }
        ]

        matches = prepare_offline_matches(
            "What time does the library close?",
            results,
        )

        self.assertEqual(len(matches), 1)

    def test_rejects_unrelated_passage(self):
        results = [
            {
                "text": "The campus library closes at 8 PM.",
                "similarity": 0.80,
            }
        ]

        matches = prepare_offline_matches(
            "What is the weather in London?",
            results,
        )

        self.assertEqual(matches, [])


class ChatViewTests(SimpleTestCase):
    """Test chatbot request handling without external API calls."""

    def setUp(self):
        self.client = Client()

    def test_chat_page_loads(self):
        with patch(
            "chatbot.views.get_rag_mode",
            return_value="sarvam",
        ):
            response = self.client.get("/chat/")

        self.assertEqual(response.status_code, 200)

    def test_rejects_empty_question(self):
        with patch(
            "chatbot.views.get_rag_mode",
            return_value="sarvam",
        ):
            response = self.client.post(
                "/chat/",
                {"question": "   "},
            )

        self.assertContains(
            response,
            "Please enter a question.",
        )

    def test_rejects_question_over_500_characters(self):
        with patch(
            "chatbot.views.get_rag_mode",
            return_value="sarvam",
        ):
            response = self.client.post(
                "/chat/",
                {"question": "a" * 501},
            )

        self.assertContains(
            response,
            "500 characters or fewer",
        )

    def test_returns_grounded_answer(self):
        query_vector = [0.0] * 768

        retrieved_results = [
            make_production_result()
        ]

        with (
            patch(
                "chatbot.views.get_rag_mode",
                return_value="sarvam",
            ),
            patch(
                "rag.embeddings.embed_query",
                return_value=query_vector,
            ) as mock_embedding,
            patch(
                "rag.supabase_store.search_chunks",
                return_value=retrieved_results,
            ) as mock_search,
            patch(
                "rag.generation.generate_answer",
                return_value="The campus library closes at 8 PM.",
            ) as mock_generation,
        ):
            response = self.client.post(
                "/chat/",
                {"question": "What time does the library close?"},
            )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.context["answer"],
            "The campus library closes at 8 PM.",
        )

        mock_embedding.assert_called_once()
        mock_search.assert_called_once()
        mock_generation.assert_called_once()

    # IMPORTANT: This method is directly inside ChatViewTests.
    # It must have exactly four spaces before def.

    def test_refuses_when_no_relevant_documents_exist(self):
        query_vector = [0.0] * 768

        with (
            patch(
                "chatbot.views.get_rag_mode",
                return_value="sarvam",
            ),
            patch(
                "rag.embeddings.embed_query",
                return_value=query_vector,
            ),
            patch(
                "rag.supabase_store.search_chunks",
                return_value=[],
            ),
            patch(
                "rag.generation.generate_answer",
            ) as mock_generation,
        ):
            response = self.client.post(
                "/chat/",
                {"question": "What is the weather in London?"},
            )

        page_content = unescape(
            response.content.decode("utf-8")
        )

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            "I couldn't find sufficiently relevant",
            page_content,
        )

        mock_generation.assert_not_called()

    def test_does_not_expose_exception_message(self):
        secret_like_value = "VERY_SECRET_TEST_VALUE"

        with (
            patch(
                "chatbot.views.get_rag_mode",
                return_value="sarvam",
            ),
            patch(
                "rag.embeddings.embed_query",
                side_effect=RuntimeError(
                    f"Authorization Bearer {secret_like_value}"
                ),
            ),
            self.assertLogs(
                "chatbot.views",
                level="ERROR",
            ) as captured_logs,
        ):
            response = self.client.post(
                "/chat/",
                {"question": "What time does the library close?"},
            )

        log_output = "\n".join(captured_logs.output)

        self.assertEqual(response.status_code, 200)

        self.assertNotIn(
            secret_like_value,
            log_output,
        )

        self.assertNotIn(
            secret_like_value,
            response.content.decode(),
        )
