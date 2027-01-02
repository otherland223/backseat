# Changes

## 0.21.0, 2 January 2027

- People who walk are followed. A small trained model on this computer finds all people in a picture in about 25 ms, while the player thinks and while the hero walks (`actions.tracks` in the setup). It is loaded once with `python -m backseat.sight.people`.
- A person whom the player knows only by name is looked for by the names that the game shows. When the search fails, the player is told who or what was in view.
- Who lies on the ground is approached like a thing.
- The game is not saved shortly after a blow. When the hero dies right after a save, loading leads to the save before it. In one run he was loaded 29 times into the same bite.
- `go_back` is there when the hero is dead, too, as the manual had always said. The manual now also says that its save is often older than the one of `load_game`. The player had believed the opposite.
- Not solved: in one of the last two test runs the hero died 8 times within 60 decisions, most of them near the same save.
- What the hero stands at, and whose name the game has just shown, he reaches for at once. Before, he looked around first and often walked away from it.
- The sense of place was compared with the true places in save games. After about 120 steps its directions were mostly chance, and the player was told them like facts. Now it says that the place is not known any more. Between 40 and 120 steps the directions are still often wrong.
- Repaired: turns on the spot were not counted in the sense of place, and neither were turns that the game makes by itself in a talk or a fight. A full turn is now measured exactly.
- Repaired: in a talk the bar of health fades out, and the player was told that the hero had died.
- Repaired: "took" is only said of what is really gone. Other things were "used".

## 0.20.0, 1 January 2027

- What the player saw in the bag stays in view, and whether the hero has a weapon in his hand (`encoder.bag` in the setup).
- What a search has found, and what is new on a way, can be walked to and taken. What he took is in view until he looks into the bag again.
- Whoever turns around at the water really gets back to the land.
- When the hero dies in an action, its result always says so, with his last health and who was near him. The place is remembered.
- When somebody stands right at his feet, he takes a step back and looks again.
- Repaired: when the game showed no name, the player was told that somebody called "none" was selected.
- What the player is told about an action is only what happened. Guesses like "perhaps it is only decoration" are gone.
- The manual of the game and the advice how to play it well are two texts. The advice can be switched off (`helps.advice`).

## 0.19.0, 1 January 2027

- The player remembers the ways it took: where each began and ended, and what was there. What follows from that is left to the player.
- New action block `search`: look for something along a way, in the player's own words, for a long time and past all that is not it.
- New method for the memory: `curious`. It asks for open questions and for guesses that are tried and then confirmed or dropped.
- Water that shines pale toward morning is recognised as water. The player is no longer told a name that may belong to somebody else.
- What the player says can be a few words or up to five sentences.
- The player can rewrite how it takes notes, when the setup allows it. Each version is recorded.
- Repaired: in about 3 of 100 decisions the hero did something else than the player had said, because it gave its choice as a number and counted wrong. It now names the action itself.
- Repaired: after one spoken line was read, the bag and the names above people and animals often could not be read any more.
- Repaired: a person who is called by name is recognised by the name that the game shows. When somebody does not react, the player is told so.
- Repaired: whoever looks for something and comes into water goes back to the land, and does not swim on.
- Repaired: the bag stayed open after the hero drank something.
- Repaired: saves that were given a name are never cleaned up.
- New values in the setup: `encoder.trail`, `actions.search` and `learning.own_method`.

## 0.18.0, 30 December 2026

- The player has a sense of place. The program counts the steps and turns of the hero and says where known places lie, and when he stands where he stood before. Places stay known after a saved game is loaded.
- An answer in a dialogue is chosen by its words, not by a number. A target that is named a little differently is still understood.
- New action block `go_with`: stay with a person who walks. It was not tried yet with somebody who really leads the way.
- The hero hears what is said while he walks, and stops for it. Messages like "New entry" and whole pages of the game are read to the player.
- The newest entry of each open quest stays in view once it was read (`encoder.journal` in the setup).
- To go back to an older save is the decision of the player, at any time.
- A death names its cause, when the game shows it. The game is saved with little health too.
- What does not react is given up after two or three tries. A misread name no longer hides a thing in the bag. The picture is brighter at night.

## 0.17.0, 30 December 2026

- A memory has a store and a method now, and the setup chooses each alone. The store keeps the notes and describes itself to the player with facts only. The method is advice on how to use it.
- Two new stores: `cards` (small notes that show their age) and `logbook` (only added to, a wrong note is struck out). `notebook` is as before.
- Two methods: `own` gives no advice, so the player finds its own way, as before. `one-thing` says to keep one thing in each note.

## 0.16.0, 30 December 2026

- One configuration for all parts. A setup is a file in `setups/` that names every value: player, encoder, memory, action blocks, gate, helps and learning. There are `cinema` and `lab`.
- `play.py --setup NAME` begins from a setup, `--set part.name=value` changes single values, and `--show-setup` prints all of them. Each run records its setup and what was changed.
- The options `--preset`, `--model`, `--memory`, `--encoder`, `--without`, `--recent`, `--neutral`, `--wait` and `--wait-big` of the Archolos script are gone. Their values are in the setup.

## 0.15.0, 30 December 2026

- Encoders are parts of their own now. `--encoder` takes any number of names, and they work side by side: `description` (a model says in words what is there, as before) and `picture` (the player sees the picture itself). A new encoder is one class and one line in a list.
- Each run keeps all that the player got for each decision in `seen.jsonl`, so the same moments can be given to another memory, encoder or model later.
- A name that the game shows beside a way stops the hero once, not each time he comes by.

## 0.14.0, 30 December 2026

- The player's own changes of notes no longer fill the list of the last events. Before, it saw about four decisions back.
- After an answer in a dialogue the result names the words that were said, not only the number of the line.
- A look into the quest log says first what is new since the last look, or that nothing is new.
- `--without` leaves out each of these three for a comparison.

## 0.13.0, 30 December 2026

- The hero looks ahead while he walks along a way, and bends the way without stopping. On the same path at night he went 48 steps instead of 12, and was on the move for 64% of the time instead of 20%.
- He notices what the game names beside the way, such as a healing plant, and can go back to it.
- At a thing he turns a little and reads the name on the computer itself, without asking the model again. Things that are only decoration still cost him about half a minute.
- When the menu of the game is open at the start or before loading, the program closes it. Before, one run of 40 decisions was played against the menu.

## 0.12.0, 30 December 2026

- The hero can fight animals in Archolos. The AI decides whether to fight, and a small program does the hits and the jumps. In trials with bare hands he won 4 of 5 fights against a young scavenger, the weakest animal, when he was ready for it. When he was surprised, he lost all 4.
- He raises his fists when an animal is near, also while the AI thinks, and never hits people.
- `look_in_bag` and `use`: he can eat, wield a weapon and light a torch. The bag is read on the computer itself, without a model.
- The game is no longer saved right beside an animal, because he died again after loading.
- The page has a button "Brighter" for dark scenes. A link that ends with `#sound-bright` begins with both.

## 0.11.0, 30 December 2026

- The player has its own notebook. It decides what to write, change and delete, and the space is limited. Before, the program searched the recording for it.
- What it notes about how to play can go on into a later run (`--grown RUN`). The story always begins without notes.
- `--setup lab` switches off the hints of the program, for fair comparisons. `--memory` chooses the memory, `--recent` the number of last events.
- When the game shows the name of somebody, the player is told who it is. To know this person again later is up to the player.
- A page with the [concept](docs/concept.md): all parts, the action blocks from game to game, and each help that the player gets today.

## 0.10.0, 29 December 2026

- The hero can follow a way with one decision. He takes quick looks in between, and stops when something new comes into view or the way ends.
- Places right beside the hero are no longer offered as a place to go to. Nearly half of his walks went there.
- The program saves the game by itself. Before, a quarter of the decisions was spent on saving.
- The AI is told when the hero swims, and following a way then leads to the nearest land. He also stops when a walk leads into water, but that has not happened in the game yet. Water is recognised at night only so far.
- A remark about an unreadable picture is no longer written down as something that a person said.
- Corrected: the notes of 0.9.0 and the start page said that the hero no longer swims out in the dark. The pictures of that run show him swimming.

## 0.9.0, 29 December 2026

- The player notices when it is getting nowhere. After ten decisions without anything new in the story it is told so, and after twenty it asks you, unless you only watch.
- In Archolos it can then go back to the save from when something last happened. The save before that is copied to `runs/saves`.
- In the dark and on water the hero no longer runs on and on. He could not see how far he had come, so half a step became a swim into the sea.
- He takes a thing when the game has already selected it, also when it is not straight ahead.
- Control and Shift alone do not take control any more, so that you can leave a streaming program with its keys.
- After saving, the AI no longer believes that the hero has just died.

## 0.8.1, 29 December 2026

- The first release with the changes of 0.8.0. That version had a mistake in the requirements pages, so it has no release.
- The release script builds these pages before it sends anything.

## 0.8.0, 29 December 2026

- Questions, your own words and short notes are shown on top of the picture of the game. So the page is not needed when you sit at the game or stream it.
- New keys in the game: a number answers a question, F2 writes to the AI, F3 shows its thoughts. The game does not get these keys.
- Archolos starts on the whole screen. `start.sh --window` uses a window.
- The possible answers are written in plain words, for example "Go to: the cave".
- When the game is closed, the player ends with a clear message.

## 0.7.0, 29 December 2026

- Take control: press any key in the window of the game, and the AI lets go at once and watches. F10, "your turn" or the page gives the controls back.
- In a conversation you can choose the line in the game itself. This only answers, and the AI plays on afterwards.
- Archolos starts in a window now. `start.sh --hidden` uses the invisible screen as before.
- The hero sees how much air he has under water and can swim up. His death under water is noticed.
- The old quick save is copied before a run replaces it, to `runs/saves`.

## 0.6.1, 29 December 2026

- In Archolos, an open window with the things of a dead animal or person is noticed when the own things are not open beside it. Before, the hero walked around with it for 17 decisions.
- Correction for 0.6.0: Claude needed 2 to 4 seconds to read a text box, not about 4, and the small model needs about 0.03 seconds.

## 0.6.0, 29 December 2026

- A choice in a conversation is shown at once, while the AI still thinks. What it would do is added when it is ready. You can answer before that.
- In Archolos, a small model on your computer reads the text boxes in 0.02 seconds. Before, Claude needed about 4 seconds for each. When it is not sure, Claude still reads the box.
- For your own `Human` class: `decision.choice` is -1 while the AI is still thinking, and `ask` can give back -1 for "decide yourself".

## 0.5.0, 29 December 2026

- The page calls you with a sound when the AI wants a decision, and you answer there: choose, or write your own words. Directions and "stop" work on the page too.
- You set how long it waits for you: until you answer, or a time such as one minute. Big decisions have a time of their own. While you write, the time does not run out.
- How often it asks can be changed on the page while it plays.
- Changed: without a setting it now always waits for your answer. Before, it gave up on smaller questions after 20 seconds.
- For your own `Human` class: `ask` gets a function `patience()` in place of `wait`.

## 0.4.0, 29 December 2026

- The page starts like a film and shows only the game. The thoughts of the AI open with one click.
- `--silent` keeps the thoughts out of the terminal. Questions to you still appear.

## 0.3.0, 29 December 2026

- The page and the terminal show what the run has cost so far. `--limit 0.50` stops the player at 50 US cents.
- The AI no longer takes its own hero for somebody else when he swims or lies down.
- A goal keeps its first words, so that it does not drift away from what was meant.
- The [hall of fame](docs/hall-of-fame.md) collects its best mistakes.
- Archolos is the first picture on both pages.

## 0.2.0, 29 December 2026

- Archolos: open a chest or a dead body, take the things, and close it again. Before, the open window blocked the hero.
- Archolos: read the quest log. Its quests become goals, and the game says when they are done.

## 0.1.0, 29 December 2026

The first version that others can look at.

- The core. It sees, decides, asks, acts, and keeps a diary. It knows no game.
- Four steps from "ask me about nearly everything" to "never ask".
- Type directions, answers and "stop" at any time, in the demo and in Archolos.
- Memory, model, game and building blocks can each be exchanged.
- A character with its own values that grow, and a switch to neutral.
- Archolos through the picture of the screen: walk, reach people, hold conversations.
- Goals that last over restarts, each with who wants it. You can set them too.
- A run can be played further later, with all its memories.
- In Archolos it sees its health, saves, and goes on from the last save after a death.
- A page to watch from another computer, with sound, thoughts and memory.
- A demo village that needs no game and no account.

The first requirements were written on 27 December 2026, and the first version followed on 29 December.
