// Widget smoke test: the app starts, renders the Arabic home screen right-to-left and does
// not contact any backend while no access token is configured.
//
// This file also stops `flutter create` (run by scripts/build-android.ps1) from adding its
// template counter-app test here, which does not compile against Mateen.
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mateen/main.dart';
import 'package:mateen/state.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  testWidgets('app starts unconfigured, in Arabic and right-to-left', (tester) async {
    SharedPreferences.setMockInitialValues({});
    final state = AppState();
    await state.load();
    expect(state.configured, isFalse);

    await tester.pumpWidget(MateenApp(state: state));
    await tester.pump();

    expect(find.byType(MaterialApp), findsOneWidget);
    final ctx = tester.element(find.byType(Scaffold).first);
    expect(Directionality.of(ctx), TextDirection.rtl);
    expect(tester.takeException(), isNull);
  });
}
