# Matn data format (`mateen.matn/1`)

One JSON file per text in `data/matn/` (bundled) or `userdata/imports/` (user imports).

```jsonc
{
  "schema": "mateen.matn/1",
  "id": "bayquniyya",                      // [a-z0-9_]; imports start with "user_"
  "title_ar": "المنظومة البيقونية",
  "title_translit": "al-Manẓūma al-Bayqūniyya",
  "author_ar": "…", "author_death_ah": 1080,
  "subject_ar": "مصطلح الحديث",
  "form": "poetry",                         // "prose" | "poetry"
  "edition": {"base": "…", "openiti_uri": "…"},
  "sources": [{"id": "shamela8567", "kind": "…", "uri": "…", "url": "…"}],
  "rights": {"text": "Public domain …", "digital_edition": {"name": "CC BY-NC-SA 4.0", "url": "…"}},
  "verification": {"status": "partial|digital-source|verified|user-provided", "method": "…", "missing": "…"},
  "variants": [{"word_ids": ["v2.w9"], "type": "replace",
                "readings": [{"source": "shamela8567", "text": "وحده"}, {"source": "jk010967", "text": "وعده"}]}],
  "source_issues": ["…"],
  "chapters": [
    {"id": "main", "title_ar": "…", "sections": [
      {"id": "main.s1", "title_ar": "…", "units": [
        {"id": "v1", "type": "verse", "number": 1, "hemistichs": ["أبدأ بالحمد مصليا على", "محمد خير نبي أرسلا"]},
        {"id": "p1", "type": "paragraph", "text": "…"}
      ]}
    ]}
  ]
}
```

* **Only the authentic text is stored** (`text` or `hemistichs`). Publisher introductions,
  commentary and footnotes must not be put into units — put them nowhere, or into metadata.
* **Words are derived**, not stored: whitespace tokens of the unit text, layout separators removed,
  punctuation kept attached in the display token. Stable ID = `<unit_id>.w<n>`; stable as long as the
  unit text does not change. Normalized comparison keys come from `normalize_word`
  (`NORMALIZATION_VERSION` is reported by `/api/info`).
* **Variants** reference word IDs of the base text; they are informational (the base text is what
  is recited).
* Unit IDs must be unique within a text. The loader validates structure and refuses empty units.
* Designed for hundreds of texts: one file per text, loaded at start-up (a 2,400-word text loads in
  milliseconds); a SQLite index is a later optimisation if the library grows to thousands of files.
