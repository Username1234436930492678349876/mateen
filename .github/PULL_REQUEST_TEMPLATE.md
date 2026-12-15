## What and why

## How it was verified
- [ ] `python -m pytest`, `ruff check .`, `mypy` pass (backend)
- [ ] `flutter analyze` / `flutter test` (if the app changed)
- [ ] Regression test added for a bug fix
- [ ] Alignment/tracker change: `tools/eval_alignment.py` re-run and recorded in `docs/TEST_RESULTS.md`

## Project rules
- [ ] No matn text generated, completed or "corrected" without a cited source
- [ ] The speech recognizer still receives audio only
- [ ] No recordings, `userdata/`, models or tokens committed
