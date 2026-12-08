# Engine

This folder holds the compiler that builds the evidence registers, the review queue
and the recipe candidate. The register writer, the register check and the synthesis
tools run this copy. They no longer fetch it from another repository.

## Where it came from

The files were copied without changes from
[CIAT/nbs_ruralscan](https://github.com/CIAT/nbs_ruralscan) at revision
`e43c42bd581dba791ce1f1697b6b41952ab0cfe3`. That is the revision the register
workflows were already pinned to. The copy covers `src/`, `scripts/`, `schema/`,
`pipeline/` and the JSON files directly under `docs/review/`.

`MANIFEST.json` lists every file with its Git blob id and file mode at that revision.
The same ids appear in `git ls-tree -r e43c42bd581dba791ce1f1697b6b41952ab0cfe3` in
the upstream repository, so any file can be compared with its original.

The upstream files are published under the MIT licence. `LICENSE` in this folder is
the upstream licence file. Author and source credits inside the files are kept as
they were written.

## Rules for changes

- Run `python workflows/local_engine.py verify` to confirm the folder still matches the
  manifest. The register check runs the same test.
- A change to a file here must update its entry in `MANIFEST.json` in the same pull
  request and keep the upstream id under `upstream`, so the change stays visible.
- A pull request that changes this folder must not also change the registers. The
  register check refuses the combination, so an engine change and a register change
  can never hide each other.
- The copies of register tables under `schema/` and `pipeline/` are the state at the
  upstream revision. The workflows overlay the current tables from `registers/` and
  `configuration/` before they run. Do not edit the copies here to change evidence.
