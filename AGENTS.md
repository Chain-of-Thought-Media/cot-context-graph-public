# cot-context-graph-public: agent instructions

This repo is public. It builds an Omnigraph graph from Chain of Thought's public corpus only.

- **Public data only.** The only input is https://chainofthought.show/corpus.json and the
  episode JSON it names. Never add private material: guest pipeline, contacts, emails,
  sponsor terms, unreleased episodes, internal repo names or paths.
- **Keep the citation contract.** Every Episode and Segment keeps `url` and `cite`, in the
  same format as the public MCP server. The license wording in README.md and schema.pg is copied verbatim
  from chainofthought.show's shared licence statement (shown on /for-agents/); change it there first.
- **Verify before push:** `python3 -m unittest`, `python3 build.py`, load every `seed/part-*.jsonl`, run
  `omnigraph lint --schema schema.pg --query queries.gq`, and run each query in `queries.gq`.
- One branch per task, named `<agent>/<topic>`, ending in a PR.
