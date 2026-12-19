# Creative Brief — Product Promo Video Studio (Launch Reel)

## 1. Project Overview
- **Product:** `product-promo-video-studio` (Antigravity Agent Skill)
- **Category:** Digital Developer & Creative Workflow Tool
- **Repository:** `https://github.com/RajsProjects/antigravity-skills`
- **Campaign Objective:** Introduce developers and creators using Google Antigravity to `product-promo-video-studio`, demonstrating how it turns a brief and assets into a structured, brand-safe promotional video workflow.
- **Target Audience:** AI engineers, indie founders, creative technologists, and Antigravity users building or automating product videos.
- **Core Concept:** From unguided prompting to cinema-grade direction—`product-promo-video-studio` turns product facts into schema-validated shot lists, deliberate camera moves, deterministic post-production graphics, and verified renders.
- **Primary Call to Action (CTA):** Install via `npx skills add RajsProjects/antigravity-skills --skill product-promo-video-studio -a antigravity -g` and explore `github.com/RajsProjects/antigravity-skills`.

## 2. Delivery Specification & Pipeline
- **Aspect Ratio & Resolution:** `16:9` widescreen, `1920 x 1080`
- **Frame Rate:** `30 fps`
- **Duration:** `24.0 seconds` (`720` frames, `6` purposeful shots)
- **Codec Target:** H.264 (`libx264`, `yuv420p`, `High` profile) + AAC stereo (`48 kHz`), with a `1920 x 1080` PNG thumbnail poster.
- **Production Pipeline (Zero Paid Video API Charges):**
  - **Visual Plates:** Text-free 16:9 keyframe plates generated via Antigravity `image-generator` subagent (`still-plus-compositing`).
  - **Motion & Typography:** Deterministic 2x-supersampled PIL + NumPy/OpenCV 2.5D camera motion, parallax, easing curves, UI cards, and callouts.
  - **Audio:** Bespoke synthesized ambient electronic score + cut-synced foley/risers in Python (`numpy` + `scipy`), loudness-normalized with `ffmpeg`.
  - **Honest Labeling:** Explicitly labeled as generated keyframe stills + 2.5D motion compositing and deterministic post-production (not AI video generation).

## 3. Visual System & Guardrails
- **Style Direction:** Futuristic technology (primary) + Premium studio (supporting influence).
- **Palette (Brown, Cream, and Black theme):**
  - Obsidian Black Base: `#0E0A08` / `#120D0A`
  - Walnut / Caramel Brown: `#92623E` / `#C49264`
  - Warm Cream (Creme): `#F5ECDC` / `#E8D4B4`
  - Soft Parchment / Taupe: `#DAC8AE` / `#A6927A`
- **Typography:** `Georgia` (editorial display accents), `Segoe UI` (UI & body hierarchy), `Consolas` (CLI commands, folder trees, schemas).
- **Safe Area:** 10% horizontal/vertical outer safe margin (`192 px` L/R, `108 px` T/B) for all critical titles, terminal commands, and CTA lockups.
- **Verified Claims Constraint:** Only reference verified package files (`SKILL.md`, 5 playbooks in `references/`, `assets/shotlist.schema.json`, `examples/sample-shotlist.json`), documented principles, and the exact install command/GitHub repo. No fabricated install counts, benchmarks, or testimonials.
