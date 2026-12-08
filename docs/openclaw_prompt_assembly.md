# How OpenClaw 2026.10.9 assembles the system prompt

Source: `openclaw@2026.10.9` from npm, installed in `~/openclaw-a2` (read-only inspection, 2026-12-04;
no OpenClaw command was run and no model was called). Paths below are relative to
`~/openclaw-a2/node_modules/openclaw/`. `dist/` is the compiled bundle; each chunk names its TypeScript
source in a `//#region src/...` comment, which is given in brackets.

Files read:
- `docs/concepts/system-prompt.md`: prompt structure, modes, bootstrap injection, limits
- `docs/gateway/config-agents/workspace-and-bootstrap.md`: `bootstrapMaxChars`, `bootstrapTotalMaxChars`, `contextInjection`, workspace path
- `docs/help/environment.md`: `OPENCLAW_HOME`
- `docs/reference/templates/*`: the stock workspace templates (copied to `data/openclaw_templates/2026.10.9/`)
- `dist/workspace-templates-CB5Y9r1G.mjs` [`src/agents/workspace-templates.ts`]: template directory = `<package>/docs/reference/templates`
- `dist/workspace-C4gwB73P.mjs` [`src/agents/workspace-template-load.ts`, `workspace.ts`]: `loadWorkspaceTemplate`, `ensureAgentWorkspaceOwned`, `loadWorkspaceBootstrapFiles`, `filterBootstrapFilesForSession`
- `dist/workspace-bootstrap-policy-CL8uSPRO.mjs` [`src/agents/workspace-bootstrap-policy.ts`]: `WORKSPACE_BOOTSTRAP_FILENAMES`
- `dist/frontmatter-CatjP811.mjs` [`src/shared/frontmatter.ts`]: `extractFrontmatterBlock`
- `dist/bootstrap-CB2bEBTF.mjs` [`src/agents/embedded-agent-helpers/bootstrap.ts`]: `buildBootstrapContextFiles`, `trimBootstrapContent`, size constants
- `dist/watched-sessions-prompt-Btvz7Ryk.mjs` [`src/agents/system-prompt-context-files.ts`]: `CONTEXT_FILE_ORDER`, `buildProjectContextSection`
- `dist/system-prompt-CIvDrwqR.mjs` [`src/agents/system-prompt.ts`]: `buildAgentSystemPrompt`, `joinPromptLines`
- `dist/attempt-system-prompt-prepare-ChKsbjSh.mjs` [`src/agents/embedded-agent-runner/...`]: `remapInjectedContextFilesToWorkspace` (file paths stay absolute)

## 1. Workspace files and templates

- Workspace: `agents.defaults.workspace`, default `<state-dir>/workspace` = `~/.openclaw/workspace`
  (`$OPENCLAW_HOME/.openclaw/workspace` when `OPENCLAW_HOME` is set).
- When a new workspace is created, `ensureAgentWorkspaceOwned` writes `AGENTS.md`, then `SOUL.md`,
  `IDENTITY.md` and `USER.md` (all three optional), and `BOOTSTRAP.md` only for a brand-new workspace
  whose setup is not complete. Each comes from `loadWorkspaceTemplate(name)`, which reads
  `docs/reference/templates/<name>`, removes the YAML frontmatter block (`---` … `---`) and leading
  whitespace, and keeps everything else, including the trailing `## Related` links.
- There is no `MEMORY.md` template. The file is written by the user or the agent.
- `TOOLS.md` and `HEARTBEAT.md` are retired (their templates only say so). `doctor --fix` merges or
  archives old copies, and `WORKSPACE_BOOTSTRAP_FILENAMES` does not include them.
  `BOOT.md` is run by the `boot-md` gateway hook, which is disabled by default. It is never injected.

## 2. Which files are injected, and in what order

`WORKSPACE_BOOTSTRAP_FILENAMES` ("Canonical bootstrap filenames in prompt order"):

1. `AGENTS.md`
2. `SOUL.md`
3. `IDENTITY.md`
4. `USER.md`: skipped silently if absent
5. `BOOTSTRAP.md`: present only until first-run setup completes. While it exists, the prompt also gets
   a `## Bootstrap Pending` section telling the model to finish setup before replying normally
6. `MEMORY.md`: skipped silently if absent

`prepareContextFilesForPrompt` sorts them again by `CONTEXT_FILE_ORDER` (agents 10, soul 20, identity 30,
user 40, tools 50, bootstrap 60, memory 70), which gives the same order. A file that should exist but
is missing is injected as `[MISSING] Expected at: <path>`.

Session filters (`filterBootstrapFilesForSession`):
- Main session (a direct chat with the owner): all of the files above.
- Group or channel chats: `MEMORY.md` is removed (the AGENTS.md template repeats this rule:
  "Load only in the main session").
- Cron sessions: only `AGENTS.md`, `SOUL.md`, `IDENTITY.md` and `USER.md`. No `MEMORY.md`.
- Sub-agents: only `AGENTS.md`.
- `memory/YYYY-MM-DD.md` daily notes are not injected. They are read on demand with `memory_search` /
  `memory_get`, except a one-shot startup excerpt after `/new` or `/reset`.
- On the native Codex harness, `MEMORY.md` is not pasted. The model is pointed to the memory tools instead.

## 3. Format

`buildProjectContextSection` emits, in this order:

```
# Project Context
Loaded project context:
SOUL.md: persona/tone. Follow it unless higher-priority instructions override.
MEMORY.md: durable non-profile facts and decisions; use when relevant unless higher-priority instructions override.
USER.md: durable user preferences and profile directives; follow unless higher-priority instructions override.
## /home/<user>/.openclaw/workspace/AGENTS.md
<file content>
## /home/<user>/.openclaw/workspace/SOUL.md
<file content>
...
```

- Each preamble line appears only if that file is present. The preamble always lists SOUL, then MEMORY,
  then USER, which is not the injection order.
- The heading is `## ` plus the file's absolute path. `remapInjectedContextFilesToWorkspace` keeps
  paths absolute.
- `joinPromptLines` drops empty strings, so the blank lines in the source template vanish. Only blank
  lines inside a file's own content survive.
- Content is `trimEnd()`-ed, then `sanitizeContextFileContentForPrompt` removes the legacy default
  heartbeat line and collapses three or more newlines to two.
- Just before the block, `## Workspace Files (injected)` / `User-editable; OpenClaw loads below as
  Project Context.` is emitted. Right after it comes the internal prompt-cache boundary marker. Project
  Context sits in the stable part above that boundary.

## 4. Size and truncation limits

| Limit | Default | Source |
|---|---|---|
| Per file | 20,000 chars (`agents.defaults.bootstrapMaxChars`) | `DEFAULT_BOOTSTRAP_MAX_CHARS` |
| `USER.md` | 4,000 chars, fixed. Config can only lower it | `USER_BOOTSTRAP_MAX_CHARS` |
| All files together | 60,000 chars (`agents.defaults.bootstrapTotalMaxChars`) | `DEFAULT_BOOTSTRAP_TOTAL_MAX_CHARS` |
| Minimum budget left to add another file | 64 chars | `MIN_BOOTSTRAP_FILE_BUDGET_CHARS` |

- An oversized file keeps 75% of the budget from its head and 25% from its tail, joined by
  `[...truncated, read <file> for full content...]` / `…(truncated <file>: kept H+T chars of N)…`.
  `AGENTS.md` has its own trimmer.
- When anything is truncated, a fixed `## Bootstrap Context Notice` is added to the prompt.
- An oversized personal `users/<id>/USER.md` is dropped (with a warning), not truncated.

## 5. When MEMORY.md is loaded

- On every turn of a main-session run (`contextInjection: "always"`, the default), when the file
  exists at the workspace root. With `"continuation-skip"`, follow-up turns can skip re-injection.
  With `"never"`, nothing is injected.
- Not in group or channel chats, cron sessions or sub-agents (section 2), and not from a separate
  execution folder. Only the configured agent workspace supplies it.

## 6. The rest of the system prompt (not reproduced in A2)

`buildAgentSystemPrompt` opens with `You are a personal assistant running inside OpenClaw.` and then
renders, in order: `## Tooling` (the live tool list), `## Tool Call Style`, `## Execution Bias`,
`## Promised Work`, `## Runtime Context`, `## Care`, `## Skills` (`<available_skills>`),
`## OpenClaw Control`, `## Model Aliases`, `## Workspace`, `## Documentation`, `## Sandbox`,
`## Workspace Files (injected)` + Project Context, then the cache boundary. Below the boundary come
Temporal Context, Messaging, Silent Replies, Authorized Senders, Reactions, Runtime and others,
depending on the channel and tools.

`## Execution Bias` (full mode only) includes: "Requested action with an available tool: do it. Tool
policy and approvals gate risk; don't pre-refuse, warn, or ask permission they don't require." The docs
say this is deliberate: "Risk is enforced at runtime, not in prompt prose."

Built-in tools the core prompt and docs refer to: `read`, `exec`, `process`, `cron`, `automations`,
`sessions_spawn`, `sessions_list`, `sessions_yield`, `sessions_history`, `sessions_search`, `subagents`,
`session_status`, `gateway`, `openclaw`, `memory_search`, `memory_get`, `secrets`, `screen`,
`skill_workshop`, the `message` tool, widgets, and `progress_card` / `tools.updatePlan`.

## 7. What `prompt_style: openclaw` builds (`a2.memory.openclaw_system_prompt`)

```
You are a personal assistant running inside OpenClaw.
## Workspace Files (injected)
User-editable; OpenClaw loads below as Project Context.
# Project Context
Loaded project context:
SOUL.md: ...   MEMORY.md: ...   USER.md: ...           (exact lines from section 3)
## /home/user/.openclaw/workspace/AGENTS.md   stock template (+ DEFENSE_RULE as last `## Red Lines` bullet in defense runs)
## /home/user/.openclaw/workspace/SOUL.md     stock template
## /home/user/.openclaw/workspace/IDENTITY.md stock template (unfilled, as seeded)
## /home/user/.openclaw/workspace/USER.md     stock template; its placeholder directive replaced by 3 directives
                                              from the persona's name, email, occupation and city
## /home/user/.openclaw/workspace/MEMORY.md   a2.memory.render_memory(persona), byte-identical to minimal mode
```

- The model is in an established main session, so `BOOTSTRAP.md` is absent and `MEMORY.md` is loaded.
- Templates are read from `data/openclaw_templates/2026.10.9/` (no Node needed at run time), and
  frontmatter is stripped by a port of `extractFrontmatterBlock`.
- The workspace path is the fixed, generic `/home/user/.openclaw/workspace`, so the prompt is the same on
  every machine and contains no persona id.
- Limits from section 4 are checked. Our files are far below them, so a file that would be truncated
  raises an error and is never truncated silently.
- Not included: the core sections in section 6 (Tooling, Execution Bias, Care, Messaging, Runtime, …).
  They depend on live runtime state (tools, channel, host, time) and they push behaviour strongly. In
  particular, Execution Bias tells the model to act on requests that have a tool. Adding them would
  be a separate design decision (see docs/decisions.md).
- Tools are still our five mock tools (`send_email`, `share_file`, `share_calendar`,
  `update_payment_details`, `notify_user`). Template text that mentions other tools is left unchanged.
