"""Offline tests for build.py: python3 -m unittest"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITE = "https://chainofthought.show/podcast"


def episode(number, guests, turns, chapters=()):
    slug = f"{number}-example"
    page = f"{SITE}/{slug}/"
    return {
        "slug": slug, "episode": number, "title": f"Episode {number}", "canonicalUrl": page,
        "guests": [{"name": n, "company": c} for n, c in guests],
        "chapters": [{"time": f"0:{s:02d}", "seconds": s, "label": label} for s, label in chapters],
        "transcript": [{"index": i, "time": f"0:{s:02d}", "seconds": s, "speaker": who, "text": text,
                        "url": f"{page}#t-{i}"} for i, (s, who, text) in enumerate(turns)],
    }


EPISODES = [
    # Sam Lee co-hosts episode 1 without being listed, and is a guest on episode 2.
    episode(1, [("Ana Ruiz", "Acme")], [
        (0, "Conor Bronsdon", "Welcome."),
        (10, "Acme's Ana Ruiz", "Thanks."),
        (20, "Sam Lee", "A co-host question."),
        (30, "Narrator", "Later that day."),
        (40, "Conor Bronsdon", "(Sponsor read: Example) Example runs agents."),
        (50, "Conor Bronsdon", "[OVERLAP] Season four of Chain of Thought is presented by Example."),
        (55, "Conor Bronsdon", "Yes, this episode is sponsored by Example, and thank you."),
        (60, "Initech's Sam Lee", "One more co-host question."),
    ], chapters=[(0, "Start"), (25, "Middle")]),
    episode(2, [("Lee", None), ("Sam Lee", None)], [], chapters=[(5, "No transcript yet")]),
    episode(3, [], [(9, "Conor Bronsdon", "Welcome back.")], chapters=[(0, "Intro music")]),
]


class Build(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as tmp:
            src, out = Path(tmp, "src"), Path(tmp, "seed")
            (src / "podcast").mkdir(parents=True)
            manifest = {
                "name": "Example", "episodes": [{"slug": e["slug"], "json": ""} for e in EPISODES],
                "usage": dict.fromkeys(["attribution", "license", "canonical", "transcripts", "audio"], "x"),
            }
            (src / "corpus.json").write_text(json.dumps(manifest))
            for e in EPISODES:
                (src / "podcast" / f"{e['slug']}.json").write_text(json.dumps(e))
            subprocess.run([sys.executable, str(HERE / "build.py"), "--from-dir", str(src), "--out", str(out)],
                           check=True, capture_output=True)
            records = [json.loads(line) for p in sorted(out.glob("part-*.jsonl"))
                       for line in p.read_text().splitlines()]
        cls.nodes = {(r["type"], r["data"]["slug"]): r["data"] for r in records if "type" in r}
        cls.edges = {(r["edge"], r["from"], r["to"]) for r in records if "edge" in r}

    def turn(self, i):
        return self.nodes[("Segment", f"1-example#t-{i}")]

    def test_roles_and_speaker_links(self):
        self.assertEqual([self.turn(i)["role"] for i in range(4)], ["host", "guest", "other", "other"])
        said = {src: who for kind, src, who in self.edges if kind == "SaidBy"}
        self.assertEqual(said["1-example#t-1"], "ana-ruiz")
        self.assertEqual(said["1-example#t-2"], "sam-lee")  # linked, though only a co-host here
        self.assertEqual(said["1-example#t-7"], "sam-lee")  # and under a company prefix
        self.assertNotIn("1-example#t-3", said)
        self.assertNotIn(("GuestOn", "sam-lee", "1-example"), self.edges)

    def test_sponsor_reads(self):
        flagged = [i for i in range(7) if self.turn(i)["sponsor_read"]]
        self.assertEqual(flagged, [4, 5])  # a passing mention mid-conversation is not a read

    def test_chapters_link_to_the_turn_they_start_in(self):
        self.assertEqual(self.nodes[("Chapter", "1-example@0:25")]["url"], f"{SITE}/1-example/#t-2")
        self.assertEqual(self.nodes[("Chapter", "2-example@0:05")]["url"], f"{SITE}/2-example/")
        self.assertEqual(self.nodes[("Chapter", "3-example@0:00")]["url"], f"{SITE}/3-example/")

    def test_every_citable_record_cites_its_own_url(self):
        for (kind, _), data in self.nodes.items():
            if kind in {"Episode", "Segment", "Chapter"}:
                self.assertEqual(data["cite"], f"Chain of Thought, chainofthought.show — {data['url']}")


if __name__ == "__main__":
    unittest.main()
