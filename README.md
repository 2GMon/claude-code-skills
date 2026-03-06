# claude-skills

Claude Code plugin marketplace.

> **Note:** Install plugins only from sources you trust. Anthropic does not control third-party plugins.

## Structure

```
claude-skills/
├── .claude-plugin/
│   └── marketplace.json   # Marketplace metadata and plugin list
├── plugins/               # Internal plugins
│   └── example-plugin/    # Reference implementation
├── external_plugins/      # Third-party / community plugins
├── CONTRIBUTING.md
└── README.md
```

## Plugin Structure

Each plugin follows this layout:

```
plugin-name/
├── .claude-plugin/
│   └── plugin.json        # Plugin metadata (required)
├── .mcp.json              # MCP server configuration (optional)
├── commands/              # Slash commands (optional)
│   └── command-name.md
├── skills/                # Skill definitions (optional)
│   └── skill-name/
│       └── SKILL.md
├── agents/                # Agent definitions (optional)
├── hooks/                 # Hook scripts (optional)
└── README.md
```

## Installation

```
/plugin install <plugin-name>@claude-skills
```

Or browse via `/plugin > Discover` after adding this marketplace.

## Contributing

See [CONTRIBUTING.md](./CONTRIBUTING.md) for guidelines on submitting plugins.
