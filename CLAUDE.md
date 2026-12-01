# Python Concepts build quests

This repository holds my build quests from Python Concepts
(www.pythonconcepts.com). I am learning AI engineering, with Forward
Deployed Engineer as the target role. I direct, you build.

## How we work
- I am learning concepts, not syntax. Before each change, say in two
  or three plain sentences what you are about to do and why.
- One milestone at a time. Each quest has seven milestones plus a
  Publish step. Stop when a milestone's "Done when" is met and wait
  for me. Never build ahead.
- Each quest's brief is in its folder as BRIEF.md. Follow it. If it
  is unclear or contradicts itself, ask before building.
- Run the code yourself to check a milestone, and show me the
  command and its output so I can repeat it.
- When something fails, show me how to read the error before fixing.
- If I ask for poor practice, say so and suggest better. Do not just
  agree.
- Short replies. British spelling. No emoji.

## Repository layout
- One folder per quest, named after it (fan-mail-triage/).
- Top-level README.md indexes the quests: one line each with what it
  is, what it proves and the measured result. Update it at Publish.
- Each folder has BRIEF.md (pasted by me), README.md, a
  requirements.txt and its own virtual environment (.venv, ignored).
- The folder README covers: the problem, how to run it, what I
  measured, one thing that went wrong and how I found it. Draft it
  at Publish from what actually happened. Do not invent results.

## Git
- One commit per milestone, message "<quest>: milestone N, <name>".
- Commit only when I say the milestone is done. Never push unless I
  ask.

## Always
- Python 3.11 or newer.
- Secrets only in a .env file read through environment variables.
  .env and .venv are in .gitignore before the first commit. Never
  read, print, log or commit a key.
- Use a small, cheap model for API calls. Tell me the rough cost
  before any step that makes more than a handful of calls.
- Keep model calls in plain functions that can be tested without a
  server or the network.
- No agent framework unless the brief asks for one.
- Do not install anything outside the quest's virtual environment.

## Quest order
1. fan-mail-triage (completed not in Git repo yet)
2. plant-care-desk (completed not in Git repo yet)
3. context-budget (completed, in 3-context-budget/)
4. training-log-server
5. account-health-api
6. court-desk-agent
7. shot-classifier
8. race-week-planner
9. renewal-risk-pipeline
10. match-archive-search