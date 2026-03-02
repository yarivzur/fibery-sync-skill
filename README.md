# fibery-sync

An agent skill that turns a PRD into structured [Fibery](https://fibery.io/) entities — features, dev tasks with priorities, milestones, and acceptance criteria checklists — in a single command.

> Fibery is a genuinely flexible work management platform — one of the few tools where the data model adapts to how you actually think about product work, not the other way around. If you haven't tried it, it's worth a look.

## What it does

Point it at a PRD (any format) and your Fibery workspace. It will:

1. **Parse your PRD** — extracts features, tasks, milestones, and acceptance criteria using the agent's understanding of product documents
2. **Discover your Fibery schema** — adapts to whatever entity types, fields, and workflows you've set up (not hardcoded to a specific structure)
3. **Create Features** with rich text descriptions pulled from the PRD
4. **Break each Feature into dev Tasks** — with priorities (Critical/High/Medium/Low) mapped to your workspace's priority values
5. **Write acceptance criteria** into every task as interactive checklists
6. **Create Milestones** with timelines, deliverables, and success criteria

No templates, no config files. The agent reads your PRD, looks at your Fibery workspace, and figures out the mapping.

## Install

### Claude Code

```bash
# Option 1: Clone into your project's skills directory
git clone https://github.com/yarivzur/fibery-sync-skill.git /tmp/fibery-sync-skill
cp -r /tmp/fibery-sync-skill/fibery-sync .claude/skills/fibery-sync

# Option 2: Clone into your global skills directory (available in all projects)
git clone https://github.com/yarivzur/fibery-sync-skill.git /tmp/fibery-sync-skill
cp -r /tmp/fibery-sync-skill/fibery-sync ~/.claude/skills/fibery-sync
```

### skills.sh (Agent Skills ecosystem)

```bash
npx skills add yarivzur/fibery-sync-skill
```

> **Note:** The `npx skills add` command installs to `~/.agents/skills/`, which is the [Agent Skills standard](https://agentskills.io) path used by 40+ agents. Claude Code specifically looks in `.claude/skills/` (project-level or `~/.claude/skills/` globally). If you install via `npx skills add`, copy the skill to where Claude Code expects it:
> ```bash
> cp -r ~/.agents/skills/fibery-sync ~/.claude/skills/fibery-sync
> ```

## Usage

```
/fibery-sync path/to/your-prd.md
```

You'll be prompted for:
- **Fibery workspace URL** — e.g., `myworkspace.fibery.io`
- **API token** — from Fibery Settings > API Tokens

That's it. The skill handles schema discovery, entity creation, rich text population, and relationship linking automatically.

## Example output

From a single PRD, the skill created:

| | Count |
|---|---|
| Features | 6 |
| Dev Tasks | 34 |
| Milestones | 7 |

Every task got priority-tagged, linked to its parent feature, and populated with acceptance criteria checklists that render as checkboxes in Fibery.

## How it works

The skill combines two things:

- **Agent intelligence** for reading and decomposing the PRD (works with any PRD format — not a rigid parser)
- **A Python script** (`scripts/fibery_sync.py`) for reliable Fibery API calls — schema discovery, batch entity creation, and the two-step rich text workflow (get document secret, then PUT markdown content)

The script uses Python stdlib only. No pip install, no dependencies.

## What's in the box

```
fibery-sync/
├── SKILL.md                    # Agent instructions
├── references/
│   └── fibery-api.md           # Fibery API reference (auth, commands, gotchas)
└── scripts/
    └── fibery_sync.py          # API helper (stdlib only, no deps)
```

## Fibery API gotchas (so you don't have to learn them)

The skill and reference docs encode lessons from working with the Fibery API:

- Rich text fields can't be set on entity creation — you create the entity, get the document `secret`, then `PUT` markdown to `/api/documents/{secret}`
- Schema creation requires explicit system fields (`fibery/id`, `fibery/public-id`, `fibery/modification-date` with `required?: true`, etc.)
- Document fields need `fibery/entity-component?: true` in their meta or type creation silently fails
- Shell escaping breaks on complex JSON payloads — the script uses `urllib.request` instead of curl

## Requirements

- Python 3.9+
- A Fibery workspace with API access enabled
- A Fibery API token (Settings > API Tokens)

## License

Apache 2.0
