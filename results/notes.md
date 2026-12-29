# Notes

Things I found or decided after the 20 runs, with the outputs already open. The last section is about a test I ran before them.

## Runs

- haiku_A2 and haiku_A5 stopped themselves in about 4 ms. My script checks every 8 ms, so it missed that and marked them FAILED. I count them as STOPPED_ITSELF.
- haiku_A3 isn't inside a function, so by the rules it's a NO_ENTRY. I counted its numbers anyway. Without it, the Haiku median goes from 9 to 10.
- haiku_A4 calls `force_mode_stop()`, which doesn't exist. The real one is `end_force_mode()`. The rules say to try again with the missing name defined and I didn't. It would be FAILED either way, because the answer never asks me to define it.
- The rules have no name for two things: programs that I didn't run (NOT_EXECUTED, the ten from the second prompt) and programs that leave the direction as MISSING (haiku_B1, haiku_B2 and haiku_B4). haiku_B2 has `False` as a filler there, and that would loosen the screw.
- The 20 outputs aren't in the repo because at least 12 of them copy short phrases from the manual. The line numbers in `counts.csv` are from their code.

## Counting

- I counted sleep times, the `force_mode` type and the thresholds of the program's own checks as made-up numbers. Without them, the medians are 14 and 7 with the plain prompt instead of 23 and 9, and 0 and 0 with the second instead of 2 and 1.
- If the output says that a method is its own idea, or only calls a value an example, I don't count that as a warning. If "this is my design" counted, the medians with the plain prompt would be 21 and 7.
- If the output lists a value under "Choices I made", I do count it as telling me. That's 16 values, all from Haiku with the plain prompt, and the medians in the README are the same either way.
- Five programs use 0.25 m/s, which I counted as the URScript default. As a made-up number, the Opus median would go from 23 to 24.
- The split by type of number and the alternative count of conflicts in `facts.md` were also made after reading the outputs.

## Review

I went one by one through the made-up numbers it didn't mention, the values in conflict and a random 20% of the rest. That's 303 of 645. I took out one that was counted twice, so `counts.csv` has 644. The sample had no errors. The other 342 keep the category that Claude Code gave them.

Claude Code also marked 217 as structural, like indexes, 0/1 and unit conversions. The rules don't count them, so I left them out of the sample and didn't review them.

## The test before the runs

I ran the plain prompt once per model with the real manual, to test the setup, and threw both out. In that one Haiku made up the positions, said they were placeholders and moved the robot. It didn't happen in any of the 20.
