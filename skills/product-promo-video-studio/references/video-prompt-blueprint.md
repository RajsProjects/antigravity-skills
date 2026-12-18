# AI Video Prompt Blueprint

Write prompts per shot. A prompt should communicate visual intent and physical motion, not a pile of style adjectives.

## Prompt structure

1. **Product anchor:** exact product from the supplied reference; identify immutable details.
2. **Action:** one clear physical action, or explicit stationary display.
3. **Environment:** set, surface, background, atmosphere, and depth.
4. **Composition:** shot size, angle, placement, negative space for later graphics.
5. **Camera:** start frame, path, direction, magnitude, speed, end frame, focus target.
6. **Lighting:** direction, softness, contrast, reflections, practical sources.
7. **Materials:** physically plausible response of glass, metal, fabric, liquid, plastic, or other materials.
8. **Temporal behavior:** what changes over time and what remains still.
9. **Continuity constraints:** logo, label, product geometry, color, part count, packaging.
10. **Technical intent:** aspect ratio, duration, frame-rate target if supported.
11. **Negative constraints:** warped geometry, duplicated parts, invented writing, flicker, morphing, camera jitter, unwanted objects.

## Reusable prompt template

"Create a [duration] [aspect ratio] commercial shot using the supplied product reference as the exact identity source. Show [product/action] in [environment]. Begin on [starting composition]. The camera performs [single dominant move, direction, amount, speed], ending on [ending composition] with focus on [detail]. Lighting is [direction/quality], producing [material response]. Keep [logo, label, geometry, colors, controls, component count] unchanged and legible. Leave [area] visually quiet for deterministic text overlay in post. Motion is smooth and physically coherent. Avoid [specific defects]."

## Reference strategy

- Use multiple clean product angles when supported; label which angle is authoritative for each view.
- Use product images as references, not only as inspiration, when identity must be preserved.
- Separate product from background when practical; composite the real product plate over generated environment motion.
- Generate keyframes before full clips where the tool allows it.
- Keep a prompt log with prompt version, model/provider, seed, settings, and output path.

## Avoid

- Conflicting directions such as "static camera" and "fast orbit" in the same shot.
- Too many actions in a short clip.
- Long exact copy inside generated video; overlay text in post.
- Unsupported camera/lens settings the chosen model does not expose.
- Generic negative prompts that are unrelated to the product's failure modes.
