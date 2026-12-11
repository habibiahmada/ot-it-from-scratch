# 16 · LLM production assistant

[← Previous: Computer vision for quality control](../15-computer-vision-qc/) · [Curriculum](../../README.md)

A shift leader asks: "Why did shift 2's OEE drop yesterday?" The answer is spread across two places: numbers in the production database and explanations in the machine manual. After this lesson you can build an assistant that finds both. It retrieves the right pages of the manual (RAG), calls read-only tools that query the production data, and lets a large language model (LLM) explain the result with sources. The retrieval and the tools run on your laptop with no API key; the part that calls Claude is shown in full and marked as not run.

![Green sparkling-wine bottles on a curved conveyor entering a guarded rotary machine, with hoses and cable ducts around it](images/rotary-bottling-machine.jpg)

*A rotary machine on a sparkling-wine bottling line. Bottles ride the curved conveyor into the carousel behind the clear guards; grey hoses and conduits run into it. Machines like this come with a thick manual of alarm codes and maintenance steps. Our fictional Filler FX-200 is a rotary machine of the same kind, and its manual is the document the assistant searches in this lesson.*

## What you will learn

- [What a production assistant is](#what-a-production-assistant-is)
- [RAG over machine manuals](#rag-over-machine-manuals)
- [Tool use against PostgreSQL](#tool-use-against-postgresql)
- [Answering "Why did shift 2's OEE drop yesterday?"](#answering-why-did-shift-2s-oee-drop-yesterday)
- [Hands-on lab](#hands-on-lab)
- [Common mistakes](#common-mistakes)
- [Check your understanding](#check-your-understanding)

## Before you start

- OEE and downtime reasons from [lesson 08](../../phase-3-data-flow/08-oee-and-production-context/), and the Mini Line Monitor database from [lesson 12](../../project/12-mini-line-monitor/).
- Basic SQL and JSON. If you have called a REST API from a backend, you know enough about HTTP.
- Versions used while writing this lesson:

| Tool | Version |
|---|---|
| Python | 3.12.3 (with the built-in `sqlite3` module) |
| uv | 0.13.14 |
| scikit-learn | 1.10.0 |
| anthropic (Python SDK) | 2.20.0, installed and imported, no request sent |

No API key is needed for the lab. The one script that can call Claude refuses to run without `ANTHROPIC_API_KEY` and has two offline modes. Never put a key in a file that goes into git; read it from the environment.

## What a production assistant is

### What it is

An **LLM** (large language model) is a model that reads text and writes text. It is good at understanding a question in plain language and at explaining things. It is bad at knowing *your* data: it has never seen your downtime table or your machine's manual, and if you ask anyway it may produce a fluent, wrong answer.

A **production assistant** fixes that by giving the LLM two kinds of help:

1. **Documents.** Before the model answers, your code finds the relevant pages of the manual and puts them in the prompt. This is **RAG** (retrieval-augmented generation).
2. **Tools.** The model can ask your code to run a function, such as "OEE per shift for these dates". Your code runs a fixed SQL query and returns the rows. This is **tool use** (also called function calling).

The model decides *what* to look up and writes the explanation. Your code decides *how* data is read, and it only ever reads.

![A Siemens SIMATIC touch operator panel showing a plant overview with valves, alarm buttons and status fields](images/hmi-siemens-multi-panel.jpg)

*An operator panel (HMI, human-machine interface) on a real plant. The bottom row has buttons such as "Alarm Summary", "Alarm History" and "Trend". Today an operator who wants to know why a machine stopped presses through these screens and then looks for the paper manual. The assistant in this lesson answers the same question in one sentence, with the alarm history and the manual page as its sources.*

### Where it fits in the Mini Line Monitor

![Architecture: PLC to Go collector to PostgreSQL; operator to assistant API to Claude API; assistant reads PostgreSQL with a SELECT-only role and reads the manual index](images/assistant-architecture.png)

*The top row is the system you built in [lesson 12](../../project/12-mini-line-monitor/). The assistant adds one API endpoint. Claude never connects to the database: it only sees what your backend sends it. The backend reads PostgreSQL through a role that can only SELECT, and no tool can write to the PLC.*

### Why factories do it this way

- **Read-only first.** Phase 4 introduced the rule "read-only first" for anything that touches OT. An assistant that could change setpoints or start the conveyor because a sentence was misread is a safety problem. Reading is safe; acting stays with people and the PLC.
- **Answers with sources.** A shift leader will not trust "the OEE dropped because of the capper" unless it comes with the numbers and the manual section. RAG and tools make every claim traceable.
- **Plain language at the edge of the line.** Operators and shift leaders are not SQL users. The assistant turns their question into the same queries an engineer would write.

### Link to web development

The assistant is a backend endpoint that calls a third-party API (Claude) and your own database. Tool use is like giving a client a small, typed RPC interface: a list of allowed functions with JSON Schema parameters, instead of raw SQL access.

## RAG over machine manuals

### What it is

**RAG** has two halves:

- **Retrieval:** find the few pieces of the manual that match the question.
- **Generation:** send those pieces with the question to the LLM and ask it to answer *only* from them, citing which piece it used.

A machine manual can be hundreds of pages. Sending all of it with every question is slow and expensive, and the important page gets lost among the others. Sending the right two pages is cheap and focused.

The lab uses a short, clearly fictional manual, `lab/manual/fx200-manual.md`, for the "Filler FX-200". It has twelve sections: machine overview, start-up, alarm codes A12 (low air pressure), A17 (fill level low), A21 (capper torque fault), A30 (conveyor jam), A40 (motor over-temperature), changeover, the torque test, maintenance, cleaning and the reject station.

### What happens, step by step

**1. Chunk.** Split the manual into **chunks**, pieces small enough to be precise but big enough to make sense alone. The lab uses one chunk per numbered section, and keeps the heading inside the chunk text, because the heading carries the alarm code:

```python
for block in re.split(r"^## ", path.read_text(), flags=re.M)[1:]:
    heading, _, body = block.partition("\n")
    num = heading.split(".")[0]
    body = " ".join(body.split())
    chunks.append(Chunk(f"FX-200 manual §{num}", heading.strip(), f"{heading.strip()}. {body}"))
```

Each chunk keeps a **source reference** such as `FX-200 manual §5`. That reference is what the answer will cite.

**2. Index.** Turn every chunk into a **vector**, a list of numbers that describes it, so chunks can be compared with a question by arithmetic. The lab uses **TF-IDF** (term frequency, inverse document frequency) from scikit-learn: each word gets a weight that is high when the word appears in this chunk but rarely in the others. "A21" appears in two sections, so it is a strong signal; "the" appears everywhere and is dropped as a stop word.

```python
self.vec = TfidfVectorizer(lowercase=True, stop_words="english",
                           ngram_range=(1, 2), sublinear_tf=True)
self.matrix = self.vec.fit_transform(c.text for c in chunks)
```

**3. Retrieve.** Turn the question into a vector the same way and compute the **cosine similarity** with every chunk: 1.0 means the same direction (same words, same weights), 0.0 means nothing in common. Keep the top 3, but only those above a minimum score of 0.05.

**4. Build the prompt.** Put the chunks in numbered `<source>` tags, add the rule "answer only from the sources, cite [1], [2]", and put the question last.

**5. Generate.** Send the prompt to the LLM. The answer cites `[1]`, which maps back to `FX-200 manual §5`.

![The question is turned into word weights, every manual chunk gets a score, two chunks above the threshold go into the prompt, and the answer cites them](images/rag-retrieval.gif)

*The scores are the real output of `lab/rag_search.py` for "Why does alarm A21 keep coming back?". Only `alarm`, `a21` and the pair `alarm a21` carry weight; "why", "keep" and "back" are stop words, and "does" and "coming" appear nowhere in the manual. Sections 5 and 12 pass the amber threshold line. The final answer is an illustrative example; no LLM was called.*

### On the bottle line

Real output of the retrieval step, plus the assembled prompt:

```
$ uv run --with scikit-learn python rag_search.py "Air pressure keeps dropping and the capper loses torque" --prompt
12 chunks, vocabulary of 721 terms
question: Air pressure keeps dropping and the capper loses torque

  0.242  FX-200 manual §9   9. Capping torque test
  0.208  FX-200 manual §5   5. Alarm A21: capper torque fault
  0.158  FX-200 manual §3   3. Alarm A12: low air pressure

--- prompt that would be sent to the LLM ---
Answer the operator's question using only the sources below. Cite sources as [1], [2]. If the sources do not contain the answer, say so.

<source id="1" ref="FX-200 manual §9">
9. Capping torque test. Use the torque tester at the inspection table. ...
</source>

<source id="2" ref="FX-200 manual §5">
5. Alarm A21: capper torque fault. Alarm A21 appears when the capping head cannot reach the set torque of 1.8 N·m or exceeds 2.6 N·m. ... Other causes are caps from a new supplier lot with a different size, and low air pressure (see alarm A12). ...
</source>

<source id="3" ref="FX-200 manual §3">
3. Alarm A12: low air pressure. Alarm A12 appears when compressed air pressure drops below 5.5 bar for more than 3 seconds. Low pressure makes the capping head and the reject pusher too weak. ...
</source>

Question: Air pressure keeps dropping and the capper loses torque
```

(The real output prints every source in full; it is shortened here with `...`.) All three sections are relevant: §3 explains low air pressure, §5 says low air pressure is one cause of A21, and §9 is the check to run afterwards.

When the manual has nothing, the threshold stops the retriever from inventing a match:

```
$ uv run --with scikit-learn python rag_search.py "What is the warranty period?"
12 chunks, vocabulary of 721 terms
question: What is the warranty period?

  no chunk scored above 0.05 -> answer: the manual does not cover this
```

### Where keyword search fails, and embeddings

TF-IDF only matches words. Watch what happens when the operator uses different words from the manual:

```
$ uv run --with scikit-learn python rag_search.py "How often do I change the rubber grips?"
12 chunks, vocabulary of 721 terms
question: How often do I change the rubber grips?

  0.068  FX-200 manual §11  11. Cleaning in place (CIP)
  0.066  FX-200 manual §5   5. Alarm A21: capper torque fault
  0.063  FX-200 manual §8   8. Changeover between bottle sizes

$ uv run --with scikit-learn python rag_search.py "When should the gripper inserts be replaced?"
12 chunks, vocabulary of 721 terms
question: When should the gripper inserts be replaced?

  0.273  FX-200 manual §10  10. Daily and weekly maintenance
  0.220  FX-200 manual §5   5. Alarm A21: capper torque fault
  0.201  FX-200 manual §9   9. Capping torque test
```

Same question, two wordings. "Grips" and "change" do not appear in the manual, which says "gripper inserts" and "replace", so the first query ranks cleaning first with almost nothing separating the top three scores (0.068, 0.066, 0.063). §5 only scrapes in through the single word "rubber", and the maintenance section that answers the question (§10: replace inserts every 400 operating hours) is not in the top 3.

**Embeddings** fix this. An **embedding model** turns text into a vector that captures meaning, so "rubber grips" and "gripper inserts" land close together. The pipeline is the same; only steps 2 and 3 change. The [Claude embeddings guide](https://platform.claude.com/docs/en/build-with-claude/embeddings) states that Anthropic does not offer its own embedding model and describes Voyage AI as one provider, with models such as `voyage-4` and `voyage-4-lite`, and an open-weight `voyage-4-nano` you can run yourself. The vectors can be stored in PostgreSQL with an extension such as pgvector, next to the production data. Embeddings were not used in this repo because they need an API key or a model download.

Keyword search still has a place. Alarm codes such as `A21` are exact strings, and keyword search finds them reliably. Anthropic's [Contextual Retrieval](https://www.anthropic.com/news/contextual-retrieval) article combines both: it uses embeddings together with BM25 (a refined TF-IDF ranking), and adds a short, chunk-specific explanation of the surrounding document to each chunk before indexing. The article reports that this reduced failed retrievals by 49 %, and by 67 % when combined with reranking.

### Why factories do it this way

- **The manual is the authority.** Maintenance procedures carry safety and warranty conditions. An answer built from the manual, with the section number, can be checked; an answer from the model's general knowledge cannot.
- **Manuals change with machine versions.** Re-indexing a new PDF is cheap; retraining a model is not.
- **"Not in the manual" is a valid answer.** With a threshold and the instruction "if the sources do not contain the answer, say so", the assistant refuses instead of guessing.

### Link to web development

Retrieval is a search endpoint, like full-text search in PostgreSQL or Elasticsearch, and chunking is the indexing job you run when documents change. The prompt template is like a server-rendered page: fixed layout, with the search results inserted.

## Tool use against PostgreSQL

### What it is

**Tool use** lets the model ask your application to run a function. You send a list of **tools** with each request. Each tool has a `name`, a `description` that tells the model when to use it, and an `input_schema` in JSON Schema that defines its arguments. When the model wants data, it stops and returns a `tool_use` block instead of an answer. Your code runs the function and sends the result back in a `tool_result` block. The model then continues.

This is from the [tool use overview](https://docs.claude.com/en/docs/agents-and-tools/tool-use/overview) and [handle tool calls](https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls) pages. The second page lists what a `tool_use` block contains (`id`, `name`, `input`) and what a `tool_result` block contains (`tool_use_id`, optional `content`, optional `is_error`). Tools you define run in your application; Anthropic calls them **client tools**, as opposed to server tools such as web search that Anthropic runs.

### The three tools

`lab/tools.py` defines three read-only tools. Here is one definition, exactly as sent to the API:

```python
{
    "name": "list_downtime",
    "description": (
        "List the downtime events (machine stops) of one production day, with start time, "
        "minutes, reason and FX-200 alarm code, plus totals per reason. Optionally filter "
        "by shift and minimum duration. Use it to explain why availability or OEE dropped."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "day": {"type": "string", "description": "Production day, YYYY-MM-DD"},
            "shift": {"type": "integer", "enum": [1, 2, 3]},
            "min_minutes": {"type": "integer", "minimum": 0},
        },
        "required": ["day"],
    },
}
```

| Tool | What it returns | Backed by |
|---|---|---|
| `get_oee_per_shift(date_from, date_to)` | availability, performance, quality and OEE per shift, plus downtime minutes and rejects | `production_shift` joined with `downtime_event` |
| `list_downtime(day, shift?, min_minutes?)` | each stop with time, minutes, reason, alarm code, and totals per reason | `downtime_event` |
| `search_manual(query)` | the top manual sections with source references | the RAG retriever above |

The descriptions matter: they are the only thing the model knows about each tool. They say what the tool returns, when to use it, and facts the model cannot guess, such as the shift times.

### What happens, step by step

1. Your backend sends the question, a system prompt and the three tool definitions to the Messages API.
2. The model reads the question and the tool descriptions. If it needs data, the response has `stop_reason: "tool_use"` and a `tool_use` block such as `{"name": "get_oee_per_shift", "input": {"date_from": "2026-12-09", "date_to": "2026-12-10"}}`.
3. Your code checks the arguments and runs the matching Python function. The function runs a **fixed, parameterised** SQL query; the model never writes SQL.
4. Your code adds the model's response to the conversation unchanged (as an `assistant` message), then adds a `user` message with one `tool_result` block per `tool_use` block, using the same `id`. The docs require the `tool_result` blocks to come first in that message.
5. It sends the whole conversation again, with the same tools.
6. Steps 2 to 5 repeat until `stop_reason` is something else, usually `"end_turn"`. The last response holds the answer as text.

![Sequence: operator asks, backend sends tools to Claude, Claude asks for OEE, backend queries the database, result goes back; repeated for downtime and the manual; then the answer](images/tool-use-loop.gif)

*Tool names, arguments and result numbers are the real output of `lab/tools.py` on the sample database. Notice that every database arrow goes between your backend and the data. The final answer text is an illustrative example written from those results; no model was called.*

The loop in `lab/assistant.py`:

```python
def ask(client, question: str, max_turns: int = 8) -> str:
    messages = [{"role": "user", "content": question}]
    for turn in range(max_turns):
        response = client.messages.create(
            model=MODEL, max_tokens=2048, system=SYSTEM, tools=TOOLS, messages=messages,
        )
        if response.stop_reason != "tool_use":
            return "".join(b.text for b in response.content if b.type == "text")

        # 1. keep Claude's turn exactly as it came back
        messages.append({"role": "assistant", "content": response.content})
        # 2. run every tool_use block and answer each one with a tool_result block
        results = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            output, is_error = run_tool(block.name, block.input)
            results.append({"type": "tool_result", "tool_use_id": block.id,
                            "content": output, "is_error": is_error})
        # 3. tool results go back as the next user message, results first
        messages.append({"role": "user", "content": results})
    return "Stopped: too many tool calls without a final answer."
```

`MODEL` is `claude-sonnet-5-5`, taken from the [models overview](https://platform.claude.com/docs/en/about-claude/models/overview) in December 2026, where it is described as the best combination of speed and intelligence. Check that page for current model IDs before you run it. `max_turns` stops a model that keeps calling tools from looping forever.

### Making "read-only" real

"The tools only read" must be enforced at three layers, not just promised in a prompt:

1. **No free SQL.** The model can only pick a tool name and fill arguments. Each tool has a fixed query with placeholders (`?` in SQLite, `$1` in PostgreSQL), so arguments are values, never SQL.
2. **Arguments are validated.** `list_downtime` checks that `day` looks like `2026-12-10` and that `shift` is 1, 2 or 3. A bad value returns an error to the model (`is_error: true`) instead of running a query.
3. **The connection cannot write.** In the lab, SQLite is opened with `mode=ro`, and a write fails:

```
sqlite3.OperationalError: attempt to write a readonly database
```

On the real Mini Line Monitor database, create a PostgreSQL role that can only read. This was **not run in this repo** (no PostgreSQL server here); the statements are standard PostgreSQL, see [GRANT](https://www.postgresql.org/docs/current/sql-grant.html) and [client connection defaults](https://www.postgresql.org/docs/current/runtime-config-client.html):

```sql
CREATE ROLE assistant_ro LOGIN PASSWORD 'set-from-a-secret-store';
GRANT CONNECT ON DATABASE line_monitor TO assistant_ro;
GRANT USAGE ON SCHEMA public TO assistant_ro;
GRANT SELECT ON production_shift, downtime_event TO assistant_ro;
ALTER ROLE assistant_ro SET default_transaction_read_only = on;
ALTER ROLE assistant_ro SET statement_timeout = '5s';
```

`GRANT SELECT` limits what the role can touch. `default_transaction_read_only` makes every transaction read-only by default. `statement_timeout` stops a slow query from loading the production database. The database name `line_monitor` is an example; use your own.

### On the bottle line

The OEE tool computes the three OEE factors from the two tables. With planned production time 450 minutes per shift and an ideal cycle time of 1.0 second per bottle:

- **availability** = run time / planned time, where run time = planned time - downtime;
- **performance** = (bottles × ideal cycle time) / run time;
- **quality** = good bottles / all bottles;
- **OEE** = availability × performance × quality.

Running the tools directly, without any model (real output):

```
$ python tools.py
get_oee_per_shift('2026-12-09', '2026-12-10')
  2026-12-09 shift 1: A=0.958 P=0.910 Q=0.991 OEE=0.864 down=19 min rejects=210
  2026-12-09 shift 2: A=0.951 P=0.911 Q=0.991 OEE=0.858 down=22 min rejects=220
  2026-12-09 shift 3: A=0.967 P=0.906 Q=0.991 OEE=0.868 down=15 min rejects=210
  2026-12-10 shift 1: A=0.956 P=0.910 Q=0.990 OEE=0.861 down=20 min rejects=230
  2026-12-10 shift 2: A=0.816 P=0.899 Q=0.965 OEE=0.707 down=83 min rejects=700
  2026-12-10 shift 3: A=0.964 P=0.895 Q=0.990 OEE=0.854 down=16 min rejects=230

list_downtime('2026-12-10', shift=2) -> totals_by_reason
  CHANGEOVER     None  stops=1 minutes=42
  CAPPER_TORQUE  A21   stops=6 minutes=38
  JAM            A30   stops=1 minutes=3

run_tool('list_downtime', {'day': 'yesterday'})
   ("ValueError: day must look like 2026-12-10, got 'yesterday'", True)

write attempt through the read-only connection:
   sqlite3.OperationalError: attempt to write a readonly database
```

Check one row by hand: shift 2 on 2026-12-10 had 83 minutes of downtime, so run time is 450 - 83 = 367 minutes = 22 020 seconds. Availability 367 / 450 = 0.816. Performance 19 800 bottles × 1.0 s / 22 020 s = 0.899. Quality 19 100 / 19 800 = 0.965. OEE 0.816 × 0.899 × 0.965 = 0.707.

The `'yesterday'` line shows why validation and `is_error` matter: the model gets a clear error and can call the tool again with a real date. The system prompt tells it today's date so it can work out "yesterday" itself.

### Why factories do it this way

- **Same numbers as the dashboard.** The tools use the same OEE formula as the Mini Line Monitor. If the assistant computed OEE its own way, the shift leader would see two different numbers and trust neither.
- **Least privilege.** The assistant's database role can read two tables. Even a bug or a manipulated prompt cannot delete downtime records or touch the PLC.
- **Treat tool output as data, not instructions.** The handle-tool-calls page warns that tool results can carry text from outside your control (for example a downtime comment typed by someone) and that such text might try to redirect the model. Keeping that content inside `tool_result` blocks, as the loop does, is the recommended place for it.

### Link to web development

Each tool is a typed API route with input validation, like a Zod schema on a Next.js route handler or a struct with validation tags in Go. The read-only role is the same idea as a database user for a reporting service that has no `INSERT` rights.

## Answering "Why did shift 2's OEE drop yesterday?"

### What happens, step by step

Putting the two halves together, a good answer to this question needs three lookups, and the order matters:

1. **Compare before concluding.** `get_oee_per_shift("2026-12-09", "2026-12-10")` shows that shift 2 on 2026-12-10 had OEE 0.707, while the other five shifts were between 0.854 and 0.868. So there *was* a drop. The factors show where: availability 0.816 instead of about 0.95, quality 0.965 instead of 0.99, performance almost normal.
2. **Find the lost time.** Availability fell, so `list_downtime("2026-12-10", shift=2)` lists the stops: a 42-minute changeover and six A21 capper torque faults totalling 38 minutes, plus one 3-minute jam.
3. **Explain the cause.** `search_manual("repeated A21 capper torque fault")` returns FX-200 manual §5 (score 0.309): repeated A21 alarms within one shift usually mean worn gripper inserts. §8 says a changeover longer than 40 minutes should be reported with the cause.

The system prompt in `lab/assistant.py` steers the model toward this order:

```
Answer with numbers from the tools, never from memory. Compare against other shifts
before calling something a drop. When you name a cause or a fix, cite the manual
section you got it from, for example (FX-200 manual §5). If the tools do not
contain the answer, say so. You can only read data; you cannot change the machine.
```

### On the bottle line

The data supports an answer like this one. It is an **illustrative example** written by hand from the real tool results above, not text generated by a model:

> Shift 2 yesterday ran at OEE 0.71, against 0.85 to 0.87 for the other shifts on 9 and 10 December. Most of the loss is availability (0.82): 83 minutes of stops. A changeover took 42 minutes, above the 40-minute limit in the manual (FX-200 manual §8), and the capper raised alarm A21 six times for 38 minutes in total. Rejects were also higher, 700 instead of about 220, which fits a capping problem (FX-200 manual §12). Repeated A21 alarms within one shift usually mean worn gripper inserts in the capping chuck; check and replace them, then run the torque test (FX-200 manual §5, §9).

Every number in it comes from a tool result, and every cause has a section number. That is the standard to hold a real model's answers to.

### Why factories do it this way

- **The question is about a comparison.** "Drop" only means something against a baseline. Asking for a date range, not a single shift, is what turns a number into an answer.
- **People keep the decision.** The assistant says "check the gripper inserts". A maintenance technician checks them and records what they found. The next time the question is asked, that record is in the data.

### Amazon Bedrock

The same loop can run on Amazon Bedrock. The [Claude in Amazon Bedrock](https://platform.claude.com/docs/en/build-with-claude/claude-in-amazon-bedrock) page describes Claude served through the same Messages API shape on Bedrock's `bedrock-mantle` endpoint, with AWS authentication and billing, and the models overview lists a Bedrock ID per model (for example `anthropic.claude-sonnet-5-5`). Model access on Bedrock is set per model, so check the console first. Bedrock also offers [Knowledge Bases](https://docs.aws.amazon.com/bedrock/latest/userguide/knowledge-base.html), a managed service for the retrieval half of RAG. None of this was run in this repo.

### Link to web development

The whole assistant is an agent loop: call an API, inspect the response type, run a handler, call again. It is the same shape as handling paginated API responses or a webhook retry loop, with the model deciding which handler runs next.

## Hands-on lab

All commands run from the lab folder:

```bash
cd phase-5-ai-on-plant-data/16-llm-production-assistant/lab
```

### 1. Search the manual

```bash
uv run --with scikit-learn python rag_search.py "Why does alarm A21 keep coming back?"
```

Expected output:

```
12 chunks, vocabulary of 721 terms
question: Why does alarm A21 keep coming back?

  0.221  FX-200 manual §5   5. Alarm A21: capper torque fault
  0.171  FX-200 manual §12  12. Reject station
```

Add `--prompt` to see the full prompt that would be sent to the LLM. Then try the questions from the RAG section, and your own. Find one where keyword search fails and one where it works.

### 2. Build the sample production database

```bash
python make_db.py
```

```
wrote plant.db: 9 shifts, 20 downtime events
```

`plant.db` is a SQLite stand-in for the Mini Line Monitor PostgreSQL database: three days, three shifts per day, with yesterday's shift 2 as the bad one. Open `make_db.py` to read the story in the data.

### 3. Run the tools directly

```bash
python tools.py
```

The expected output is the block in [On the bottle line](#on-the-bottle-line-1) of the tool use section. Check one OEE row by hand.

Then call the manual tool through the same `run_tool` function the loop uses:

```bash
uv run --with scikit-learn python -c "
from tools import run_tool; import json
text, is_error = run_tool('search_manual', {'query': 'repeated A21 capper torque fault'})
print(is_error, [(h['source'], h['score']) for h in json.loads(text)])"
```

```
False [('FX-200 manual §5', 0.309), ('FX-200 manual §9', 0.082)]
```

### 4. Run the loop without a model

`--scripted` replaces Claude with a fixed script of three tool calls, so you can watch the loop run the real tools and build the messages. The final line is a placeholder, not an LLM answer.

```bash
uv run --with scikit-learn python assistant.py --scripted
```

```
[turn 1] get_oee_per_shift({"date_from": "2026-12-09", "date_to": "2026-12-10"}) -> 1190 chars
[turn 2] list_downtime({"day": "2026-12-10", "shift": 2}) -> 1117 chars
[turn 3] search_manual({"query": "repeated A21 capper torque fault"}) -> 1189 chars
[scripted mode: 3 tool results were sent back; a real model would now write the answer from them]
```

The `[turn ...]` lines go to stderr, so your terminal may show them before or after the last line.

`--dry-run` prints the first request body without sending it:

```bash
python assistant.py --dry-run
```

```
{
  "model": "claude-sonnet-5-5",
  "max_tokens": 2048,
  "system": "You are the production assistant for a bottle-filling line with a Filler FX-200.\nToday is 2026-12-11. ...",
  "tools": [
    {
      "name": "get_oee_per_shift",
      "description": "Return availability, performance, quality and OEE for each shift of the bottle-filling line between two production days (inclusive). ...",
      "input_schema": {
        "type": "object",
        "properties": {
          "date_from": {
            "type": "string",
            "description": "First production day, YYYY-MM-DD"
          },
...
```

(Shortened here; the script prints the first 1500 characters.)

### 5. Run it against Claude (requires ANTHROPIC_API_KEY, not run in this repo)

With your own key from the Claude Console:

```bash
export ANTHROPIC_API_KEY=...     # from your shell or a secret manager, never from a committed file
uv run --with anthropic --with scikit-learn python assistant.py "Why did shift 2's OEE drop yesterday?"
```

Without the key the script stops before importing the SDK (real output):

```
Set ANTHROPIC_API_KEY first, or use --dry-run / --scripted.
```

Compare the model's answer with the illustrative answer above: does every number come from a tool result, and does every cause have a section number?

## Common mistakes

**Missing `tool_result` after a `tool_use`.** If you append the assistant's tool call but forget to send a result for every `tool_use` block, or put other text before the results, the API rejects the request. The handle-tool-calls page names the error to look for: "tool_use ids were found without tool_result blocks immediately after". Fix: one `tool_result` per `tool_use`, same `id`, first in the next `user` message.

**Rebuilding the assistant message by hand.** Copying only the text of the response and dropping the `tool_use` block breaks the pairing above. Fix: append `response.content` unchanged, as the loop does.

**Letting the model write SQL.** A tool called `run_sql(query)` looks flexible. It also lets a misunderstanding or a manipulated prompt run any statement the role allows. Fix: fixed queries per tool, validated arguments, and a SELECT-only role as the last line of defence.

**Dates the model cannot resolve.** Without today's date in the system prompt, "yesterday" has no meaning to the model, and a tool that accepts any string fails inside SQL or, worse, returns nothing. The lab tool rejects it clearly:

```
ValueError: day must look like 2026-12-10, got 'yesterday'
```

Fix: put the current date in the system prompt and validate formats in the tool.

**Write attempt on the read-only connection.** If you add a tool that writes and test it against `plant.db`, it fails with:

```
sqlite3.OperationalError: attempt to write a readonly database
```

That is the protection working. Do not "fix" it by removing `mode=ro`.

**Keyword retrieval with operator vocabulary.** "Rubber grips" did not find "gripper inserts". Fix: test retrieval with the words operators really use, add embeddings, or add a glossary of synonyms to the chunks.

**Running without a key.** `Set ANTHROPIC_API_KEY first, or use --dry-run / --scripted.` Fix: export the key in your shell. Do not hard-code it.

## Check your understanding

1. Why does the assistant use tools for OEE numbers instead of putting the whole `production_shift` table in the prompt?
   <details><summary>Answer</summary>A real table grows every shift, so it would not fit, and sending it every time is slow and costly. A tool returns only the rows asked for, computed with the same formula as the dashboard, and keeps database access behind fixed, validated, read-only queries.</details>

2. TF-IDF ranked "Cleaning in place" first for "How often do I change the rubber grips?". Explain why, and name two fixes.
   <details><summary>Answer</summary>TF-IDF matches words, and the manual says "gripper inserts" and "replace", not "rubber grips" and "change", so the maintenance section shared no words with the question, and the scores of the top three were nearly equal noise. Fixes: use an embedding model that matches meaning; add synonyms or context to the chunks (as in contextual retrieval); or combine embeddings with keyword search.</details>

3. List the three layers that keep the assistant read-only, and say which one still protects you if the other two have a bug.
   <details><summary>Answer</summary>Fixed parameterised queries per tool (no free SQL), argument validation, and a database connection that cannot write (SQLite `mode=ro`, or a PostgreSQL role with only SELECT and `default_transaction_read_only`). The database permission is the last line: even buggy code cannot write through a connection that has no write rights.</details>

4. After the model returns `stop_reason: "tool_use"`, what exactly does your code send next?
   <details><summary>Answer</summary>The whole conversation so far, plus the model's response content unchanged as an `assistant` message, plus a `user` message whose content starts with one `tool_result` block for each `tool_use` block, each with the matching `tool_use_id`. The same `tools` list is sent again.</details>

5. Shift 2 had OEE 0.707. Which of the three factors explains most of the drop, and which tool call told you why?
   <details><summary>Answer</summary>Availability: 0.816 against about 0.95 to 0.97 on other shifts, because of 83 minutes of downtime. `list_downtime` for 2026-12-10 shift 2 showed a 42-minute changeover and six A21 capper faults (38 minutes); `search_manual` then explained A21.</details>

## Further reading

- [Claude: tool use overview](https://docs.claude.com/en/docs/agents-and-tools/tool-use/overview)
- [Claude: handle tool calls](https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls) — `tool_use`, `tool_result`, `is_error` and ordering rules.
- [Claude: models overview](https://platform.claude.com/docs/en/about-claude/models/overview) — current model IDs, including Bedrock IDs.
- [Claude: embeddings](https://platform.claude.com/docs/en/build-with-claude/embeddings)
- [Claude: mitigate jailbreaks and prompt injections](https://platform.claude.com/docs/en/test-and-evaluate/strengthen-guardrails/mitigate-jailbreaks)
- [Claude in Amazon Bedrock](https://platform.claude.com/docs/en/build-with-claude/claude-in-amazon-bedrock)
- [Anthropic Python SDK](https://github.com/anthropics/anthropic-sdk-python)
- [Contextual Retrieval (Anthropic)](https://www.anthropic.com/news/contextual-retrieval)
- [Amazon Bedrock documentation](https://docs.aws.amazon.com/bedrock/) and [Knowledge Bases](https://docs.aws.amazon.com/bedrock/latest/userguide/knowledge-base.html)
- [scikit-learn TfidfVectorizer](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html)
- [PostgreSQL GRANT](https://www.postgresql.org/docs/current/sql-grant.html) and [client connection defaults](https://www.postgresql.org/docs/current/runtime-config-client.html)
- [SQLite URI filenames (`mode=ro`)](https://www.sqlite.org/uri.html)
- [Overall equipment effectiveness (Wikipedia)](https://en.wikipedia.org/wiki/Overall_equipment_effectiveness)
- [AI Engineer roadmap](https://roadmap.sh/ai-engineer) and [AI Agents roadmap](https://roadmap.sh/ai-agents)

## Image credits

Diagrams and animations without a row here are generated by `tools/animations/p5_llm_*.py`.

| File | Source | Author | Licence |
|---|---|---|---|
| `rotary-bottling-machine.jpg` | [Sparkling wine bottling line at Columbia Crest.jpg](https://commons.wikimedia.org/wiki/File:Sparkling_wine_bottling_line_at_Columbia_Crest.jpg) | Agne27 | CC BY-SA 3.0 |
| `hmi-siemens-multi-panel.jpg` | [Siemens Simatic Multi Panel.JPG](https://commons.wikimedia.org/wiki/File:Siemens_Simatic_Multi_Panel.JPG) | Alf van Beem | CC0 |
