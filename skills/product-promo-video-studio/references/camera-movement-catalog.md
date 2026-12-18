# Camera Movement Catalog

Use camera movement as storytelling. A move is successful when it reveals form, scale, texture, function, or context.

## Core moves

| Move | What it communicates | Prompt direction | Watch-outs |
|---|---|---|---|
| Slow push-in | Importance, detail, premium focus | Camera advances smoothly toward a fixed focal point; finish on a precise detail | Avoid digital zoom feel; preserve scale and geometry |
| Pull-back reveal | Context, full silhouette, surprise reveal | Start tight or partially occluded, dolly backward to reveal complete product | Ensure the reveal does not expose invented product sides |
| Orbit / arc | Shape, materials, 3D form | Camera follows a short controlled arc around a stationary product | Specify arc angle and direction; avoid full spin unless warranted |
| Lateral slider | Surface finish, edge profile, precision | Camera tracks left/right parallel to the product | Keep parallax and perspective consistent |
| Tilt reveal | Height, silhouette, premium stature | Tilt from a meaningful base/detail up to the hero feature | Don't tilt through geometry or overshoot the logo |
| Crane / pedestal | Scale, presentation, hierarchy | Camera rises or lowers vertically with stable horizon | Avoid combining with a large orbit in one short shot |
| Top-down drop | Layout, arrangement, packaging contents | Camera descends toward a carefully arranged overhead composition | Verify component count and shadows |
| Tracking follow | Use in context, movement, utility | Camera travels alongside or behind a moving subject/product | Keep subject speed and camera speed coherent |
| Rack focus | Change of attention | Focus shifts from foreground detail to hero product or vice versa | Use a fixed camera or restrained movement; don't blur copy |
| Macro glide | Craft, texture, ingredients, finish | Very close camera glides over a surface with controlled shallow depth | Avoid synthetic textures and impossible scale cues |
| Whip / snap pan | Energy, transition, urgency | Short fast pan with intentional motion blur, settling on a stable composition | Use sparingly; product must be readable after the move |
| Handheld micro-movement | Human presence, documentary realism | Subtle stabilized handheld drift, not uncontrolled shake | Usually wrong for luxury precision or technical proof |

## Move specification template

- Start frame: [distance, angle, product position]
- End frame: [distance, angle, product position]
- Path: [linear / arc / vertical / combined]
- Direction: [left/right/up/down/clockwise/counter-clockwise]
- Magnitude: [distance or arc degrees]
- Speed: [slow / measured / energetic]
- Easing: [ease-in / linear / ease-out]
- Focus: [exact focal target]
- Subject motion: [none / rotate / open / pour / unfold / move]
- Stability constraints: [logo, label, geometry, colors, parts]

## Product-category guidance

- Beauty, fragrance, watches, jewelry: macro glide, short orbit, rack focus, soft push-in; keep reflections controlled and branding sharp.
- Consumer electronics: precision slider, measured orbit, detail push-in, screen reveal; screens and UI should be composited from approved assets.
- Food and beverage: macro push, overhead drop, steam/liquid motion when physically credible; avoid invented ingredients or impossible pours.
- Apparel and footwear: tracking, low-angle hero, material macro, controlled turn; preserve seams, logos, and proportions.
- Home and industrial goods: slider, tilt reveal, wide-to-close move, functional demonstration; show scale accurately.
- Digital products/software: camera moves are usually simulated through layered UI, parallax, and interface transitions; never fabricate product UI or data.

## Shot-level constraints

One dominant camera move per shot is the default. If a move changes camera position and lens perspective, describe it as a dolly/orbit rather than a zoom. If exact geometry is critical, use 3D assets or compositing instead of expecting a generative model to preserve every edge.
