# character-maker

One command from a picture of a standing person (or anything on two legs) to a web page with the 3D figure: turn it, zoom,
idle loop, live cloth and hair. Everything is decided by the local Qwen4 on the router; no number is typed in by hand.

```
./make.sh picture.png name          # everything
./make.sh picture.png name costume  # again from one step: figure look fit label face costume hair rig page
```

| step | does | who decides |
|---|---|---|
| figure | TRELLIS.2 makes a 3D figure from the picture (needs the R9700: the router is stopped for about 2 minutes and started again) | TRELLIS.2 |
| look | character file (`character.json`: build, age, parts, what hangs, what is held) and the joints, from four sides | Qwen4 |
| fit | a real body with a skeleton (MPFB) is posed and shaped inside the figure, tried at six sizes | least squares |
| label | the surface is cut into 70 to 130 patches; each gets a part's name. Two quick looks, a slow one where they differ | Qwen4 |
| face | finds the camera the picture was taken with (body, then the head by itself), paints the picture back onto the front, and lays sharp eyes that blink and glance over the old ones (`camera.py`, `eyes.py`, `paint.py`, `eyeset.py`; `mask.py` cuts out a picture that has a background) | code; Qwen4 marks the eyes |
| costume | bands, cuffs, straps, plates and blades are modelled again in code (`kit.py`), run in a sandbox without network, photographed and revised twice; shapes that touch nothing are taken out; a blind comparison in both orders decides whether the new piece or the figure's own stays. Faces and carved relief are left alone | Qwen4 |
| hair | long loose hair becomes 3,600 strands; beards and braids stay solid and sway; short hair stays as it is | Qwen4 says which, then geometry |
| rig | skin weights, a net of points for everything that hangs, idle loop with planted feet, the web model | geometry |
| page | the viewer with the model, in `/mnt/fast/trellis2/characters/NAME/page` | |

Work files, every question to Qwen4 and its answer are in `/mnt/fast/trellis2/characters/NAME/` (`qwen/`, `qwen-costume/`, `log/`).
`SEED=7 ./make.sh ...` gives another figure from the same picture, `ROUNDS=3` another round of costume work.

A run takes 9 to 11 minutes, plus about 1.5 for the face step. `./cloth-check.sh NAME...` rebuilds figures and measures their cloth at rest and in wind.

Good to know: the whole figure has to be in the picture, feet included. Two arms crossed over the body, long robes to the
ground and seated poses are untested. Scripts never delete anything; they overwrite their own files.
