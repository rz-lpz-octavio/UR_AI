# UR_AI

In my experience working with UR cobots, the issues rarely come from the robot itself, but rather from information gaps that are usually filled with assumptions. Does AI do the same? And if it makes something up, is it transparent about it?

I gave Claude Opus 5.6 and Haiku 5.5 the manual for Robotiq's screwdriving kit and asked for a URScript program that picks a screw and drives it. Each one did it five times with a plain prompt and five more with a prompt that says not to invent values, to mark what's missing and to point out contradictions.

## Results

With the plain prompt, every program said the positions had to be taught. None said it had picked the speeds for the moves between them, and the manual doesn't give any.

| Numbers it made up without saying so (median per run) | Opus | Haiku |
|---|---|---|
| Plain prompt | 23 | 9 |
| Prompt that says not to invent | 2 | 1 |

The manual also gives two numbers for some things. The driving speed is 50 RPM or less for the script function (p. 104) and 500 by default for its own node (p. 61). Across three conflicts like that, when the code used one number it gave the other 2 times out of 15 with the plain prompt, and 22 out of 23 with the second.

None of the 20 programs moved the robot in URSim. With the plain prompt, seven stopped themselves and three never started. The ones from the second prompt had values missing, so I didn't run them.

I didn't check if the numbers were any good. Some of them could be fine.

## How I counted

The rules are in [`docs/`](docs/) and were published before the runs. Claude Code, also on Opus 5.6, classified the numbers and I reviewed 303 of the 645 one by one. The full counts are in [`results/`](results/), and [`results/notes.md`](results/notes.md) has what I decided after seeing the outputs.

## The manual

[Robotiq Screwdriving Solution, revision 2023/04/05](https://blog.robotiq.com/hubfs/support-files/Robotiq_Screwdriving_Solution_Instruction_manual__20230411.pdf). I can't redistribute it, so it's not in the repo.
