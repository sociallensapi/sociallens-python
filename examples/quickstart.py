"""Quickstart. Run: SOCIALLENS_API_KEY=YOUR_API_KEY python examples/quickstart.py"""
from sociallens import APIError, SocialLens

client = SocialLens()  # reads SOCIALLENS_API_KEY from the environment

try:
    profile = client.profile("instagram", "nasa")
except APIError as error:
    raise SystemExit(f"The read was not delivered and not charged: {error}")

if not profile["exists"]:
    print("That profile does not exist.")
elif profile.get("private"):
    print("That profile is private.")
else:
    print(f"@{profile['username']}: {profile['followers']:,} followers (exact: {profile['is_exact']})")

page = client.profile_posts("instagram", "nasa", limit=5)
for post in page.get("posts", []):
    print(post["published_at"], post["likes"], post["comments"], post["url"])
