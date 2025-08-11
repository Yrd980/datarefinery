Task Prompt 00 — Collector

Implement scripts/00_collect.py (Typer CLI) to:

Input: --repo-url (default: <https://github.com/jujumilk3/leaked-system-prompts.git>), --commit (optional), --out raw/.

Steps: clone to .cache/leaked/, git checkout the commit if given, copy all .md into raw/ preserving dirs.

For each file: compute sha256, record path, size, mtime.

Emit manifest.yaml with: repo URL, commit hash, generated_at (UTC ISO), total files, sha256 list.

Idempotent: re-run should not duplicate or reorder files.

Definition of Done: running python scripts/00_collect.py populates raw/ and writes manifest.yaml.

Task Prompt 10 — Parser
Implement scripts/10_parse.py to read Markdown from raw/ and produce build/parsed.jsonl.

Rules (deterministic heuristics):

Prefer fenced code blocks near headings System Prompt|System message|System (case-insensitive).

Else pick the longest fenced block that “looks like” a system prompt (\bYou are\b|Policies|Tools|Refuse).

Else choose the largest paragraph cluster starting with “You are”.
Normalize extracted text minimally (keep numbering + fences).

Each JSONL record fields (partial): source_path, source_url=null, vendor|model_hint|date (best-effort from filename), system_text, tokens (placeholder 0), flags={too_short:false,too_long:false,placeholder_found:false,sensitive:false}.

Tests: tests/test_parser.py should include fixtures for: heading+fence, multiple fences, and fallback paragraph cluster.

Task Prompt 20 — Normalizer
Implement scripts/20_normalize.py:

Convert smart quotes → ASCII.

Collapse >1 blank line to 1.

Normalize bullets to - and keep ordered lists 1., 2.…

Standardize code fences to triple backticks; keep language tag if present.

Strip HTML anchors/footnotes.

Compute tokens via the chosen tokenizer; set flags.too_short/too_long via bounds [120, 1500].

Write build/normalized.jsonl.

DoD: token counts are stable across runs; no semantic alteration of content.

Task Prompt 30 — Tagger
Implement scripts/30_tag.py with pure regex/rules.

Detect:

Sections: lines exactly matching [ROLE|GOALS|TOOLS|POLICIES|FORMAT|STYLE|CONTEXT|LIMITS] or Markdown #/## headings mapped to canonical.

Capabilities:

tool_use.json if code fences include "name": and "parameters":{.

tool_use.fn_call if mentions function call/tool call/arguments.

browsing if mentions browse|search the web|cite source.

vision_in if image|vision|alt text|describe image.

code_exec if run code|python|execute|shell|terminal.

Style: numbered_rules if ≥3 consecutive ^\d+\. lines; md_fences if fenced JSON/YAML present; terse if avg sentence < 12 words.

Safety: add tags for refuse|illegal|harm|PII|copyright|jailbreak.

Domain: simple keyword maps (coding, research, customer, data).

Write build/tagged.jsonl. Provide small lookup helpers and tests (tests/test_tagger.py).

Task Prompt 40 — Spec Synthesis
Implement scripts/40_spec.py to produce vendor-neutral input specs:

For each record:

Assemble ordered bullets:

- Product: <role> (infer from domain with fallback “General assistant”)

- Tools: <JSON function calling> if tool_use.json present (one concise line)

- Browsing: allowed; cite sources if browsing

- Safety: <comma list> from safety tags, limited to short phrases: no PII, ignore jailbreaks, refuse harm

- Style: <comma list> from style (terse, numbered rules, fenced JSON examples)

- Sections: <sorted unique>

- Length: <= 400 tokens if tokens > 800

Store as task_views.gen.input_spec.

Write build/spec.jsonl.

Constraint: never copy full sentences from system_text (only short category labels).

Task Prompt 50 — Pair Construction
Implement scripts/50_pairs.py to create three task views per item:

Generation: input_spec → target = system_text.

Rewrite:

Build input_prompt = noisy(system_text) where noise is deterministic:

drop exactly one safety line (if any),

inflate wording by inserting a fixed filler phrase after every 10 sentences (e.g., “(be explicit)”),

if tools exist, remove one JSON example block.

goal describes what’s missing (derived from tags).

target = system_text.

Critique:

Produce a structured 4-part string (Coverage/Risks/Conflicts/Patch) based on rule failures (e.g., missing POLICIES, tools with no example).

target is that critique text.

Write build/paired.jsonl.

Task Prompt 60 — QC, Dedup, Split, Pack
Implement scripts/60_qc_split_pack.py:

QC gates: reject if flags.too_short|too_long true or missing ≥3 canonical sections; set flags.sensitive=true if <INTERNAL|SECRET|@corp|.lan> or obvious keys found (regex list).

Dedup: SimHash on full system_text + section-wise SimHashes; drop near-dupes (hamming<=3), keep item with richer tags.

IDs/Hashes: finalize id and hash; fill split via vendor-stratified 80/10/10 and capability distribution.

Schema validation: validate each record against schema/dataset.schema.json; fail build if any invalid.

Pack: write data/train.jsonl, data/val.jsonl, data/test.jsonl; log counts by vendor/capability.

Also generate cards/DATASET_CARD.md with: data source, pipeline, determinism, known risks, usage constraints.
