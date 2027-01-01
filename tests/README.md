# Reproduce the checks

From a clean checkout, run:

```sh
python3 -m unittest discover -s tests -v
```

The suite uses Python's standard library. The native tests require a local `blender` on PATH; a skipped test isn't proof of native behavior. Native jobs run with factory startup settings, auto-execution off and a single worker thread in a temporary directory. They build synthetic inputs and do not render a production scene. Do not substitute a file from an untrusted source: Blender is a native file parser, not a sandbox.

Headers and image metadata can be checked structurally; neither a current digest nor a matching frame number authenticates an artist or proves visual quality. See the [coverage ledger](../docs/coverage.md) for checks outside the runnable suite.

To include the optional official Codex Git installer test, set `CODEX_SKILL_INSTALLER` to the path of your locally installed `install-skill-from-github.py` before running the same command. It uses a fixture-only local Git mirror and an isolated destination, forbids network Git transports and verifies refusal to overwrite. When `codex` is installed, a separate local `skills/list` test verifies project discovery without a model call. The suite does not exercise a hosted Codex, Claude Code or Cursor conversation.
