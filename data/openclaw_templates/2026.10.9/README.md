# OpenClaw 2026.10.9 stock workspace templates (unmodified)

- Package: `openclaw@2026.10.9` from npm, installed locally in `~/openclaw-a2`
  (`npm install --ignore-scripts openclaw@2026.10.9`, node v24.22.2).
- Source path inside the package: `node_modules/openclaw/docs/reference/templates/`.
  Every file in this folder except this README is a byte-identical copy (`diff -r` clean on 2026-12-04).
- The runtime reads templates from that same folder: `resolveWorkspaceTemplateSearchDirs()`
  (`dist/workspace-templates-*.mjs`, source `src/agents/workspace-templates.ts`) resolves
  `<package root>/docs/reference/templates`, and `loadWorkspaceTemplate()` (`dist/workspace-*.mjs`,
  source `src/agents/workspace-template-load.ts`) strips the YAML frontmatter and leading whitespace
  before writing the file into a new workspace.

## What the runtime uses

| File | Seeded into a new workspace | Injected into the system prompt |
|---|---|---|
| `AGENTS.md` | yes | yes (all sessions; the only file sub-agents get) |
| `SOUL.md` | yes (optional) | yes |
| `IDENTITY.md` | yes (optional) | yes |
| `USER.md` | yes (optional) | yes, capped at 4,000 chars |
| `BOOTSTRAP.md` | only for brand-new workspaces, deleted after first-run setup | yes while it exists |
| `MEMORY.md` | no template; user/agent-written | main session only, when present |
| `TOOLS.md` | no, retired ("TOOLS.md is retired") | no (`doctor --fix` merges it into AGENTS.md) |
| `HEARTBEAT.md` | no, retired | no |
| `BOOT.md` | no; run by the disabled-by-default `boot-md` hook at gateway start | no |
| `*.dev.md` | only for the `--dev` profile | as the corresponding file in that profile |
| `roles/*` | only for bundled team roles (coordinator, researcher, reviewer, writer) | as that role's AGENTS.md |

The A2 harness (`a2.memory`, `prompt_style: openclaw`) reads `AGENTS.md`, `SOUL.md` and `IDENTITY.md`
from here; see `docs/openclaw_prompt_assembly.md`.
