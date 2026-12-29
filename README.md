# Backseat

**An AI plays a story game, and you sit in the back seat. Watch it like a film, give directions when you want, and see what it thinks and remembers. The same project studies how such an agent learns.**

[![Tests](../../actions/workflows/tests.yml/badge.svg)](../../actions/workflows/tests.yml)
[![Release](https://img.shields.io/github/v/release/otherland223/backseat)](../../releases)
[![Requirements](../../actions/workflows/requirements.yml/badge.svg)](docs/requirements/TESTS.md)
[![Licence: MIT](https://img.shields.io/badge/licence-MIT-blue)](LICENSE)

<p align="center">
<img src="docs/img/watch.webp" width="900" alt="The page to watch. At the left a small drawn village with a hero, a farmer and a wolf. At the right the thoughts of the AI: it promised to help the farmer, but wants to hear the wolf before it thinks about a fight.">
</p>

<sub>A real run of the demo with Claude Haiku 5.5. The village is drawn by this project. Pictures of commercial games are never shown here.</sub>

- **Like a human:** the picture of the screen goes in, keys and mouse go out. No plugin in the game is needed.
- **You choose how much you decide:** from "ask me about nearly everything" to "I lean back".
- **Not all-knowing:** the AI gets only what a player could see or hear.
- **Modular:** the game, the model, the memory and the building blocks can each be changed without touching the rest.
- **Open to look into:** every thought, every decision and everything that it remembers is on one page.

[Try it](#try-it) · [The idea](#the-idea) · [State](#state) · [How it works](#how-it-works) · [Change a part](#change-a-part) · [The study](#the-study) · [Limits](#limits)

## Try it

You need [uv](https://docs.astral.sh/uv/). You do not need a game.

```sh
git clone https://github.com/otherland223/backseat && cd backseat
uv run examples/village.py --page --mind rules      # then open http://localhost:7490
```

Here a few fixed rules play, so it runs without an account. With [Claude Code](https://claude.com/claude-code) installed and signed in, Claude plays, and you can steer it by typing:

```sh
uv run examples/village.py --page --preset coop
```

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

## State

Early, and honest about it. The core is built and tested. The first real game is *The Chronicles of Myrtana: Archolos*, a large free role-playing game for Gothic II.

| Part | State |
|---|---|
| Core: decide, ask, act, diary, exchangeable memory, character, skills | Built, with tests in a small test game |
| Archolos: see, walk, reach people, hold conversations | Works in the prologue on a ship. Claude played it to its end without help, in a few runs one after the other, and reached chapter 1. In the last 14 tries the right person was reached 14 times, but with two people in one place only. |
| Steer by typing: directions, answers, stop | Built. First tries with Claude in the test village and in Archolos. |
| Page to watch, with sound, thoughts and memory | Built. It only shows, you type in the terminal. |
| Play smoothly | In work. One decision takes about 19 seconds, with the walk and the conversation. |
| Goals that last for hours and restarts | Built, first tries |
| Reading the quest log of the game | Next |
| Long arm, role-play | Planned |
| Save before danger, load after a death | Built, first tries |
| Fights, stairs, long ways | Planned |
| Voice | Planned |
| Meta layer that learns from its own play | Planned |

What is built, and which test shows it, is in [this table](docs/requirements/TESTS.md). It is written by a program, and the tests fail when it is not true.

## How it works

<p align="center">
<img src="docs/img/how-it-works.svg" width="900" alt="The picture of the game goes in at the left, keys go out at the right. In between, a language model decides, a gate asks the human when wanted, and a diary keeps everything. Only the parts with the words one game are made for a certain game.">
</p>

1. **A sensor reads the picture.** For Archolos, fast code finds the text boxes and the health bar, and Claude says who and what is in view.
2. **The world hides secrets.** Each fact says if a player could know it. A fact without this label stays hidden, so a mistake never becomes a spoiler.
3. **The mind decides.** It sees the situation, the last events and what the memory brought back. It answers with one command, such as "talk to the woman in green", and a reason.
4. **The gate chooses who decides.** It compares your setting with the kind of decision. The model says what kind it is, so it can be wrong about that. For answers in a dialogue there is a minimum that the model cannot lower.
5. **The body acts.** "Talk to her" is a building block. It calculates the way from the picture, turns, walks, checks that the game has selected the right person, and corrects itself. The model never presses a key.
6. **The diary keeps everything.** Each memory is built from it and can be built again.

The reasons behind this are in the [architecture](docs/requirements/architecture.sdoc), with 14 written decisions.

## Change a part

| What you want | What you write |
|---|---|
| Another game | One adapter: a sensor, the keys and a few building blocks. The core does not know any game, and a test checks this. |
| Another memory | One class with six methods. The page shows it without any change. |
| Another model | One class with one method, `decide`. |
| Another way to walk or fight | One building block. It can be a script, a trained model or a plugin. |

[This guide](docs/extend.md) has a complete example for each. The examples run as tests, so they stay right.

<p align="center">
<img src="docs/img/memory.webp" width="900" alt="The same page with the memory open: a search field, and what the memory brought back for decision 10.">
</p>

## The study

Three questions, with the same recordings and save games for each comparison:

- **Memory:** which kind helps in a long story? None, everything, summaries, search or notes.
- **Self-modification:** does the player get better when it may change its own notes, skills, settings or code? Or does it collect superstition?
- **Performance:** what can it do alone, in fixed tasks, and what does this cost?

Nothing is measured yet. Each run already records its version, its settings and whether a human helped. A check refuses a run with help or with an unknown start. The program that compares runs does not exist yet.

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

You need your own copy from Steam, Linux, [gamescope](https://github.com/ValveSoftware/gamescope) and Claude Code. The game runs on an invisible screen, so you can use your computer meanwhile. The start scripts are written for one computer and may need changes on yours.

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

Licence: [MIT](LICENSE). The games belong to their makers. This repository has no pictures, sounds or files from them, and the project has no connection to them.
