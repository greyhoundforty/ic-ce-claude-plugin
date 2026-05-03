# IBM Cloud Code Engine — Claude Code Plugin

A Claude Code plugin that bundles deep IBM Cloud Code Engine domain knowledge
and live API access into a single installable unit. Covers the IBM-specific
patterns, gotchas, and CLI conventions that are not well-represented in Claude's
training data.

---

## What this plugin provides

**8 skills** that activate automatically based on context:

| Skill | Covers |
|---|---|
| `code-engine-apps` | Creating, deploying, scaling, and troubleshooting CE applications |
| `code-engine-jobs` | Batch job definitions, array jobs, job runs, retry behaviour |
| `code-engine-builds` | Source-to-image builds, Buildpacks vs Dockerfile, ICR push |
| `code-engine-projects` | Project lifecycle, IAM roles, VPC-connected projects |
| `code-engine-secrets-configmaps` | Secret formats, configmaps, env-from and volume bindings |
| `code-engine-networking` | Custom domains, app visibility, egress IPs, service-to-service |
| `code-engine-observability` | CLI log streaming, Log Analysis forwarding, Monitoring metrics |
| `code-engine-service-bindings` | Binding COS, Cloudant, Event Streams, ICD to apps and jobs |

**Live API access** via the IBM Cloud MCP server — ask Claude to list projects,
query app status, check build runs, and more without leaving your conversation.

---

## Prerequisites

### IBM Cloud CLI

```bash
# Install the IBM Cloud CLI
curl -fsSL https://clis.cloud.ibm.com/install/osx | sh    # macOS
# https://cloud.ibm.com/docs/cli for Linux / Windows

# Install required plugins
ibmcloud plugin install code-engine
ibmcloud plugin install container-registry

# Verify
ibmcloud ce version
ibmcloud cr version
```

### Authentication

The MCP server runs `ibmcloud` commands on your behalf. You must be logged in
before starting a Claude Code session with this plugin:

```bash
ibmcloud login --apikey $IBMCLOUD_API_KEY -r us-south
ibmcloud target -g <resource-group>
```

If you use `fnox` for secret management:

```bash
fnox run -- ibmcloud login --apikey $IBMCLOUD_API_KEY -r us-south
```

---

## Installation

### Local (development / testing)

```bash
git clone git@github.com:greyhoundforty/ic-ce-claude-plugin.git
cd ic-ce-claude-plugin

# Start Claude Code with the plugin loaded
claude --plugin-dir .

# Or use the mise task
mise run test
```

### Global (permanent install)

Copy or symlink the plugin directory to your Claude Code plugins folder:

```bash
# macOS / Linux
ln -s "$(pwd)" ~/.claude/plugins/ibmcloud-code-engine

# Then start Claude normally — the plugin loads automatically
claude
```

---

## Usage

### Skills activate automatically

Just describe what you want to do — the right skill activates based on context:

```
"How do I deploy a private Docker image to Code Engine?"
→ activates code-engine-apps

"I need to run a batch job across 100 parallel workers"
→ activates code-engine-jobs

"My CE build is failing — no buildpack detected"
→ activates code-engine-builds

"How do I bind my COS instance to a CE application?"
→ activates code-engine-service-bindings
```

### Invoke a skill explicitly

```
/ibmcloud-code-engine:code-engine-apps
/ibmcloud-code-engine:code-engine-projects
/ibmcloud-code-engine:code-engine-jobs
/ibmcloud-code-engine:code-engine-builds
/ibmcloud-code-engine:code-engine-secrets-configmaps
/ibmcloud-code-engine:code-engine-networking
/ibmcloud-code-engine:code-engine-observability
/ibmcloud-code-engine:code-engine-service-bindings
```

### Live API queries (requires active ibmcloud login)

The MCP server wires the `ibmcloud` CLI directly. Ask Claude:

```
"List my Code Engine projects"
"What's the status of my my-app application?"
"Show me the last 5 build runs for my-build"
"Which resource groups do I have access to?"
```

### Reload after edits (no restart needed)

```
/reload-plugins
```

---

## Development

### Running tests

```bash
cd tests
pip install -r requirements.txt
pytest -v
```

Tests validate:
- Plugin manifest structure and required fields
- MCP config: correct server command, transport, and required CE tools
- Each skill: frontmatter completeness, description quality, required sections
  (Prerequisites, IAM, Common failure patterns), minimum content length

### Checking prerequisites

```bash
mise run check
```

Verifies `ibmcloud` CLI and required plugins are installed.

### Project structure

```
.
├── .claude-plugin/
│   └── plugin.json              # Plugin manifest
├── skills/
│   ├── code-engine-apps/
│   │   └── SKILL.md
│   ├── code-engine-builds/
│   │   └── SKILL.md
│   ├── code-engine-jobs/
│   │   └── SKILL.md
│   ├── code-engine-networking/
│   │   └── SKILL.md
│   ├── code-engine-observability/
│   │   └── SKILL.md
│   ├── code-engine-projects/
│   │   └── SKILL.md
│   ├── code-engine-secrets-configmaps/
│   │   └── SKILL.md
│   └── code-engine-service-bindings/
│       └── SKILL.md
├── tests/
│   ├── conftest.py
│   ├── test_manifest.py
│   ├── test_mcp_config.py
│   ├── test_skills.py
│   └── requirements.txt
├── .mcp.json                    # MCP server wiring (ibmcloud CLI)
├── mise.toml                    # Task runner
└── README.md
```

---

## MCP server details

The plugin uses the official IBM Cloud MCP server built into the `ibmcloud` CLI
(v2.23+). No separate server process is needed.

```json
{
  "mcpServers": {
    "ibmcloud": {
      "command": "ibmcloud",
      "args": ["--mcp-transport", "stdio", "--mcp-tools", "..."]
    }
  }
}
```

Tools enabled: `target`, `resource_groups`, `code-engine_apps`, `code-engine_job`,
`code-engine_project_*`, `code-engine_build_*`, `code-engine_buildrun_*`.

---

## Contributing

Skills live in `skills/<name>/SKILL.md`. Each file has YAML frontmatter
(`name`, `description`) followed by Markdown content. The `description` field
controls when Claude auto-activates the skill — keep it tightly scoped to
IBM Cloud / Code Engine topics to avoid false triggers on generic questions.

Run `pytest` before submitting a PR — the test suite catches missing sections,
stub content, and frontmatter issues automatically.
