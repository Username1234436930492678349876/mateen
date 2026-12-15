import 'package:flutter_test/flutter_test.dart';
import 'package:mateen/models.dart';
import 'package:mateen/theme.dart';

void main() {
  test('MatnDetail parses backend structure and keeps display text intact', () {
    final j = {
      'id': 'risala_jamia',
      'title_ar': 'الرسالة الجامعة',
      'verification': {'status': 'partial'},
      'chapters': [
        {
          'id': 'intro', 'title_ar': 'المقدمة',
          'sections': [
            {
              'id': 'intro.s1', 'title_ar': null,
              'units': [
                {
                  'id': 'intro.u1', 'type': 'paragraph', 'number': null,
                  'words': [
                    {'id': 'intro.u1.w1', 'i': 0, 'd': 'وبعدُ،', 'h': null},
                    {'id': 'intro.u1.w2', 'i': 1, 'd': 'فهذه', 'h': null},
                  ],
                },
              ],
            },
          ],
        },
      ],
    };
    final m = MatnDetail.fromJson(j);
    expect(m.words.length, 2);
    expect(m.words.first.display, 'وبعدُ،');
    expect(m.verification['status'], 'partial');
  });

  test('stripTashkeel removes diacritics only (display helper)', () {
    expect(stripTashkeel('وَبَعْدُ'), 'وبعد');
    expect(stripTashkeel('الرَّحْمٰنِ'), 'الرحمن');
  });

  test('WState parses update entries', () {
    final s = WState.fromJson({'i': 3, 's': 'incorrect', 'p': false, 'heard': 'مفصلة', 'err': 'substitution'});
    expect(s.s, 'incorrect');
    expect(s.err, 'substitution');
  });
}
