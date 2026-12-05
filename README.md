# pudding-puppy

[![make.fun · u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8](https://make.fun/badge/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8.svg)](https://make.fun/bounty/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8?utm_source=github&utm_medium=readme&utm_campaign=u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8)
[![rank](https://make.fun/badge/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8/nmlyz/pudding-puppy/rank.svg)](https://make.fun/bounty/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8)
[![reward](https://make.fun/badge/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8/nmlyz/pudding-puppy/reward.svg)](https://make.fun/bounty/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8?utm_source=github&utm_medium=readme&utm_campaign=u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8)

pudding-puppy draws a portrait of a puppy peeking over a knitted teal
blanket, front paws draped over the fold, a small blue butterfly
resting on the bridge of its nose — as a 1024x1024 PNG.

The picture is drawn entirely by the program: warm morning light, soft
bokeh, big amber eyes with catchlights glancing up at the butterfly,
one long floppy ear and one flipped over, blush, a tongue blep, and
pink paw pads. It uses only the Python standard library — no image
libraries, no network, no fonts on disk. The shapes are drawn on a
supersampled canvas with plain vector geometry, and the PNG file is
encoded by hand. Running the program twice writes byte-identical
output.

## Run it

```sh
python3 main.py
```

Writes `entry.png` to `/output` (or `$MAKEFUN_OUTPUT_DIR` when set) and
prints its size and SHA-256.
