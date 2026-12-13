# Reviewing a heavy landing

Start with a short cut that includes the approach, the first loaded pose and the recovery. Play it at speed with dust, camera shake and sound disabled. Name what moves first, what gives way and what keeps moving after the feet stop. If the answer is unclear, adjust the pose or timing before adding effects.

## Read the landing

Track the body and two off-axis markers on each loaded foot. From a lite-blender-cli checkout use the [landing check](../../../USAGE.md#checking-a-landing). For a moving deck, put its origin on a rigid part with local Z up.

```sh
python check_landing.py shot.blend --body Hull --supports Heel Toe --contact 130 --end 133 --relative-to Deck
```

The [integration test](../../../test_direct.py) makes a small example with a turning, translating deck. Run `python -m unittest -v test_direct.Integration.test_landing` to try it without a scene file.

| Frame | Heel and toe Z | Hull Z | Observation in deck space |
|---|---:|---:|---|
| 130 | 0 | 4 | Both markers start loaded. |
| 131 | -0.5 | 3.5 | The gap stays at 4. The toe moves 0.03 in X and 0.04 in Y. |
| 132 | -1 | 1 | The toe returns. The gap reaches 2. |
| 133 | -1 | 1.5 | The hull recovers 0.5 while both supports hold. |

Checking only the first and last frames misses the 0.05 toe excursion. Checking height alone misses it on every frame. Review the toe and heel together at frame 131 to decide whether the motion is an intended pivot. Validate contact with the evaluated mesh and surface in Blender. Split the interval at each transfer of load.

## Give the motion weight

- **Approach.** Let the main mass carry momentum into a turn or braking arc. Offset the movement of suspended feet, cables and panels. When thrust changes, check the body response and the exhaust in the same frames.
- **Contact.** Hold a wide enough view to see the closing gap. Follow the load down. Keep the support point steady in the surface plane while the feet descend with a yielding surface. Let the upper mass continue into compression after the first resistance.
- **Failure.** Keep identifiable panels visible as they buckle. Release attached pieces from their current world pose with inherited motion. Give large sections a chance to tumble and drag before small debris settles. Test a clean silhouette before layering sparks and dust.
- **Recovery.** Leave the wreck in the path of the next step. Check clearance through the lift and verify that dust, scuffs and discarded parts stay where the load hit. Label directed failure timing and simulated motion separately in the shot notes.

Use a fixed physics step for repeatable debris. At 24 fps a 240 Hz simulation takes ten steps per frame. Cache the resulting poses by frame or replay from a known state. Rendering the same frame twice must never advance the simulation twice.

## Direct the people in the foreground

Give one person a readable intention, such as listening to a headset and waving a companion back. Keep the glove at the ear as the head turns. Give the other arm clear space against the background. Plant each boot before shifting weight, then offset the reactions of the surrounding group. Watch at delivery size with the machine visible for scale.

Start with shoulder width, neck length, elbow bends and a recognizable hand silhouette. Use cloth folds at flexing joints, seams, straps and visor reflections where the camera resolves them. Check the grip, the face and the turn in flat light. Move the camera only after deciding which gesture the audience needs to see.

## Verify the delivered cut

1. **Map the edit.** Keep a table of source pose, output frame and sound cue. When a renderer retimes or offsets a Blender pose, sample the final transforms there too. Match poses across edits for visual comparisons. Align first contact and play both at the same speed to compare weight.
2. **Listen for two events.** Mark first contact and the moment the structure bottoms out. At 24 fps, 14 frames between hits span 28,000 samples per channel at 48 kHz. Listen to the decoded export. Matching audio packets establish which mix was used. Cue placement also needs a picture check.
3. **Test seeks.** Render the same frames after the opening, in reverse order and during a continuous pass. Include a close human silhouette, a cut, contact and flying debris. For motion blur use the preceding timeline pose of each part and reset history across cuts. Compare matching raw outputs on the same device and settings. Record each frame number, pass, hash and any differing pixel count before clearing scratch files.
4. **Locate differences.** Compare transforms, surface colors, normals, depth and lighting in order. If thin overlapping surfaces vary only in depth, test explicit depth writes on that renderer and recheck both quality and cost. A matching pair of sparse runs alone cannot establish agreement with a continuous master.
5. **Check delivery.** Reopen the package in a clean folder, rebuild a sample and decode every movie. Check frame count, timing, color tags and audio duration. Inspect brief flashes and intentional holds separately. For HDR, distinguish metadata and a tone-mapped preview from playback on an HDR display.
