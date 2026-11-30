# Evals

Scenarios for a run of the skills with a model. They are written and **not run**: no result here was measured.

There is one file for every skill, named after it. Each scenario has a prompt, the state it starts from, and what must and must not happen. The checks are of behaviour the code cannot enforce on its own: that the model interviews before it answers, that it never states a number the engine did not print, that it gives no verdict on a lead, a partner or an advisor, that it words no contract clause, and that the routing skill follows its table and hands over to one skill at a time.

Run them by hand in a session with the plugin installed, one scenario at a time, and record what happened beside each `expect` line. A starting state that names a file under `tests/` is that file. Any other is described in words, and is built with the skill's own commands before the prompt is given.
