# Sources

The upstream repos `.epf3/research/` cites, at the commits they were read at.
They are not committed here (53 MB, each its own git repo). Fetch them only to re-run or check
research; nothing at run time reads them.

```bash
cd "$(git rev-parse --show-toplevel)/sources"
fetch() { git clone -q "$2" "$1" && git -C "$1" checkout -q "$3"; }
fetch backnotprop_pstack https://github.com/backnotprop/pstack.git       18e0e908a13553b0e58d065ab26dbc9a972ec8ba
fetch google_egm         https://github.com/google/elephant-goldfish-model.git 8c29f560e300471d458b71d1131834e097b18d4f
fetch mattpocock_skills  https://github.com/mattpocock/skills.git         6654f6b60cd9d5be8b54c6fafe44346dabeb3b76
fetch obra_superpowers   https://github.com/obra/superpowers.git          b36e0829c6d0140e93cfef2ca599b1b07d4a7797
fetch upstash_context7   https://github.com/upstash/context7.git          ea19d322e71f850e60248c2ea67b097aa76f8cdf
```

## Ideas the skills took

The projects and posts whose ideas the skills use, each project at the commit read. Nothing of
theirs is fetched at run time. pstack now lives in `cursor/plugins`; the fetch above keeps the
older copy that the research cites.

| Project | Commit read |
| --- | --- |
| [gstack](https://github.com/garrytan/gstack) | e5d29cc |
| [mattpocock/skills](https://github.com/mattpocock/skills) | 688f28b1 |
| [pstack, in cursor/plugins](https://github.com/cursor/plugins/tree/main/pstack) | aa9d1dfe (its testing skills 3f7f415) |
| [web-agent-testers](https://github.com/pierridotite/web-agent-testers) | af82597 |
| [mobile-agent-testers](https://github.com/pierridotite/mobile-agent-testers) | 5d7ccc9 |
| [agent-browser](https://github.com/vercel-labs/agent-browser) | e461e8e |

Posts on X, rewritten in our own words:

- gwevans6: https://x.com/gwevans6/status/2135441238375489556
- Hartdrawss: https://x.com/Hartdrawss/status/2131758675211468849
- vineerpasam: https://x.com/vineerpasam/status/2128536866387636702 and https://x.com/vineerpasam/status/2128862314304823655
