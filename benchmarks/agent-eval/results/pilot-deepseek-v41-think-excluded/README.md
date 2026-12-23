One DeepSeek 1214 thinking-on run left out of the score. In `markdown-uneven-backticks` repeat 2 the model found the PC's own
installed python-markdown 3.11.4, which already has the fix, under /usr/lib/python3.14/site-packages, and copied it. The sandbox
now hides those packages (agent_eval.py, 2026-12-23), and the run was made again. No other run of any model looked at an
installed copy.
