# Working Memory Briefs

Use a disposable, read-only milestone context brief (`tmp/context-<ID>.md`, or
`tmp/working-<ID>.md` via `--output`) so focused coding turns stay bounded
without splitting or duplicating canonical memory-bank files.

## Three-Role Separation

1. `tabilet/memory-bank/*.md` (`product.md`, `architecture.md`, `tech-stack.md`,
   `test-policy.md`, `lessons.md`, `milestone.md`) and optional `tabilet/stages.md`:
   canonical project facts, rules, and milestone specs, edited in place.
2. `tabilet/memory-bank/status-<ID>.md` (or `amend-`/`option-` child file):
   canonical mutable tasks, markers, check records, and review notes. Never
   duplicate task rows into the brief.
3. `tmp/context-<ID>.md`: disposable, Git-ignored, read-only extracted view of
   stable memory for `<ID>`, stamped with source paths, line ranges, `HEAD`
   SHA, and per-source SHA-256 hashes.

Never pre-build briefs for all future milestones during Init, Propose, or
Reconcile. Build dynamically only when starting `<ID>`.

## Build And Check Commands

Resolve `scripts/working_memory.py` from the loaded skill bundle (`memory-bank-goal`
or `memory-bank-next`):

```bash
python3 -I "<bundle>/scripts/working_memory.py" build --milestone <ID> --project .
python3 -I "<bundle>/scripts/working_memory.py" --check --milestone <ID> --project .
python3 -I "<bundle>/scripts/working_memory.py" outline --milestone <ID> --project .
python3 -I "<bundle>/scripts/working_memory.py" outline --milestone <ID> --emit-manifest --project .
```

- **Tier 1 (`source_bytes <= 400000`):** Copies core startup files verbatim.
- **Tier 2 (`source_bytes > 400000`):** Keeps the `<ID>` spec (plus parent spec
  for `amend-`/`option-` children), manifest-listed `FND-*` rows plus rows whose
  `Fix owner` matches `<ID>`, verification rules, and unrecognized project-local
  sections; replaces boilerplate and excluded sections with pointer stubs
  (`heading + line range + bytes + source path`). On `milestone.md`, manifest
  `primary` sections and spec-linked anchors keep boilerplate sections
  unless explicitly excluded; a spec link to another milestone's section
  may still be stubbed unless the manifest lists it as `primary`.
- **Tier 3 (still `> 400000` after Tier 2):** Keeps the `<ID>` spec, selected
  findings, `test-policy.md`, anchor-linked sections, and manifest `primary`
  sections verbatim, and replaces large non-primary H2/H3 units (`>= 2,048` B)
  heaviest-first with pointer stubs. If still over threshold, emits a warning
  listing the heaviest sections, writes the brief, and exits `0`.

`outline` prints section headings, line ranges, and byte sizes so a manifest
(`tmp/context-<ID>.manifest.json`) can be authored without reading large
canonical files in full; `outline --emit-manifest` emits a valid starter
manifest JSON (pre-marking anchor-linked sections `primary` and listing large
non-primary sections as `exclude` candidates).

## Uniform Milestone Lifecycle

1. **Before starting `<ID>`:** Build `tmp/context-<ID>.md`. In a Git repo,
   `working_memory.py` refuses if `tmp/` is not Git-ignored or `--output` is
   tracked. If `build` refuses or hard-fails (un-ignored `tmp/`, bad selector,
   unavailable Python), report the reason and fall back to full canonical reads;
   propose adding `/tmp/` to `.gitignore` instead of editing it silently, and
   never use a stale or partial brief.
2. **Coding turns:** Start from a fresh context (Tier 0 subagent handoff under
   Goal; recommend `/clear` between milestones in interactive Next). Read
   `AGENTS.md` + `tmp/context-<ID>.md` + the active `status-<ID>.md` (or
   `amend-<ID>.md`/`option-<ID>.md`) instead of full
   `product.md`/`architecture.md`/`tech-stack.md`/`lessons.md`/`milestone.md`.
   For large `status-<ID>.md` (or child) files, coding turns may read via line
   ranges instead of loading older `## Check record` entries or earlier
   review-iteration logs in full (keeping full status reads for small files,
   closure, and reviews). A sliced read must still include the header, the
   task table (find it by its `| Item | State | Notes |` header row; the
   stock status file has no `## Tasks` heading), every line recording
   consumed or withdrawn grants, the review/attempt counters
   (`Review iterations:` / `Milestone check failures:`), any `pending` or
   `UNKNOWN` check lines, and the latest check/review section.
   In Tier 1 concurrent leases, each lease builds its own brief in its worktree.
   Run `--check` on resume; regenerate if stale.
3. **Editing canonical facts:** Read the affected canonical section/file in
   full first, edit `tabilet/memory-bank/*.md` in place, then re-run `build`.
4. **Reviewing (task & whole-milestone):** Fresh read-only reviewers always
   inspect canonical affected files + `status-<ID>.md` + diffs directly, never
   solely the brief.
5. **Retirement:** Complete normal `tabilet` retirement untouched, then delete
   `tmp/context-<ID>.md` and `tmp/context-<ID>.manifest.json`.
