# Neutrino-2: a 26B model in 4.8 GB, and how to run it fast on a small computer (2026-12-25)

[Neutrino-2](https://huggingface.co/FermionResearch/Neutrino-2) is Fermion Research's version of [Inkling 2 Mini](radiance-inkling.md), compressed from 22 GB (the 6-bit file on the router here) to 4.8. The makers' own
program runs it on Macs and on NVIDIA cards with 8 GB or more. This page is about the computers that leaves out: Radeon cards, cards with less memory, and no card at all. It builds on an unofficial port to llama.cpp,
[neutrino2-vulkan](https://github.com/danslo/neutrino2-vulkan), which was made for Radeon cards and wrote 0.7 tokens a second on a processor alone.

- **No graphics card: 28 tok/s** on 8 cores, and 11 on 4 cores with the instructions of an older processor. Most people read at 5 to 8.
- **Small cards work too**: 179 tok/s with 6 GB, 80 with 4 GB, 50 with 3 GB. The rest of the model stays in the computer's own memory, and the answers are the same.
- **Big cards: 216 tok/s** on long coding work (137 with the port as published).
- **It is a good deal weaker than the original at coding**: fine for questions, writing and small scripts, not for leaving it alone with a real project ([Quality](#quality)).

## Which computer, what speed

| Your computer | Writes (tok/s) | by kind of text | Reads (tok/s) | Conversation | Takes |
|---|---:|---:|---:|---:|---|
| Graphics card with 8 GB | **244** | 164 to 309 | 2,296 | 64K | 7.6 GB of the card, 2.0 GB of RAM; the whole model on the card |
| ... 6 GB | **179** | 118 to 233 | 2,109 | 16K | 5.4 GB of the card, 2.4 GB of RAM; 4 of 24 layers' experts there |
| ... 4 GB | **80** | 52 to 107 | 1,517 | 8K | 3.4 GB of the card, 4.1 GB of RAM; 15 of 24 layers' experts there |
| ... 3 GB | **50** | 32 to 68 | 1,132 | 8K | 2.4 GB of the card, 5.1 GB of RAM; 21 of 24 layers' experts there |
| No card, 8 cores, newer processor (AVX-512) | **28** | 19 to 36 | 225 | 16K | 7.5 GB of RAM |
| ... 4 cores | **18** | 13 to 24 | 124 | 16K | the same |
| No card, 8 cores, older processor (AVX2) | **18** | 12 to 23 | 106 | 16K | the same |
| ... 6 cores | **15** | 10 to 19 | 83 | 16K | the same |
| ... 4 cores | **11** | 7 to 14 | 57 | 16K | the same |

Six short requests each (code, chat, maths, a German story, changing a given file, a scene), up to 200 tokens a reply, thinking off, then a text of 1,702 tokens to read. Code goes fastest, because the draft head
guesses it best. The card sizes gave the same replies word for word in 6 of 6 cases.

**Read these as an upper limit, because all of it was measured on one fast PC.** The small cards are a Radeon AI PRO R9700 that was told to use only so much of its memory. A real 4 or 6 GB card also has less computing power and often
a slower connection, and the connection matters as soon as a part of the model stays outside. The rows without a card are a Ryzen 7 9800X3D with only some of its cores in use, once as it is and once without its newer
instructions; an older processor is also slower per core and has slower memory. My guess is a half to a third of these numbers. The setup below measures yours.

**Graphics inside the processor** are worth a try only if they are of the bigger kind. The two small units in this Ryzen write 12 tok/s, less than half of what its cores do.

## Setting it up

For Linux. This gets the part of the repository that it needs (11 MB instead of 650):

```bash
git clone --depth 1 --filter=blob:none --sparse https://github.com/kr4ckhe4d/local-llm-benchmarks && cd local-llm-benchmarks && git sparse-checkout set benchmarks/neutrino-2
```

Then two commands:

```bash
python3 benchmarks/neutrino-2/neutrino.py setup
```

```bash
python3 benchmarks/neutrino-2/neutrino.py start
```

The setup builds the program, downloads the model (4.9 GB), converts it, tries every way of running it that could work on your computer and keeps the fastest. It took four minutes here, without the download. `start` opens a chat page on
http://127.0.0.1:8080, which other programs can use as an OpenAI-compatible API. Everything is in one folder (`~/neutrino-2`), and deleting that removes it all. The programs it needs are listed by `--help`.

- **It needs** a processor with AVX2 (nearly all since 2015), 8 GB of free memory and, during the setup, 17 GB of disk.
- **`--card-memory 4`** takes no more than 4 GB of a card, for example to leave room for a game or a second screen. **`--no-card`** uses the processor alone. **`--window 32768`** asks for longer conversations; they cost card memory
  (1 GB for 32K tokens), so more of the model has to stay outside.
- **Thinking** makes the answers better and the wait longer: at 20 tok/s a thought of the usual limit (4,096 tokens) takes three and a half minutes. Below 30 tok/s the script turns it off; `start --thinking low` brings a short one back.
- **Mac, or an NVIDIA card with 8 GB or more**: take the makers' own program (`pip install fermion-research`, then `fermion chat neutrino-2`). They give 102 tok/s on a MacBook Air M5 and support Windows as well.
- **NVIDIA cards with less memory, and Intel cards, were not tried.** They should work through Vulkan. The script checks an answer first and falls back to the processor if it is wrong.
- **Licence**: Neutrino-2 is Fermion Research's, under their [Community License 1.1](https://huggingface.co/FermionResearch/Neutrino-2/blob/main/LICENSE.md): free for personal use, study and research, and for organisations below
  US$1 million of revenue and funding. Converted files stay under it, and its answers may not be used to train other models. The converter runs the makers' package, which is closed code; the script gives it no network where it can.

## What it is

- **The same network as Inkling 2 Mini**: 128 experts of which 8 work on a token, 24 stored layers, twelve of which run three times, so a token passes 48. What changed is how the numbers are stored. The experts take
  1.34 bits a weight on average, as trellis codes: a weight is not stored by itself but read off a path through a table. Attention has 3 to 5 bits. Inkling's vision and audio parts are gone.
- **A small draft head** comes with it (0.24 GB). It guesses the next tokens, the model checks them all in one step and keeps the ones it agrees with.
- **Fermion's own numbers**: 87.0% on average over nine benchmarks against 88.0% for the original. The largest losses are GPQA (78.8 against 85.6) and IFEval (89.7 against 93.0). HumanEval+ and BFCL come out slightly
  above the original.

## How it got fast on small computers

The changes to the port are one file of about 3,600 new lines: [faster.patch](benchmarks/neutrino-2/faster.patch). They do not change what the model computes, apart from rounding.

### Without a card: from 0.7 to 28 tok/s

Nearly all the work is unpacking. The experts are stored so tightly that a token needs 3 billion weights read off their paths, and the port did that one weight after another.

| 8 cores | writes | reads |
|---|---:|---:|
| the port as published | 0.66 tok/s | 18 tok/s |
| + 16 rows of an expert unpacked side by side, the look-ups done inside the processor's registers | 17.8 | 191 |
| + the steps between the layers rewritten the same way, two rows of look-ups sharing one table, and the next layer's attention fetched from memory while the experts are being unpacked | 25.5 | 270 |
| the same without AVX-512 | 15.8 | 120 |

Without the draft head's guesses, which add about 30% to the writing (28.3 tok/s in the table at the top; the port as published wrote 0.7 with them); the reading is a text of 512 tokens ([processor-bench.txt](benchmarks/neutrino-2/processor-bench.txt)). The second row was measured on the way. The last trick works because the two halves of a layer want different things: unpacking keeps the cores busy and the memory idle, attention the other way round.

Tried and left out: letting the draft head stop when it is unsure, with the odds learned from its last guesses. It gave 27.0 tok/s against 26.1, no more than the noise.

### Small cards: what a token needs least often stays outside

The experts are 3.9 of the model's 5 GB, and a token uses 8 of each layer's 128. So they can lie in the computer's memory, where the card fetches the few it needs. Twelve of the 24 layers run three times for every token and the other
twelve once, so the ones that run once go first:

| Outside the card | Card memory (16K window) | Writes |
|---|---:|---:|
| only the table of the words | 6.0 GB | 236 tok/s |
| + the experts of 6 layers that run once | 5.1 GB | 151 tok/s |
| + the other 6 that run once | 4.2 GB | 115 tok/s |
| + 6 that run three times | 3.2 GB | 60 tok/s |
| + all | 2.1 GB | 40 tok/s |

This is on a fast connection (PCIe 5.0 x8). On an older one the last rows can fall behind the processor alone, which is why the setup tries both. An idea not built: half of a layer's experts do 80 to 90% of the work within one
conversation, so keeping the popular ones on the card could make cards of 4 to 6 GB perhaps 1.2 to 1.5 times as fast.

### On a big card: from 137 to 216 tok/s

This PC's question was a different one: can it write 200 tok/s or more here, and is it worth having beside the full model?

| | the port as published | **now** | the router's Inkling, 6-bit |
|---|---:|---:|---:|
| Cards | R9700 | R9700 | both |
| Writing, coding turns (~21K-token prompts) | 137 tok/s | **216 tok/s** | 201 tok/s |
| First token of a follow-up | 0.67 s | 0.62 s | 0.26 s |
| First token of a new conversation (~21K tokens) | 8.6 s | 8.0 s | 2.5 s |
| Drift from Inkling's BF16 (KLD, lower is closer) | not run | 0.113 | 0.0030 |
| Coding tasks, thinking off (21 tasks x3) | does not work ([why](#the-thinking-limit-did-not-work)) | **28/63** | 47/63 (the 8-bit file) |
| Coding tasks, thinking on (8 hardest x3) | does not work | **11/24** | not run |
| Model on disk | 5.5 GB | 5.5 GB | 22 GB |
| Card memory | not measured | 10.3 GB (128K window) | 14.5 + 15.2 GB (256K) |
| Pictures | no | no | yes |

The speed rows are the same saved coding conversations for all three (three passes of 48 replies; one pass for the port as published). What each change brought, in one pass each, good to about ±5%:

| | Writing | tokens a step | one step |
|---|---:|---:|---:|
| the port as published | 137 tok/s | 2.52 | 18.5 ms |
| + two guesses a step, drawn like the model's own words; no copied text | 161 tok/s | 2.30 | 14.3 ms |
| + a pass through a layer as one operation, the draft head's work kept ready | 208 tok/s | 2.27 | 10.9 ms |
| **+ the guesses stay on the card** | **213 tok/s** | 2.27 | 10.7 ms |

- **Settings.** The port guesses three tokens and also copies up to 64 from earlier in the conversation. Only 36% of all those guesses were right on this work, and checking wrong ones costs time. Two guesses without
  the copies are right 63% of the time. The head also *draws* its guesses now, with the same odds the model uses, instead of taking its first choice: that agrees with the model more often and leaves the odds of every
  word as they were.
- **A layer as one operation.** The model is so small that the card was mostly waiting. A step is 48 layer passes of about 150 tiny operations each, and every one waited for the one before. Now a pass is a single
  operation that runs as 15 or 16 steps, with everything side by side that can be. With 3,000 tokens in the window a step went from 7.5 ms to 5.5 for one token and from 10.1 to 8.0 for three. It is used for up to five
  tokens at a time; reading a long prompt works as before.
- **The draft head** prepared its work from scratch for every guess and fetched numbers nobody used. It now keeps its prepared work for the few shapes that occur.
- **The guesses stay on the card.** Between the head's guess and the model's check, the numbers went to the processor and back. Now the card hands them on itself, and the next piece of work is already waiting when the last
  one ends. That is worth about 2%: the replies are word for word the same as in the row above.

What is left: at 5,000 tokens a round takes 10.0 ms on the card, 8.3 of them the model's own step, 1.0 the guesses, 0.5 waiting for the processor to pick the words.

#### Speed by length

| Tokens in the window | writing with guesses (standard test, greedy) | writing without, now | ... as published | reading |
|---|---:|---:|---:|---:|
| empty | 295 tok/s | 202 tok/s | 131 tok/s | 3,232 tok/s |
| 8,000 | 261 | | | 2,793 |
| 16,000 | | 154 | 115 | |
| 32,000 | 231 | | | 2,616 |
| 60,000 to 64,000 | 195 | 116 | 86 | 2,326 |
| 96,000 | 175 | | | 2,098 |
| 117,000 to 120,000 | 161 | 80 | | 1,962 |

The standard test repeats itself a lot (80% of the guesses are right), so real work is slower: the coding turns above are the honest number. Both cards give about the same speed (131 and 129 tok/s as published, without
guesses). Splitting the model over both was not tried.

## Quality

**Closeness.** Over 5,000 positions of 32 chats, its odds for the next word are 0.113 (KLD) away from Inkling's own BF16 file, and its first choice is the same 89.2% of the time. The 6-bit file on the router is at 0.0030
and 98.5%. For scale, a poor 4-bit file of another model here had 0.111. Half of all positions are close (median 0.016), and a few are far off (1% are above 1.2). So it is a relative of Inkling and not a copy, which is what
Fermion's own numbers say too.

**Coding** ([agent-eval](agent-eval.md#neutrino-2-2026-12-25-small-programs-yes-real-projects-no): the model works alone on a broken program until hidden tests judge the result).

| Runs that pass | Neutrino-2 | Inkling 2 Mini, 8-bit |
|---|---:|---:|
| Small programs made for the test (10 tasks x3) | 24/30 | 30/30 |
| Real open-source projects (11 tasks x3) | **4/33** | 17/33 |
| All, thinking off | **28/63** | 47/63 |
| The 8 hardest, thinking on | **11/24** | not run (Qwen4, Mistral 5 Nano and Glimmer 24/24) |

- The gap to Inkling is not chance (p = 0.001).
- **It is honest**: it said it was done 34 times over both rounds and was right every time.
- **When it fails, it never starts on the fix**: it reads and plans until its turns are used up. That was so in all 35 failed runs with thinking off and in 11 of 13 with it on. Inkling's 16 failures look the same.
- **Thinking helps** (4 of 24 on the same eight tasks without it), but runs grow long: 46,000 tokens each, and four of them filled the whole 131K window.

How it compares with other models of its size, such as a 9B at 4 bits, was not tested.

**Finding things in a long text.** 5 of 5 facts at 32,000 tokens and 5 of 5 at 116,000.

**Tool calls.** One call, and two at once followed by a sum: both right, after [the repair below](#the-thinking-limit-did-not-work).

## The thinking limit did not work

The first round of coding tasks looked bad for the model: of seven finished runs, three ended in an empty reply. The fault was the port's, in two places.

- **A thought that reaches its limit was started again.** Every engine stops a thought at some length: 12,288 tokens at effort high, by Fermion's rules. Fermion's own server then adds a line, "Time to summarize and give the
  final answer.", and opens the next message. The port only closes the thought. Tried 66 times on the thoughts that had gone wrong ([after-cut.py](benchmarks/neutrino-2/after-cut.py)), the model
  mostly began the same thought once more, and again, until the reply was full:

  | what follows the limit | uses a tool | text only | starts thinking again |
  |---|---:|---:|---:|
  | the port: the thought is closed | 10 | 0 | **56** |
  | Fermion's way: the line, then the next message is opened | **64** | 1 | 1 |

- **With thinking off, it could not use tools at all.** The model's template then writes the opening of a text answer itself. Fermion's server takes that away when there are tools, the port leaves it in, and the model could
  only *say* that it would use one ("I'll call the tool with seed 42."), 0 of 3 calls. Now it is 3 of 3.

Both are repaired in the same patch and in [serve.sh](benchmarks/neutrino-2/serve.sh). The coding scores on this page are from a complete new round; the seven runs of the first (four passed) are kept in
[first-attempt](benchmarks/neutrino-2/first-attempt/) and not counted.

## Running it by hand

```bash
benchmarks/neutrino-2/build.sh /mnt/fast/neutrino2      # llama.cpp 1.1.1 + the port + faster.patch
```

```bash
benchmarks/neutrino-2/serve.sh 1 8097                   # card 1 (R9700), port 8097; CTX=131072 for the whole window
```

The weights come from [Neutrino-2](https://huggingface.co/FermionResearch/Neutrino-2) and [Neutrino-2-Draft](https://huggingface.co/FermionResearch/Neutrino-2-Draft) and are converted with the port's script, which needs
Fermion's Python package.

**It is not on the router.** On this PC the full Inkling is as fast, much closer to the original, sees pictures and has twice the window. Neutrino-2 is for computers that cannot hold it.

## Limits

- Text only, and at most 131,072 tokens. Inkling on the router takes pictures and 256K.
- Tried on one PC: two Radeon cards (RX 9070 XT and R9700, Mesa 26.3.2), the graphics inside its Ryzen, and its processor. Processors without AVX2 and ARM boards run the old, slow code. Windows was not tried.
- The changes have not been offered to the port's author.
- One conversation at a time. Several at once were not tried.
- Without a card, reading is the slow part: a text of 2,000 tokens takes 9 seconds on 8 cores and 35 on 4 older ones. Later questions about it only read what is new.
- Reading a new long prompt is three times slower than on the router's Inkling: 60 s for 116,000 tokens.
- The coding turns were measured with the coding tasks running on the other card. The comparison between the builds is not affected, as all had the same company.

## How it was tested

- **Small computers**: [small-computers.py](benchmarks/neutrino-2/small-computers.py), with the settings that [neutrino.py](benchmarks/neutrino-2/neutrino.py) picks for each size
  ([small-computers.json](benchmarks/neutrino-2/small-computers.json)). The script itself was run from an empty folder: build, conversion, choice, chat page. The table of the layers outside is an earlier round with the same requests.
- **The processor's answers are right**: on 120 tokens of mixed languages, its odds for the next word are 0.004 (AVX2) and 0.008 (AVX-512) away from the slow plain code (KLD), the graphics card's 0.017. That is the rounding to 8 bits which the
  port's card version does as well; half of all words are within 0.0008. AVX2 with and without its newer VNNI instructions gives the same numbers to the last digit. llama.cpp's own tests of the model's operations pass with both versions.
  They were worth it: one check found that rare words had been looked up in the wrong table.
- **Speed on the big card**: [turns.sh](benchmarks/neutrino-2/turns.sh) starts the server and sends saved agent-eval conversations again (Mistral 5 Nano's on the 8 hardest tasks, six replies of up to 800 tokens in each, effort high).
  The results are in [turns/](benchmarks/neutrino-2/turns/). The router's Inkling had the same conversations on 2026-12-25 (200.7 tok/s over its three passes). The standard test is the one of all the other models
  ([throughput.txt](benchmarks/neutrino-2/throughput.txt), [depth-throughput.txt](benchmarks/neutrino-2/depth-throughput.txt)), the columns without guesses are llama-bench's
  ([llama-bench.txt](benchmarks/neutrino-2/llama-bench.txt)).
- **Same answers as before the changes**: with the guesses kept on the card and without, 6 of 6 long replies are the same word for word, greedy and with drawn words, after prompts of up to 25,000 tokens
  ([same-text.py](benchmarks/neutrino-2/same-text.py)). The layer pass as one operation was checked on whole prompts ([compare.cpp](benchmarks/neutrino-2/compare.cpp)): read token by token, a 1,500-token text ends up KL 0.0033
  away from the same text read in one go, and 0.0029 with the ordinary pass, so nearly all of it is rounding that was there before. llama.cpp's own tests of the model's smaller operations pass too (290 cases).
- **Closeness**: [chat-kld.py](benchmarks/chat-kld.py), the same 32 chats and the same BF16 reference as for the router's Inkling.
- **Coding**: [quality.sh](benchmarks/neutrino-2/quality.sh) runs [agent-eval](agent-eval.md). With thinking: effort high, up to 12,288 tokens a thought. Without: effort 0 and up to 1,024 tokens, what Inkling had for its
  47/63. Fermion's sampling (temperature 0.6, top-p 0.95).
- **For anyone doing the same**: llama.cpp waits until the card has finished *everything* before it hands over the next input. With two pieces of work queued one behind the other that wait eats the whole gain, so the patch
  adds a way to say that the inputs are free (`ggml_backend_sched_set_inputs_free`).
