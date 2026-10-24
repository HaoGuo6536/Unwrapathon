# E4 — citation verifier adversarial set (2026-10-21)

- **Bar (SPEC-001 §2.6 E4):** 100% of bad citations caught, 100% of good citations pass.
- **Result: PASS.** 10 of 10 bad cases caught, each with exactly its expected reason; 11 of 11
  good cases pass.
- **Commit:** `60bd037` (PLAN-007 code), parent `0e30436`.
- **Command:** `.venv/Scripts/python -m pytest -q tests/test_verifier.py -k "e4_bad"` and
  `... -k "e4_good"`. The full file has 65 tests, all passing.
- **Environment:** Python 3.13.7 (`.venv`), Windows 11, AMD Ryzen 9 9950X3D 16-Core Processor.
  The verifier is model-free and network-free, so the machine has no effect on the result.

| Case (`tests/fixtures/adversarial_citations.py`) | Expected | Result |
|---|---|---|
| paraphrase | `QUOTE_NOT_VERBATIM` | caught |
| one word dropped | `QUOTE_NOT_VERBATIM` | caught |
| case changed | `QUOTE_NOT_VERBATIM` | caught |
| `...` elision | `QUOTE_NOT_VERBATIM` | caught |
| quote from b1 cited as b1 under theme A | `ID_NOT_IN_THEME` | caught |
| quote from b1 cited as a1 | `QUOTE_NOT_VERBATIM` | caught |
| end of a1 + start of a2 (spans two records) | `QUOTE_NOT_VERBATIM` | caught |
| fabricated but valid UUID | `ID_UNKNOWN` | caught |
| malformed id `rec-123` | `ID_UNKNOWN` | caught |
| 24-character verbatim quote | `QUOTE_TOO_SHORT` | caught |
| exact; newline vs space; doubled spaces (record and quote); curly→straight and straight→curly apostrophes; decomposed→composed and composed→decomposed `é`; curly double quotes; non-breaking space; exactly 25 characters | pass | all pass |

Other checks in the same run:
- Check order: a fabricated id with a 10-character quote reports `ID_UNKNOWN`.
- Verdict rules: 3 good → VERIFIED; 2 good → PARTIAL; 3 good + 1 bad → PARTIAL; all bad →
  REJECTED; no citations → REJECTED with `checked == 0`.
- Inputs are not mutated.
- A non-string `record_id` is rejected as `ID_UNKNOWN` and does not raise.
- Importing `unwrapathon.verify` loads none of `anthropic`, `google`, `httpx`, `requests`,
  `urllib`, `socket`, `sentence_transformers`, `torch`.
- `ast-grep run -l python -p 'import anthropic' src/unwrapathon/verify/` finds nothing.

Known open points, recorded and not changed here:
- Three identical citations count as three passes, so the label reads VERIFIED. This is the
  PLAN-007 §6 open question on SPEC-001 S8; a test pins the current behaviour.
- A combining mark with no precomposed form survives NFC, so a quote may end just before one.
  This is within S8's three normalisation rules.
- `verify_theme` rebuilds the dataset's id → text map on every call. Callers that verify many
  themes (PLAN-008, PLAN-010) should build `raw_texts` once and call `verify` directly.
