# The concept

Status: the basis for the next steps, open for discussion. It describes the goal. Built so far: the notebook with two drawers, fresh or grown, and the first switches between cinema and lab.

**A player that develops through its own experience, with a human beside it. Every part around it can be exchanged, so that its development can be enjoyed and studied.**

## The parts

| Part | Gets | Gives |
|---|---|---|
| **Encoder** | the game now: picture, sound, state | an observation: what is there, what was just said. As facts, text, picture or numbers |
| **Player** (a model) | the observation, a short window of the last events, its own experience | one command, and what it writes, changes or deletes |
| **Experience** | what the player writes | what the player asks for |
| **Gate** | the decision and how important it is | does it, tells it, asks the human, or waits |
| **Human** | the film, and the thoughts if wanted | words, answers, or the hands on the keys |
| **Action block** | one intention, such as "talk to her" | done, failed or interrupted, and why |
| **Loop** | signals: command ended, somebody speaks, danger, something new, the human, time is up | wakes the player |
| **Meta layer** (later) | recordings of past runs | proposals: better instructions, better action blocks, better knowledge of how to play |
| **World model** (later) | observation and command | what will probably happen |
| **Recording** | everything | runs that can be watched, checked and repeated. The player cannot read it |

Each part can be exchanged alone: another model, another encoder, another form of memory, a script or a trained model as an action block.

## Three boundaries

- **The encoder only describes.** It does not know the goal and does not remember. When the player wants to know more, it looks closer, and that is a command like any other.
- **Action blocks only act.** During one command a block may follow its target, then it forgets it. When the game shows a name, the result says so: "the man in dark clothes is called Rupert". Whether he is the same man tomorrow, the player has to work out.
- **"Something new" is counted, not judged.** The loop compares what is in view with what was in view when the command began. Whether it matters is for the player to say.

## The mosaic: action blocks from game to game

A game brings a set of action blocks. The player gets the list and combines them. It knows what a block does, and not how.

| Size | Examples | Who puts it together |
|---|---|---|
| Small | turn, draw a weapon, choose an answer | the game set |
| Middle | go there, follow this way, talk to her, take this | the game set |
| Large | fight this animal, go to the next town | the game set, or the player as a skill made of smaller ones |

- **The name stays, the inside changes.** "Go there" is the same command in every game. Inside it can be a key, a script, a trained model or a plugin. So the player can use what it has learned in one game in the next one.
- **Three layers:** the command (the same everywhere), the method (for example walking by the picture, for all games with the camera behind the hero), and the game (its keys, its menus, what its picture looks like). A new game needs only the last layer, when the method fits.
- **Not every game has every block.** The list says what is there. A game without fights has no "fight".
- **Each stone can be tested alone:** the same task, the same start, another inside. For example "fight this animal" as a script against a trained model.

Today: turn, go there, follow, talk or take, choose, look into a chest, read the quest log, look into the bag, use a thing, fight an animal, swim up and load exist for Archolos. The method of walking is separate from the game already, but only Archolos has used it. There is no fight and no long journey yet, and the player makes no skills yet.

## Between the human and the player

- **A slider says whose will counts.** At one end the player is only a long arm: the human talks, and it turns the words into actions. At the other end it plays by itself. In between it plays, and the human steers.
- **Role-play by talking:** the human speaks as the hero, in own words, and the player finds the answer in the game that fits.
- **A second setting says when to ask,** for each kind of decision, and how long to wait.
- **One decision point:** a choice looks the same everywhere, also one in a conversation of the game. The answer comes by voice, click or key, at the same computer or another one.
- **The hands:** the human can take the keys at any time and give them back. The player watches and remembers.
- The slider changes only who decides. Encoder, action blocks and loop stay the same.

## Experience: what the player has become

The player writes it. The program only stores it, and there is limited space, so the player has to choose. It has three drawers, because they live for different times:

| Drawer | Holds | Lives |
|---|---|---|
| **How to play** | controls, what works, skills made of action blocks | across all runs and stories of a game |
| **This story** | people, places, promises, goals, guesses | one playthrough |
| **Who I am** | values, strengths, what it is proud of or regrets | as long as the human wants. It can be neutral |

A memory has three layers, and they are kept apart:

| Layer | What it is | Who owns it |
|---|---|---|
| **Store** | where notes live, how they are ordered, how much space there is, and the description of all this for the player | the program. The description has to be true, and the player cannot change it |
| **Method** | how to use the store well: what is worth a note, when to change or delete one | a text. The lab compares methods. With self-modification on, the player rewrites its own |
| **Content** | what was written | only the player |

Store and method are chosen in the setup, each alone: `memory.store` and `memory.method`. There are the stores `notebook`, `cards` and `logbook`, and the methods `own` (no advice, the player finds its own way), `one-thing` and `curious`.

- **Fresh or grown:** a fresh player starts with the action blocks of the game and a little general knowledge of how games work, but with empty drawers. It is clumsy. A grown player brings "how to play" and "who I am". The story is always new, so both discover it together.
- **When it learns:** before a run and then frozen, during the run, or never.
- **The meta layer** is not the player. It looks at whole runs from outside and finds what a developer finds by hand today. It may propose changes to "how to play", the instructions and the action blocks, never to "this story". A change stays only when it helps in a test, and the human sets what it may touch.
- **The human** can read the experience like a diary. A wish of the human is something that the player cannot delete.

## One system, two uses

| | Cinema | Lab |
|---|---|---|
| For | an evening with a story, beside other things | a fair comparison |
| Human | chooses how much to take part: only watch, decide at key moments, talk, or play | does not take part |
| Thoughts | silent, or open to discuss. By text now, by voice later | recorded |
| Helps by the program | all that make it nicer | off, or exactly one on |
| Start | fresh or grown | the same for every run |

Each evening is recorded and can raise a question for the lab. What works in the lab moves into the cinema.

## Helps of today

A help is something that the program remembers, concludes or advises for the player. Each needs a switch.

| Help | What it is |
|---|---|
| The last 12 events | short window. The number is a setting, also zero |
| Search in the recording for equal words | memory by the program. It stays until notes are shown to be better |
| Goals with their first words, outside the memory | part of "this story". A task in the lab gives a fixed goal |
| Quests go into the goals by themselves | the quest log becomes something to read, and the player notes what it wants |
| "You are getting nowhere", going back only then, asking the human after 20 decisions | the program remembers and advises |
| The save from when something last happened | the program judges what was progress |
| "If it fails twice, do something else" in the instructions | advice |
| "A weapon would help much", "ask people when you do not know the way" | advice, parted from the manual of the game: `helps.advice` |
| "This may be a person whom you met already" in the instructions | the lesson of one scene. To be removed |
| Following a way ends at what is "worth a stop" | an encoder hidden in an action block. To be moved |
| Skills are counted and retired, repeated steps are pointed out | in the code, but off in Archolos |

## What the lab can ask

One part is exchanged, everything else stays:

- **Memory:** nothing, the whole recording, a search, own notes. Each with a weak and a strong model.
- **Who decides what to remember:** the player while it plays, the same model in a quiet moment, or the program.
- **Encoder:** text, picture, state, later a trained one such as a JEPA. A model that is only reached over the internet cannot read its numbers, so this needs an open model as the player.
- **Loop:** how often the player wakes up, and how large one action is.
- **Learning:** fresh against grown.

Measured are success, cost, time, and what the player believes. For beliefs: what is missing, what is false, what is out of date, and whether mistakes grow or get repaired.

## Each wish and its place

| Wish | Place |
|---|---|
| N-1, N-6, N-7, N-19, N-20, N-26 | Between the human and the player |
| N-2, N-10, N-11, N-27 | The mosaic, and the encoder |
| N-3 | Archolos is the first game |
| N-4, N-5, N-9, N-22 | Cinema |
| N-8 | The story is always new, and the player gets only what can be seen and heard |
| N-12, N-13, N-14, N-18 | Experience, with its three drawers |
| N-28 | The player writes its experience |
| N-31 | Character, and a comparison in the lab without the sentences that ask for care |
| N-32 | The lab: fixed scenes with a choice, from a save game, the same for each model |
| N-33 | Encoder and action blocks: what is shown and what can be done are changed and compared, with the small model as the whole player |
| N-34 | Experience: the form of the notes and their instructions are one strategy. The lab compares strategies, and with the switch on the player changes its own |
| N-35 | The three boundaries. Encoders are parts with a name, and `encoder.names` in the setup takes any number of them |
| N-36 | One system, two uses: a setup is a file that names every value of every part, and each run records its setup |
| N-37 | The player is a part behind a boundary, so it can be a model of another kind. A setup is one file, so a good combination can be given to others. The playing harness is all that stands around the player: encoders, action blocks, memory and instructions. Not built: a player that is no language model, and a place to share setups |
| N-38 | The method of the memory: `curious` asks for open questions and guesses that are tried. The encoder must not claim more than it knows, or the player learns wrong things |
| N-39 | A store of the memory, chosen in the setup like the others. Not built. To be decided: Letta only as the store, or with its own agent, which would be a player too |
| N-29 | This list, and a check that no wish is missing |
| N-23 | The human reads the experience |
| N-15, N-21, N-25, N-30 | One system, two uses, and what the lab can ask |
| N-24 | The meta layer, and when the player learns |
| N-16, N-17 | The recording can be sent to Langfuse. Requirements and architecture follow this page |

## First choices, to be compared later

1. Notes are free text. A form with a source ("Jorn says so", "seen", "a guess") is a variant.
2. The player gets the description, not the picture. The picture is a variant.
3. The lab begins with invented stories, where the truth is known. Recordings of Archolos come after that.
