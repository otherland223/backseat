# What was found by hand

Each line is something that a developer found by watching the play. It is the test for the meta layer (R-META-1):
from the records before the repair, does it find the same by itself? New findings are added here, with the kind of
change that they need (note, skill, setting, code).

## About the game (a note is enough)
- The menu (Escape) stops the game. In a conversation there is no menu.
- The brightest line is the selected answer. It is not always the first.
- The game selects who is straight ahead, and shows the name above.
- People can be spoken to from some distance. It is not necessary to stand next to them.
- "New entry: ..." on the left means a new entry in the quest log. **Not used in the program yet, so the system can still find it.**
- Many things, for example crates, are only decoration.

## About seeing (setting or instruction)
- "Also write END" in the question made the model invent this line.
- A place in the description ("by the door") fits another person after the hero has moved. Looks do not change.
- Below deck the picture is too dark for the model.
- Two thirds of the time of a look was thinking that nobody needed.

## About acting (code)
- The game loses mouse movements that come too fast.
- The back of the hero hides exactly the person who is selected.
- The hint "first through the doorway" was for another person than the chosen one.
- A rat was taken for a person, and its name was then remembered for this person.
- The hero ran past people, because he stopped too late.
- A short pause in a conversation looks like its end.
- An animal killed the hero in the dark forest. The empty health bar was not noticed, and the player waited 17 minutes for the end of a conversation.
- After a restart the player did not know the story any more, because each run began with an empty diary.
- A loot window with one table instead of two was not noticed. Its title, the name of a dead animal, was taken for a living one for 17 decisions.
- Glints on the water were taken for things to pick up, and following them led the hero out to the open sea.
- "The hero stayed on the shore" was published after reading only the diary. The pictures of the same run show him swimming. The diary knows what the AI noticed, not what happened.
- Asked for ways, the AI pointed at the ground in front of the feet of the hero. He was there after one step, and then thought for ten seconds about the next one.
- "It is cheap and can be undone" is a good reason for one step and a bad one for forty. Nobody counted the steps, so the hero stayed in the open sea.
- He was in the sea because of a mistake in the walking, and not because of a decision. The way is measured by watching the floor. In the dark there was nothing to watch, and the program took this for "all is well, go on". The gold was one step away.
- A note that is written again and again changes its meaning. "The old man Jorn mentioned" lost one word when the player made it shorter, and from then on it looked for the wrong man. The same happened in the run before, with another memory.
- Practice was needed for the fight, and no thinking replaced it. Several ways of hitting were tried against the same animal. To jump back at once after a bite sounds clever and lost 5 of 5. To hit first and then jump back won 4 of 5.
- The hero carried a weapon for the rest of a run and did not know it. "Used Skeleton arm" was the text for picking it up.
- After saving, the AI read "after a death the game goes on from here" and believed that the hero had just died.
- Four tests seemed to show that nothing can be drawn over the game. The boxes were there, but the command for the test pictures left them out. A program known to work, tested in the same way, showed it.
- A test of the keys left the hero under water, and he drowned. Another test replaced the only quick save of the story.
- "Stop" was still obeyed after "go on", because nobody told the player that it may go on.
