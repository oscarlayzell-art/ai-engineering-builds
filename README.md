# AI engineering builds

Build quests from Python Concepts, one folder per quest.

| Quest | What it is | What it proves | Measured result |
|---|---|---|---|
| [context-budget](3-context-budget/) | Four ways to fit a support chat into a model request: full history, last 6 turns, summary note plus last 6, extracted JSON facts plus last 6 | Context can be cut without losing answers, but only if the facts are kept; a one-off condensing call only pays off past a break-even point | Full 4/4, recent 1/4, summary 4/4 at 71% of full's cost per question (cheaper overall from 8 questions), facts 4/4 at 55% (from 4); facts' schema was built from the test questions, so real use would need a larger one. With prompt caching, full's input cost fell to 40% on the first run and 12% on a repeat; the shorter versions were below the 512-token caching minimum |
