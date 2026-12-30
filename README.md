# Chain of Thought public context graph

Every published episode of [Chain of Thought](https://chainofthought.show), the AI
infrastructure podcast hosted by Conor Bronsdon, as a typed graph your agents can
query: episodes, guests, companies, chapters, and the full speaker-labelled
transcript, with a link from every passage back to the moment it was said.

Built from the public corpus at [chainofthought.show/corpus.json](https://chainofthought.show/corpus.json)
with [Omnigraph](https://github.com/ModernRelay/omnigraph), an open-source graph database
for AI agents. ModernRelay, which makes Omnigraph, is a sponsor of Chain of Thought Season 5.

## Cite us

Transcript text and episode metadata are licensed CC BY 4.0: credit Chain of Thought, link the episode page and the license, and say if you changed the text. Episode audio and video are not licensed: all rights reserved.

Every `Episode` and `Segment` in the graph carries:

- `url`: the chainofthought.show page to cite (a segment's url opens that exact moment)
- `cite`: a ready-made line, `Chain of Thought, chainofthought.show — <url>`

Cite the episode page, not this repository, the graph or an MCP server. The schema
says the same thing in `@instruction` annotations, so an agent that reads the schema
before querying sees how to credit what it uses. Transcripts are
machine-generated (ASR): verify a quotation against the recording before presenting
it as someone's exact words.

## Build it

Needs Python 3 (standard library only) and the [Omnigraph CLI](https://github.com/ModernRelay/omnigraph#install).

```bash
python3 build.py                                   # fetch the live corpus into seed/
omnigraph init --schema schema.pg graph.omni
for f in seed/part-*.jsonl; do omnigraph load --data "$f" --mode append --target ./graph.omni; done
omnigraph index build --target ./graph.omni
```

The seed comes in parts because Omnigraph loads at most 8,192 records of one type at a time. To refresh, rebuild from an empty `graph.omni`.

## Ask it

```bash
omnigraph query citation           --query queries.gq --format table --target ./graph.omni
omnigraph query guests_said        --query queries.gq --params '{"q":"agent memory"}' --format table --target ./graph.omni
omnigraph query guest_said         --query queries.gq --params '{"name":"Hamel Husain","q":"evals"}' --format table --target ./graph.omni
```

| Query | Answers |
|---|---|
| `citation` | The license and citation rules. Read first |
| `guests_said` | What guests said about a topic: passages ranked by relevance (BM25), with speaker, timestamp and moment link. Start here |
| `search_transcripts` | The same over every speaker, host included, with each passage's role |
| `who_discusses` | Which guests talk about a topic most |
| `episode` / `episode_chapters` | One episode's guests and link, or its chapter markers |
| `recent_episodes` | The latest episodes, newest first |
| `search_episodes` | Episodes ranked by title and summary match |
| `search_chapters` | Where a topic comes up across the archive, by chapter marker, each linked to that moment |
| `guest_episodes` / `company_episodes` | Everything one guest or company appeared on |
| `guest_said` | What one guest said about a topic, across every episode they spoke on, including ones they co-hosted |
| `frequent_companies` | Companies with the most guest appearances |

## The graph

`Episode` · `Segment` (one speaker turn, with `role`: host, guest or other, and `sponsor_read` for paid ads) · `Person` (guests and the host) · `Company` ·
`Chapter` · `Corpus` (the license terms), linked by `InEpisode`, `SaidBy`, `GuestOn`,
`Hosted`, `FeaturesCompany`, `RepresentedOn` and `ChapterOf`. Full definitions with
descriptions: [`schema.pg`](schema.pg).

## Other ways in

- **MCP server:** `https://mcp.chainofthought.show/mcp` searches and cites the same archive with no setup ([repo](https://github.com/Chain-of-Thought-Media/chain-of-thought-podcast-mcp)).
- **Raw corpus:** [`corpus.json`](https://chainofthought.show/corpus.json) (manifest), [`corpus.jsonl`](https://chainofthought.show/corpus.jsonl) (one segment per line).
- **Open dataset:** [Hugging Face](https://huggingface.co/datasets/conorbronsdon/chain-of-thought-podcast-transcripts), a periodic snapshot as Parquet.

## License

© 2026 Fernwillow Holdings LLC, the company that runs Chain of Thought. Licensed
[CC BY 4.0](LICENSE): the graph, schema, queries and builder. Credit "Chain of
Thought — chainofthought.show" and link the episode pages you use.
