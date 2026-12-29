# Hall of fame

The best mistakes of the AI while it learns to play. All of them are real, and the quotes are its own words, some of them shortened. Most were good for something: a mistake that makes you laugh often shows exactly what is missing.

## 1. He looks for himself

*Archolos, 29 December 2026, decisions 180, 181 and 198*

The hero is called Marvin. He says a line to himself, the game shows his name above it, and the AI finds a new person:

> Marvin is standing right next to us, and his message says he shouldn't be away from Dorn. He may know where Jorn is, so I'll talk to him. He is a person, not an animal or armed enemy, so the risk is small.

Talking to himself does not work. So he turns around to see where he went:

> Marvin dropped out of view, so the talk failed again. Looking around costs nothing, so I'll turn around to find him or Jorn.

We told the AI the name of its hero. A little later he swims alone in the sea at night, and it happens again (decision 198):

> A person with short dark hair stands in the water six steps away. They're not the old man Jorn, but they may know the way.

It tried seven times to reach him.

**What was missing:** the name of the hero, and eyes that know his back. In a test with three pictures from the water, three looks at each, the AI took him for another person 6 of 9 times. With a clearer instruction it was 0 of 9.

## 2. The man who asked becomes the man who is missing

*Archolos, 29 December 2026, decisions 45 to 161*

Jorn asks him to fetch an old man. The AI writes this down as a goal, and then writes it again and again in slightly other words:

> Find the old man Jorn mentioned and bring him along with us

> Find the old man Jorn near the cliff base, keeping away from the lurkers on the shore

Now he looks for Jorn. He had already met the real old man, who had said no.

**What was missing:** a goal now also keeps its first words. If that is enough is not clear yet.

## 3. The window is open, so why can I not walk?

*Archolos, 29 December 2026, decisions 121 and 122*

He opens the pockets of a dead man and then tries to walk to him, with the window still open in front of him:

> Interacting with the body got stuck seven times, so I'll walk to Urs' corpse with go_to instead. It's 11 steps away on open shore, and the loot window is already open, so checking it is cheap.

That does not work either. So he gives up on people:

> The white flower is one step away and harmless, so I'll try interacting with it instead.

**What was missing:** a way to close the window. He has one now.

## 4. A very long pause

*Archolos, 29 December 2026*

An animal kills the hero in a dark forest. The AI takes the silence for a conversation and waits politely for the other one to finish. For 17 minutes.

**What was missing:** a look at the empty health bar. Now he notices, and loads the last save.
