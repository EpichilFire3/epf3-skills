#!/usr/bin/env python3
"""Query the research skill's sources and print one line per hit.

Raw API responses run to kilobytes of JSON or XML. This prints what a ranking decision needs:
score, date, title, link. Standard library only, Python 3.8 or later, no keys, no login.

A 403 or 429 prints BLOCKED and exits 3. Do not retry it: list the source as not checked.

    search.py hn "<query>" [--comments] [--min-points N] [--days N]
    search.py essays "<query>" [--min-points N] [--days N]
    search.py so "<query>" [--site stackoverflow]
    search.py devto <tag> [--days N]
    search.py arxiv "<query>"
    search.py hf-papers "<query>"
    search.py hf-models "<query>"
    search.py writers [--category ai]
"""

import argparse
import gzip
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

UA = "epf3-research/1"
TIMEOUT = 15
WRITERS = Path(__file__).resolve().parent / "writers.txt"

# Domains that are not essays: code hosts, registries, papers, video, social.
NOT_ESSAYS = ("github.com", "gitlab.com", "codeberg.org", "arxiv.org", "huggingface.co",
              "youtube.com", "youtu.be", "x.com", "twitter.com", "bsky.app", "reddit.com",
              "news.ycombinator.com", "pypi.org", "npmjs.com", "crates.io", "docs.google.com")


class Blocked(Exception):
    pass


def get(url, source):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            body = resp.read()
            if resp.headers.get("Content-Encoding") == "gzip":
                body = gzip.decompress(body)
            return body
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            raise Blocked(f"BLOCKED {source} HTTP {e.code}: do not retry, list it as not checked")
        raise SystemExit(f"FAILED {source} HTTP {e.code}")
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise SystemExit(f"FAILED {source}: {getattr(e, 'reason', e)}")


def get_json(url, source):
    return json.loads(get(url, source))


def clean(text, width=100):
    text = re.sub(r"\s+", " ", html.unescape(text or "")).strip()
    return text if len(text) <= width else text[: width - 3] + "..."


def day(value):
    """ISO string or unix seconds -> YYYY-MM-DD."""
    if isinstance(value, (int, float)):
        return time.strftime("%Y-%m-%d", time.gmtime(value))
    return (value or "")[:10] or "----------"


def line(score, date, title, url, extra=""):
    print(f"{score:>7}  {date}  {clean(title)}  {url}" + (f"  [{extra}]" if extra else ""))


def domain(url):
    host = urllib.parse.urlparse(url or "").netloc.lower()
    return host[4:] if host.startswith("www.") else host


def hn_hits(args, tags, per_page):
    filters = [f"points>={args.min_points}"] if args.min_points else []
    if args.days:
        filters.append(f"created_at_i>{int(time.time()) - args.days * 86400}")
    q = {"query": args.query, "tags": tags, "hitsPerPage": per_page}
    if filters:
        q["numericFilters"] = ",".join(filters)
    url = "https://hn.algolia.com/api/v1/search?" + urllib.parse.urlencode(q)
    return get_json(url, "hn")["hits"]


def thread(object_id):
    return f"https://news.ycombinator.com/item?id={object_id}"


def cmd_hn(args):
    if args.comments:
        for h in hn_hits(args, "comment", args.limit):
            line("-", day(h.get("created_at")), f"on: {h.get('story_title')} | {h.get('comment_text')}",
                 thread(h["objectID"]))
        return
    for h in hn_hits(args, "story", args.limit):
        line(h.get("points") or 0, day(h.get("created_at")), h.get("title"),
             h.get("url") or thread(h["objectID"]),
             f"{h.get('num_comments') or 0} comments {thread(h['objectID'])}")


def load_writers():
    rows = []
    if not WRITERS.exists():
        return rows
    for raw in WRITERS.read_text(encoding="utf-8").splitlines():
        body = raw.split("#", 1)[0].split()
        if len(body) >= 2:
            rows.append({"domain": body[0].lower(), "category": body[1],
                         "vendor": "vendor" in body[2:]})
    return rows


def listed(host, writers):
    return next((w for w in writers if host == w["domain"] or host.endswith("." + w["domain"])), None)


def essay(hit):
    """A write-up, not a launch: has a link, is not Show or Launch HN, is not a bare landing
    page, and is not on a code host, registry, paper or social domain."""
    url = hit.get("url")
    if not url or {"show_hn", "launch_hn"} & set(hit.get("_tags", [])):
        return False
    if urllib.parse.urlparse(url).path.strip("/") == "":
        return False
    host = domain(url)
    return not any(host == d or host.endswith("." + d) for d in NOT_ESSAYS)


def cmd_essays(args):
    if args.min_points is None:
        args.min_points = 100
    writers = load_writers()
    hits = [h for h in hn_hits(args, "story", min(100, max(50, args.limit * 4))) if essay(h)]
    unlisted = Counter()
    for h in hits[: args.limit]:
        host = domain(h["url"])
        w = listed(host, writers)
        if not w:
            unlisted[host] += 1
        mark = "writer, vendor" if w and w["vendor"] else "writer" if w else host
        if host == "medium.com" or host.endswith(".medium.com"):
            mark += ", unreachable: read the thread"
        line(h.get("points") or 0, day(h.get("created_at")), h.get("title"), h["url"],
             f"{mark}; {h.get('num_comments') or 0} comments {thread(h['objectID'])}")
    repeat = [f"{d} ({n})" for d, n in unlisted.most_common() if n > 1]
    if repeat:
        print("writer candidates (repeat hits, not in writers.txt): " + ", ".join(repeat))


def cmd_so(args):
    q = {"order": "desc", "sort": "votes", "q": args.query, "site": args.site,
         "pagesize": args.limit}
    data = get_json("https://api.stackexchange.com/2.3/search/advanced?" + urllib.parse.urlencode(q), "so")
    for i in data.get("items", []):
        line(i.get("score", 0), day(i.get("creation_date")), i.get("title"), i.get("link"),
             f"{i.get('answer_count', 0)} answers{', accepted' if i.get('accepted_answer_id') else ''}")
    left = data.get("quota_remaining")
    if left is not None and left < 50:
        print(f"note: Stack Exchange quota {left} calls left today", file=sys.stderr)


def cmd_devto(args):
    tag = re.sub(r"[^a-z0-9]", "", args.query.lower())
    q = {"tag": tag, "top": args.days or 365, "per_page": args.limit}
    for a in get_json("https://dev.to/api/articles?" + urllib.parse.urlencode(q), "devto"):
        line(a.get("positive_reactions_count", 0), day(a.get("published_at")), a.get("title"),
             a.get("url"), f"{a.get('comments_count', 0)} comments, {a.get('reading_time_minutes', '?')} min")


def cmd_arxiv(args):
    terms = " AND ".join(f"all:{t}" for t in args.query.split())
    q = {"search_query": terms, "sortBy": "relevance", "max_results": args.limit}
    root = ET.fromstring(get("https://export.arxiv.org/api/query?" + urllib.parse.urlencode(q), "arxiv"))
    ns = {"a": "http://www.w3.org/2005/Atom"}
    for e in root.findall("a:entry", ns):
        authors = [n.text for n in e.findall("a:author/a:name", ns)]
        who = (authors[0] + (" et al." if len(authors) > 1 else "")) if authors else "?"
        line("-", day(e.findtext("a:published", "", ns)), e.findtext("a:title", "", ns),
             e.findtext("a:id", "", ns), who)


def cmd_hf_papers(args):
    url = "https://huggingface.co/api/papers/search?" + urllib.parse.urlencode({"q": args.query})
    for p in get_json(url, "hf-papers")[: args.limit]:
        paper = p.get("paper", {})
        line(paper.get("upvotes", 0), day(paper.get("publishedAt")), paper.get("title"),
             f"https://huggingface.co/papers/{paper.get('id')}", f"{p.get('numComments', 0)} comments")


def cmd_hf_models(args):
    q = {"search": args.query, "sort": "downloads", "limit": args.limit}
    for m in get_json("https://huggingface.co/api/models?" + urllib.parse.urlencode(q), "hf-models"):
        line(m.get("downloads", 0), day(m.get("createdAt")), m.get("id"),
             f"https://huggingface.co/{m.get('id')}",
             f"{m.get('likes', 0)} likes, {m.get('pipeline_tag') or 'no task'}, downloads are 30 days")


def cmd_writers(args):
    by_cat = {}
    for w in load_writers():
        if args.query in (None, "", w["category"]):
            by_cat.setdefault(w["category"], []).append(w["domain"])
    if not by_cat:
        raise SystemExit(f"no writers for category {args.query!r} in {WRITERS}")
    for cat, domains in by_cat.items():
        print(f"{cat}: {json.dumps(domains)}")


COMMANDS = {"hn": cmd_hn, "essays": cmd_essays, "so": cmd_so, "devto": cmd_devto,
            "arxiv": cmd_arxiv, "hf-papers": cmd_hf_papers, "hf-models": cmd_hf_models,
            "writers": cmd_writers}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("source", choices=COMMANDS)
    p.add_argument("query", nargs="?", help="search terms; a tag for devto; a category for writers")
    p.add_argument("--limit", type=int, default=10)
    p.add_argument("--min-points", type=int, default=None, help="hn, essays (essays default 100)")
    p.add_argument("--days", type=int, default=None, help="hn, essays: only the last N days. devto: top of N days")
    p.add_argument("--comments", action="store_true", help="hn: search comments, not stories")
    p.add_argument("--site", default="stackoverflow", help="so: any Stack Exchange site, e.g. ai, datascience")
    p.add_argument("--category", help="writers: same as the positional query")
    args = p.parse_args()
    if args.source == "writers":
        args.query = args.category or args.query
    elif not args.query:
        p.error(f"{args.source} needs a query")
    args.limit = max(1, min(args.limit, 50))
    try:
        COMMANDS[args.source](args)
    except Blocked as e:
        print(e, file=sys.stderr)
        sys.exit(3)


if __name__ == "__main__":
    main()
