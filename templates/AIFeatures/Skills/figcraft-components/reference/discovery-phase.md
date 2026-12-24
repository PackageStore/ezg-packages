# Discovery

The FigCraft version of `figma-components/reference/discovery-phase.md`
(forked from the Figma plugin skill `figma-generate-library`). There is no
codebase token extraction: the design file is the source of truth for the
design system, so discovery reads the FigCraft file and the project's own
registries.

## 1. What to read instead of a codebase

| Source | What it tells you |
|---|---|
| `psd-to-figcraft` / the project's component registry | What every existing set is for, and what art is not yet a component |
| the project's 9-slice specs | Which plates are 9-sliced and with what borders |
| the project's component id map | The machine-readable set id map |
| `figcraft-tokens/reference/token-taxonomy.md` | Which values already have a token |
| the project PSD or Figma source | The design intent for screens not yet in FigCraft |

Read every registry and id map from the project's data directory, never from
this skill. **The registry drifts**, and ids from a Figma file are not FigCraft
ids: always confirm against the live FigCraft file (`component.list`).

## 2. Inspect the file

Run `scripts/coverage.py --file F --page <Components | Icons | Screens>`. It is
read-only and returns:

- on a page with components: every set and standalone component, variant
  count, axes, component properties, description length, loose top-level nodes
- on a screens page: per screen total nodes, top-level instances, free
  non-instance nodes and grid style; repeated free nodes grouped by name stem,
  size and type, split into cross-screen and same-screen repeats

The audit is the live source. Report its counts from the run, never from a
frozen table. **Always re-measure.**

### Read the numbers this way

**Free-node count is the coverage signal.** A screen with many free nodes is
carrying structure that should be a master. Rank the screens by free-node count:

| Free nodes | Reading |
|---|---|
| lowest | The standard the other screens should reach |
| mid | Fine — mostly grouped structure and genuine one-offs |
| highest | The outlier — attack it first |

**Variant depth is the other signal.** Divide total variants by set count; a
ratio near 1 means most sets have a single axis. Interactive sets carrying no
`State` at all are the gap.

## 3. Libraries

`library.list` shows the libraries this file has enabled and what it
publishes; `library.list {assets: true}` lists their components, styles and
variables. A game file that publishes nothing and enables nothing is local:
record "no libraries; file is local" in the gap analysis and build locally. Do
not pull in a starter kit (`template.list`): the art is hand-painted and the
Unity import reads this file's own nodes.

## 4. Build the plan

Produce three tables before writing anything.

**Promotion table** — one row per candidate:

| Candidate | Repeats | Screens | Decision | Target set |
|---|---|---|---|---|

**State table** — one row per interactive set:

| Set | Existing axis | States to add | New variant count |
|---|---|---|---|

**Token gap table** — every value a new master needs that has no token:

| Value | Where | Token needed | Owner |
|---|---|---|---|

The third table is a handoff to `figcraft-tokens`, not work for this skill. If
it is non-empty, the token job runs first.

## 5. Conflict resolution

| Conflict | Who wins | Why |
|---|---|---|
| Registry says a set exists, the file says it does not | **The file** | Update the registry in the same pass |
| The source art (PSD or imported Figma) and the FigCraft screen disagree | **The source** | It is the verified source; art tolerance is 0.00 px |
| A master's size is off the column grid | **The master** | Resizing breaks the verify pass. Pin it as debt |
| A new master's size is off the grid | **The grid** | Snap it to `span(n)` before building |
| Upstream convention disagrees with the file's names | **The file** | Renaming breaks the id maps and the prefab names |
| Two sets could cover the same art | **Ask** | Merging sets is cheap now and expensive after screens instance both |

## 6. Stop and report

Present the three tables and stop. Do not start writing until the scope is
agreed. Creating a page, a component, a variable or a style all count as
mutation, and none of them is harmless setup.
