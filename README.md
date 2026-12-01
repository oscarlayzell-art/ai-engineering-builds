# AI engineering builds

Build quests from Python Concepts, one folder per quest.

| Quest | What it is | What it proves | Measured result |
|---|---|---|---|
| [context-budget](3-context-budget/) | Three ways to fit a support chat into a model request: full history, last 6 turns, summary note plus last 6 | Context can be cut without losing answers, but only if the facts are kept; token savings only beat a one-off summary cost past a break-even point | Full 4/4, recent 1/4, summary 4/4 at 66% of full's cost per question; summary is cheaper overall from 6 questions per note |
