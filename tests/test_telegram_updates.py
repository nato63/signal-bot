import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import Mock, patch

import main


class TelegramUpdateTests(unittest.TestCase):
    @patch("main.time.sleep")
    @patch("main.requests.get")
    def test_reports_telegram_polling_errors(self, get, sleep):
        response = Mock()
        response.ok = False
        response.status_code = 409
        response.json.return_value = {
            "ok": False,
            "description": "Conflict: another getUpdates request is active",
        }
        get.return_value = response
        output = StringIO()

        with redirect_stdout(output):
            updates = main.get_updates(timeout=0)

        self.assertEqual(updates, [])
        self.assertIn("another getUpdates request is active", output.getvalue())
        sleep.assert_called_once_with(5)

    @patch("main.requests.get")
    def test_returns_updates_from_successful_response(self, get):
        response = Mock()
        response.ok = True
        response.json.return_value = {"ok": True, "result": [{"update_id": 1}]}
        get.return_value = response

        self.assertEqual(
            main.get_updates(offset=1, timeout=0), [{"update_id": 1}]
        )


if __name__ == "__main__":
    unittest.main()
