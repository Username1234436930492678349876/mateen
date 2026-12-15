# Contributing to Mateen

Thank you for helping. You do not need to be a programmer: verifying texts, recording test
recitations, translating and reporting problems are just as valuable as code.

## Ways to help
| You are… | Good starting points |
|---|---|
| A student or teacher of the mutun | Check a bundled text against a printed edition; report wording problems with the **Text correction** issue form; suggest texts to add (with a legally reusable source). |
| An Arabic speaker | Review UI strings (`web/i18n.js`, `flutter_app/lib/l10n.dart`) and `README.ar.md`. |
| A tester | Follow [docs/BETA_TESTING.md](docs/BETA_TESTING.md) and report what Mateen got right and wrong. |
| A developer | Issues labelled `good first issue` / `help wanted`; the aligner, ASR engines, Flutter app. |

## Non-negotiable project rules
1. **Text authenticity.** Never generate, complete, paraphrase or "fix" matn text with a model or
   from memory. Every word in `data/matn/` must trace to a source in `data/sources/SOURCES.md`.
2. **ASR independence.** The recognizer receives audio only — no reference text, prompts or hotwords.
3. **Honest accuracy.** Prefer `uncertain` over a false alert or a false acceptance. Simulated
   (typed) input must stay flagged. Report only numbers you actually measured.
4. **Privacy.** Local-first; no telemetry; audio retention off by default.

## Development setup
Windows: `scripts\setup.ps1` (creates `.venv`, installs, runs tests). Any OS:
```bash
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt -r backend/requirements-dev.txt
cd backend
python -m pytest            # tests (no model or GPU needed)
python -m ruff check .      # lint
python -m mypy              # types
python -m mateen_server --engine none   # UI-only server at http://127.0.0.1:8765
```
Flutter: `cd flutter_app && flutter pub get && flutter analyze --no-fatal-infos && flutter test`.

## Pull requests
* One topic per PR; describe what changed and how you verified it.
* Every bug fix gets a regression test. Alignment changes must keep `tests/test_alignment.py`
  green **and** re-run `tools/eval_alignment.py`; record results in `docs/TEST_RESULTS.md`.
* Changing `normalize_word` output → bump `NORMALIZATION_VERSION`, update `docs/NORMALIZATION.md`.
* UI strings: Arabic first, English second. Keep the web client build-free (no CDN, no bundler).
* Never commit recordings, `userdata/`, models or tokens.
* By contributing you agree that your contribution is licensed under the project licence
  (Apache-2.0 for code; text data under the licence stated in `data/README.md`).

Contributors using AI coding assistants: `CLAUDE.md` summarises the project rules for them.
