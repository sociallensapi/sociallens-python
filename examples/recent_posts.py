"""Read a profile's recent posts. One page per credit.
Run: SOCIALLENS_API_KEY=YOUR_API_KEY python examples/recent_posts.py
"""
from sociallens import SocialLens

client = SocialLens()  # reads SOCIALLENS_API_KEY from the environment

# limit goes from 1 to 50 (default 10) and only trims the page.
page = client.profile_posts("instagram", "nasa", limit=10)

for post in page.get("posts", []):
    print(post["published_at"], post["likes"], post["comments"], post["url"])
