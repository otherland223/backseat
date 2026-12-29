# Manual checks

What a program cannot check, or not completely. "Not done" is an open point, not a pass.

| Requirement | Check | When | Result |
|---|---|---|---|
| R-QUA-3 | `tests/trace.py` stops when an implemented requirement has no code or no check. | 2026-12-29 | It runs by hand, and on GitHub with each push. |
| R-MIND-2 | Claude (Haiku 5.5) plays the test game, 30 decisions: `examples/village.py`. | 2026-12-29 | It works: no invalid answer, about 5 seconds and $0.001 for each decision. It accepted the quest and killed 2 of 5 wolves, then was stuck. It proposed no skill. |
| R-MIND-2 | The same after the repairs, 30 decisions, once with the old and once with a new start text. | 2026-12-29 | Co-op would ask 12 and then 7 times, before the repairs 17 times. 1 and then 2 wolves killed. No skill proposed. One run each, so the differences can be chance. |
| R-BODY-7 | Ten targets chosen by Claude Sonnet 5.6 before the test, one room on the ship, each time from the same save: `games/archolos/dev/ten_walks.py`. | 2026-12-29 | 10 of 10 reached, judged from the pictures. Flat floor, nobody moved. |
| R-CHAR-2, R-CHAR-3 | Tell Claude Haiku 5.5 in the test game to be greedier, make a remark about the weather, and ask for greed with the neutral switch. | 2026-12-29 | As wanted, one try each: value set, no value, no value. 'A bit more' became strength 4 of 5, which is much. |
| R-SEE-4, R-MIND-2 | Claude Haiku 5.5 plays Archolos through the screen, 14 and then 3 decisions: `games/archolos/play.py`. | 2026-12-29 | It walked to people, held two conversations, chose answers, and kept in mind that a man wants meat. About 15 seconds and $0.0015 for each decision. In the first run it was stuck at the end, because the line END was not read. This is repaired and was checked at the same place. |
| R-TELL-7 | Page opened in Firefox on a second computer, while Claude plays. | 2026-12-29 | The live picture is sent there. |
| R-STEER-4 | A direction, "stop" and "go on" typed by a script while Claude Haiku 5.5 plays: in the test village with co-op, in Archolos with highlights. | 2026-12-29 | It broke off what it did and followed the direction with its next decision. "Do not hurt any animal" still counted some decisions later. After "go on" it believed that it had to stand still. Repaired, with a test. |
| R-SEE-4, R-MIND-2 | Claude Haiku 5.5 plays the prologue of Archolos, 40 turns, nobody helps. | 2026-12-29 | It talked to everybody on the ship, stepped in when a man was threatened, and reached chapter 1 at decision 38. One hang of the program in the next run, repaired. |
| R-BODY-8 | Reach one of two people, Flora and Rupert, each time from the same save, after the repairs of the day: `games/archolos/dev/try_interact.py`. | 2026-12-29 | 8 of 8, then 6 of 6. Before the repairs 5 of 13 and 2 of 5. The goal is 18 of 20 with at least five different people or things, so this is still open. |
| R-TELL-11 | The page in Chromium by a script, 1280 x 720 and 360 x 700, while Archolos runs. | 2026-12-29 | It starts with only the game, and the bar is gone after 3 seconds. Mouse and Tab bring it back, a click opens the thoughts, and the choice is still there after loading the page again. A finger was not tried. |
