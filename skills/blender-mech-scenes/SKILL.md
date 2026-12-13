---
name: blender-mech-scenes
description: Block, model, rig and direct original or supplied mechanical characters in Blender. Use for giant robots, hard-surface walkers, heavy landings, staged destruction, nearby human performers, hand-held props, folding assemblies, planted supports, cue timing or shot continuity. Includes read-only motion checks with lite-blender-cli.
---

# Blender mech scenes

Build the performance in Blender. Use a working copy for edits and keep the source rig available for comparison. The CLI reads trusted saved scenes. It cannot create the character, save edits or render a shot.

## Decide what the viewer must see

Write one sentence per beat with the cause, the response and the part of the silhouette that changes. Put the first audible cue, first visible reaction, first independent limb motion, contact and recovery on separate timeline markers where the action calls for them. Check the intended frame rate and the delivery aspect ratio before blocking.

Choose an inexpensive proof that can fail early. For example, scrub the camera from first foot contact until both feet settle. Can a viewer tell which foot took the weight before dust covers it? With two similar machines, give each a different shoulder span, hip height, stride and turn rate. Use a doorway, vehicle or rail to keep the scale legible across cuts.

## Build a silhouette that can move

1. Block the pelvis, chest, head recess, shoulder caps, forearms, upper and lower legs and feet as separate clay masses. Set the ground plane and joint centers before cutting panels. Compare front, side and three-quarter views at one scale, then look through the shot camera. Mark any side you had to infer from the available views.
2. Try the largest stride, deepest compression, full torso turn and highest reach while the shapes are cheap. Leave room for the knee to fold and the shoulder plate to pass the chest. Bridge a visible gap with a socket, bearing or flexible boot only where the parts actually meet.
3. Give the largest plates thickness and a readable edge radius. Use secondary shapes for overlaps, hinges, vents and access panels. Reserve bolts, seams and fine scratches for areas that survive the final camera distance. For an open housing, model an outer lip, dark return wall and recessed rotating detail. Keep dark gaps visible as the center brightens.
4. Test the neutral clay under a large soft key and a raking edge light. A dark band that moves when the light moves may be a reflection. A seam that persists in clay merits a check of normals, joins and thickness.
5. Anchor paint, insignia and patterns to each moving rigid part. Break up roughness before adding chips. Concentrate wear on exposed edges, dust below the knees and streaks under seams. Compare the same patch on the plate at two poses. If the pattern slides, check its texture coordinates.

## Give every moving contact an owner

- Record character left and right independently of screen direction. Keep rigid panels attached to a single moving link. Put a rotating insert under the housing and animate its own pivot.
- For a held prop, choose one grip socket. Keep the prop length fixed. Pose the arm, then turn the glove and prop together about that socket. Check the exposed handle, end cap and guard against the forearm through the full arc. Include the hip on the recovery step. The glove is meant to touch the handle.
- For a loaded foot or support hand, lock a contact target in world space and solve back to the body. Transfer weight onto the other supports before lifting it. Check the toe and heel as well as the ankle. An ankle can stay still while a sole pivots through the ground.
- For an imported rig, preserve the source rest matrices, scale and visible detail. Compare the parked, extended and loaded poses before retiming. A stowed assembly and a hanging hand can come from different source poses. Check their alignment in torso space before blending.

## Stage mass, timing and camera together

Lead a change of direction with the gaze or upper body. Carry the pelvis along the old path briefly. Let distal parts settle last. During a powered approach, show a change in altitude and a braking arc. At touchdown, let the feet meet the ground, the body compress and the upper mass catch up. Offset the ground response and sound to fit the visible contact. Review the motion once without effects or camera shake.

A distant light or smoke trail can announce an arrival while the foreground character keeps searching. Hold a readable gap between hearing the cue and committing to the next action. If the brief asks to conceal a rigid grip, stay wide and let the shoulder occlude the hand while the elbow and carried shape separate from the body. For an exposed handoff, articulate the fingers and verify contact from the actual angle before moving in.

Frame the extremes of the motion. Track the highest point of a folding assembly during the turn, and the tip of a long prop during recovery. Ease the camera out ahead of the highest point. At hard cuts, inspect both adjoining frames for motion blur crossing the cut.

## Prove the shot and leave it editable

Use [Shot checks](references/shot-checks.md) for a worked timing example, a runnable Python check of independent motion and planted supports, and the limits of origin measurements.

For a heavy landing, [review the impact](references/impact-review.md). Separate the travel of the surface from the compression of the body. Keep the silhouette readable through contact, give nearby people an action that establishes scale, then check the retimed animation and audio in the delivery timeline.

Review a short, full-speed export with sound before the expensive pass. Change one cause at a time. Save a new render directory for each changed range and verify both seams before reusing unaffected frames. Reopen the saved project with its packaged dependencies, check the exported frame count and listen to the decoded cue. Keep a concise record of the working take, unresolved visual limits and how to rebuild it.
