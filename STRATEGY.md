# Pudding Puppy — design note

One image, one puppy, drawn entirely with code (Python standard library only,
no image assets, no network). The program writes a single 1024x1024 PNG.

## Composition

- The puppy peeks out of a knitted blanket that fills the lower half of the
  frame, so the face is the first thing seen and the blanket gives the scene
  a warm, tucked-in feeling.
- Oversized amber eyes look up, slightly cross-eyed, at a small blue butterfly
  resting near the nose. The gaze gives the still image a moment and a story
  instead of a plain frontal portrait.
- One ear hangs long and floppy; the other is flipped back showing its pink
  inner side. The asymmetry keeps the silhouette from reading as clip art.
- Both front paws rest on the blanket fold with pink pads showing, the tongue
  peeks out, and soft blush marks sit on the cheeks.
- A heart patch on the blanket and a warm cream background keep the palette
  gentle and the contrast focused on the face.

## Rendering

- Shapes are layered back to front (background, blanket, ears, head, muzzle,
  eyes, butterfly) with soft edges and simple shading, all deterministic:
  two runs produce byte-identical output.
