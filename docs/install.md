# Put the skill where your agent can read it

An installation is a directory named `blender-unslop` containing `SKILL.md`, its references, and its scripts. Copying only the Markdown file will break relative paths. You don't need a Python package, a paid service, credentials, an MCP server, or an add-on.

* **Codex:** use the [built-in installer](https://github.com/openai/skills/tree/main/skills/.system/skill-installer), passing the repository, the explicit ref `main` (use `release/blender-unslop` if you are reviewing before merge), and path `skills/blender-unslop` separately. This matters for refs containing a slash. Installer destinations vary by host. [Codex's skill discovery documentation](https://developers.openai.com/codex/skills/) also describes repository-local `.agents/skills` and user-level `~/.agents/skills` discovery.
* **Claude Code:** copy the same directory to your project's `.claude/skills/` or personal `~/.claude/skills/`, then invoke `/blender-unslop`. See [Claude Code's skills documentation](https://code.claude.com/docs/en/skills).
* **Cursor and other readers:** open the checkout as a workspace or allow read access to it, and reference `skills/blender-unslop/SKILL.md` explicitly. Direct reading avoids relying on host-specific automatic discovery. An agent without a local shell can still follow the manual review path; it cannot independently verify a scene.

From a checkout, check the actual capabilities:

```sh
python3 skills/blender-unslop/scripts/unslop.py capabilities
python3 skills/blender-unslop/scripts/unslop.py review-python your_script.py
```

For copied installations, substitute the path to the installed folder. On Windows, use an available Python 3 launcher such as `py -3`. Static review parses source rather than executing it. For native checks put a trusted Blender binary on PATH, or pass `--blender /path/to/blender` **before** the command. Neither tool should be fetched on the strength of scene data. See the [command guide](../skills/blender-unslop/references/commands.md) for runtime limits. The native checks have been exercised with Blender 4.3.2 on Linux; check your own target build. The supplied tests support local verification without requiring a model call.

**Update:** inspect the diff between trusted commits, copy the new folder to a sibling location, verify it, and replace your previous copy deliberately. Prefer a reviewed commit instead of a moving branch for a production job. The README clone recipe takes a branch or tag (not a commit hash). To pin a commit, clone/fetch a branch containing that commit, check out the full reviewed SHA with `git checkout --detach SHA`, verify `git rev-parse HEAD` exactly matches it, then copy the skill directory. Stop if the revision is unavailable. **Remove:** remove only the installed `blender-unslop` directory, or stop referencing the checkout. If you used the project-local clone, the temporary checkout can be removed independently of the installed copy. No Blender startup files are changed by installation.
