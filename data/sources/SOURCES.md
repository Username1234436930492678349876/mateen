# Text sources, verification and rights

Nothing in `data/matn/` was written, completed, paraphrased or corrected by a language model.
Every word was copied from a retrievable source listed here. `backend/tools/build_matn_data.py`
regenerates the JSON files from these sources.

## الرسالة الجامعة والتذكرة النافعة — الحبيب أحمد بن زين الحبشي (ت 1144هـ)

**Status: PARTIAL — 31 words verified (opening of the author's introduction only).**

| Unit | Text | Evidence |
|---|---|---|
| `intro.u1` | وبعدُ، فهذه مسائل مختصرة من بعض كتب حجة الإسلام الغزالي غالبًا، من عرفها وعمل بها نرجو له من الله أن يكون من أهل العلم ظاهرًا وباطنًا، وبالله التوفيق. | Quoted as matn (separately from the commentary) in lesson 1 of the «الرسالة الجامعة» series on alhabibumar.com. The core sentence is also quoted by the Dar al-Minhaj product page (1435 AH edition, ISBN 9789953541136) and by Goodreads. |
| `intro.u2` | أركان الإسلام خمسة: | Same lesson page (matn heading that follows the introduction). Marked `truncated`. |

**Why so little?** In the Claude Chat build environment:

* the text is not in the OpenITI corpus (checked the `1150AH` repository, where an author who died in 1144 AH would be);
* the web-fetch tool refuses to copy long passages verbatim, and Hugging Face / most websites were not reachable from the shell;
* search-result snippets are fragmentary and mostly commentary.

Reconstructing the rest from memory or from fragments would break the project's authenticity
rule, so it was not attempted. **To recite beyond the opening, import your own edition**
(web client → استيراد نص, or the app's Import screen). An imported text is labelled
"user-provided" and is used exactly as pasted.

**Recorded variants** (see `variants` in `risala_jamia.json`): punctuation/tanween placement
(«غالبًا، من» vs «غالباً. من»), and the publisher blurb quoting the sentence without «وبعدُ، فـ».

**Rights:** the author died in 1144 AH / 1732 CE, so the text itself is in the public domain.
No modern editor's tashkeel, headings, footnotes or commentary are included. Modern printed editions
(e.g. Dar al-Minhaj, Islamosaic's *The Encompassing Epistle*, 2016) are copyrighted and were not copied.

**Recommended next step:** obtain a public-domain or openly licensed full edition (an early
lithograph or a permissively licensed transcription), transcribe it, and verify it against at
least one printed edition before marking it `verified`.

## المنظومة البيقونية — البيقوني (ت نحو 1080هـ)

* Base text: OpenITI `1080IbnMuhammadBayquniDimashqi.ManzumaBayquniyya.Shamela0008567-ara1`
  (Shamela 8567; دار المغني، ط1، 1420هـ/1999م), 34 verses, repository https://github.com/OpenITI/1100AH.
* Collated word-by-word against `...JK010967-ara1`. Variants recorded: v2 «وحده» / «وعده»,
  v15 «زكن» / «وكن».
* Status: `digital-source` — copied verbatim, not yet checked against print by a human.

## متن سفينة النجاة — سالم بن سمير الحضرمي (ت 1271هـ)

* Source: OpenITI `1271SalimHadrami.MatnSafinatNaja.ShamAY0037367-ara1` (Shamela repository text),
  https://github.com/OpenITI/1275AH. Publisher not given in the source metadata.
* The source file continues with «سفينة الصلاة» by a different author; the text was cut after
  «…وجميع المسلمين آمين».
* Source typing issues kept as-is (not silently corrected): words joined without spaces such as
  «لاإله إلاالله», «الذكروالأنثى». The aligner tolerates split/joined writing.
* Sections are groups of 10 paragraphs for navigation only — not authorial divisions.
* Status: `digital-source`.

## OpenITI licence

OpenITI releases are published on Zenodo (DOI 10.5281/zenodo.3082463) under
**CC BY-NC-SA 4.0** (checked 2026-12-15). The underlying pre-modern works are public domain; the
digital transcriptions carry this licence. Attribution is given here and in each JSON file.
**Non-commercial**: re-evaluate before any commercial release (see ROADMAP.md).

## Other requested mutun — status

| Text | Status |
|---|---|
| الأربعون النووية | Found in OpenITI (`0700AH/.../0676Nawawi.ArbacunaNawawiyya.Sham19Y0147927-ara2`), but this edition interleaves the editor's introduction, Ibn Rajab's additions and takhrīj notes. Needs careful separation of the author's text — not included yet. |
| الورقات | Found in OpenITI (`0500AH`, two witnesses: Shamela0006297, JK000308). Not processed yet. |
| ألفية ابن مالك | Found in OpenITI (`0675AH/.../0672IbnMalik.Alfiyya.Shamela0008522-ara1`). Not processed yet. |
| متن الآجرومية، تحفة الأطفال، المقدمة الجزرية، متن أبي شجاع | Not found by a quick filename search of OpenITI 0600AH, 0725AH, 0850AH and 1200AH. The search used transliterated names and may have missed files catalogued under other titles — worth a second look. |
| الرسالة المعاونة (الحداد، ت 1132هـ) | Not found by filename search in OpenITI 1150AH. |

## Fonts

Amiri (SIL OFL 1.1, © The Amiri Project Authors) and Noto Sans Arabic (SIL OFL 1.1, © The Noto
Project Authors), taken from the google/fonts repository. Licence texts are next to the font files.
