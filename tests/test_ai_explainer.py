import unittest
from unittest.mock import Mock, patch

import requests

import ai_explainer


class AiExplainerTests(unittest.TestCase):
    @patch("ai_explainer.requests.post")
    def test_uses_deepseek_when_gemini_fails(self, post):
        deepseek_response = Mock()
        deepseek_response.json.return_value = {
            "choices": [{"message": {"content": "Backup explanation"}}]
        }
        post.side_effect = [requests.Timeout("Gemini unavailable"), deepseek_response]

        with (
            patch.object(ai_explainer, "API_KEY", "gemini-test-key"),
            patch.object(ai_explainer, "DEEPSEEK_API_KEY", "deepseek-test-key"),
        ):
            result = ai_explainer.explain("BTC-USD\nBias: BUY")

        self.assertEqual(result, "Backup explanation")
        self.assertEqual(post.call_count, 2)
        self.assertEqual(
            post.call_args.kwargs["headers"]["Authorization"],
            "Bearer deepseek-test-key",
        )

    @patch("ai_explainer.requests.post")
    def test_does_not_call_deepseek_when_gemini_succeeds(self, post):
        gemini_response = Mock()
        gemini_response.json.return_value = {
            "candidates": [
                {"content": {"parts": [{"text": "Gemini explanation"}]}}
            ]
        }
        post.return_value = gemini_response

        with (
            patch.object(ai_explainer, "API_KEY", "gemini-test-key"),
            patch.object(ai_explainer, "DEEPSEEK_API_KEY", "deepseek-test-key"),
        ):
            result = ai_explainer.explain("BTC-USD\nBias: BUY")

        self.assertEqual(result, "Gemini explanation")
        self.assertEqual(post.call_count, 1)


if __name__ == "__main__":
    unittest.main()
