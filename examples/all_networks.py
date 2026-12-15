"""The same handle across many networks, with one loop and one schema.
Change the platform and the field names stay the same.
Run: SOCIALLENS_API_KEY=YOUR_API_KEY python examples/all_networks.py
"""
from sociallens import APIError, SocialLens

client = SocialLens()  # reads SOCIALLENS_API_KEY from the environment
handle = "mrbeast"

for platform in ["instagram", "tiktok", "youtube", "x", "facebook"]:
    try:
        profile = client.profile(platform, handle)
    except APIError as error:
        print(f"{platform:10} not delivered, not charged: {error}")
        continue
    if profile.get("exists"):
        print(f"{platform:10} {profile['followers']:>14,}  exact={profile['is_exact']}")
    else:
        print(f"{platform:10} not found")
