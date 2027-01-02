# Accept a change, not an activity log

**For a candidate change** (not read-only diagnosis), write one sentence in the form “Change X, so that in shot Y we can observe Z.” Identify the artifact revision, owner, consumers, baseline and test budget. List properties under *must change*, *must not change*, *allowed collateral*, *unknown*. Include scale, intent, identity, composition, animation, export contracts, UVs, materials and dependency links when relevant. Define the stop condition and rollback before mutation.

**During.** Give each candidate a fresh output. Change the least that addresses the *cause*, not necessarily the fewest vertices or lines. Keep a failed hypothesis separate. Broadening scope requires a revised contract. If the scene or external service changes underfoot, invalidate the plan. Discovery and measurement are executable; policy about appropriateness and downstream acceptance is advisory unless an actual independent gate enforces it.

**After.** Reopen/re-import the candidate, replay the failed control, check protected consumers, an adverse angle/frame and the intended deliverable. Separate *technical*, *visual* and *external target* verdicts. An operator may succeed while the file stays wrong.

## Python A–E

| Gate | Test | Stop or hand off when… |
|---|---|---|
| A: static | Parse and compile-check the source without executing or importing it; locate calls, data flow, file/network effects and cleanup paths. Use a preinstalled existing linter for style if helpful. | Source is missing/dynamic or syntax invalid. A clean syntax tree is not an execution grant. |
| B: API semantics | Tie every suspect call to its actual Blender API/build, owner, mode, view layer, original/evaluated stage, read/write set and allowed postcondition. Audit shared IDs, library overrides, sockets, handlers and cleanup. | Context/ownership is ambiguous. |
| C: controlled execution | With permission and a reviewed implementation, run in a clean background process on a tiny synthetic copy; capture exit, time, selected frame and result. Test a second run and an interrupted path. | Runtime unavailable, untrusted code or excessive cost. |
| D: actual effects | Inspect baseline and reopened candidate; compare measured fields and consumers against the preservation contract. Record delta, collateral and non-measured properties. | Unexpected delta, deterministic failure or no measurable effect. |
| E: regression | Reproduce failing-before/passing-after; test positive/negative controls, difficult frame, export/reload or viewport comparator as required. | Required evidence absent (visual only when contracted), held-out view regresses, or independent control disagrees. |

## Choose useful visual evidence

Keep side-by-side source → baseline → candidate on the same lens, camera, pose, color management, light, resolution and crop except the declared factor under test. Record what could not be matched. Pair a hero frame with a hostile light/angle and a held-out view. For geometry use clay plus silhouette/normals; for optical response use beauty plus lobe-isolated passes; for matte/volume use alpha, depth and black/white backing; for motion use adjacent frames at delivery FPS and a short clip. Review at intended display size as well as a 1:1 crop. Thresholds belong to the job: specify scale, units and tolerance before looking at results. Pixel differences locate *change*, not improvement. Blind/randomize a pair for a subtle style decision and allow ties. If the intent owner is the only credible judge, the visual verdict remains pending.

## Record the judgment

An observation is not a defect until a declared invariant is broken. Track the lifecycle: OBSERVED → SUSPECTED → CONFIRMED → ROOT_CAUSE_IDENTIFIED → REMEDIATION_PLANNED → FIX_APPLIED → TECHNICALLY_VERIFIED, with VISUALLY_VERIFIED required only where the brief calls for it. Record false positives as REJECTED, missing evidence as HOLD/NOT_VERIFIED, and new harm as REGRESSION_DETECTED. A rejected change is discarded, not rationalized as progress.

For a candidate seeking promotion, keep a private case ledger in the format `schemas/case.json`. Link local evidence by relative filename and SHA-256. Supply before (original test FAIL), cause (discriminating test PASS), after and guard (PASS), and visual (PASS when required). Keep one actual delta per leaf; allowed paths are exact and may not overlap protected paths. Added/removed fields can include before_present/after_present flags to distinguish absence from null. A declared post-change or guard/visual verdict must cite nonempty evidence beyond baseline bytes; one candidate-specific paired artifact may support multiple roles. Run:

```sh
python3 scripts/unslop.py verify-case job/case.json
```

The checker verifies evidence bytes, separate after evidence, declared results and path boundaries. `EVIDENCE_COMPLETE` means the packet is internally complete, not that a viewer agrees. `REGRESSION_DETECTED` or `HOLD` is not permission to promote the candidate. For a reviewed visual tie with no demonstrated benefit, record `visual: NO_GAIN` with the matched evidence: this holds promotion without calling the attempt harmful. A matched tie satisfies a visual preservation requirement if assessed against the predeclared guard (PASS); use NO_GAIN only when improvement was intended. A substantiated guard failure or visible regression wins unless stale evidence first blocks the packet; an unreviewed result is `NOT_VERIFIED`, not a tie. Paths and case labels must not reveal private source materials when publishing regression tests. See [worked case](../examples/ownership/case.json).
