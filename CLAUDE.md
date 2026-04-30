
## Artifact output paths

All skill-generated files must be written to the current working directory, not to `~/.gstack/`. Use this folder map instead of the default gstack paths:

| Skill / artifact type | Write here |
|-----------------------|-----------|
| CEO plans (`/plan-ceo-review`) | `docs/strategy/` |
| Product design docs (`/office-hours`) | `docs/design/` |
| Engineering plans (`/plan-eng-review`) | `docs/engineering/` |
| Design plans (`/plan-design-review`, `/design-consultation`) | `docs/design/` |
| Checkpoints (`/context-save`) | `docs/checkpoints/` |
| QA reports (`/qa`, `/qa-only`) | `docs/qa/` |
| Review reports (`/review`) | `docs/reviews/` |
| Any other skill output | `docs/` |

Create the folder if it doesn't exist. Still write the mirrored copy to `~/.gstack/` for telemetry and brain-sync purposes, but the primary file that gets shown to the user and used as the working artifact must be the one in the local `docs/` folder.

## Skill routing

When the user's request matches an available skill, invoke it via the Skill tool. When in doubt, invoke the skill.

Key routing rules:
- Product ideas/brainstorming → invoke /office-hours
- Strategy/scope → invoke /plan-ceo-review
- Architecture → invoke /plan-eng-review
- Design system/plan review → invoke /design-consultation or /plan-design-review
- Full review pipeline → invoke /autoplan
- Bugs/errors → invoke /investigate
- QA/testing site behavior → invoke /qa or /qa-only
- Code review/diff check → invoke /review
- Visual polish → invoke /design-review
- Ship/deploy/PR → invoke /ship or /land-and-deploy
- Save progress → invoke /context-save
- Resume context → invoke /context-restore
