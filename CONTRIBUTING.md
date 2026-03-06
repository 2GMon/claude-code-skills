# Contributing

## Adding a Plugin

1. Create a directory under `plugins/` (internal) or `external_plugins/` (third-party)
2. Add `.claude-plugin/plugin.json` with required metadata
3. Add your plugin components (commands, skills, MCP config, etc.)
4. Register the plugin in `.claude-plugin/marketplace.json`

## plugin.json fields

```json
{
  "name": "plugin-name",
  "description": "What this plugin does",
  "author": {
    "name": "Your Name",
    "email": "you@example.com"
  }
}
```

## marketplace.json entry fields

| Field | Required | Description |
|-------|----------|-------------|
| `name` | yes | Plugin identifier (matches directory name) |
| `description` | yes | Short description shown in marketplace |
| `author` | yes | Author name/email |
| `source` | yes | Relative path (e.g. `"./plugins/my-plugin"`) or URL object |
| `category` | no | One of: `development`, `productivity`, `learning`, `security`, `testing`, `design`, `database`, `deployment`, `monitoring` |
| `homepage` | no | URL to plugin homepage or repository |
| `version` | no | Semantic version string |
| `tags` | no | Array of tags (e.g. `["community-managed"]`) |

## Skill format

```
skills/skill-name/SKILL.md
```

```markdown
---
name: skill-name
description: Trigger conditions for this skill
version: 1.0.0
---

# Skill content here
```

## Command format

```
commands/command-name.md
```

```markdown
---
description: Short description for /help
argument-hint: <arg> [optional]
allowed-tools: [Read, Glob, Grep]
---

# Command instructions here
```

## Review Checklist

- [ ] `plugin.json` present and valid
- [ ] Added to `marketplace.json`
- [ ] README.md included
- [ ] No hardcoded secrets or credentials
- [ ] Tested locally before submitting
