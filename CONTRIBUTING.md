# Contributing to `editing-skills`

Every skill in this monorepo lives in its own self-contained directory under `skills/<skill-name>/` so it works seamlessly across `npx skills`, Claude Code, Google Antigravity, Cursor, and Codex.

## Adding a New Editing Skill

1. Create a folder `skills/<skill-name>/` using lowercase hyphenated naming (e.g. `skills/short-reframe/`, `skills/cutlist-assemble/`).
2. Add `SKILL.md` with YAML frontmatter (`name` and `description`):
   ```markdown
   ---
   name: your-skill-name
   description: >-
     Clear third-person description of what the skill does and when an agent should activate it.
   ---
   ```
3. Follow **progressive disclosure**:
   - Keep `SKILL.md` focused on the core workflow and CLI invocations.
   - Put deep parameter tables and format specs in `references/`.
   - Put runnable tools in `scripts/` (with isolated `.venv` bootstrapping if third-party Python packages are needed — never run global `pip install`).
4. Never commit raw media files (`*.mp4`, `*.mov`, `*.wav`), `.venv/`, or personal/machine-specific paths.
5. Run `./scripts/install.sh` to link and test your new skill locally before opening a PR.
