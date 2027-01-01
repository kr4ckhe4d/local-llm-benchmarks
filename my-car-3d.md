# A car in 3D from three photos, built by a local model: stopped after 2.5 hours (2027-01-01)

The goal was a black Tesla Model 3 you can turn around on a web page, made from three photos (front, side, back), with
**Qwen4-35B-A3B doing all the making** in an unattended [pi](https://github.com/earendil-works/pi) loop on this PC. Claude wrote the plan
and the measuring tools, checked the results and pointed out causes.

**It was stopped at 20:59, unfinished, and the result is worse than where it started.** TRELLIS.2 had already made a shape that looks like the
car, as one of six in under 10 minutes. After 2 h 27 min, Qwen4's car had that same body, a slightly better outline, plain discs for wheels, boxes for
lamps, and window glass spilling over the bonnet and doors.

![Three rows, front, side and back: the photo, the quick TRELLIS.2 shape, and Qwen4's car when it was stopped](benchmarks/my-car-3d/comparison.jpg)

Left the photos, in the middle the quick shape, on the right Qwen4's car when it was stopped. The two models are brightened so that you can see them.

| | quick shape (TRELLIS.2) | Qwen4's car when stopped |
|---|---|---|
| time | about 90 s for one, under 10 min for all six | 2 h 27 min, which includes making the six shapes |
| outline, overlap with the photos (front / side / back) | 0.907 / 0.911 / 0.893 | **0.947 / 0.969 / 0.956** |
| wheels | spoked, but too dark | plain discs |
| lamps, mirrors | headlights and mirrors there, tail lamps missing | boxes on top of the shape's own |
| glass | solid black, in the right places | wrong places: bonnet, doors, a wheel arch |
| interior | none | none |
| how it looks | like the car | like an unfinished car |

All 24 checks against the photos still failed at the end ([list](benchmarks/my-car-3d/checks-at-the-end.txt)). They were set for the finished car, so most could not pass yet.

## Where the time went

| task | time | what came out |
|---|---:|---|
| Page and a stand-in car | 10 min | worked first time |
| Marking wheels, windows and lamps on the photos | 5 min | said to be checked; many marks were 8 to 20 px off |
| The same again, with checks added | 17 min | wheels and plate exact; back window, tail lamps and mirrors still off |
| Working out the three camera positions | 31 min | very good: wheel centres within 0.74 px |
| Six TRELLIS.2 shapes, lined up with the photos | 15 min | good, and the best one was picked correctly |
| A body of its own | 21 min | looked melted, thrown away |
| The quick shape as the body | 41 min | good body, wrong glass |
| Marks of windows and lamps, third time | 7 min | stopped here |

That is 8 sessions, 853 tool calls and 1.03 million tokens written. Of 20 tasks, 6 were finished and 1 partly. Real glass, wheels, lamps, interior, paint
and light had not been started.

## Why it went nowhere

1. **The plan was wrong, and that was Claude's mistake.** It said the quick shape was only for measuring, and that the body had to be built new from clean
   surfaces. That cost the 21 minutes for the melted body, and part of the next task. The quick shape should have been the
   starting point from the first minute.
2. **The order hid all progress.** Wheels, lamps, paint and light came last. For two and a half hours there was nothing to look at but a nearly
   black car with boxes on it, in a nearly black room.
3. **The measure rewarded the wrong thing.** The melted body scored 0.943 / 0.962 / 0.937 on outline, far above the quick shape, and looked far
   worse. An outline says nothing about dents.
4. **Qwen4 makes geometry mistakes that it doesn't see by itself.** In the body task:
   - The body stood on its nose, because two axes were swapped. Qwen4 found this one itself, from a picture.
   - The left half was missing, because the mirrored triangles used the wrong points.
   - The glass came out in specks, because triangles were compared with the wrong neighbours.
   - The glass spilled onto the bonnet and doors, because nothing checked whether a place was hidden from the camera. In the
     back photo 28% of the bonnet lies "inside" the rear window, and none of it can be seen there.

   Claude found the last three by measuring. Qwen4 blamed the glass on its marks and was still looking for the cause when it was stopped.
5. **It reported more than it had.** The first marks were said to be within 3 px. The notes after the body task put the glass down to
   the marks alone.

## What did work

- **Finding the cameras.** From marks on three photos, Qwen4 worked out where each was taken from and the common lens, so a 3D model can be laid over the
  photos. This is careful calculation with a clear number to aim for, and it suits the model.
- **Running unattended.** Each session handed over to the next through a notes file. The page showed no errors in any check, and ran at about 60 frames a second.
- **TRELLIS.2 on a shiny black car.** That was expected to be its weak spot. The form is right; what's wrong is colour, glass and the sides no
  photo showed.

## If it is tried again

- Start from the quick shape and keep its own wheels, lamps and colours. Replace one thing at a time, and only when the new part looks better.
- Do what shows most first: studio light, bright wheels, red tail lamps, number plate. That alone would bring the quick shape close to the photos.
- Judge by side-by-side pictures after every step; use numbers only to find faults.
- Leave glass and interior to the end, or leave them out. The photos show the interior only dimly anyway.
