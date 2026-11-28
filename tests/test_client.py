"""Offline tests: the HTTP layer is replaced by a fake session, so no key and no credits are used."""
import os
import unittest
from unittest import mock

import requests

from sociallens import (
    AccountBusyError,
    APIConnectionError,
    APIError,
    AuthenticationError,
    InsufficientCreditsError,
    NotAvailableError,
    RateLimitError,
    SocialLens,
    SourceUnavailableError,
)


class FakeResponse:
    def __init__(self, status_code, body=None, headers=None, text=None):
        self.status_code = status_code
        self._body = body
        self.headers = headers or {}
        self._text = text

    def json(self):
        if self._body is None:
            raise ValueError("not json")
        return self._body


class FakeSession:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def get(self, url, params=None, headers=None, timeout=None):
        self.calls.append({"url": url, "params": params, "headers": headers, "timeout": timeout})
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


PROFILE = {
    "exists": True, "username": "nasa", "platform": "instagram", "private": False,
    "followers": 104237805, "followers_rounded": 104237805, "is_exact": True,
    "fetched_at": "2026-11-24T19:35:58Z", "credits": {"source": "paid", "charged": 1, "balance": 7999},
}


def client_with(*responses, **kwargs):
    session = FakeSession(*responses)
    return SocialLens("YOUR_API_KEY", session=session, **kwargs), session


class ClientTests(unittest.TestCase):
    def test_profile_sends_the_documented_request(self):
        client, session = client_with(FakeResponse(200, PROFILE))
        data = client.profile("instagram", "nasa")
        self.assertEqual(data["followers"], 104237805)
        call = session.calls[0]
        self.assertEqual(call["url"], "https://api.sociallens.dev/v1/profile")
        self.assertEqual(call["params"], {"platform": "instagram", "username": "nasa"})
        self.assertEqual(call["headers"]["Authorization"], "Bearer YOUR_API_KEY")

    def test_optional_parameters(self):
        client, session = client_with(FakeResponse(200, PROFILE), FakeResponse(200, {"exists": True}),
                                      FakeResponse(200, {"exists": True}), FakeResponse(200, {"exists": True}))
        client.profile("linkedin", "shopify", type="company", fresh=True, cache_max_age="1d")
        self.assertEqual(session.calls[0]["params"], {
            "platform": "linkedin", "username": "shopify", "type": "company", "fresh": 1, "cache_max_age": "1d"})
        client.profile_posts("tiktok", "nasa", limit=5)
        self.assertEqual(session.calls[1]["url"], "https://api.sociallens.dev/v1/profile-posts")
        self.assertEqual(session.calls[1]["params"], {"platform": "tiktok", "username": "nasa", "limit": 5})
        client.post_comments("reddit", "https://www.reddit.com/r/science/comments/abc/x/", limit=20)
        self.assertEqual(session.calls[2]["url"], "https://api.sociallens.dev/v1/post-comments")
        client.followers("nasa", cursor="abc")
        self.assertEqual(session.calls[3]["url"], "https://api.sociallens.dev/v1/followers")
        self.assertEqual(session.calls[3]["params"], {"platform": "tiktok", "username": "nasa", "cursor": "abc"})

    def test_post_following_and_ping_paths(self):
        client, session = client_with(FakeResponse(200, {"exists": True}), FakeResponse(200, {"exists": True}),
                                      FakeResponse(200, {"ok": True, "user_id": 1}))
        client.post("tiktok", "https://www.tiktok.com/@tiktok/video/7106594312292453675")
        client.following("nasa")
        self.assertTrue(client.ping()["ok"])
        self.assertEqual([c["url"].rsplit("/", 1)[1] for c in session.calls], ["post", "following", "ping"])
        self.assertEqual(session.calls[0]["params"]["url"], "https://www.tiktok.com/@tiktok/video/7106594312292453675")

    def test_exists_false_is_a_result_not_an_error(self):
        client, _ = client_with(FakeResponse(200, {"exists": False, "username": "nope", "platform": "tiktok"}))
        self.assertFalse(client.profile("tiktok", "nope")["exists"])

    def test_invalid_key(self):
        client, _ = client_with(FakeResponse(401, {"error": "invalid_token", "message": "API key missing, invalid or revoked."}))
        with self.assertRaises(AuthenticationError) as ctx:
            client.ping()
        self.assertEqual(ctx.exception.status, 401)
        self.assertEqual(ctx.exception.code, "invalid_token")

    def test_no_credits_and_not_available(self):
        client, _ = client_with(FakeResponse(402, {"error": "no_credits", "message": "No credits left."}),
                                FakeResponse(501, {"error": "platform_not_available", "message": "Not available."}))
        with self.assertRaises(InsufficientCreditsError):
            client.profile("tiktok", "nasa")
        with self.assertRaises(NotAvailableError):
            client.followers("nasa", platform="instagram")

    def test_rate_limit_is_retried_using_retry_after(self):
        client, session = client_with(
            FakeResponse(429, {"error": "rate_limited", "message": "Too many requests.", "retry_after": 7},
                         headers={"Retry-After": "7"}),
            FakeResponse(200, PROFILE))
        with mock.patch("sociallens.client.time.sleep") as sleep:
            data = client.profile("instagram", "nasa")
        self.assertTrue(data["exists"])
        self.assertEqual(len(session.calls), 2)
        sleep.assert_called_once_with(7.0)

    def test_source_unavailable_after_retries(self):
        down = FakeResponse(503, {"error": "source_unavailable", "message": "Source unavailable right now."},
                            headers={"Retry-After": "30"})
        client, session = client_with(down, down, down)
        with mock.patch("sociallens.client.time.sleep") as sleep:
            with self.assertRaises(SourceUnavailableError) as ctx:
                client.profile("instagram", "nasa")
        self.assertEqual(len(session.calls), 3)
        self.assertEqual(sleep.call_count, 2)
        self.assertEqual(ctx.exception.retry_after, 30.0)

    def test_account_busy_without_retries(self):
        client, session = client_with(FakeResponse(409, {"error": "account_busy", "message": "Busy."}), max_retries=0)
        with self.assertRaises(AccountBusyError):
            client.profile("instagram", "nasa")
        self.assertEqual(len(session.calls), 1)

    def test_rate_limit_error_class(self):
        client, _ = client_with(FakeResponse(429, {"error": "rate_limited", "message": "Too many."}), max_retries=0)
        with self.assertRaises(RateLimitError):
            client.profile("instagram", "nasa")

    def test_network_error_is_not_retried(self):
        client, session = client_with(requests.ConnectionError("boom"))
        with self.assertRaises(APIConnectionError):
            client.profile("instagram", "nasa")
        self.assertEqual(len(session.calls), 1)

    def test_non_json_error_body(self):
        client, _ = client_with(FakeResponse(500, None, text="<html>error</html>"))
        with self.assertRaises(APIError) as ctx:
            client.profile("instagram", "nasa")
        self.assertEqual(ctx.exception.status, 500)
        self.assertIsNone(ctx.exception.code)

    def test_missing_key(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ValueError):
                SocialLens()

    def test_key_from_environment(self):
        with mock.patch.dict(os.environ, {"SOCIALLENS_API_KEY": "YOUR_API_KEY"}, clear=True):
            client = SocialLens(session=FakeSession())
        self.assertEqual(client._headers["Authorization"], "Bearer YOUR_API_KEY")
        self.assertNotIn("YOUR_API_KEY", repr(client))


if __name__ == "__main__":
    unittest.main()
