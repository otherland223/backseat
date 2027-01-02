# Backseat

**An AI plays a story game while you do other things. You follow it like a film and make the decisions that matter to you. Speak or click to steer it, or take control at any time and play yourself.**

**The problem:** a great story game can take a hundred hours, and not everybody has that time. A recorded playthrough shows the story, but you cannot say "wait, ask him about his brother". Backseat lies between playing and watching. The AI does the walking, the searching and the talking, so nobody has to stay at the keyboard. When a key moment comes, you type a sentence or choose the answer, and otherwise the AI decides.

**The state:** watching and steering work, but this is an early version. One decision takes 25 seconds on average, the AI can fight only the weakest animals, and it has played only the beginning of one real game. It calls you with a sound when it wants a decision from you. Taking control works in first tests, steering by voice is planned.

**The aim behind it:** a lab for agents that works like a mosaic. Memory, model, eyes and skills are separate parts, and scripts, trained models and later world models can be plugged in for single tasks. A language model knows which skills it has, such as "go there", "talk to him" or "draw a weapon", and decides which one to use. So different parts can be compared in the same long game. The first parts can be exchanged today. The experiments have not started.

[![Tests](../../actions/workflows/tests.yml/badge.svg)](../../actions/workflows/tests.yml)
[![Release](https://img.shields.io/github/v/release/otherland223/backseat)](../../releases)
[![Requirements](../../actions/workflows/requirements.yml/badge.svg)](https://otherland223.github.io/backseat/requirements/index.html)
[![Licence: MIT](https://img.shields.io/badge/licence-MIT-blue)](LICENSE)

<p align="center">
<img src="docs/img/archolos.webp" width="900" alt="At the left a scene in the hold of a ship in Archolos, with a choice of two answers. At the right the thoughts of the AI: it walked to Ezekiel to ask him what he knows, and asks first why he is sailing to Archolos.">
</p>

<div align="center">

<sub>Claude Haiku 5.5 plays *The Chronicles of Myrtana: Archolos*, the first real game that is connected. Here the thoughts are open. Without them, the page shows only the game.</sub>

</div>

- It sees only the picture of the screen and uses keyboard and mouse, so the game needs no plugin.
- You choose how much you decide, from "ask me about nearly everything" to "I lean back".
- Hidden data of the game is never passed to the AI. It may still know a famous game from its training.
- Another game, model or memory can be added as a small Python class. The [guide](docs/extend.md) has an example for each.
- The page shows only the game, like a film. One click adds the thoughts, decisions and memory of the AI, and the cost of the run.

<div align="center">

[Try it](#try-it) · [The idea](#the-idea) · [Your part](#your-part) · [State](#state) · [How it works](#how-it-works) · [Change a part](#change-a-part) · [The study](#the-study) · [Limits](#limits)

</div>

## Try it

You need [uv](https://docs.astral.sh/uv/). You do not need a game.

```sh
git clone https://github.com/otherland223/backseat && cd backseat
uv run examples/village.py --page --mind rules
```

Open <http://localhost:7490> right away. It plays for about a minute, and Ctrl+C ends it. Here a few fixed rules play, so it runs without an account. With [Claude Code](https://claude.com/claude-code) installed and signed in, Claude plays, and you can steer it on the page or by typing in the terminal:

```sh
uv run examples/village.py --page --preset coop
```

With `coop` it asks you about people, quests and its character. `director` asks more, `highlights` less, `watch` never. It waits until you answer. With `--wait 60` it decides by itself after a minute, and `--wait-big` sets the same for big decisions. All of this can be changed on the page while it plays. The text of the game goes to Anthropic and counts towards your plan, about a tenth of a US cent for each decision at API prices.

This is from a real run, shortened. The first line is the direction, typed by a test script:

```text
Do not hurt any animal. Talk to the farmer and then tell me what you think of him.

  The farmer seems worn out and quick to blame the wolves, but he has only told us
  his side. I'd like to hear the wolf's side before we decide how to help. Walking
  toward the wolf without drawing a weapon keeps us on your rule.
  ...
  So far he has offered one line: he pays for dead wolves once there are five.
  That is a bounty, so he wants the wolves killed, which runs against your rule.
```

## The idea

How much the AI decides alone is a setting. At one end it only does what you say, at the other end it plays by itself.

<p align="center">
<img src="docs/img/slider.svg" width="900" alt="One scale from a long arm that only does what you say to an AI that plays by itself. The four steps on the right are built in the core, the two on the left are planned.">
</p>

Long games are hard on an AI's memory, which makes them useful for research. One case from Archolos: a man named Jorn asked the AI to fetch an old man. About 100 decisions later, it was looking for Jorn. See [The study](#the-study).

## One system, many games

The system itself contains no code for any particular game, and a test looks for the names of the connected games in it. Everything about a game is in an adapter that you plug in: how to see the game, which keys it has, and a few action blocks such as "talk to".

| Game | What it is for |
|---|---|
| [The village](examples/village.py) | A tiny game in this repository, for the tests and for a first try without a game |
| [Archolos](games/archolos) | *The Chronicles of Myrtana: Archolos*, a large free role-playing game for Gothic II. The first real test, seen only through its picture. |
| Enderal | Planned, to find out what really carries over to a second large game |
| [Yours](docs/extend.md) | One adapter |

## What exists already

Most of this has been done before in other projects:

- [Cradle](https://github.com/BAAI-Agents/Cradle) (2024) also uses only the screen, keyboard and mouse, and follows the main story of Red Dead Redemption 2. It plays much better than Backseat, and it finishes its tasks alone, without a human who steers.
- [Voyager](https://arxiv.org/abs/2305.16291) (2023) writes its own skills in Minecraft and gets better with them. It uses a programming interface to the game, not the picture. The skills here follow this idea.
- [Claude Plays Pokémon](https://techcrunch.com/2025/02/25/anthropics-claude-ai-is-playing-pokemon-on-twitch-slowly) (2025) showed that thousands of people like to watch a model think while it plays. The viewers cannot steer.
- [SIMA 2](https://deepmind.google/blog/sima-2-an-agent-that-plays-reasons-and-learns-with-you-in-virtual-3d-worlds/) (2025) is the nearest relative. It plays many 3D games together with a human, follows instructions, explains its plans and learns by itself. When it came out, only selected researchers and developers could use it. Backseat is open, stays with one long story, and has a setting for who decides what.
- [Continual Harness](https://arxiv.org/abs/2605.09998) (2026) grew out of Gemini Plays Pokémon. The agent improves its own instructions, skills and memory during one run, and its authors measured that this helps. The planned meta layer goes in the same direction.
- [Orak](https://arxiv.org/abs/2506.03610) and similar benchmarks compare models in many games with fixed tasks. They are the better choice for comparing models.

## Your part

When the AI wants a decision from you, it opens a **decision point**: what is to be decided, the possible answers, and how long it waits. In a conversation it opens at once, while the AI is still thinking. A conversation in the game works like every other decision. You answer in the way that suits you at that moment, and all ways lead to the same place.

| You want to | How | State |
|---|---|---|
| answer | Click on the page, or type your own words | Built |
| | Say it | Planned |
| | Press its number in the game. The question appears on top of the picture. | Built, not tried by a person yet |
| | In a conversation, pick the line in the game itself | Built, tried in one conversation |
| give a direction | Type it on the page, in the terminal, or in the game after F2 | Built |
| | Say it | Planned |
| play yourself | Press any key in the game. The AI lets go at once, and watches until you press F10 or give control back on the page. | Built. Tried once by a person in Archolos, through game streaming. |
| see what it thinks | F3 in the game, or "Show thoughts" on the page | Built |
| do nothing | The AI goes on, or waits for you. That is a setting. | Built |

There are two places to sit. At the **computer of the game**, you can use the game itself, with your own keyboard and mouse. At **another computer**, the page brings you picture, sound and questions. To play from there, use a program for game streaming such as [Sunshine](https://github.com/LizardByte/Sunshine). One short try with it worked. It sends the whole picture, so the questions should appear there too, but this was not tried yet.

## State

The core works and has tests. Archolos is the only real game that is connected so far.

**The system, the same for every game**

| Part | State |
|---|---|
| decide, ask, act, diary, exchangeable memory, character, skills | Built, with tests in a small test game |
| Steer by typing: directions, answers, stop | Built. First tries with Claude in the test village and in Archolos. |
| Page to watch, with sound. Thoughts and memory can be opened | Built. `--silent` keeps the thoughts out of the terminal too. |
| Take over and play yourself, at the computer of the game or from another one | Built, tried once in Archolos through game streaming |
| Goals that last for hours and restarts | Built, first tries |
| Long arm (it does only what you say), role-play (you speak as the hero) | Planned |
| Questions on the page, with a sound, answers and directions | Built. You set how often it asks, and how long it waits: until you answer, or for example one minute. |
| Questions on top of the picture of the game, with keys to answer | Built. Tested in Archolos with keys from a second program. |
| Notice when it gets nowhere, and do something else | Built. Checked with recorded runs, it was not needed in a new run yet. |
| A signal for key moments without a question, and "what did I miss?" | Planned |
| Steer and answer by voice | Planned |
| Meta layer (it improves its own notes, skills and settings after playing) | Planned |

**Archolos, the first game**

| Part | State |
|---|---|
| See, walk, reach people, hold conversations | Works in the prologue on a ship. Claude played it to its end without help, in several runs one after the other, and reached chapter 1. The right person was reached in all of the last 14 tries. Only two different people in one room were tested. |
| Read the quest log, search chests and bodies | Works, but tried on only a few |
| Save before danger, load after a death, go back to where the story went on | Built, first tries |
| Walk in the dark, and stay out of the water | In progress. In the last run at night he was in the water once, at the start, and came out. In the run before, he swam for minutes. |
| Play smoothly | In progress. In a run of 60 decisions, one took 25 seconds on average and 16 in the median, with the walk and the conversation. |
| Fights with animals, and using things from the bag | First version. Only tried against the weakest animal. |
| Fights with people, stairs, long ways | Planned |

What is built, and which test shows it, is in [this table](docs/requirements/TESTS.md). A program writes this table, and the tests fail when it is out of date.

## How it works

<p align="center">
<img src="docs/img/how-it-works.svg" width="900" alt="The picture of the game goes in at the left, keys go out at the right. In between, a language model decides, a gate asks the human when wanted, and a diary keeps everything. Only the parts with the words one game are made for one particular game.">
</p>

1. **Seeing.** For Archolos, fast code finds the text boxes and the health bar, and Claude says who and what is in view.
2. **Filtering spoilers.** Each fact is marked when a player could know it. Facts without this mark are not passed on.
3. **Deciding.** The language model gets the situation, the last events and what the memory brought back. It answers with one command, such as "talk to the woman in green", and a reason.
4. **Asking you, or not.** Your setting is compared with the kind of decision. The model names the kind, so it can be wrong about it. For answers in a dialogue there is a minimum that the model cannot lower.
5. **Acting.** The AI acts through action blocks. "Talk to her" is one. It calculates the way from the picture, turns, walks, checks that the game has selected the right person, and corrects itself. The model never presses a key.
6. **Remembering.** The player has its own notebook with limited space. It decides what to write, change and delete. The program chooses nothing.
7. **Recording.** Everything goes into a diary that the player cannot read, except for the last events. Runs can be checked and repeated with it.

The reasons behind this are in the [architecture](docs/requirements/architecture.sdoc), with the decisions that are made and those that are still open.

## Change a part

| What you want | What you write |
|---|---|
| Another game | One adapter: a sensor, the keys and a few action blocks. |
| Another memory | One class with six methods. The page shows it without any change. |
| Another model that decides | One class with one method, `decide`. In Archolos, Claude still looks at the pictures. To replace Claude completely, that part has to be changed too. |
| Another way to walk or fight | One action block. It can be a script, a trained model or a plugin. |

[This guide](docs/extend.md) has a complete example for each. The examples run as tests, which keeps them correct.

<p align="center">
<img src="docs/img/memory.webp" width="900" alt="The same page with the memory open: a search field, and what the memory brought back for decision 10.">
</p>

## The study

The aim is to replace one part at a time, keep everything else the same, and measure what changes.

| Part | Exists today | Planned to compare |
|---|---|---|
| Memory | None, a search in the diary, or a notebook that only the player writes | The whole diary, summaries, and other memory architectures |
| Model that decides | Claude, or a few fixed rules | Several Claude models, models of other companies, local models |
| Eyes | Claude describes the picture | Picture encoders, for example to notice "this place was seen before" |
| World model | Nothing, and no place to plug it in yet | A trained model, such as a JEPA, that predicts what an action will change |
| Reading text | A small trained model reads a text box in about 0.03 seconds. Claude needs 2 to 4. | The same for menus, maps and signs |
| Following people | A small trained model finds the people in a picture in about 0.03 seconds. Claude says who is meant, and the small one keeps track of where that person walks. | The same for animals |
| Skills | Written action blocks, such as "go to this person" | Trained models for walking or fighting, and blocks of different sizes, from "draw a weapon" to "go to the next town" |

The benchmarks will be fixed tasks from the same save games, and fixed questions about the same recorded story. Each result will come with its cost, its time and the spread between equal runs, and other people will be able to test their own part in the same way. One part of the benchmarks will use the test village, so that nobody needs a commercial game for it.

Three questions come first:

- **Memory:** which kind helps in a long story, and does the answer change with the model?
- **Self-modification:** does the player get better when it may change its own notes, skills, settings or code? Or does it write down rules that only worked once by chance?
- **Performance:** what can it do alone, in fixed tasks, and what does this cost?

None of this has been measured yet, and the number of runs for each comparison is not decided. The hints of the program can be switched off for a comparison, and the number of last events is a setting. Some helps cannot be switched off yet. The [concept](docs/concept.md) lists them all.

Each run already records its version, its settings and whether a human helped. A check refuses a run with help or with an unknown start. The program that compares runs does not exist yet.

Until the meta layer exists, people and Claude Code find the mistakes by watching. [This list](docs/lessons.md) collects them, and the [hall of fame](docs/hall-of-fame.md) tells the strangest ones. Later the list will be used as a test, to see if the meta layer finds the same mistakes in the old recordings.

## Limits

- It is not ready for an evening of fun yet. The hero often stands still while the model looks and thinks.
- Only the prologue and the start of chapter 1 of one game were played, on Linux, at 1280 x 720.
- It calculates distances for a flat floor. Stairs and hills will be wrong.
- It can fight only weak animals. When it is ready, it won 4 of 5 fights with bare hands against the weakest one. When it was surprised, it lost all 4.
- It takes many small steps and saves too often. In its last run it was still on the same piece of shore after 40 decisions.
- After a direction from you, it needs some seconds before it acts on it.
- The model may know a famous game from its training. This is not measured yet.
- It is for single-player games only, and makes no attempt to hide from anti-cheat software.

## Play Archolos with it

You need Linux, the free game "The Chronicles Of Myrtana: Archolos" from Steam, the game Gothic II that it is built on, [gamescope](https://github.com/ValveSoftware/gamescope) and Claude Code. The game runs on the whole screen, or in a window with `--window`. Questions appear on top of the picture: a number answers, F2 lets you write to the AI, F3 shows its thoughts. With `--hidden` the game runs on an invisible screen, and you watch on the page. The start scripts are written for one computer and may need changes on yours.

```sh
games/archolos/start.sh                                         # Steam has to run
uv run python -m backseat.sight.people                           # once: loads the small model that finds people, 36 MB
uv run games/archolos/play.py --turns 20 --set gate.preset=coop   # load a game first, then type at any time
uv run games/archolos/play.py --show-setup                      # each value of each part, as a run would use it
uv run games/watch.py                                           # then open http://localhost:7490
```

The page has no login. Bind it only to your own computer or a private network.

**Privacy and cost:** pictures and text of the game go to Anthropic. A run of 20 decisions was worth about 4 US cents at API prices. With a Claude plan it counts towards your limits.

## Tests

```sh
tests/check.sh        # style, links, requirements: a few seconds
uv run pytest         # everything that needs no real game
```

Each test names the requirement that it checks. The check fails when a requirement is marked as built but has no linked code or test. What only a human can check is in [manual checks](docs/requirements/manual-checks.md), with date and result.

## How it was made

AI agents (Claude Code) wrote the code, the requirements and this page. The vision, the decisions and the judgement of how it plays come from a human.

Licence: [MIT](LICENSE). The games belong to their makers. This repository shows one scene of Archolos, on two pictures of the page, which the licence does not cover. It has no other pictures, sounds or files from the games, and the project has no connection to them.
