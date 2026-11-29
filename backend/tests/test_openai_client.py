import json
import os
import unittest
from unittest.mock import patch

import httpx
from openai import OpenAI

from app.core.config import OpenAIConfigurationError
from app.services.openai_client import OpenAIRequestError, generate_text


TEST_ENV = {"OPENAI_API_KEY": "fake-test-key", "OPENAI_MODEL": "test-model"}


def stub_openai(handler):
    def build_client(**options):
        return OpenAI(**options, http_client=httpx.Client(transport=httpx.MockTransport(handler)))

    return patch("app.services.openai_client.OpenAI", side_effect=build_client)


def text_response(text, *, status="completed"):
    return httpx.Response(200, json={
        "id": "resp_test",
        "object": "response",
        "status": status,
        "output": [{
            "id": "msg_test",
            "type": "message",
            "role": "assistant",
            "status": status,
            "content": [{"type": "output_text", "text": text, "annotations": []}],
        }],
    })


class OpenAIClientTests(unittest.TestCase):
    def test_sends_configured_request_and_returns_response_text(self):
        def handle(request):
            self.assertEqual(request.method, "POST")
            self.assertEqual(str(request.url), "https://api.openai.com/v1/responses")
            self.assertEqual(request.headers["Authorization"], "Bearer fake-test-key")
            self.assertEqual(json.loads(request.content), {
                "model": "test-model",
                "input": "Say hello.",
                "instructions": "Be brief.",
                "max_output_tokens": 1024,
                "store": False,
            })
            return text_response(" Hello! ")

        with patch.dict(os.environ, TEST_ENV, clear=True), stub_openai(handle):
            self.assertEqual(generate_text("Say hello.", instructions="Be brief."), "Hello!")

    def test_missing_settings_fail_before_creating_a_client(self):
        cases = (
            ({"OPENAI_MODEL": "test-model", "OPENAI_API_KEY": " "}, "OPENAI_API_KEY"),
            ({"OPENAI_API_KEY": "fake-test-key"}, "OPENAI_MODEL"),
        )
        for environment, missing in cases:
            with self.subTest(missing=missing), patch.dict(os.environ, environment, clear=True):
                with patch("app.services.openai_client.OpenAI") as client:
                    with self.assertRaisesRegex(OpenAIConfigurationError, missing):
                        generate_text("Say hello.")
                    client.assert_not_called()

    def test_authentication_failure_does_not_expose_key(self):
        def handle(request):
            return httpx.Response(401, json={"error": {"message": "Invalid key fake-test-key"}})

        with patch.dict(os.environ, TEST_ENV, clear=True), stub_openai(handle):
            with self.assertRaisesRegex(OpenAIRequestError, "Check OPENAI_API_KEY") as error:
                generate_text("Say hello.")
        self.assertNotIn("fake-test-key", str(error.exception))

    def test_rejects_incomplete_and_empty_responses(self):
        cases = (
            ("incomplete", "Partial text", "did not complete"),
            ("completed", " ", "returned no text"),
        )
        for status, text, message in cases:
            with self.subTest(status=status), patch.dict(os.environ, TEST_ENV, clear=True):
                with stub_openai(lambda request: text_response(text, status=status)):
                    with self.assertRaisesRegex(OpenAIRequestError, message):
                        generate_text("Say hello.")
