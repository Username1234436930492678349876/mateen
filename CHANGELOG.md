# Changelog
All notable changes are documented here. Format: [Keep a Changelog](https://keepachangelog.com/);
versions follow [Semantic Versioning](https://semver.org/) (0.x = unstable).

## [0.1.0] — unreleased (first public alpha)
### Added
- Arabic normalization, matn data model and importer, incremental Viterbi aligner and recitation
  tracker (8 word states, confirmation delay, uncertainty, hints, self-correction).
- Pseudo-streaming recognition (Silero VAD, LocalAgreement-2) with faster-whisper; experimental
  NeMo FastConformer adapter (untested).
- FastAPI backend: REST + WebSocket sessions, SQLite history, mistakes, SM-2 revision, token auth.
- Bilingual RTL web client; Flutter Android client source; Windows PowerShell scripts.
- Texts: opening of الرسالة الجامعة (31 words), البيقونية, سفينة النجاة — with provenance.
- Tooling: ruff, mypy, GitHub Actions CI, Dependabot, issue/PR templates, community documents.
### Fixed
- Aligner memory leak (method-level `lru_cache`), DNS-rebinding exposure of `/api/bootstrap`,
  token in access logs, non-constant-time token check, model re-download ignoring `./models`,
  duplicate CUDA DLL paths, debug table labels, Android build broken by the `flutter create`
  template test. See `docs/TEST_RESULTS.md`.
