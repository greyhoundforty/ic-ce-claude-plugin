---
name: code-engine-apps
description: Use this skill when the user wants to create, deploy, update, scale, or troubleshoot IBM Cloud Code Engine applications. Triggers on keywords like 'deploy app', 'create application', 'scale to zero', 'rolling update', 'CE app', 'Code Engine application', 'registry secret', or 'private image deploy'.
---

# Code Engine Applications

> **Skill status:** Phase 2 — full content coming in the next development session.

This skill will cover:
- Creating and deploying CE applications from container images
- Registry access secrets for private images (ICR and external registries)
- Updating applications and the `--wait` flag behavior difference vs create
- Scale-to-zero configuration and the `--min-scale 1` pattern for health checks
- Environment variables: inline `--env` vs configmap/secret references
- Revision traffic splitting
- Common IAM gotchas (Developer role required)
