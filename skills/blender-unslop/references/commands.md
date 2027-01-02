# Local workflow

From the installed skill directory, use Python 3.11+ (`hashlib.file_digest`). On Windows the launcher may be `py -3`. Inspect the bundled helpers before running them. No network, third-party Python module or add-on is required. Blender is optional for static source and PNG checks.

```sh
python3 scripts/unslop.py capabilities
python3 scripts/unslop.py review-python build_scene.py
python3 scripts/unslop.py --threads 2 --timeout 60 inspect setup.blend --scene Shot --view-layer Beauty --object Pillar --frame 24
```

Use `--blender PATH` **before** the subcommand for a trusted binary. Timeout (1–600 seconds per Blender invocation) and threads (1–16) go there too. Match the production Blender build; do not assume that a newer build round-trips an older project. A missing executable leaves the AST, PNG checks and expert procedures usable. Discoverable host `bpy` is not a successful import; the background handshake exercises embedded `bpy` independently.

**Static review.** Parses and compile-checks up to 1 MiB in the host Python grammar without importing or executing the input. Gate A here is syntax, not a full effects review. Selected call patterns receive line numbers and a follow-up test. Resolve dynamic dispatch, handlers and multi-file imports separately. Syntax errors exit 1. An advisory signal exits 0 with `status=REVIEW`; a clean parse is not permission to execute.

**Inspect.** Factory startup, background process, auto-execution disabled. Repeat `--object` to focus the measurement. Use exact scene and view-layer names for a multi-scene file, or omit both for its active context. With no selection inspect the selected layer, not excluded collections. Names must resolve uniquely; choose a different unambiguous scope for linked-name collisions. An unevaluated selected object, blocked auto-execution or invalid driver on an evaluated object/its data or shape keys refuses the snapshot; even a nonselected parent can corrupt a selected transform. This bounded graph check is conservative, not complete dependency or driver validation. Auto-execution stays disabled. The worker updates that layer and verifies its viewport depsgraph before measuring. Output includes owners, world matrices, evaluated bounds, source/evaluated mesh fingerprints, nominal source/evaluated triangles (polygon loops minus two per face, not render cost), modifier order, UV/attribute inventory and boundary/winding counts. For modern `CURVES` (not legacy spline curves), compare offsets, owners and typed POINT/CURVE values, including position and radius when present. Unmeasured attribute types are named, not silently treated as equal. A curve hash is not a swept-radius contact test. Geometry Nodes and collection/vertex/face instancers retain measured mesh/curve components, but their complete output bounds and equality are not established, with or without an optional GN instance probe. Such carriers have no whole-set AABB and keep an otherwise unchanged comparison PARTIAL, as do unmeasured curve values. A positively observed zero-vertex non-instanced mesh also has no AABB, but is not an unknown output. Two legacy snapshots without a view-layer witness remain readable but cannot establish that context; recapture both for a scoped comparison. Three-axis world AABB overlap is a broad-phase **candidate**, not contact. Exact penetration, render-time modifiers, UV coordinates, shader graphs, animation curves, simulations and linked-file contents are outside this fingerprint. No arbitrary script or expression can be supplied. Blender is a native parser; the launcher passes a short OS/graphics/locale environment allowlist rather than forwarding the host environment. The native process retains host filesystem/process privileges; this is **not a sandbox**. Open trusted files only, or use an externally isolated environment; if neither is available, stop at static evidence.

**Budget.** One probe checks one frame and never renders. Default two threads, 90 seconds per Blender subprocess; copy/reopen uses several. Maximum scene 512 MiB, 128 selected objects, 16,384 inventoried objects, 750,000 vertex/edge/loop elements per mesh and three million in a snapshot. For `CURVES`, a column is limited to 8 million scalar values and a probe to 32 million. `--node-cost` walks at most 65,536 viewport instance records; beyond the cap, counts are unknown, not truncated estimates. Inspect direct node groups up to 4,096 nodes and 16,384 links; other graphs stay outside that witness. Driver validity checks cover at most 16,384 evaluated object records and 65,536 direct driver records. These bounds apply after Blender loads/evaluates data; they are **not OS memory limits**. A heavy modifier can exhaust memory sooner. For an unknown cost use a proxy or an appropriately isolated worker with an OS cap. Excess scope is refused rather than silently sampled.

**Observe a change.** Save JSON in an empty job directory; shell redirection can overwrite files. Compare requires matching scene, layer, depsgraph mode, frame **and subframe**, Blender version, probe options and object set. Explicit --frame selects a whole frame (zero subframe); omitted --frame retains the saved time. Old snapshots without the new temporal or instance witness remain readable, not complete; recapture both when contexts differ. Failed/blocked reports cannot be compared. Reuse a scoped snapshot instead of repeatedly loading a large archive only while source and dependency revisions, tool/build and evaluated context all match. Reopen after edits; if a dependency cannot be pinned, do not use cached evidence. Recollect both sides when comparing an old unnamed-layer record with a new one. After creation or deletion, declare a different review scope. An identical geometry digest does not imply identical appearance.

```sh
python3 scripts/unslop.py inspect base.blend --object Left --object Right > before.json
python3 scripts/unslop.py inspect candidate.blend --object Left --object Right > after.json
python3 scripts/unslop.py compare before.json after.json
```

**One executable remedy.** Making a mesh single-user is correct only when edits should *not* propagate to other owners. Generate a plan; review revision, target, owners, write set, unknowns and rollback. With permission:

```sh
python3 scripts/unslop.py plan-isolate base.blend --object Left > plan.json
python3 scripts/unslop.py isolate-mesh base.blend --plan plan.json --output local-copy.blend --approve
```

Planning requires a local shared mesh. Execution additionally requires one local scene, no library links or overrides, no unlinked objects, no animated mesh data or shape keys on the target, and understood mesh users; incomplete component or evaluation coverage is refused before staging. Stage beside the source, retain relative file bases, bind only the target to a new local mesh. Reopen separately; verify the original digest, exact owner split, geometry and remaining measured state before publishing the new file. The filesystem must support hard links for exclusive publication. Stale plans, existing outputs and already-local targets are refused. Keep/reopen the original to roll back; no source is deleted. Other repair paths are bounded expert procedures, not hidden automatic edits.

**Verify a frame.** Record the expected binding *when the trusted render job produces its output*, not from the suspect PNG during verification:

```sh
python3 scripts/unslop.py record-frame frame0024.png --scene shot.blend --frame 24 > expected.json
python3 scripts/unslop.py check-frame frame0024.png --scene shot.blend --frame 24 --manifest expected.json
```

Compare PNG integrity, decompressed scanlines, frame, dimensions and hashes against the declared binding. Accept either the record-frame envelope or its five-field data object (plus the documented producer digest when used). Unknown binding fields are refused, not ignored. The manifest records an operator-declared association. Its five fields do not cover render overrides, linked assets, caches or job-specific settings; a digest does not prove who rendered the pixels. Retain the job ID, camera, settings, dependencies and log. PNG only, noninterlaced, ≤16 MP, ≤64 MiB decoded; select an approved external decoder for other formats. For a sequence compare expected frame numbers against the job range and verify *all* deliverables; report sampling separately.

**Result.** JSON stdout, human-readable `--help`. Exit 0: completed measurement, plan or review (possibly PARTIAL/REVIEW). Exit 1: check failed. Exit 2: blocked, invalid input, unavailable runtime or timeout. Read the scope, findings and limits; zero is not visual acceptance. A crashed worker is not a clean result.

**Expert evidence.** `python3 scripts/unslop.py verify-case examples/ownership/case.json` demonstrates the case checker. See [acceptance](acceptance.md) before interpreting the result.

**In-memory render overrides.** The five-field PNG receipt stays available. For a job where the same saved frame can render in different poses, import the bundled `scripts/producer_state.py` into your trusted producer. After applying overrides and before rendering that scene/layer, call `capture_state(source_sha256=verified_source_digest, controls=["Head"])`; supply actual objects with shape keys, or an empty list if none need coverage. Write the returned dictionary as JSON next to the render job. Current producer-state v2 captures evaluated camera/light transforms, type-specific light shape, selected render settings including Cycles adaptive and volume settings, and named morph values. V1 states remain readable but lack those additional witnesses. State version participates in the digest; a v2 expected state cannot validate a v1 receipt. Keep a separately approved expected state; collect it from the intended setup, **not** by copying the suspect job's sidecar.

```sh
python3 scripts/unslop.py record-frame shot.png --scene shot.blend --frame 24 --producer-state actual.json > receipt.json
python3 scripts/unslop.py check-frame shot.png --scene shot.blend --frame 24 --manifest receipt.json --producer-state expected.json
```

The verifier compares state content independent of JSON formatting. A state-bound receipt cannot silently fall back to a byte-only check. The witness is supplied by the producer, not authenticated provenance. Image width and height are independently checked against the recorded PNG, not inferred or authenticated from the producer settings. Non-selected controls, shader graphs, compositor, external caches, render-time handlers and engine-specific overrides can still change pixels. Add job-specific evidence and visual review where they matter.
