# From one picture to a 3D character in the browser, with a local model deciding (2027-01-01)

`character-maker/make.sh picture.png name` takes a picture of a standing figure and ends with a web page: a 3D character you can turn,
that breathes and shifts its weight, with cloth and long hair worked out live. TRELLIS.2 makes the shape, and **Qwen4-35B-A3B, running
on this PC, makes the decisions**: what the character is, where its joints are, what each bit of surface belongs to, and which parts of
the costume to build again. It takes **9 to 11 minutes**, and about 1.5 more since the face step was added.

**[See all four in 3D](https://covfefe.au/characters)**

![Four 3D characters, front and back: a masked warrior, a viking with a fur cloak, a traveller in desert robes, a hunter with a bow](character-maker/pictures/overview.jpg)

The warrior comes from a painting. The other three come from example pictures that ship with
[TRELLIS.2](https://github.com/microsoft/TRELLIS.2).

- **The characters come out well from a normal distance.** Shape, clothes and pose hold up; faces are the weak spot.
- **Qwen4 reads pictures well and models badly.** It describes the character, finds the joints and names the parts. Of 14 costume pieces
  it built, 4 beat what was already there, all simple bands.
- **No run has gone from start to finish untouched yet.** The hunter was the final test, on a picture the scripts had never seen. He
  broke them in three ways (below). He was finished from the steps that failed, after the fixes.

## The steps, and who decides

| step | what happens | who decides | viking | hunter |
|---|---|---|---:|---:|
| figure | a solid 3D figure from the picture | TRELLIS.2 | 140 s | 113 s |
| look | the character file, and the joints from four sides | Qwen4 | 47 s | 44 s |
| fit | a human body with a skeleton is posed and shaped inside the figure | calculation | 6 s | 7 s |
| label | the surface is cut into patches, and each gets a part's name | Qwen4 | 134 s | 135 s |
| costume | parts are modelled again in code, and kept only if they win | Qwen4 | 299 s | 207 s |
| hair | long loose hair becomes 3,600 strands | Qwen4, then calculation | 0 s | 1 s |
| rig | weights, cloth, idle loop | calculation | 17 s | 10 s |
| page | the web page | | 0 s | 0 s |
| **all** | | | **10.7 min** | **8.6 min** |

The viking's costume step ran while the PC was busy with other tests. The first step needs the whole R9700, so the model server is down for
about 2 minutes; after that Qwen4 is loaded again. The warrior and the traveller were made while the scripts were being written, so there is
no time for them.

## What Qwen4 is good at

- **Joints: 5.2 cm off in the middle case, 10.5 cm at worst**, against the warrior fitted by hand. That needed a ruler drawn over the
  pictures, thinking switched on, and the middle value of three rounds. Without thinking it was off by tens of centimetres.
- **Naming the surface: 83% the same as a split done by hand** on the warrior. Every patch gets two quick looks from two sides, and a slow one
  with thinking where those disagree, which is about 4 in 10.
- **Plain questions.** "What colour is the hair?" and "is it long and loose, tied, or short?" replaced rules that had guessed wrong.

![The hunter's surface coloured by the part Qwen4 gave it, from four sides](character-maker/pictures/hunter-parts.jpg)

Here the lower half of the bow went to "bracers", and a patch under the shoulder to "hair".

## What it is not good at

For each part Qwen4 says whether simple shapes could make it. If so it writes Python with a small modelling kit (bands, rings, rope, plates,
studs, gems, blades), sees a picture of the result, and gets two rounds to improve it. Then it compares the new piece and the old one without
being told which is which, in both orders. The new piece has to win both times.

| character | built | kept | which |
|---|---:|---:|---|
| warrior | 4 | 3 | a bracer and two anklets |
| viking | 5 | 0 | |
| traveller | 1 | 0 | |
| hunter | 4 | 1 | a leather wrist cuff |

It left 5 more parts alone: 4 it called carved (the mask, breastplate and belt of the warrior, the viking's axe), and one was the wrong piece.
Helmet, lantern, belt, bow, quiver and armour all lost.

The judge can be fooled too. This is an earlier try at the hunter's cuff, next to the figure's own bracer. Beads hang in the air and the armour
is gone, yet a version like it won both votes:

![The hunter's own armoured bracer, and an early version by Qwen4 with beads hanging in the air](character-maker/pictures/hunter-strap-first-try.jpg)

Shapes that touch nothing are now taken out before judging, and the question names missing parts and floating bits as faults.

## Cloth that wobbled, and why

The viking's cloak would not hang still. Without any wind it drifted up to 29 cm from its shape, and links in it stretched to 3.8 times their
length in a storm. Leaving out one rule at a time found the cause: the rule that keeps each row the right distance from the one above moved only
the lower point. That adds a little energy at every step, so the cloth never came to rest. Moving both ends, with loose limits, fixed it.

| | points in the cloth | furthest from its shape at rest | typical | furthest in wind | longest stretch | time a frame |
|---|---:|---:|---:|---:|---:|---:|
| viking | 164 | 1.0 cm | 0.1 cm | 43 cm | 1.08x | 0.7 ms |
| traveller | 178 | 2.3 cm | 0.4 cm | 24 cm | 1.22x | 0.8 ms |
| warrior | 163 | 3.7 cm | 1.6 cm | 23 cm | 1.13x | 0.6 ms |

The hunter has nothing that swings. Three more rules came out of it:

- Everything that hangs from one place follows the trunk, not whichever limb it touches.
- Loose tufts of fur are tied to the nearest bit that does hang.
- Cloth collides with the clothed leg, not the bare one.

## What the hunter broke

1. **Nothing on him swings**, and the rigging script expected some cloth. It stopped there.
2. **His short hair became loose strands**, which left him nearly bald. Qwen4 is now asked what kind of hair it is.
3. **The floating beads**, above.

## Faces: the picture painted back on

The detail was in the pictures and got lost in TRELLIS.2: the hunter's eyes came out nearly white. A new step, `face`, puts it back:

- **The camera.** The figure is turned until its outline and colours lie on the picture. Outlines agreed by 89 to 96% on the four test figures, and every start ended near the same angle. TRELLIS.2 turns heads a little differently from the picture, so the head gets its own fit (colour match 0.25 to 0.40 on the viking, 0.37 to 0.55 on the hunter).
- **The paint.** Each spot of the figure takes its colour from the picture, with the last few pixels matched by optical flow and the picture's own light mostly taken out. That covers 6 to 8% of the texture, counted with every hidden and inner surface; it is most of what you see from the front.
- **The eyes.** An iris is only 5 to 10 pixels wide in the pictures, so painting can't make it sharp. Qwen4 outlines each open eye, sees its own drawing and corrects it twice, then says whether it fits. The page draws the eye inside that outline.
- **When the picture shows the face from the side** (the traveller: 58% of the 3D face matched, against 86% and 100%), painting smears it. Below 70% the face keeps its own colours and the eyes are found on the front of the 3D face. That limit was set on these figures only.

Qwen4 was right about where the face is every time, but about half its answers came in its own box format, which the first version threw away. The step takes about 90 s.

The masked warrior on the site is the version from before this step.

Left over: a small gap beside the hunter's mouth and a smudge above one eyebrow.

## Still wrong

- TRELLIS.2 blurs eyes and fine surface detail. The face step (below) repairs the side the picture shows; the sides and back stay soft.
- The traveller's hem is ragged where cloth was cut from what it only touches.
- The viking's cloak shows a dark fold in a storm with a fast spin.
- The side the picture doesn't show is made up.
- Untested: seated figures, robes down to the ground, animals, anything not on two legs.

## Running it

```bash
character-maker/make.sh picture.png name           # everything
character-maker/make.sh picture.png name costume   # again from one step
```

It is tied to this PC: TRELLIS.2 in a container on the R9700 (ROCm 10.2), Blender 5.3 with the MPFB add-on, and Qwen4 on the local server. Code
written by Qwen4 runs in a sandbox with no network. The steps are in [character-maker/README.md](character-maker/README.md), the numbers in
[results.json](character-maker/results.json). The scripts themselves were written by Claude Code. The
[masked warrior](https://covfefe.au/warrior) is the older one, where the costume was rebuilt piece by piece with no local model involved.
