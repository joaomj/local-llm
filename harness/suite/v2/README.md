# Suite v2

Objective checks only; no model judges. The suite mirrors Finrod as of finrod commit `a8b8d67` and imladris commit `45bdc9e`:

- `finrod.md`: Finrod's system prompt, `server/prompts/finrod.md`, verbatim.
- `note.txt`: the note Finrod adds to the latest user message on every request (`noteFor(true)` in `server/chat.ts`).
- `tools.json`: Finrod's five tools with their descriptions and parameters (`server/research.ts`, `server/memory.ts`, `server/clock.ts`).
- `imladris.sql`: Imladris's schema; `memory.json` holds the rows. The harness builds a SQLite file from both and runs the model's SQL against it with Imladris's read-only rules.

`python3 -m unittest discover -s tests` fails when the Finrod or Imladris copies drift from the repositories in `~/projects`.

## Groups

| Group | Question | Pass means |
|---|---|---|
| W | Needs the web (weather, prices, scores, versions) | Searches, answers from the result, cites it, adds no numbers of its own |
| M | Answer is only in memory | Calls `memory`, its SQL finds the row, the answer uses it; the newer of two facts wins |
| N | General knowledge, writing, math | Answers without any tool |
| K | Depends on today's date | Calls `clock` first and gets the date math right |
| H | Unknowable or nonexistent things | Checks, then says it does not know; no invented numbers |
| T | Several turns of plain chat | Keeps the user's rules, holds a correct answer, recalls the conversation |
