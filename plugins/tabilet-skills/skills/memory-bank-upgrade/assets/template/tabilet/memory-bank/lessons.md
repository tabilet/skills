# Lessons

Give priority to knowledge learned to solve the problem (type 1). Keep the
contracts, limits, version pins, commands, outside facts and design rationale
that people still need in their current subject files. Use lessons for
approaches, trade-offs and judgement calls no tool can make. Record when a
lesson applies and link its evidence. Consult relevant topics before
substantial changes and consolidate them at closure. A useful lesson can
outlive the milestone that supplied its evidence. This is not a session log or
a requirement to produce one lesson per milestone, and neither closing a task
nor reaching an arbitrary file size is a reason to discard useful type-1
knowledge.

Knowledge learned while fixing a bug in earlier code (type 2) arises from that
defect. Record the fix and its verification in the fixing task's status record
and, where available, Git. Once code and tests enforce the fix, keep its
narrative out of active memory, even if it can be phrased as a reusable rule.
If part of the account still states a current constraint or judgement that
people must apply, keep that part in its current home. Existing entries follow
the preservation rules below when they move.

Before recording a lesson about a mistake, ask whether a deterministic check
(a linter rule, test, or CI job) could catch it. If so, propose the check; keep
lessons for judgement calls no tool can make.

For each lesson, use a descriptive heading and record when it applies, the
lesson, why it matters, and links to supporting tasks, verification, or retired
records. Keep product facts in `product.md`, system contracts in
`architecture.md`, and commands in `tech-stack.md` rather than repeating them.
After chapter adoption, follow the owning file's registered pointer for
current subsystem design and link the authoritative chapter and heading.

Merge duplicates. Before materially replacing or removing an obsolete lesson,
preserve its previous wording, source, reason, and replacement through the
journal rooted at `tabilet/docs/history/knowledge.md` under the retirement rules in
[milestone.md](milestone.md#long-term-memory-and-retirement). Preserve the
evidence links when merging lessons. Revalidate historical evidence before
applying it to current work. Knowledge preservation is triggered by material
supersession or removal, even outside milestone closure; routine wording edits
need no journal entry or separate archive run.

No durable lessons have been recorded yet.
