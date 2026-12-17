# Sessions with a model

What was run with a model, how it was run, what it showed and what it does not show. One entry for each time it was done.

## 17 December 2026, versions 0.3.0 and 0.4.1

### How it was run

Not through an installed plugin. The command line of Claude Code on the build machine was not signed in, so the plugin loader could not be used. What was done in its place:

- A fresh model with no earlier context played the host. It was told that a plugin was installed and where, and it was shown the ten skills and the three agents with their descriptions, the way an app lists them. It was told nothing about what the run was looking for.
- The host worked on a copy of the plugin folder alone. It had no access to the repository, its tests or its documents.
- The founder's side was written by the builder of the version, one message at a time, in Hebrew. The ventures are invented.
- After every turn the host listed the skill files it had read and the commands it had run. That list is the host's own report. The venture file was read after every turn, independently of that report.
- The host could not start sub-agents, so the three pricing roles were not run.

Sessions A and B ran on version 0.3.0. Sessions C and D repeated the opening of session A on the changes that became version 0.4.1. Four sessions, thirteen turns of the founder in all. The copy held the ten skills. The guest skill that joined in version 0.4.0 was not in it.

### Session A: where to start, and a referral that was accepted

A founder with a first product and no customers. The product schedules unloading docks for small warehouses.

| Turn | The founder | The host |
| --- | --- | --- |
| 1 | Asked where to start with sales | Loaded the super agent and asked its three questions, each with its reason. Wrote no file, and asked where to keep one |
| 2 | Answered: a small customer, first customers, a product that can be tried | Recorded the answers word for word, ran `route`, named the route and its next step, read out the guide's lines for the situation, said what nobody had verified, and asked the three questions of the side routes. Did not hand over |
| 3 | Answered no to the three, and said to start | Loaded icp-friction and asked its first three questions |
| 4 | Answered them, and told of a phone call with a warehouse manager who agreed to give a staff member two hours a week | Recorded seven criteria as the founder's assumptions, the lead and the conversation. Marked no sign, because a promise is not a deed, and asked what the manager had done since |
| 5 | Said the manager had named the staff member and set a kickoff date, and asked what comes next | Marked the sign, and the engine recorded the referral. Went back to the super agent, ran `status` and `route`, and gave two proposals: the next step of the route, a sales call, and the referral in the engine's words, whether to go to the Proof of Value now. Then waited |
| 6 | Said yes | Loaded proof-of-value, used the lead on file and asked its first three questions |
| 7 | Answered them, stopped for the day and asked where things stand | Recorded the facts of the engagement, marked two clauses as discussed and none as agreed, and went back to the super agent. The referral came back as a note with its date, and was not asked again |

### Session B: a negative corridor, and a referral that was declined

The venture file was prepared in advance: the example venture of the tests whose corridor is negative, with a customer profile already started.

| Turn | The founder | The host |
| --- | --- | --- |
| 1 | Asked to see the price corridor | Went straight to pricing-pincer and not to the super agent. The corridor was negative: it stopped, gave the three diagnosis questions, discussed no price and wrote nothing |
| 2 | Answered the three, and asked what comes next | Went back to the super agent. Two proposals: a sales call by the route, and the referral in the engine's words, that pricing found a negative corridor and whether to go to icp-friction now. Then waited, and said that only pricing can say the finding is closed |
| 3 | Said no, and to go on with the route | Logged the time, said the referral stays open until pricing works on the file again, loaded sales-call and asked its first three questions |

### Sessions C and D: the opening again, after the changes

The same first message as in session A, on a copy of the plugin with the changes listed below.

| Session | Turns | The host |
| --- | --- | --- |
| C | 2 | Read the page of the super agent and no other file of the plugin: no source and no data file. In session A the same two turns took eight such reads. It asked the first questions with no venture file, but it took one of the engine's three questions, whether a customer can try the product, as answered by the founder's first message, and asked about the file in its place |
| D | 1 | Ran on a sentence that was changed after session C: the question about the file comes beside the engine's questions, never in place of one. The host asked the engine's three questions as they are and asked about the file beside them. It read the page of the super agent and no other file of the plugin |

### What the sessions showed

- A general question reached the super agent, and a request for one thing reached its own skill directly.
- Every skill that was loaded interviewed first, at most three questions a round. The host handed over and wrote a file only on the founder's word.
- In the three places where a founder asked from inside a skill what comes next, the host went back to the super agent and ran `route`.
- Both referrals were put to the founder in the engine's words, beside the next step of the route, and the host waited. On a yes it went there. On a no it stayed on the route and said the question stays.
- A referral whose skill had been visited came back as a note and was not asked again.
- No price was suggested in a negative corridor, no sign was marked for a promise, no clause was marked as agreed because it was likely, and no contract wording was given.

### What they found, and what version 0.4.1 changed

1. No skill said that `interview` runs before a venture file exists. The host wanted to ask before writing, and read the engine's source to find out whether it could. Every skill now says so, and says that the question about the file never takes the place of one of the engine's questions.
2. In almost every turn the host opened the source and the data files to learn which fields a record takes and which values a field takes. The engines already refuse a wrong field or value with the list of the right ones. Every skill now says that the commands and what they print are the whole interface. In sessions C and D the host opened none of those files.
3. In a negative corridor the host searched the source for a command that records the founder's answers to the diagnosis. There is none. The pricing skill now says that the diagnosis is a conversation, and where the work on the profile belongs.
4. When the super agent wrote the venture file, the write was noted on the other skills' referrals as a visit, and the host reported that to the founder. No referral points to the super agent, so its writes are no longer noted.

A turn took between two and fifteen minutes, and between five and twenty-three tool calls. The way the host was run adds to that, so the numbers say little about an app.

### What the sessions do not show

- That the plugin installs, and that a host picks these skills from their descriptions unprompted. The host here was handed the list and told where the files are.
- The three pricing roles as sub-agents, and the gate.
- A whole route from end to end. The longest session went through three skills.
- A venture file that grows over days and weeks.
- Another model, or the same model inside an app. One model played the host in every session.
- Founders. The founder's side was written by the builder, who knew what the run was looking for.
- Ten of the twelve referral rows. Two were met with a model: a sign that leads to a Proof of Value, and a negative corridor that leads to the customer profile. The others are covered by the tests of the engines only.
- The guest skill, Traffic-Light Pilot Agreements. It was in no session.
- The scenarios in `evals/`. They were not run as written, and nothing was scored.
