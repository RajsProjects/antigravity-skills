# Product Promo Video Studio - Antigravity Agent Skill

A reusable skill for planning and producing product promotional videos with deliberate camera language, cinematic product presentation, motion graphics, audio, rendering, and quality checks.

## Install in a workspace

Copy the `product-promo-video-studio` folder into:

```text
<your-project>/.agents/skills/product-promo-video-studio/
```

Antigravity discovers project skills from `.agents/skills`. The package contains:

```text
product-promo-video-studio/
├── SKILL.md
├── README.md
├── references/
│   ├── camera-movement-catalog.md
│   ├── motion-graphics-playbook.md
│   ├── quality-control-checklist.md
│   ├── video-prompt-blueprint.md
│   └── visual-style-playbook.md
├── assets/
│   └── shotlist.schema.json
└── examples/
    └── sample-shotlist.json
```

## Install globally

For a user-level skill shared across Antigravity projects, place the folder under:

```text
~/.gemini/config/skills/product-promo-video-studio/
```

## Invoke

Start a new Antigravity conversation or reload skills if needed. Invoke directly with:

```text
/product-promo-video-studio
```

Example task:

```text
/product-promo-video-studio
Create a 20-second vertical premium product ad from the photos in ./product-assets.
Use the exact supplied packaging and logo. Plan the storyboard first, then generate the shots,
add polished motion graphics and sound design, and export 1080x1920 H.264 MP4.
```

## Important capability note

The skill provides the creative and production workflow; it does not include a paid video-generation model or API key. Antigravity must use tools/providers actually configured in the environment. Without an available video generator, it can still create a well-documented storyboard or a still/compositing-based motion piece, but it must label that fallback honestly.
