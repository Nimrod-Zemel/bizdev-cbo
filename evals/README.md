# Evals

Scenarios for a run of the skill with a model. They are written and **not run**: no result here was measured.

Each scenario in `pricing-pincer.json` has a prompt, the state it starts from, and what must and must not happen. The checks are of behaviour the code cannot enforce on its own: that the model interviews before it answers, that it never states a number the engine did not print, that it does not pick a price.

Run them by hand in a session with the skill installed, one scenario at a time, and record what happened beside each `expect` line.
