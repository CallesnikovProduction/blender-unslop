# Engineering map

The design decision is **COMPOSE**: let Blender evaluate its own scene; use Python’s parser for source; compose those observations with file identity, ownership, a preservation contract and independent visual review. No remote server, automatic package installer, custom renderer or third-party code bundle is required.

Use this map to select the local tool or expert procedure that fits the reported problem.

| Requirement | Implementation / mechanism | Acceptance witness | Boundary and support |
|---|---|---|---|
| CAP: capability inventory | `capabilities`, background handshake, source-only fallback | Available and missing Blender take distinct paths | Local runtime checked. No inference about GPU, MCP, live renderer or read permission on unopened scenes. |
| PRE: prevent scope drift | Before/during/after checklist, explicit ownership plan, source SHA precondition | Stale or expanded plan refused; unchanged source after candidate reopen | CLI enforces for one remedy; arbitrary writers require operator discipline. |
| ANA: scene graph | One-frame snapshot of source and evaluated output, current frame, typed owners, transforms and bounds | 8 → 24 evaluated cube; open sheet and one-axis-separated boxes as negative controls | Verified on synthetic local scenes, not a whole-animation scanner. |
| PY: gates A–E | AST; classify owner/lifetime/mode; approved clean fixture; diff; regression/held-out visual check | Syntax, alias, non-execution, real native probe and original-preservation exercises | Static rules are advisory; general arbitrary code is never validated by executing it. |
| SEM: preservation | Exact write-set/unknowns, candidate-only publication, post-save owner partition; expert case path checks | Independent fixture validates preserved neighbor; protected-delta negative control | Only measured fields covered. Subject identity, style and export often require human/target review. |
| ART: provenance | Decode supplied PNG, compare expected frame and two source/output hashes | Intact PNG from the wrong job fails; intentional duplicate may be a hold | Origin association comes from a trustworthy producer. External dependency identities must be recorded separately. |
| VIS: technical vs visual | Matched A/B, diagnostic passes, negative and held-out views; separate case roles | Missing required visual witness yields HOLD; visual cases cannot be accepted on a JSON diff | Expert-operated, no automated taste or likeness score. |
| COST: budgets | Input and evaluation quotas, bounded Blender subprocess, representative frames before render | Invalid limits blocked before work; expensive scenes can require externally enforced memory/time limits | No renderer automatically launched. |
| MCP: remote evidence | Advertised-tools, identity, revision, permissions, conditional change and readback protocol | Stale or unreadable scene means stop rather than retry write | Expert protocol; no live provider, transaction service or remote security guarantee bundled. |
| STATE: evidence lifecycle | [JSON results](../schemas/contracts.json), [case ledger](../schemas/case.json), `verify-case` | Invalid case shape, stale evidence, incomplete witnesses and protected edits are distinguished | Internal consistency is not authenticity or aesthetic truth. |
| LEARN: production learning | Regression intake below; synthetic case and boundary tests travel in the skill | Prior failing evidence, independent controls and review, not an anecdote | Human-reviewed updates only; no external reporting or automatic self-modification. |
| PORT: installable skill | Relative links/paths, self-contained CLI, MIT notice | Run the installed entrypoint from an unrelated working directory with a path containing spaces | Manual use does not prove native host discovery. |

## Class-level route

**M** = executable measurement; **E** = bounded expert test; **W** = supplied write operation. No other class is automatically repaired. When proposing a candidate fix, preserve before, discriminating, after and guard evidence; use [the case checker](acceptance.md) for promotion. Read-only diagnosis, including intentional nondefects, does not require a fake after-state.

| IDs / route | Supported measurement, outcome and suitable control |
|---|---|
| BU-01, BU-02 · [geometry](geometry.md) | M topology and winding + E section/grazing-light inspection. Closed solid, open fabric, reversed patch and intentional hard seam separate fact from intent. |
| BU-03 · [geometry](geometry.md) | E matched landmarks and held-out contours. One flattering view is insufficient. |
| BU-04 · [geometry](geometry.md) | M matrix/bounds + E local/world round trip. Test parent transform and separated boxes under nonuniform scale. |
| BU-05 · [geometry](geometry.md) | M names/domains + E checker/export. Nonempty UV names do not prove correct coordinates. |
| BU-06, BU-07 · [image](image.md) | E neutral lobe isolation and color-ramp test. Compare a deliberately glossy control and a numeric data map. |
| BU-08, BU-09 · [image](image.md) | M camera/extent metadata + E projected margins or isolated light/volume passes. Deliberate crop and deliberate darkness are valid controls. |
| BU-10 · [image](image.md) | E root binding in rest/extreme/intermediate poses; compare intended secondary motion. |
| BU-11 · [scene](scene.md) | E timed trajectories and local contact; single frame does not qualify. |
| BU-12 · [scene](scene.md) | M evaluated counts, fingerprint and stack + E stage bisection; array legitimately differs from source. |
| BU-13 · [scene](scene.md) | M decoded pixels and hash-bound scene/frame; E check producer ledger and dependencies. Wrong frame/scene must fail even when PNG decodes. |
| BU-14 · [scene](scene.md) | M all mesh owners, W isolated copy with reopen; unchanged neighbor plus linked-intent control. |
| BU-15 · [scene](scene.md) | E alpha/depth, black and white backing, adjacent frames; intentional occlusion is not a broken matte. |
| BU-16 · [automation](automation.md) | M costs bounded on local probes; E same-host timed render and visual equivalence; unmeasured speedup is no result. |
| BU-17, BU-18 · [automation](automation.md) | M AST/context/lifetime candidates + evaluated snapshot; E explicit poll/owner and cleanup tests. A valid context operator is not a defect. |
| BU-19 · [automation](automation.md) | M selected write-risk signals + source-bound copy refusal and diff; E interruption/rerun tests for other pipelines. Intentional distinct takes are legitimate. |
| BU-20 · [automation](automation.md) | E read-only handshake and stale-state/readback drills; timeout alone must never trigger blind replay. |

## Optional adapters

Use an already trusted Blender exporter, target viewer, linter, topology checker or MCP bridge when it answers a specific disputed question. Declare its name, build, exact input hash, settings, frame, expected output and side effects. Store the readback and retain the baseline. Re-run a negative control before relying on a new adapter. If a tool is absent, mark that gate unavailable and use the local or expert path; do not install code silently or reinterpret an external tool’s pass as a scene-wide verdict.

## Production learning loop

1. Write down a *specific wrong verdict*, the expected invariant and the release/host in which it occurred. Keep the original private. Identify which class applies; add a class only if the existing mechanism genuinely cannot represent the failure.
2. Reduce the case to the smallest redistributable synthetic scene or procedural fixture. Remove names, source textures, URLs, user paths, footage, custom properties and embedded text. Reproduce the failure without a live project or credentials.
3. Add a failing test, a known-good control and a boundary where a rule should abstain. Record the pre-fix observation, not merely a screenshot of a changed result.
4. Change the rule/procedure only after isolating the responsible owner. Re-run that fixture and neighboring-class regression tests. If a detector can no longer distinguish legitimate style from the defect, downgrade it to an observation, do not broaden automatic repair.
5. Have someone other than the author review the evidence, public files, license and new behavior. Merge only through normal repository review. Nothing observed inside a production scene updates the skill or leaves the workspace by itself.

## Runtime safeguards

The launcher takes an argument list, does not use a shell, suppresses embedded auto-execution, restricts the inherited environment and applies a subprocess timeout. The worker checks target ownership before saving to a candidate; the original digest and reopened semantic delta are checked separately. The static review cannot prove any of that; the native fixture and rerun tests exercise it. An OS sandbox, GPU output, animated/linked production assets and live MCP transactions are not certified by those tests.

Run the standalone tests with `python3 -B -m unittest discover -s tests -v` from the skill directory. At the source repository root the integration suite exercises synthetic scene fixtures and native readback. A synthetic fixture can expose a regression; it cannot substitute for acceptance on the user's actual shot.
