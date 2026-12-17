# Examples

Short, copy-paste Python scripts for the [SocialLens API](https://sociallens.dev/docs). Each one reads public social data across 17 networks with one key and one JSON schema. Set your key once, then run any file:

```bash
export SOCIALLENS_API_KEY=YOUR_API_KEY   # get one free at https://sociallens.dev/register
python examples/follower_count.py
```

A new account starts with 250 free reads, no card. One credit per delivered read, and errors are never charged.

| File | What it shows |
| --- | --- |
| [follower_count.py](follower_count.py) | The exact follower count of any public handle, on any network. |
| [quickstart.py](quickstart.py) | A profile and its recent posts, end to end. |
| [all_networks.py](all_networks.py) | The same handle across Instagram, TikTok, YouTube, X and Facebook, with one loop and one schema. |
| [recent_posts.py](recent_posts.py) | One page of a profile's recent posts, with likes, comments and the post URL. |
| [error_handling.py](error_handling.py) | The typed errors the client raises, and why a failed read is never charged. |

## Related

- Full endpoint reference: https://sociallens.dev/docs
- Register for a free key: https://sociallens.dev/register
- Pricing and credits: https://sociallens.dev/pricing
