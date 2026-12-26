import unittest
from unittest import mock

import webhook_server


class WebhookAuthTests(unittest.TestCase):
    def setUp(self):
        self.client = webhook_server.app.test_client()

    def test_closed_without_configured_secret(self):
        with mock.patch.multiple(webhook_server, WEBHOOK_SECRET="", TELEGRAM_WEBHOOK_SECRET=""), \
                mock.patch.object(webhook_server, "invia_telegram") as send:
            self.assertEqual(self.client.post("/webhook", json={"secret": ""}).status_code, 401)
            self.assertEqual(self.client.post("/telegram-webhook", json={}).status_code, 401)
            send.assert_not_called()

    def test_correct_secret_is_accepted(self):
        with mock.patch.multiple(webhook_server, WEBHOOK_SECRET="a", TELEGRAM_WEBHOOK_SECRET="b"), \
                mock.patch.object(webhook_server, "invia_telegram"):
            self.assertEqual(self.client.post("/webhook", json={"secret": "a"}).status_code, 200)
            ok = self.client.post("/telegram-webhook", json={},
                                  headers={"X-Telegram-Bot-Api-Secret-Token": "b"})
            self.assertEqual(ok.status_code, 200)


if __name__ == "__main__":
    unittest.main()
