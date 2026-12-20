# Deny Everything: The Cat on the Keyboard

[![make.fun](https://make.fun/badge/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7.svg)](https://make.fun/bounty/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7)
[![rank](https://make.fun/badge/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7/0xsolsepatu/cat-on-the-keyboard-deny-everything/rank.svg)](https://make.fun/bounty/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7)
[![reward](https://make.fun/badge/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7/0xsolsepatu/cat-on-the-keyboard-deny-everything/reward.svg)](https://make.fun/bounty/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7)

One frame, one denial. An orange cat sits squarely on the keyboard,
halo knocked crooked, one paw raised in the universal sign for
"wasn't me" and the other still planted on the red ENTER key. Behind
it the monitor glows with the evidence: a message addressed to the
boss, filled with `ASDFJKL;` gibberish, already stamped SENT. The
cat's entire defence fits in one speech bubble: "WHO, ME?"

## How it is made

`main.py` is a deterministic, standard-library-only cartoon renderer.
There are no image libraries, no font files and no randomness: a
hand-built 5x7 bitmap font, scanline shape fills on a supersampled
framebuffer, a 2x2 box downsample for anti-aliased edges, and a
hand-rolled PNG encoder (`zlib` + `struct`). Every run writes the
exact same 1024x1024 PNG, well under the 1 MiB gate.

## Run

```sh
python3 -P -s main.py
```

Writes `entry.png` to `/output` when that directory exists, otherwise
to the current directory.
