# Append-only pending override catalogues

Existing scientific-history files are immutable after entering main. Each new
addition uses its own directory and `overrides.csv` with the original header.
`workflows/t4_synthesis/override_candidates.py` reads the original catalogue plus
these additions, rejects repeated IDs, and generates the flat typed candidate view.
T4 preparation freezes the original catalogue and every applicable addition; new
entries for other practices do not invalidate unrelated input packets. Pending records do not approve
or activate mappings; accepted proposals retain their existing protected workflow.

| Addition | Review |
|---|---|
| `forest-restoration-2026-12-11` | [Native forest/woodland moisture convention](../reviews/forest-moisture-2026-12-11/README.md): AI 0.05/0.20 anchors, smooth dry tail, combined cold rule, evidence and ecosystem safeguards; pending. |

This index is itself a historical file once merged. Future entries can be discovered
from catalogue directories without rewriting prior files. Use new review documents
and dashboard links for later status/supersession discussion.
