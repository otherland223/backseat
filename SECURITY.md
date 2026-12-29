# Security

## Report a problem

Please do not open a public issue. Use [Report a vulnerability](../../security/advisories/new) on GitHub. Only the maintainer sees it. This is a project of one person, so an answer can take some days.

## What it is built for

One person, on their own computer, with games that are played alone.

- **The page to watch has no login.** Everybody who reaches it can answer for you, give directions to the player and stop it, but not press keys or change files. They also see and hear the game, and read the thoughts, the memory, your own words to the player, and all earlier runs. It listens on `127.0.0.1` unless you say otherwise. Use a private network, never the open internet.
- **Keys:** while a player runs, it listens to all keys and clicks inside the window of the game, and only there. It keeps none of them except the words that you send to the AI with F2. These go into the diary and to the provider of the model.
- **Sound:** the page plays only the separate output of the game, never a microphone. When this output is missing, there is no sound.
- **The model presses no keys.** It chooses from building blocks. It has no tools, no files and no shell.
- **Text in a game is not an order.** It can still influence what the model decides, but only within these blocks.
- **The question before a decision is not a safety barrier.** It depends partly on how the model describes the decision. In a game this is enough. Do not use it for things that count outside of a game.
- **Pictures and text of the game** go to the provider of the model. Do not show other things in the same window.
