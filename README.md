# Backseat

**An AI plays a story game, and you sit in the back seat. Watch it like a film, give directions when you want, and see what it thinks and remembers.**

It has two purposes. One is joy: a story game that you can follow and steer without playing it yourself. The other is research on agents: which kind of memory helps over many hours, how an agent learns from its own play, and what happens when it may change its own skills and code. The first works in a small way today. For the second, the parts are built and the experiments are still to come.

[![Tests](../../actions/workflows/tests.yml/badge.svg)](../../actions/workflows/tests.yml)
[![Release](https://img.shields.io/github/v/release/otherland223/backseat)](../../releases)
[![Requirements](../../actions/workflows/requirements.yml/badge.svg)](https://otherland223.github.io/backseat/requirements/index.html)
[![Licence: MIT](https://img.shields.io/badge/licence-MIT-blue)](LICENSE)

<p align="center">
<img src="docs/img/watch.webp" width="900" alt="The page to watch. At the left a small drawn village: the hero stands beside a wolf, without a weapon. At the right the direction: do not hurt any animal. Below it the thoughts of the AI, which looks for a way to help the farmer without hurting the wolf.">
</p>

<sub>A recorded run of the demo with Claude Haiku 5.5. A test script typed the direction. The village is drawn by this project.</sub>

It is early: it is slow, it cannot fight, and it has played only the beginning of one real game.

- It plays like a human: the picture of the screen goes in, keys and mouse go out. No plugin in the game is needed.
- You choose how much you decide, from "ask me about nearly everything" to "I lean back".
- It gets only what a player could see or hear, so it cannot spoil the story from inside the game.
- The game, the model, the memory and the building blocks can each be changed without touching the rest.
- You can read every thought, every decision and everything that it remembers on one page.

**[See two real runs in the browser](https://otherland223.github.io/backseat/)**, and decide what you would have said.

[Try it](#try-it) · [The idea](#the-idea) · [State](#state) · [How it works](#how-it-works) · [Change a part](#change-a-part) · [The study](#the-study) · [Limits](#limits)

## Try it

You need [uv](https://docs.astral.sh/uv/). You do not need a game.

```sh
git clone https://github.com/otherland223/backseat && cd backseat
uv run examples/village.py --page --mind rules
```

Open <http://localhost:7490> right away. It plays for about a minute, and Ctrl+C ends it. Here a few fixed rules play, so it runs without an account. With [Claude Code](https://claude.com/claude-code) installed and signed in, Claude plays, and you can steer it by typing:

```sh
uv run examples/village.py --page --preset coop
```

With `coop` it asks you about people, quests and its character. `director` asks more, `highlights` less, `watch` never. The text of the game goes to Anthropic and counts towards your plan, about a tenth of a US cent for each decision at API prices.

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

Some games tell a great story and take a hundred hours. Not everybody has the time, or wants to fight every wolf. A recorded playthrough shows the story, but you cannot say "wait, ask him about his brother".

Backseat is something in between: **an interactive film that runs beside you.** The AI walks, talks and decides. You watch, discuss, give a direction, or take a decision that matters to you.

<p align="center">
<img src="docs/img/slider.svg" width="900" alt="One scale from a long arm that only does what you say to an AI that plays by itself. The four steps on the right are built in the core, the two on the left are planned.">
</p>

It is also a study. A long game is a good test for an agent: it must remember people for hours, notice lies, keep a goal, and learn how a strange world works. See [The study](#the-study).

## One system, many games

Backseat is not a bot for one game. The system decides, asks, remembers and shows its thoughts, and it knows no game at all. A test checks that the names of the connected games do not appear in its code. A game is a part that you plug in: how to see it, which keys it has, and a few building blocks such as "talk to".

| Game | What it is for |
|---|---|
| [The village](examples/village.py) | A tiny drawn game in this repository, for the demo and the tests |
| [Archolos](games/archolos) | *The Chronicles of Myrtana: Archolos*, a large free role-playing game for Gothic II. The first real test, seen only through its picture. |
| Enderal | Planned, to find out what really carries over to a second large game |
| [Yours](docs/extend.md) | One adapter |

<p align="center">
<img src="docs/img/archolos.webp" width="900" alt="At the left a scene in the hold of a ship in Archolos, with a choice of two answers. At the right the thoughts of the AI: it walked to Ezekiel to ask him what he knows, and asks first why he is sailing to Archolos.">
</p>

The same page as in the village, now with Archolos. The picture shows the game *The Chronicles of Myrtana: Archolos*, and the rights to it stay with the makers of the game. The MIT licence of this repository does not cover it.

## What exists already

The parts are not new. The combination, with a human in the middle, is what this project tries.

- [Cradle](https://github.com/BAAI-Agents/Cradle) (2024) also uses only the screen, keyboard and mouse, and follows the main story of Red Dead Redemption 2. It is much further in playing. It is built to finish tasks alone, not to share a story with a human.
- [Voyager](https://arxiv.org/abs/2305.16291) (2023) writes its own skills in Minecraft and gets better with them. It uses a programming interface to the game, not the picture. The skills here follow this idea.
- [Claude Plays Pokémon](https://techcrunch.com/2025/02/25/anthropics-claude-ai-is-playing-pokemon-on-twitch-slowly) (2025) showed that thousands of people like to watch a model think while it plays. The viewers cannot steer.
- [SIMA 2](https://deepmind.google/blog/sima-2-an-agent-that-plays-reasons-and-learns-with-you-in-virtual-3d-worlds/) (2025) is the nearest relative. It plays many 3D games together with a human, follows instructions, explains its plans and learns by itself. When it came out, only selected researchers and developers could use it. Backseat is open, stays with one long story, and has a setting for who decides what.
- [Continual Harness](https://arxiv.org/abs/2605.09998) (2026) grew out of Gemini Plays Pokémon. The agent improves its own instructions, skills and memory during one run, and its authors measured that this helps. The planned meta layer goes in the same direction.
- [Orak](https://arxiv.org/abs/2506.03610) and similar benchmarks compare models in many games with fixed tasks. For comparing models, use those.

## State

It is early. The system is built and tested. One real game is connected so far.

**The system, the same for every game**

| Part | State |
|---|---|
| decide, ask, act, diary, exchangeable memory, character, skills | Built, with tests in a small test game |
| Steer by typing: directions, answers, stop | Built. First tries with Claude in the test village and in Archolos. |
| Page to watch, with sound, thoughts and memory | Built. It only shows, you type in the terminal. |
| Goals that last for hours and restarts | Built, first tries |
| Long arm (it does only what you say), role-play (you speak as the hero) | Planned |
| Voice | Planned |
| Meta layer (it improves its own notes, skills and settings after playing) | Planned |

**Archolos, the first game**

| Part | State |
|---|---|
| See, walk, reach people, hold conversations | Works in the prologue on a ship. Claude played it to its end without help, in several runs one after the other, and reached chapter 1. In the last 14 tries the right person was reached 14 times, but with two people in one place only. |
| Read the quest log, search chests and bodies | Works, tried on few |
| Save before danger, load after a death | Built, first tries |
| Play smoothly | In work. One decision takes about 19 seconds, with the walk and the conversation. |
| Fights, stairs, long ways | Planned |

What is built, and which test shows it, is in [this table](docs/requirements/TESTS.md). It is written by a program, and the tests fail when it is not true.

## How it works

<p align="center">
<img src="docs/img/how-it-works.svg" width="900" alt="The picture of the game goes in at the left, keys go out at the right. In between, a language model decides, a gate asks the human when wanted, and a diary keeps everything. Only the parts with the words one game are made for a certain game.">
</p>

1. **A sensor reads the picture.** For Archolos, fast code finds the text boxes and the health bar, and Claude says who and what is in view.
2. **The world hides secrets.** Each fact says if a player could know it. A fact without this label stays hidden, so forgetting it does not become a spoiler.
3. **The mind decides.** It sees the situation, the last events and what the memory brought back. It answers with one command, such as "talk to the woman in green", and a reason.
4. **The gate chooses who decides.** It compares your setting with the kind of decision. The model says what kind it is, so it can be wrong about that. For answers in a dialogue there is a minimum that the model cannot lower.
5. **The body acts.** "Talk to her" is a building block. It calculates the way from the picture, turns, walks, checks that the game has selected the right person, and corrects itself. The model never presses a key.
6. **The diary keeps everything.** Each memory is built from it and can be built again.

The reasons behind this are in the [architecture](docs/requirements/architecture.sdoc), with the decisions that are made and those that are still open.

## Change a part

| What you want | What you write |
|---|---|
| Another game | One adapter: a sensor, the keys and a few building blocks. The core does not know any game, and a test checks this. |
| Another memory | One class with six methods. The page shows it without any change. |
| Another model that decides | One class with one method, `decide`. In Archolos, Claude still looks at the pictures. That is a second part to change. |
| Another way to walk or fight | One building block. It can be a script, a trained model or a plugin. |

[This guide](docs/extend.md) has a complete example for each. The examples run as tests, so they stay right.

<p align="center">
<img src="docs/img/memory.webp" width="900" alt="The same page with the memory open: a search field, and what the memory brought back for decision 10.">
</p>

## The study

Three questions, with the same recordings and save games for each comparison:

- **Memory:** which kind helps in a long story? None, everything, summaries, search or notes. Only none and search exist today.
- **Self-modification:** does the player get better when it may change its own notes, skills, settings or code? Or does it collect superstition?
- **Performance:** what can it do alone, in fixed tasks, and what does this cost?

Nothing of this is measured yet, and the number of runs for each comparison is not decided. There is also a trap: every player gets its last 12 events and its open goals, whatever its memory is. So "no memory" is not really none, and the study needs a version without them too.

Each run already records its version, its settings and whether a human helped. A check refuses a run with help or with an unknown start. The program that compares runs does not exist yet.

Until the meta layer exists, people and Claude Code find the mistakes by watching. [This list](docs/lessons.md) collects them. Later it is the exam: does the system find the same things by itself, from the old recordings?

## Limits

- It is not ready for an evening of fun yet. The hero often stands still while the model looks and thinks.
- Only the prologue of one game was played, on Linux, at 1280 x 720.
- It calculates distances for a flat floor. Stairs and hills will be wrong.
- It cannot fight in a real game. In its first night in a forest, an animal killed the hero.
- After a direction from you, it needs some seconds before it acts on it.
- The model may know a famous game from its training. This is not measured yet.
- For games that you play alone. It is not made for online games, and does not hide from protection against cheating.

## Play Archolos with it

You need Linux, the free game "The Chronicles Of Myrtana: Archolos" from Steam, the game Gothic II that it is built on, [gamescope](https://github.com/ValveSoftware/gamescope) and Claude Code. The game runs on an invisible screen, so you can use your computer meanwhile. The start scripts are written for one computer and may need changes on yours.

```sh
games/archolos/start.sh                                         # Steam has to run
uv run games/archolos/play.py --turns 20 --preset coop          # load a game first, then type at any time
uv run games/watch.py                                           # then open http://localhost:7490
```

The page has no login. Bind it only to your own computer or a private network.

**Privacy and cost:** pictures and text of the game go to Anthropic. A run of 20 decisions was worth about 4 US cents at API prices. With a Claude plan it counts towards your limits.

## Tests

```sh
tests/check.sh        # style, links, requirements: a few seconds
uv run pytest         # everything that needs no real game
```

Each test names the requirement that it checks. The run stops when something that is built has no code or no test. What only a human can check is in [manual checks](docs/requirements/manual-checks.md), with date and result.

## How it was made

The PI has the vision, decides, and watches the play. AI agents (Claude Code) wrote the code, the requirements and this page.

Licence: [MIT](LICENSE). The games belong to their makers. This repository shows one screenshot of Archolos, which the licence does not cover. It has no other pictures, sounds or files from the games, and the project has no connection to them.
