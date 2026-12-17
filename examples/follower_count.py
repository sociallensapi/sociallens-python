"""Get the exact follower count of any public handle, on any of the 17 networks.
Run: SOCIALLENS_API_KEY=YOUR_API_KEY python examples/follower_count.py
"""
from sociallens import APIError, SocialLens

client = SocialLens()  # reads SOCIALLENS_API_KEY from the environment

# Change these two lines for any handle on any supported network
# (instagram, tiktok, youtube, x, facebook, threads, linkedin, pinterest, reddit, and more).
platform = "instagram"
handle = "nasa"

try:
    profile = client.profile(platform, handle)
except APIError as error:
    # A failed read is never charged.
    raise SystemExit(f"Not delivered, not charged: {error}")

if not profile.get("exists"):
    raise SystemExit(f"@{handle} was not found on {platform}.")

count = profile["followers"]
label = "exact" if profile["is_exact"] else "rounded by the platform"
print(f"@{profile['username']} on {platform}: {count:,} followers ({label})")
