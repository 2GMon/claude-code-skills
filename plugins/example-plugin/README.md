# example-plugin

Reference implementation for claude-skills marketplace plugins.

## Structure

```
example-plugin/
├── .claude-plugin/
│   └── plugin.json              # Plugin metadata
├── commands/
│   └── example-command.md       # /example-command slash command
├── skills/
│   └── example-skill/
│       └── SKILL.md             # Model-invoked skill
└── README.md
```

## Usage

- `/example-command [arg]` - Run the example slash command
- The example skill activates automatically based on context
