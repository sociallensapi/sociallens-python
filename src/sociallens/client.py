"""Client for the SocialLens API. Reference: https://sociallens.dev/docs"""
from __future__ import annotations

import os
import time
from typing import Any, Dict, Optional

import requests

from ._version import __version__
from .errors import RETRYABLE_STATUSES, STATUS_TO_ERROR, APIConnectionError, APIError

DEFAULT_BASE_URL = "https://api.sociallens.dev"

#: Values accepted by the ``platform`` parameter on /v1/profile. The 8 newest networks
#: (telegram onward) support the profile endpoint only.
PLATFORMS = (
    "tiktok", "instagram", "youtube", "facebook", "x", "reddit", "linkedin", "threads", "pinterest",
    "telegram", "bluesky", "truthsocial", "cosmos", "soundcloud", "kwai", "github", "spotify",
)

#: The 9 original networks, which also support the richer post, comment and list endpoints.
CORE_PLATFORMS = ("tiktok", "instagram", "youtube", "facebook", "x", "reddit", "linkedin", "threads", "pinterest")

#: Which platforms each method supports. For reference: the client does not block a call,
#: the API answers 501 platform_not_available (never charged) when a platform is not offered.
COVERAGE = {
    "profile": PLATFORMS,
    "profiles": ("tiktok", "instagram", "youtube", "x", "facebook", "threads", "pinterest"),
    "post": ("tiktok", "instagram", "youtube", "facebook", "x", "reddit", "threads", "pinterest"),
    "profile_posts": CORE_PLATFORMS,
    "post_comments": ("tiktok", "instagram", "youtube", "facebook", "reddit"),
    "followers": ("tiktok",),
    "following": ("tiktok",),
    "search": ("tiktok", "instagram", "threads", "youtube", "x", "reddit"),
    "post_transcript": ("youtube", "tiktok", "instagram", "x", "reddit", "facebook", "rumble"),
    "demographics": ("tiktok",),
    "emails": ("instagram", "tiktok", "youtube", "x", "facebook"),
    "ads_search": ("facebook", "linkedin", "tiktok", "google"),
}

#: Values accepted by ``cache_max_age``.
CACHE_MAX_AGE = ("1d", "3d", "7d", "14d", "30d")

_DEFAULT_RETRY_DELAY = {409: 2.0, 429: 5.0, 503: 30.0}


class SocialLens:
    """Reads public social media data through the SocialLens API.

    Every method returns the JSON body of the API as a ``dict``, unchanged.
    A 200 answer is not always a profile with data: check ``exists`` (and ``private``
    on profiles) before reading counters.

    Args:
        api_key: your key (``sk_live_...``). When omitted, the ``SOCIALLENS_API_KEY``
            environment variable is used.
        base_url: API origin. Change it only for testing.
        timeout: seconds to wait for one HTTP answer.
        max_retries: how many times to retry a 409, 429 or 503. Those statuses are
            never charged. Network errors and timeouts are not retried.
        max_retry_delay: upper bound, in seconds, for one wait between retries.
        session: a ``requests.Session`` to reuse, for example to set proxies.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = 60.0,
        max_retries: int = 2,
        max_retry_delay: float = 60.0,
        session: Optional[requests.Session] = None,
    ) -> None:
        api_key = api_key or os.environ.get("SOCIALLENS_API_KEY") or os.environ.get("SOCIALLENS_KEY")
        if not api_key:
            raise ValueError(
                "No API key. Pass api_key or set SOCIALLENS_API_KEY. "
                "Get a free key at https://sociallens.dev/register"
            )
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.max_retries = max(0, int(max_retries))
        self.max_retry_delay = max_retry_delay
        self._session = session or requests.Session()
        self._headers = {
            "Authorization": f"Bearer {api_key}",
            "Accept": "application/json",
            "User-Agent": f"sociallens-python/{__version__}",
        }

    def __repr__(self) -> str:
        return f"SocialLens(base_url={self.base_url!r})"

    # ------------------------------------------------------------------ endpoints

    def ping(self) -> Dict[str, Any]:
        """GET /v1/ping. Checks the key. Free. Returns ``{"ok": True, "user_id": ...}``."""
        return self._request("ping", {})

    def profile(
        self,
        platform: str,
        username: str,
        *,
        type: Optional[str] = None,
        fresh: bool = False,
        cache_max_age: Optional[str] = None,
    ) -> Dict[str, Any]:
        """GET /v1/profile. One public profile. All 17 platforms (the 8 newest are profile only).

        Args:
            platform: one of ``PLATFORMS``.
            username: the public handle, with or without ``@``. A subreddit name on Reddit.
                A full URL is accepted for Facebook and LinkedIn.
            type: LinkedIn only: ``"company"`` (default) or ``"person"`` when ``username``
                is a name and not a URL.
            fresh: skip the short read cache.
            cache_max_age: ``"1d"``, ``"3d"``, ``"7d"``, ``"14d"`` or ``"30d"``. Lets the
                source answer from its own stored copy.
        """
        return self._request("profile", {
            "platform": platform,
            "username": username,
            "type": type,
            "fresh": 1 if fresh else None,
            "cache_max_age": cache_max_age,
        })

    def profiles(
        self,
        platform: str,
        usernames,
        *,
        fresh: bool = False,
        cache_max_age: Optional[str] = None,
    ) -> Dict[str, Any]:
        """POST /v1/profiles. Read up to 25 public profiles in one call.

        One platform per call: tiktok, instagram, youtube, x, facebook, threads, pinterest.

        Args:
            platform: the network every handle in ``usernames`` belongs to.
            usernames: 1 to 25 handles, with or without ``@``. A list of strings, or a
                single string separated by commas, spaces, semicolons or newlines.
                Duplicates are removed and the list is capped at 25 by the API.
            fresh: skip the short read cache.
            cache_max_age: ``"1d"``, ``"3d"``, ``"7d"``, ``"14d"`` or ``"30d"``.

        You are charged one credit per profile actually returned. Handles that do not
        exist and source errors are never charged. If the balance runs out partway
        through, the call stops and ``stopped_reason`` is set; the body is still HTTP 200,
        so read ``stopped_reason`` rather than relying on an exception for no-credits here.

        Returns the batch body: ``platform``, ``requested``, ``results`` (each item has a
        ``status`` of ok, not_found or error; an ok item carries the full profile fields),
        ``summary``, ``credits``, ``stopped_reason`` and ``fetched_at``.
        """
        handles = usernames if isinstance(usernames, str) else list(usernames)
        body: Dict[str, Any] = {"platform": platform, "usernames": handles}
        if fresh:
            body["fresh"] = 1
        if cache_max_age is not None:
            body["cache_max_age"] = cache_max_age
        return self._request("profiles", {}, method="POST", json_body=body)

    def post(
        self,
        platform: str,
        url: str,
        *,
        fresh: bool = False,
        cache_max_age: Optional[str] = None,
    ) -> Dict[str, Any]:
        """GET /v1/post. One public post or video by URL. All platforms except LinkedIn."""
        return self._request("post", {
            "platform": platform,
            "url": url,
            "fresh": 1 if fresh else None,
            "cache_max_age": cache_max_age,
        })

    def profile_posts(
        self,
        platform: str,
        username: str,
        *,
        limit: Optional[int] = None,
        fresh: bool = False,
        cache_max_age: Optional[str] = None,
    ) -> Dict[str, Any]:
        """GET /v1/profile-posts. One page of the recent posts of a profile. The 9 core networks.

        ``limit`` goes from 1 to 50 (default 10) and only trims the page.
        """
        return self._request("profile-posts", {
            "platform": platform,
            "username": username,
            "limit": limit,
            "fresh": 1 if fresh else None,
            "cache_max_age": cache_max_age,
        })

    def post_comments(
        self,
        platform: str,
        url: str,
        *,
        limit: Optional[int] = None,
        fresh: bool = False,
        cache_max_age: Optional[str] = None,
    ) -> Dict[str, Any]:
        """GET /v1/post-comments. One page of the comments of a post.

        TikTok, Instagram, YouTube, Facebook and Reddit. ``limit`` goes from 1 to 100
        (default 20) and only trims the page.
        """
        return self._request("post-comments", {
            "platform": platform,
            "url": url,
            "limit": limit,
            "fresh": 1 if fresh else None,
            "cache_max_age": cache_max_age,
        })

    def followers(
        self,
        username: str,
        *,
        platform: str = "tiktok",
        cursor: Optional[str] = None,
        cache_max_age: Optional[str] = None,
    ) -> Dict[str, Any]:
        """GET /v1/followers. One page of the follower list. TikTok only.

        Pass ``next_cursor`` from the previous answer as ``cursor`` to read the next page.
        Each page is one credit.
        """
        return self._request("followers", {
            "platform": platform,
            "username": username,
            "cursor": cursor,
            "cache_max_age": cache_max_age,
        })

    def following(
        self,
        username: str,
        *,
        platform: str = "tiktok",
        cursor: Optional[str] = None,
        cache_max_age: Optional[str] = None,
    ) -> Dict[str, Any]:
        """GET /v1/following. One page of the accounts a profile follows. TikTok only."""
        return self._request("following", {
            "platform": platform,
            "username": username,
            "cursor": cursor,
            "cache_max_age": cache_max_age,
        })

    def search(
        self,
        platform: str,
        query: str,
        *,
        type: str = "users",
        cursor: Optional[str] = None,
    ) -> Dict[str, Any]:
        """GET /v1/search. Find profiles or content by keyword, one page per credit.

        ``type="users"`` finds profiles (TikTok, Instagram, Threads); ``type="videos"``
        finds content (TikTok, YouTube, X, Reddit). Pass ``cursor`` from the previous answer for the next page.
        """
        return self._request("search", {
            "platform": platform,
            "query": query,
            "type": type,
            "cursor": cursor,
        })

    def post_transcript(
        self,
        platform: str,
        url: str,
        *,
        fresh: bool = False,
        cache_max_age: Optional[str] = None,
    ) -> Dict[str, Any]:
        """GET /v1/post-transcript. A video's transcript as text and timed segments.

        YouTube, TikTok, Instagram, X, Reddit, Facebook and Rumble. A video with no
        captions comes back with ``exists`` true and ``text`` null, which is not an error.
        """
        return self._request("post-transcript", {
            "platform": platform,
            "url": url,
            "fresh": 1 if fresh else None,
            "cache_max_age": cache_max_age,
        })

    def demographics(
        self,
        platform: str,
        username: str,
        *,
        fresh: bool = False,
        cache_max_age: Optional[str] = None,
    ) -> Dict[str, Any]:
        """GET /v1/demographics. A profile's audience by country. TikTok only."""
        return self._request("demographics", {
            "platform": platform,
            "username": username,
            "fresh": 1 if fresh else None,
            "cache_max_age": cache_max_age,
        })

    def emails(
        self,
        platform: str,
        username: str,
        *,
        fresh: bool = False,
        cache_max_age: Optional[str] = None,
    ) -> Dict[str, Any]:
        """GET /v1/emails. Public contact emails of a creator. Costs 2 credits.

        Instagram, TikTok, YouTube, X and Facebook. Returns the emails with their
        sources, plus the websites and linked profiles found.
        """
        return self._request("emails", {
            "platform": platform,
            "username": username,
            "fresh": 1 if fresh else None,
            "cache_max_age": cache_max_age,
        })

    def ads_search(
        self,
        platform: str,
        query: str,
        *,
        country: Optional[str] = None,
        cursor: Optional[str] = None,
    ) -> Dict[str, Any]:
        """GET /v1/ads-search. Public ads for a search term, one page per credit.

        Facebook, LinkedIn and TikTok return individual ads; Google returns matching
        advertisers. ``country`` (a two letter code, Facebook only) defaults to US.
        """
        return self._request("ads-search", {
            "platform": platform,
            "query": query,
            "country": country,
            "cursor": cursor,
        })

    # ------------------------------------------------------------------ transport

    def _request(
        self,
        path: str,
        params: Dict[str, Any],
        *,
        method: str = "GET",
        json_body: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        query = {key: value for key, value in params.items() if value is not None}
        url = f"{self.base_url}/v1/{path}"
        attempt = 0
        while True:
            try:
                if method == "POST":
                    response = self._session.post(url, json=json_body, headers=self._headers, timeout=self.timeout)
                else:
                    response = self._session.get(url, params=query, headers=self._headers, timeout=self.timeout)
            except requests.RequestException as exc:
                raise APIConnectionError(f"Could not reach {url}: {exc}") from exc

            body = self._decode(response)
            status = response.status_code
            if status == 200:
                if body is None:
                    raise APIError("The API answered 200 with a body that is not JSON.", status=status)
                return body

            error = self._build_error(response, body or {})
            if status in RETRYABLE_STATUSES and attempt < self.max_retries:
                attempt += 1
                delay = error.retry_after if error.retry_after is not None else _DEFAULT_RETRY_DELAY[status]
                time.sleep(min(delay, self.max_retry_delay))
                continue
            raise error

    @staticmethod
    def _decode(response: requests.Response) -> Optional[Dict[str, Any]]:
        try:
            body = response.json()
        except ValueError:
            return None
        return body if isinstance(body, dict) else None

    @staticmethod
    def _build_error(response: requests.Response, body: Dict[str, Any]) -> APIError:
        status = response.status_code
        code = body.get("error") if isinstance(body.get("error"), str) else None
        message = body.get("message") if isinstance(body.get("message"), str) else f"HTTP {status}"
        retry_after: Optional[float] = None
        for raw in (response.headers.get("Retry-After"), body.get("retry_after")):
            try:
                retry_after = float(raw)  # type: ignore[arg-type]
                break
            except (TypeError, ValueError):
                continue
        error_class = STATUS_TO_ERROR.get(status, APIError)
        return error_class(message, status=status, code=code, body=body, retry_after=retry_after)
