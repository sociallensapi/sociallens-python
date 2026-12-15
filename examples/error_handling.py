"""Handle the typed errors the client raises. A failed read is never charged.
Run: SOCIALLENS_API_KEY=YOUR_API_KEY python examples/error_handling.py
"""
from sociallens import (
    APIError,
    AuthenticationError,
    InsufficientCreditsError,
    NotAvailableError,
    RateLimitError,
    SocialLens,
)

client = SocialLens()  # reads SOCIALLENS_API_KEY from the environment

try:
    profile = client.profile("instagram", "nasa")
    print(f"@{profile['username']}: {profile['followers']:,} followers")
except AuthenticationError:
    print("Your key is missing or invalid. Get one at https://sociallens.dev/register")
except InsufficientCreditsError:
    print("Out of credits. Top up at https://sociallens.dev/pricing")
except RateLimitError as error:
    print(f"Slow down. Retry after {error.retry_after} seconds.")
except NotAvailableError:
    print("That platform does not offer this endpoint.")
except APIError as error:
    # Any other API error. The read was not delivered and not charged.
    print(f"Not delivered, not charged: {error}")
