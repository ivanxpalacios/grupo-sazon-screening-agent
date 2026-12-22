# Sazi: delivery driver screening agent for Grupo Sazón

Sazi is a conversational agent that runs the first screening of candidates for Grupo Sazón's delivery driver role. It talks with the candidate in English or Spanish. During the conversation it collects their name, driver's license, zone, availability, preferred shift, experience and start date. If the candidate confirms the summary, it creates the application as JSON. You can chat with it in the terminal or on a web job page.

The full conversation design is in the [design summary (PDF)](docs/entregable/design-summary.pdf). Five real conversations with the agent are in [sample conversations](docs/entregable/sample-conversations.md).

## Setup

Requirements: Python 3.13, [uv](https://docs.astral.sh/uv/), [Ollama](https://ollama.com/) and Node.js (only for the web chat).

```sh
uv sync                                    # Python dependencies
ollama pull gemma4:12b                     # default model, runs locally
uv run python scripts/update_catalog.py    # postal code catalog (required, see below)
```

The catalog script downloads Correos de México's official postal code file into `data/postal-codes-cdmx.csv`. Its notice forbids redistribution, so the file is not in git. Sazi does not start without it.

To use Groq instead of Ollama, put `GROQ_API_KEY=...` in a `.env` file at the root. Nothing else needs it.

Run it:

```sh
uv run sazi chat                           # chat in the terminal
uv run sazi serve                          # web chat: API on 127.0.0.1:8000 ...
cd web && npm install && npm run dev       # ... plus the page, served by Vite
uv run sazi cases --all                    # run the test cases (3 runs each)
uv run sazi chat --extraction groq:gpt-oss-120b --writing groq:gpt-oss-120b   # use Groq
```

With the web chat running, open http://localhost:5173 for the job page and the chat, and http://localhost:5173/recruiters for the recruiters' view: a table of the applications saved by the web and terminal chats.

Tests: `uv run pytest`, `uv run mypy` and, in `web/`, `npm test`.

## Architecture

Each candidate message goes through two model calls. The code sits between them and makes every decision:

```text
candidate message
  → extraction (LLM, temperature 0): data and signals as JSON with a fixed schema
  → code: validates, stores, detects corrections, looks up the zone, works out the start date,
          picks the next step
  → writing (LLM, temperature 0.7): Sazi's message for that step
```

- [`src/sazi/interview.py`](src/sazi/interview.py): the interview. It holds state and steps, and creates the application at the end.
- [`src/sazi/prompts.py`](src/sazi/prompts.py), [`models.py`](src/sazi/models.py): prompts and the model client (Ollama or Groq), configured per stage in [`models.toml`](models.toml).
- [`src/sazi/zones.py`](src/sazi/zones.py), [`start_date.py`](src/sazi/start_date.py): zone lookup in the postal code catalog, and start date parsing.
- [`src/sazi/cli.py`](src/sazi/cli.py), [`server.py`](src/sazi/server.py): the terminal chat and the FastAPI server behind the web chat.
- [`src/sazi/applications.py`](src/sazi/applications.py): saves each application as a JSON file and lists them.
- [`web/`](web/): React + Vite + TypeScript. It shows the job page, a messaging-style chat with quick replies and, at `/recruiters`, a table of the saved applications.
- [`cases/`](cases/), [`evaluation.py`](src/sazi/evaluation.py): test conversations in YAML and the runner that scores them.

## Key design decisions

1. **The code runs the interview, not the model.** The model has no tools. It only extracts a fixed JSON and writes the reply. In the prototype, the tool-calling version often answered well but did not save the data: 4 to 18 of 21 conversations were correct, depending on the model. The extraction version got 21 of 21. See [ADR 0001](docs/adr/0001-diseno-de-extraccion-con-modelo-local.md).
2. **Two stages, configured separately.** Extraction and writing each have their own provider, model and parameters in [`models.toml`](models.toml). That gives deterministic extraction and natural writing.
3. **Local model by default, cloud as an option.** `gemma4:12b` runs in Ollama, so no candidate data leaves the machine and it costs nothing. Groq (`gpt-oss-120b`) can be swapped in per stage from the command line.
4. **Zones come from an official catalog, not from the model.** The model only copies the place as the candidate wrote it. The code finds the alcaldía (Mexico City borough) in Correos de México's postal code catalog, and Sazi always confirms it. See [application fields](docs/diseno/campos-solicitud.md).
5. **Measured with test cases.** Each case in [`cases/`](cases/) is a scripted candidate with expected results. A case counts as passed only if all *k* runs pass (pass^k). Reports are in [`results/`](results/).
6. **Applications are plain JSON files.** When a candidate confirms the summary, the web server and the terminal chat save the application in `data/applications/<application_id>.json`, ignored by git because it holds personal data. Conversations that close without an application save nothing, and test case runs never save. Recruiters see every saved application, newest first, at `/recruiters` in the web app (read only). While there is none, `sazi serve` copies in the fictional examples of [`data/example-applications/`](data/example-applications/), so the screen is never empty on a first run. Conversations in progress live only in the server's memory.

Conversation flow and Sazi's personality: [`docs/diseno/`](docs/diseno/). Domain glossary: [`CONTEXT.md`](CONTEXT.md).

## Potential improvements

- **Latency:** a turn takes about 7–20 s on an M1 Pro. Streaming the reply or using a faster model would help.
- **Storage:** save applications in a database instead of JSON files, and keep conversations in progress when the server restarts.
- **Recruiters' login:** the `/recruiters` screen has no access control; today the server only listens on this computer.
- **Deployment:** publish the web chat so real candidates can use it.
- **Inactivity:** send a friendly reminder after a few minutes of silence, then close without saving.
- **Service area:** expand beyond the five test alcaldías.
- **More test cases:** there are 14 individual cases plus five combined ones (A–E), out of the 30 planned.
- **Varied acknowledgements:** so Sazi stops repeating "Got it" before each question.
