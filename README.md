# Antigravity Skills

A collection of reusable [Agent Skills](https://agentskills.io/home) for **Google Antigravity** (Antigravity App, Antigravity CLI, and Antigravity IDE), structured for one-command installation via `npx skills`, direct workspace discovery via `.agents/skills.json`, or manual copy.

## Available Skills

| Skill | Description | Path |
| --- | --- | --- |
| [`product-promo-video-studio`](skills/product-promo-video-studio/) | Plan and produce promotional videos for physical or digital products with structured storyboards, camera language, AI video prompt blueprints, deterministic motion graphics, audio direction, rendering, and QA checklists. | [`skills/product-promo-video-studio/SKILL.md`](skills/product-promo-video-studio/SKILL.md) |

## Demo Video

A 24-second 1080p launch promo created with `product-promo-video-studio` (brown, cream, and black theme; generated text-free keyframe plates, 2.5D motion compositing, deterministic typography, synthesized stereo audio, and FFmpeg encoding):

[![Product Promo Video Studio Launch Promo](https://github.com/RajsProjects/antigravity-skills/releases/download/promo-v1/thumbnail_1080p.png)](https://github.com/RajsProjects/antigravity-skills/releases/tag/promo-v1)

Editable source files live in [`promo-video/`](promo-video/) (`creative-brief.md`, `shotlist.json`, `build_promo.py`, `audio_synth.py`, and `generation-manifest.json`). Final video binaries and poster thumbnails are hosted on the [`promo-v1` release](https://github.com/RajsProjects/antigravity-skills/releases/tag/promo-v1).

## Installation

### Option 1: Skills CLI (`npx skills`)

List skills in this repository:

```bash
npx skills add RajsProjects/antigravity-skills --list
```

Install a specific skill into your current workspace (`.agents/skills/`):

```bash
npx skills add RajsProjects/antigravity-skills --skill product-promo-video-studio -a antigravity
```

Install globally across all Antigravity projects (`~/.gemini/config/skills/`):

```bash
npx skills add RajsProjects/antigravity-skills --skill product-promo-video-studio -a antigravity -g
```

Install all skills in this repository:

```bash
npx skills add RajsProjects/antigravity-skills -a antigravity
```

### Option 2: Manual Copy

Copy any skill folder from `skills/<skill-name>/` to one of Antigravity's standard discovery locations:

- **Workspace (project-local):** `<your-project>/.agents/skills/<skill-name>/`
- **Global (macOS / Linux):** `~/.gemini/config/skills/<skill-name>/`
- **Global (Windows PowerShell):** `$env:USERPROFILE\.gemini\config\skills\<skill-name>\`

### Option 3: Reference via `skills.json`

Clone this repository locally and register its `skills/` directory in your project's `.agents/skills.json` or global `~/.gemini/config/skills.json`:

```json
{
  "entries": [
    {
      "path": "/path/to/antigravity-skills/skills",
      "include_only": ["product-promo-video-studio"]
    }
  ]
}
```

## Usage in Antigravity

Start a new Antigravity conversation (or run `/skills reload` in the Antigravity CLI). Skills activate automatically when your task matches their description, or you can invoke one explicitly with a slash command:

```text
/product-promo-video-studio
Create a 20-second vertical premium product ad from the photos in ./product-assets.
Use the exact supplied packaging and logo. Plan the storyboard first, then generate the shots,
add polished motion graphics and sound design, and export 1080x1920 H.264 MP4.
```

> **Capability note:** `product-promo-video-studio` provides the creative direction, shot-list schema, prompting blueprint, graphics/audio guidance, and QA workflow. It does not bundle paid AI video-generation models, API keys, or media licenses—Antigravity uses tools and providers configured in your environment and falls back honestly when generative video is unavailable.

## Repository Structure

```text
antigravity-skills/
├── .agents/
│   └── skills.json                      # Workspace manifest exposing ./skills
├── .github/
│   └── workflows/
│       └── validate-skills.yml          # Automated frontmatter, schema, & CLI discovery checks
├── scripts/
│   └── validate_skills.py               # Local & CI skill validator
├── skills/
│   └── product-promo-video-studio/
│       ├── SKILL.md                     # Core instructions & YAML frontmatter
│       ├── README.md                    # Skill-specific usage docs
│       ├── references/                  # On-demand playbooks & checklists
│       ├── assets/                      # JSON Schema (shotlist.schema.json)
│       └── examples/                    # Example shot list (sample-shotlist.json)
├── LICENSE
└── README.md
```

## Adding a New Skill

Each skill lives one level deep under `skills/<skill-name>/` and follows the [Antigravity Agent Skills](https://antigravity.google/docs/skills) guidelines:

1. Create `skills/<skill-name>/SKILL.md` with lowercase `kebab-case` `name` (matching the folder name, `<= 64` chars) and concise third-person `description` (`<= 1,024` chars).
2. Keep `SKILL.md` concise (`< 24 KB` Markdown body, `< 500` lines recommended) and offload detailed tables, schemas, or templates into `references/`, `assets/`, `examples/`, or `scripts/`.
3. Update the **Available Skills** table in this `README.md`.
4. Run validation locally before committing:

```bash
python scripts/validate_skills.py
npx --yes skills add . --list
```

## License

[MIT](LICENSE)
