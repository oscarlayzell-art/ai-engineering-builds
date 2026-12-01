# Context budget

I am building a small Python project to learn. Work in small steps and explain each one briefly.

Goal: compare three ways of fitting a long support chat (chat.jsonl) into a model request, by tokens used and answers kept.

Versions: "full" (all turns), "recent" (last 6 turns), "summary" (a note of the older turns in 80 words or fewer, plus the last 6 turns).

For each version ask the four questions in questions.jsonl and mark an answer right if it contains answer_contains.

Constraints: one function builds the message list for any version, in the order system prompt, note, turns, question.

Read input token counts from the usage figures the API returns. Read the API key from an environment variable.

Start with step 1 only: a virtual environment, the package I need, and a script that loads both files and prints how many turns and questions it found.
