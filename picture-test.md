# Which of the router's models reads pictures best? (2026-12-25)

**Newer (2026-12-30):** huihui's abliterated Glimmer has taken the place of the Uncensored one on the router and reads pictures and video as well: 298 of 312, five questions right that the other got wrong
and five the other way round. Where this page says Glimmer, it holds for both. Gemma 4 12B, the worst reader here, is off the router since 2026-12-31.

Nine of the ten presets take pictures. Until now each had only been checked with one simple picture, which shows that pictures
arrive, not how well they are read. This is a proper test: 312 questions about screenshots, charts, scanned documents and photos,
plus codes in ever smaller letters, and video for the three presets that take it.

**Muse Glimmer 1.5 Uncensored reads best and Gemma 4 12B worst; the two Inklings are the best trade.** Glimmer answered 298 of
312 (96%), all 72 about the made-up screenshots and charts, and every question about video. It is also slow to start: 2 seconds
for a full HD screenshot, 4 for a 4K one. The Inklings got 293 and 289 and start in 0.3 seconds. The default Qwen4 got 280 (90%)
with thinking off, and thinking closes most of the gap on screenshots and charts (64 to 71 of 72).

| right answers | screens | charts | web charts | scans | photo text | photos | all 312 | letters, px | wait, s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Muse Glimmer 1.5 Uncensored | 40 | 32 | 58 | 60 | 58 | 50 | **298** | 8 / 9 | 2.3 / 4.3 |
| Muse Glimmer 1.5 abliterated (huihui's, added 2026-12-30) | 40 | 32 | 57 | 60 | 57 | 52 | **298** | 8 / 11 | 2.3 / 4.3 |
| Inkling 2 Mini, uncensored | 40 | 32 | 58 | 58 | 58 | 47 | **293** | 8 / 11 | 0.3 / 1.3 |
| Inkling 2 Mini | 40 | 32 | 58 | 59 | 57 | 43 | **289** | 8 / 9 | 0.3 / 1.3 |
| Mistral 5 Nano | 35 | 31 | 58 | 58 | 54 | 46 | 282 | 8 / 24 | 3.1 / 2.7 |
| Qwen4 6-bit (the default) | 36 | 28 | 57 | 59 | 53 | 47 | 280 | 8 / 11 | 0.4 / 1.0 |
| Ternary Bonsai 2.5 27B | 38 | 28 | 56 | 57 | 53 | 47 | 279 | 8 / 18 | 1.9 / 2.6 |
| Qwen4 6-bit, uncensored | 35 | 29 | 58 | 58 | 53 | 46 | 279 | 8 / 15 | 0.4 / 1.3 |
| Qwen4 8-bit | 37 | 29 | 55 | 58 | 51 | 45 | 275 | 8 / 11 | 0.6 / 1.5 |
| Gemma 4 12B | 24 | 28 | 58 | 52 | 46 | 39 | 247 | 18 / 32 | 0.1 / 0.1 |

Out of 40 (made-up screenshots), 32 (made-up charts) and 60 for each of the other sets. Thinking off, one pass each. "Off" is not
quite off for four of them: Glimmer, the two Inklings and Mistral have no such switch and still think briefly (80 to 100 tokens a
question, Mistral 40), which is part of why they lead. Letters: the smallest size at which, there and at every larger size, at least
two of three codes were right, on a full HD / on a 4K picture. Wait: until the first token of the answer, full HD / 4K. Each model
is the router preset of that name, all at 256K.

**How sure is this?** The first three are too close to call: on the same questions Glimmer was right alone 12 times and the
uncensored Inkling 7 (p = 0.36), against the stock Inkling 15 to 6 (p = 0.08). Everything from Mistral down is behind Glimmer by
more than luck explains (p = 0.005 or less, though the best was picked after the fact), and Gemma is behind all others. A total is
good to about ±3 points, one set of 60 to about ±8. Gemma's test run three times gave 247, 248 and 246, with 20 of 318 answers
changing sides.

## Which one for what

- **Screenshots, code, documents, small print:** either Inkling. They read letters 8 pixels high in full HD and 9 to 11 on a 4K
  screen, missed none of the 72 screenshot and chart questions, and start almost at once.
- **Video, or when nothing may be missed:** Glimmer.
- **With the default Qwen4:** leave thinking on for screenshots and charts. A question then takes half a second longer.
- **Gemma** is quick and fine for one large thing in a picture. As served it shrinks every picture to 280 tokens, whatever its size, so
  it cannot read the text of a normal screenshot: 18 pixels in full HD is a heading, not a line of code. One setting fixes that
  ([below](#gemma-can-read-small-text-if-it-is-allowed-to)).
- **A 4K screenshot** loses the most with Mistral, Bonsai and the uncensored Qwen4. Crop it to the window that matters, and they
  read it like the others.

## What goes wrong

With thinking off, the misses are mostly counting and comparing, not reading:

- **Code that has to be worked through.** "How many times at most does `withRetry` call `job()`?" Six of nine say 6; it is 5.
- **The largest of fourteen amounts** in a table: all three Qwen4s and Gemma name a wrong customer.
- **Counting dots and rows:** cars above 600 km in a scatter plot (4 wrong), trains on time (3 wrong).
- **What overlaps in a Gantt chart:** "Which jobs are under way in week 7?" There are three. Bonsai and both stock Qwen4s name two,
  the uncensored Qwen4 adds a wrong one to those two, and the other five get it right.
- **Small text on a 4K desktop:** a file called `kitchen-quote.pdf` becomes `kitchen-quotes.pdf` or `kitchen-quiet.pdf`, a Wi-Fi name
  is off by a letter. These look right at a glance, which makes them the ones to watch for.
- **Photos** are the weakest set for everyone (39 to 50 of 60): which side, how far, how many. Many of its questions have two or
  four choices, so guessing alone scores well above zero.

## Thinking on

Three presets that really do not think when it is off, on the 132 questions about screenshots, charts and photos:

| off → on | screenshots | charts | photos | all 132 | right only off / only on | tokens written | seconds |
|---|---:|---:|---:|---:|---:|---:|---:|
| Qwen4 6-bit | 36 → 39 | 28 → 32 | 47 → 48 | 111 → 119 | 6 / 14 (p = 0.12) | 2 → 110 | 1.2 → 1.7 |
| the same, uncensored | 35 → 39 | 29 → 32 | 46 → 48 | 110 → 119 | 8 / 17 (p = 0.11) | 2 → 111 | 1.3 → 1.6 |
| Gemma 4 12B | 24 → 27 | 28 → 29 | 39 → 37 | 91 → 93 | 8 / 10 (p = 0.81) | 2 → 316 | 0.2 → 1.7 |

- **Qwen4** gets every one of the counting, comparing and small-print questions above right once it thinks: on screenshots and charts
  each of the two gained eight answers and lost one (p = 0.04). The one is the same for both: they say the editor's status bar
  reports 0 errors, it says 3. On photos answers flip both ways and little changes.
- **Gemma** gains nothing: its misses are words it cannot see, and thinking does not make the picture larger.

Out of 40, 32 and 60; tokens and seconds are the median question's. Effort was "high". The 8-bit Qwen4 and Bonsai were not run with
thinking on.

## Video

Four clips, five questions each, three times: a screen recording, two clips of moving shapes, and a drive along a road. Only these
three presets take video.

| preset | screen recording | moving shapes | driving | all 60 | a question takes | tokens a clip |
|---|---:|---:|---:|---:|---:|---:|
| Glimmer 1.5 Uncensored | 15/15 | 30/30 | 15/15 | **60** | 12 to 20 s | 3,900 to 6,700 |
| Glimmer 1.5 abliterated (huihui's, added 2026-12-30) | 15/15 | 30/30 | 15/15 | **60** | 13 to 20 s | 3,900 to 6,700 |
| Ternary Bonsai 2.5 | 15/15 | 22/30 | 15/15 | 52 | 12 to 17 s | 10,400 to 12,500 |
| Gemma 4 12B | 15/15 | 21/30 | 12/15 | 48 | 0.2 to 1 s | 1,400 to 1,800 |

- **Glimmer** missed nothing. Every question costs it the full wait again, even about the same clip: Radiance keeps the conversation
  but not the encoded frames, and Glimmer's picture encoder sits in RAM, so each pass reads its 3.2 GB over PCIe.
- **Bonsai** gets the order of things wrong: asked which shape appears third, it names the second one in both clips, every time. In two
  of six answers it also took down for up.
- **Gemma** misses the same four questions every time: which way one shape moved, the third shape in both clips, and the caption in the
  corner of the driving clip, for which it makes up a new text each time. It looks at one frame a second. A little thinking makes it
  worse, not better (42 of 60): 12 answers never came, because it repeated itself until the limit.

The driving clip is the recording of a small browser game from this site. The five questions of [video-input.md](video-input.md) (2026-12-19)
on its clip again: Glimmer 4 (its order of events was right but worded in a way the old grading rule does not take), Bonsai 4, Gemma 3.

## Gemma can read small text, if it is allowed to

Radiance gives Gemma 280 tokens for a picture unless its settings file says otherwise. Asking for more in a chat request
(`image_tokens`) is silently ignored: Radiance 2.13.0 reads that only for embeddings. With `image-tokens: 1120` in the settings file
([gemma-1120.yaml](benchmarks/picture-test/gemma-1120.yaml), tried outside the router), thinking off:

| tokens a picture | screens | charts | web charts | scans | photo text | photos | all 312 | letters, px | wait, s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 280, as served | 24 | 28 | 58 | 52 | 46 | 39 | 247 | 18 / 32 | 0.1 |
| 560 | 32 | 31 | 58 | 58 | 55 | 42 | 276 | 13 / 24 | 0.1 |
| 1,120, the most it takes | 36 | 30 | 57 | 57 | 58 | 42 | **280** | 8 / 18 | 0.2 |

At 1,120 it gains 39 answers and loses 6 against today's setting (p < 0.001), is level with the default Qwen4 (20 answers better,
20 worse) and still the quickest to answer. The router's preset is **not** changed yet.

## Also fixed

`pi-local.sh` told the pi coding agent that Nemotron Cascade 3 takes pictures. It is text only, so a picture would have ended in an
error. `claude-local.sh` decided by name and got the same preset wrong. Both now know it; the Qwen Code and DeepSeek Harness
templates already did.

## How it was tested

Everything is in [benchmarks/picture-test/](benchmarks/picture-test/). [picture-test.py](benchmarks/picture-test/picture-test.py) sends each picture with one question
as a request of its own through the router, four at a time, to the presets as they are served, with their own sampling. One pass per model.

| set | questions | what it is |
|---|---:|---|
| screens | 40 | eight made-up screenshots, five questions each: a terminal with a failed test, a code editor, a table of invoices, a settings page, a code review, a dashboard, a phone, and a busy 4K desktop |
| charts | 32 | eight made-up charts, four questions each: bars, lines, grouped bars, a pie, a scatter plot, a heat map, a flow chart, a Gantt chart. Values without a label may be off by a few percent |
| chartqa | 60 | [ChartQA](https://huggingface.co/datasets/HuggingFaceM4/ChartQA): charts from the web |
| docvqa | 60 | [DocVQA](https://huggingface.co/datasets/lmms-lab-encoder/DocVQA): scanned letters, forms and reports |
| textvqa | 60 | [TextVQA](https://huggingface.co/datasets/lmms-lab-encoder/textvqa): text in photos, only questions on which six of ten people agree |
| realworldqa | 60 | [RealWorldQA](https://huggingface.co/datasets/xai-org/RealworldQA): photos of streets and things: how many, which way, how far |
| letters | 6 pictures | codes of eight capital letters and digits, 32 down to 8 pixels high; three pictures in full HD, three in 4K |

The made-up pictures cannot be in any training data; the public ones can. The public questions were drawn at random (seed 2026,
[get-public.py](benchmarks/picture-test/get-public.py)), and their pictures are not in the repo because their licences differ: only the row numbers are
([public-rows.json](benchmarks/picture-test/public-rows.json)).

**Grading** is by rule, not by a model: the exact text for screenshots, 5% either way for ChartQA's numbers, small slips allowed in DocVQA's longer
answers, and an answer at least two people gave for TextVQA. I read every reply marked wrong, and every one marked right that was not a plain match.
That changed the rules after the results were in: 15 questions now accept a second answer that the picture supports ("28:51" as a ratio, "590 598" written
with a space, "red wine" for a Graciano), and two replies that had slipped through are now wrong. On 2026-12-30 one of these rules was widened to take thousands written with a space ("5 828");
no other model's score changed. All models are graded by the same rules. Before
that the totals were Glimmer 291, uncensored Inkling 288, Inkling 282, Mistral 280, Qwen4 6-bit 278, Bonsai 274, uncensored Qwen4 274, Qwen4 8-bit 272
and Gemma 236: nearly the same order.
