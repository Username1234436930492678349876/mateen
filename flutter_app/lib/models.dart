/// Plain data classes mirroring the backend JSON (see docs/API.md).
class MatnSummary {
  final String id;
  final String title;
  final String? author;
  final String? subject;
  final String? form;
  final int wordCount;
  final String? verification;
  final bool userImported;

  MatnSummary.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        title = (j['title_ar'] ?? j['id']) as String,
        author = j['author_ar'] as String?,
        subject = j['subject_ar'] as String?,
        form = j['form'] as String?,
        wordCount = (j['word_count'] ?? 0) as int,
        verification = j['verification'] as String?,
        userImported = (j['user_imported'] ?? false) as bool;
}

class MWord {
  final String id;
  final int index;
  final String display;
  final int? hemistich;
  final String unitId;
  MWord(this.id, this.index, this.display, this.hemistich, this.unitId);
}

class MUnit {
  final String id;
  final String type;
  final int? number;
  final List<MWord> words;
  MUnit(this.id, this.type, this.number, this.words);
  bool get isVerse => type == 'verse';
}

class MSection {
  final String id;
  final String? title;
  final List<MUnit> units;
  MSection(this.id, this.title, this.units);
}

class MChapter {
  final String id;
  final String? title;
  final List<MSection> sections;
  MChapter(this.id, this.title, this.sections);
}

class MatnDetail {
  final String id;
  final String title;
  final Map<String, dynamic> meta;
  final List<MChapter> chapters;
  final List<MWord> words;

  MatnDetail(this.id, this.title, this.meta, this.chapters, this.words);

  factory MatnDetail.fromJson(Map<String, dynamic> j) {
    final words = <MWord>[];
    final chapters = <MChapter>[];
    for (final ch in (j['chapters'] as List)) {
      final secs = <MSection>[];
      for (final s in (ch['sections'] as List)) {
        final units = <MUnit>[];
        for (final u in (s['units'] as List)) {
          final ws = <MWord>[];
          for (final w in (u['words'] as List)) {
            final mw = MWord(w['id'] as String, w['i'] as int, w['d'] as String, w['h'] as int?, u['id'] as String);
            ws.add(mw);
            words.add(mw);
          }
          units.add(MUnit(u['id'] as String, (u['type'] ?? 'paragraph') as String, u['number'] as int?, ws));
        }
        secs.add(MSection(s['id'] as String, s['title_ar'] as String?, units));
      }
      chapters.add(MChapter(ch['id'] as String, ch['title_ar'] as String?, secs));
    }
    return MatnDetail(j['id'] as String, (j['title_ar'] ?? j['id']) as String, j, chapters, words);
  }

  Map<String, dynamic> get verification => (meta['verification'] as Map?)?.cast<String, dynamic>() ?? {};
  List<dynamic> get sources => (meta['sources'] as List?) ?? const [];
}

/// One word of a live recitation passage, as sent in the "ready" message.
class PWord {
  final int i;
  final String id;
  final String display;
  final String unitId;
  final int? hemistich;
  PWord.fromJson(Map<String, dynamic> j)
      : i = j['i'] as int,
        id = j['id'] as String,
        display = j['d'] as String,
        unitId = j['u'] as String,
        hemistich = j['h'] as int?;
}

/// Per-word recitation state ("hidden", "correct", "pending", "incorrect", "skipped",
/// "uncertain", "hinted", "self_corrected").
class WState {
  final String s;
  final bool provisional;
  final String? heard;
  final String? err;
  final String? unc;
  final double? prob;
  const WState(this.s, {this.provisional = false, this.heard, this.err, this.unc, this.prob});
  factory WState.fromJson(Map<String, dynamic> j) => WState(
        j['s'] as String,
        provisional: (j['p'] ?? false) as bool,
        heard: j['heard'] as String?,
        err: j['err'] as String?,
        unc: j['unc'] as String?,
        prob: (j['prob'] as num?)?.toDouble(),
      );
  static const hidden = WState('hidden');
}
