# Shot checks

## Put the reaction on the right frame

For a constant-rate render, the time of a frame in the exported clip is `(frame - first_exported_frame) * fps_base / fps`. Include any audio strip offset when placing a cue. For a trimmed review clip, recompute from its first exported frame. The frame on which a strip starts can precede the first clear note if the sound fades in.

Here is one example at 24 fps with a 1.5 second search. The values illustrate a particular performance. Adapt them to the shot.

| Frame | What changes | What should hold |
|---|---|---|
| 25 | A musical phrase and a distant trail begin | Hand hangs at the side |
| 25-60 | Torso looks to one side and back across | Wrist and folded pack stay fixed relative to the torso |
| 61-86 | Elbow rises, hand travels behind the shoulder | Pack stays folded |
| 87-99 | Body takes the weight | Hand and pack settle together |
| 100 | Pack swings clear | Camera stays wide enough for the arc |
| 130-160 | Upper body scans in a low stance | Loaded feet remain planted |

Test the frame immediately before each event as well as the frame on it. A nice still at the expected cue can hide an action that started early. Check the first move at normal speed, muted, then with the decoded audio.

## Separate character motion from joint motion

Use Blender object origins or small marker empties on the parts of interest. For a bone rig, attach an empty to the bone at the point to track. Put a marker off the hinge axis to make rotation visible in its XYZ path. An object rotating around its own origin can report a constant position.

Use `positions` from lite-blender-cli 0.3 or later. The reference can be any object in the active scene. World space shows a foot slipping across the floor. Torso space reveals a reach while the entire character is turning. A moving camera changes neither measurement.

```sh
lite-blender-cli positions shot.blend --names Wrist PackMark --relative-to Hull --frames 25 60 61 86 99 100
lite-blender-cli positions shot.blend --names LeftHeel RightHeel --frames 130 145 160
```

To catch a one-frame excursion, sample the whole interval. Run this from the repository checkout or with the client installed. Substitute the object names and choose a tolerance appropriate to the scale of the reference object. The client rounds to five decimal places. A scaled reference changes the units of the local result.

```python
from math import dist
from bpy_direct import Blender

def first_departure(rows, column, tolerance):
    rest = rows[0][column]
    return next((r[0] for r in rows if dist(r[column], rest) > tolerance), None)

with Blender("shot.blend") as app:
    upper = app.positions(["Wrist", "PackMark"], range(25, 101), relative_to="Hull")
    feet = app.positions(["LeftHeel", "RightHeel"], range(130, 161))

print("Reach frame", first_departure(upper, 1, 0.001))
print("Swing frame", first_departure(upper, 2, 0.001))
for column, name in enumerate(("LeftHeel", "RightHeel"), 1):
    drift, frame = max((dist(r[column], feet[0][column]), r[0]) for r in feet)
    print(name, "peak drift", drift, "at frame", frame)
```

For the timing above, expect the first departures at 61 and 100. A result of `None` means the sampled marker never crossed the chosen threshold. If the part visibly turns, check marker placement. A first-frame offset requires comparison to a known parked pose outside the interval. On a moving platform, measure the supports relative to that platform.

## Know when to switch to Blender

| Question | Stronger check |
|---|---|
| Does a handle pass through a cuff? | Use evaluated meshes after modifiers. Transform both into one space. Test the exposed regions for triangle overlap over the full motion. Check interior containment separately when one closed shape could sit fully inside another. Record the worst frame and inspect it in clay. |
| Does a sole actually touch the ground? | Compare heel and toe contact points to the ground surface. Check the frame before contact, the loaded interval and release. |
| Will a silhouette clip? | Project the evaluated mesh through the active camera at the delivery aspect ratio. Check depth and all four edges on every frame of the move. Review the smallest margin in the render, including blur. |
| Does a painted stripe swim? | Compare a tracked patch on the moving plate across frames. Inspect the mapping and object transforms if the stripe drifts relative to the edge. |
| Does the action read? | Play the encoded shot with sound. Ask a viewer what moved first and when the character committed. Compare that account to the cue sheet. |

Keep these claims separate. Stationary origins can coexist with mesh intersections. A clean geometry check cannot establish whether a viewer noticed the cue.
