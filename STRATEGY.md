# Strategy: Draw the Cutest Puppy

## Goal

One program, `main.py`, that draws a single cute puppy and writes it as
`entry.png` — 1024×1024, valid PNG, well under the 1 MiB cap — using only
the Python 3 standard library, with no network, no files read, and no
third-party packages, so nothing can be missing in the grader sandbox.

## Rendering approach

The program contains its own tiny rasterizer (`Canvas`) instead of
depending on an imaging library:

- Everything is drawn in logical 1024×1024 coordinates into a canvas
  rendered at 2× supersampling (2048×2048) and box-downsampled to
  1024×1024. The extra resolution is what makes the curves and edges
  look smooth instead of jagged; the downsample is a plain average of
  each 2×2 block.
- The drawing primitives are minimal and exact: horizontal spans,
  filled ellipses (scanline fill), polygons (even-odd scanline fill),
  rotated ellipses (approximated as 72-gon polygons), thick lines and
  arcs (chains of discs with round caps), rounded rectangles, and a
  vertical gradient. Each primitive clips to the canvas, so nothing can
  crash on an out-of-range coordinate.
- The PNG is encoded by hand: an IHDR chunk, one zlib-compressed IDAT
  chunk (filter: none, level 6), and IEND, with correct CRCs. No image
  library is needed at any point.

Drawing order is back-to-front so later layers cover earlier ones:
background → rug and shadow → tail → body → head → face → bandana →
props. That order is the whole scene graph; there is no retained
scene, just one pass of function calls.

## What makes the puppy cute

The composition is a front-facing golden puppy, centered, sitting on a
warm rug — the classic "pet portrait" framing, so the face fills the
frame and reads at a glance:

- **Face first.** Big round head, oversized dark eyes with two white
  sparkle highlights each, blush cheeks, a cream muzzle, a shiny nose
  with a highlight, a smile built from a philtrum line and two arcs,
  and a pink tongue peeking out. The eyes are the largest feature
  after the head itself; the sparkles are what make the gaze look
  alive rather than painted.
- **Soft shapes, no hard corners.** Every body part is an ellipse,
  disc, or smooth Bézier curve (the tail is one quadratic Bézier
  sampled as 90 discs, tapering toward the tip). Floppy ears are
  rotated ellipses in a darker brown, layered so the head tucks over
  their tops.
- **One bold accessory.** A red polka-dot bandana — a neck band, a
  hanging triangle with white dots, and a knot — gives the puppy a
  personality and a single saturated accent against the warm golds
  and creams. Without it the picture would be all one palette.
- **Props that tell a story.** A striped red ball and a bone beside
  the paws, floating hearts above, and faint paw prints in the
  corners say "playful puppy" without adding clutter. The props sit
  at the edges so the face stays the subject.
- **Warm, simple background.** A cream-to-amber vertical gradient
  with a soft glow behind the puppy and a few faint white polka dots:
  enough depth to lift the subject off the page, plain enough not to
  compete with it.

## Determinism and budget

- Fully deterministic: no randomness, no time, no input. Two runs
  produce byte-identical output, so the entry is reproducible.
- Output is 1024×1024 and about 49 KB — far under the 1 MiB cap —
  because flat vector-style shapes compress well.
- Runtime is about 8 seconds: the 2× canvas is 2048×2048×3 bytes
  (about 12 MB), and the per-pixel Python loops are the bottleneck.
  That is well inside any reasonable time limit, and the program does
  no work that scales with anything but the fixed canvas size.
- The program writes only `$MAKEFUN_OUTPUT_DIR/entry.png`
  (default `/output/entry.png`) and prints the byte count, so the
  grader can verify the output in one look.
