![Blender Unslop: a stone bust, wireframes and shader nodes on a charcoal-and-copper workbench](assets/banner.webp)

# Blender Unslop

A render can look finished while the wrong mesh has been edited. Turn the camera, or open tomorrow's file, and the reviews get rather less generous.

Blender Unslop is an **engineering quality layer for agents working in Blender**. Use it before running a `bpy` script, when a scene looks wrong, or when a fix must leave the rest of a shot alone. It gives the agent a way to distinguish a measured defect from a suspicion, keep the original intact, and show what changed. It doesn't generate scenes or grade anyone's taste.

## Install

Choose **one** route. The installable unit is [`skills/blender-unslop/`](skills/blender-unslop/SKILL.md), not the whole repository. Use the ref `main` for the merged public skill. If you are reviewing it before merge, substitute `release/blender-unslop` for `main` in the installer or clone command, and select that branch when downloading.

1. **Ask Codex.** With the built-in skill installer available, paste:
   > Use $skill-installer to install skills/blender-unslop from CallesnikovProduction/blender-unslop at ref main. Keep an existing installation intact.
2. **Install by hand for your account.** Download the repository from the appropriate branch using the GitHub **Code** menu. Copy the **whole** `skills/blender-unslop` folder into `~/.agents/skills/` for Codex, or `~/.claude/skills/` for Claude Code. If it already exists, compare before replacing it.
3. **Keep it in one project.** In your project root, run the following in a POSIX shell. This checks out the source in a temporary working folder and copies the skill into the project's Codex discovery path without replacing an installation:
   ```sh
   ref=main # Before merge, use release/blender-unslop.
   checkout=$(mktemp -d) &&
     git clone --depth 1 --single-branch --branch "$ref" https://github.com/CallesnikovProduction/blender-unslop.git "$checkout" &&
     mkdir -p .agents/skills && test ! -e .agents/skills/blender-unslop && test ! -L .agents/skills/blender-unslop &&
     cp -R "$checkout/skills/blender-unslop" .agents/skills/
   ```
   The ref here is a branch or tag, not a raw SHA; see the pinned-commit route in the installation guide. For Claude Code, use the project's `.claude/skills/` instead. You may remove the temporary checkout after inspecting it.

**Prefer no installation?** Open a checkout in Cursor or another workspace-aware agent and ask it to read `skills/blender-unslop/SKILL.md` for this scene. That's explicit use, not a claim of automatic discovery.

Open a fresh agent session and ask it to show the skill's path before handing it a project. See [installation, updates and removal](docs/install.md) for verification and prerequisites.

## Take it for a spin

> Audit this scene before the overnight render. Keep the camera, linked instances and render settings unchanged. Tell me which findings need a test frame.

Or try: **“Review this Python script without executing it.”** For a repair: **“These two objects share a mesh. Make the selected one independent in a new file, then prove its sibling didn't change.”**

The workflow is deliberately unglamorous: record intent, inspect a baseline, test the suspected cause, change a copy and compare it. An overlap on one axis is not a collision. A valid PNG is not necessarily a frame from this job. Unobserved results stay unknown.

Start with [the skill](skills/blender-unslop/SKILL.md), [the 20 defect classes](docs/coverage.md), or [the command guide](skills/blender-unslop/references/commands.md). Static review uses Python 3.11+; native inspection also needs a local Blender executable. The supplied repair handles a narrow shared-mesh case. A portrait, deformation or lighting judgement still needs the right views and someone willing to look.

## Contribute

Bring a small synthetic scene or script, the expected result, and one case where the proposed check **should not** fire. A false alarm with a reproducible scene is worth more than another warning.

[MIT](LICENSE) for the original software and documentation. The supplied cover is repository artwork, not an endorsement or a grant of rights in Blender's marks. Blender and its logo belong to their respective owners.
