#!/usr/bin/env python3
"""Build seed/part-NN.jsonl for the Chain of Thought public context graph.

Source: the public episode corpus at https://chainofthought.show/corpus.json
(CC BY 4.0 text and metadata; see `usage` in the manifest). Standard library only.

    python3 build.py                         # fetch the live corpus
    python3 build.py --from-dir ./snapshot   # offline: corpus.json + podcast/<slug>.json

Then load it (README, "Build it"). Every record keeps the corpus's citation
terms: a `cite` line and a `url` pointing at the chainofthought.show page.
"""
import argparse
import json
import re
import sys
import unicodedata
import urllib.request
from pathlib import Path

HOST = "Conor Bronsdon"
UA = "cot-context-graph-public build.py"
# The opening of a paid sponsor read. Newer transcripts label it "(Sponsor read: Name)";
# older ones only have the spoken line. Same rule as the public MCP server.
SPONSOR_READ = re.compile(
    r"^(?:\[OVERLAP\]\s*)?(?:\(Sponsor read\b|(?:This episode|Season \w+ of Chain of Thought)"
    r" is (?:also )?(?:presented|sponsored|delivered|brought to you) by\b)", re.I)

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--base-url", default="https://chainofthought.show")
ap.add_argument("--from-dir", help="read corpus.json and podcast/<slug>.json from this folder instead of fetching")
ap.add_argument("--out", default=str(Path(__file__).resolve().parent / "seed"),
                help="folder for part-NN.jsonl files")
args = ap.parse_args()


def get_json(url, local):
    if args.from_dir:
        return json.loads((Path(args.from_dir) / local).read_text())
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def ascii_fold(s):
    # "Ciarán" -> "ciaran", "João" -> "joao": stable, readable public ids
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", ascii_fold(s)).strip("-") or "unknown"


def cite(url):
    # Same format as the public MCP server (mcp.chainofthought.show), so citations match.
    return f"Chain of Thought, chainofthought.show — {url}"


out = []
edges = set()
people, companies = {}, {}


def person(name):
    s = slugify(name)
    if s not in people:
        people[s] = name
        out.append({"type": "Person", "data": {"slug": s, "name": name}})
    return s


def company(name):
    key = re.sub(r"[^a-z0-9]", "", ascii_fold(name))  # "Modern Relay" == "ModernRelay"
    if key and key not in companies:
        companies[key] = name
        out.append({"type": "Company", "data": {"slug": key, "name": name}})
    return key or None


manifest = get_json(f"{args.base_url}/corpus.json", "corpus.json")
usage = manifest["usage"]
endpoints = manifest.get("endpoints", {})
corpus = {
    "slug": "chain-of-thought",
    "name": manifest["name"],
    "attribution": usage["attribution"],
    "license": usage["license"],
    "cite_rule": usage["canonical"],
    "transcripts_note": usage["transcripts"],
    "media_note": usage["audio"],
}
if usage.get("redistribution"):
    corpus["redistribution"] = usage["redistribution"]
if endpoints.get("dataset"):
    corpus["dataset_url"] = endpoints["dataset"]
if endpoints.get("mcp"):
    corpus["mcp_url"] = endpoints["mcp"]
if manifest.get("dataUpdatedAt"):
    corpus["data_updated_at"] = manifest["dataUpdatedAt"].replace("+00:00", "Z")
out.append({"type": "Corpus", "data": corpus})


def named(label, names):
    """The person a speaker label names: "Databricks' Carly Taylor" counts as Carly Taylor.
    The longest name wins, so "Initech's Alex Kim" is never a guest called Kim."""
    return names.get(max((n for n in names if label == n or label.endswith(" " + n)), key=len, default=None))


host = person(HOST)
episodes = [(e["slug"], get_json(e["json"], f"podcast/{e['slug']}.json")) for e in manifest["episodes"]]
# Every guest of any episode, so a turn by someone who co-hosted this one still links to them.
known = {g["name"].lower(): person(g["name"]) for _, ep in episodes for g in ep.get("guests", [])}
n_segments = 0
for slug, ep in episodes:
    url = ep["canonicalUrl"]
    data = {"slug": slug, "title": ep["title"], "url": url, "cite": cite(url)}
    for src, dst in [("episode", "number"), ("season", "season"), ("durationSeconds", "duration_seconds")]:
        if isinstance(ep.get(src), int):
            data[dst] = ep[src]
    if ep.get("publishedAt"):
        data["published_on"] = ep["publishedAt"][:10]
    if ep.get("summary"):
        data["summary"] = ep["summary"]
    if ep.get("youtubeUrl"):
        data["youtube_url"] = ep["youtubeUrl"]
    out.append({"type": "Episode", "data": data})
    edges.add(("Hosted", host, slug))

    guests = {}
    for g in ep.get("guests", []):
        pid = person(g["name"])
        guests[g["name"].lower()] = pid
        edges.add(("GuestOn", pid, slug))
        if g.get("company"):
            cid = company(g["company"])
            if cid:
                edges.add(("FeaturesCompany", slug, cid))
                edges.add(("RepresentedOn", pid, cid))

    timed = [s for s in ep.get("transcript", []) if isinstance(s.get("seconds"), int)]
    for c in ep.get("chapters", []):
        cslug = f"{slug}@{c.get('time') or len(out)}"
        # Link to the turn being spoken when the chapter starts, or the page if it starts before anyone speaks.
        turns = [s for s in timed if isinstance(c.get("seconds"), int) and s["seconds"] <= c["seconds"]]
        curl = max(turns, key=lambda s: (s["seconds"], s["index"]))["url"] if turns else url
        cd = {"slug": cslug, "label": c["label"], "url": curl, "cite": cite(curl)}
        if c.get("time"):
            cd["time"] = c["time"]
        if isinstance(c.get("seconds"), int):
            cd["seconds"] = c["seconds"]
        out.append({"type": "Chapter", "data": cd})
        edges.add(("ChapterOf", cslug, slug))

    for s in ep.get("transcript", []):
        # key on the page anchor, so ids survive if segments are renumbered
        sslug = f"{slug}#{s['url'].rsplit('#', 1)[-1]}"
        sd = {"slug": sslug, "text": s["text"], "url": s["url"], "cite": cite(s["url"])}
        for k in ("speaker", "time"):
            if s.get(k):
                sd[k] = s[k]
        if isinstance(s.get("seconds"), int):
            sd["seconds"] = s["seconds"]
        out.append({"type": "Segment", "data": sd})
        edges.add(("InEpisode", sslug, slug))
        label = (s.get("speaker") or "").lower()
        role = "other"
        if label == HOST.lower():
            role = "host"
            edges.add(("SaidBy", sslug, host))
        else:
            match = named(label, guests)
            if match:
                role = "guest"
            match = match or named(label, known)  # a co-host here who is a guest elsewhere
            if match:
                edges.add(("SaidBy", sslug, match))
        sd["role"] = role
        sd["sponsor_read"] = bool(SPONSOR_READ.match(s["text"]))
        n_segments += 1

# Omnigraph caps one load at 8,192 keyed records per type, so write parts that
# stay under it. Nodes come before edges, so every part's edges find their nodes.
LIMIT = 8000
records = out + [{"edge": k, "from": a, "to": b} for k, a, b in sorted(edges)]
folder = Path(args.out)
folder.mkdir(parents=True, exist_ok=True)
for old in folder.glob("part-*.jsonl"):
    old.unlink()
parts, counts = [[]], {}
for rec in records:
    kind = rec.get("type") or rec["edge"]
    if counts.get(kind, 0) >= LIMIT:
        parts.append([])
        counts = {}
    counts[kind] = counts.get(kind, 0) + 1
    parts[-1].append(rec)
for i, part in enumerate(parts):
    with open(folder / f"part-{i:02d}.jsonl", "w") as f:
        for rec in part:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

print(f"episodes {len(episodes)}, segments {n_segments}, people {len(people)}, "
      f"companies {len(companies)}, edges {len(edges)}, parts {len(parts)}", file=sys.stderr)
