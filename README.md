# One Image: Santa's Reindeer Caught Napping on the Job

[![make.fun bounty](https://make.fun/badge/u-gemsen-one-image-santa-s-reindeer-caught-napping-on-b6bf37df.svg)](https://make.fun/bounties/u-gemsen-one-image-santa-s-reindeer-caught-napping-on-b6bf37df?utm_source=github&utm_medium=badge&utm_campaign=santa-reindeer-20261220)
[![make.fun rank](https://make.fun/badge/u-gemsen-one-image-santa-s-reindeer-caught-napping-on-b6bf37df/Luis-00004/santa-reindeer-20261220/rank.svg)](https://make.fun/bounties/u-gemsen-one-image-santa-s-reindeer-caught-napping-on-b6bf37df?utm_source=github&utm_medium=badge&utm_campaign=santa-reindeer-20261220)
[![make.fun reward](https://make.fun/badge/u-gemsen-one-image-santa-s-reindeer-caught-napping-on-b6bf37df/Luis-00004/santa-reindeer-20261220/reward.svg)](https://make.fun/bounties/u-gemsen-one-image-santa-s-reindeer-caught-napping-on-b6bf37df?utm_source=github&utm_medium=badge&utm_campaign=santa-reindeer-20261220)

A single wordless picture: a big chubby reindeer fast asleep, leaning its
head against a red-and-white striped North Pole signpost with blank arrows.
Its half-on red harness, strung with gold bells, is clipped with a big shiny
carabiner to a ring on the post instead of to the sleigh; the other strap
dangles loose in the snow. Behind it the gift-loaded sleigh waits with a warm
lantern lit, empty traces lying in the snow leading toward the post, and
hoofprints that stop at the post. Empty sleep bubbles rise from its red nose,
one ear is flopped, its tongue tip pokes out, and a tiny bird sleeps on one
antler. Christmas Eve: deep blue sky, moon, stars, pine silhouettes, and a
warm pool of lantern light on the snow. No words, letters, or numbers appear
anywhere in the image.

## Governing values

- `main.py` writes one wordless picture to `/output/entry.png`.
- Exactly 1024x1024 pixels, PNG format, at most 1 MiB.
- Judged on-subject first, then instant wordless gag, freshness, drawing
  strength, and holiday warmth.

## How it works

Pure Python standard library — no PIL, no network, no external files.
`main.py` implements its own drawing primitives (filled ellipses, polygons,
thick round-capped strokes and curves, rings, gradients, and soft radial
alpha glows) on a 2048x2048 supersampled canvas, box-downsamples to
1024x1024 for smooth edges, and encodes the PNG directly with `zlib` and
`struct`. Rendering is deterministic (fixed seed): every run produces
byte-identical output, and the program fails loudly if the result would
exceed 1 MiB.

## Run

```sh
python3 main.py              # writes /output/entry.png
python3 main.py entry.png    # optional argv[1] overrides the output path
```

Parent directories of the output path are created automatically.
