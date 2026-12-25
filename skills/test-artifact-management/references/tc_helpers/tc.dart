/// TC ID helper for Dart `test` and Flutter `flutter_test`.
///
/// Dart's `test()` runs the body inside a callback and does not expose the
/// currently-running test name to the body. We solve this by wrapping
/// `test()` and `testWidgets()` so the TC IDs are recorded at registration
/// time (keyed by the test file and the full name of the test).
///
/// Use `tcGroup` (not plain `group`), so that the helper knows the full name of
/// a test, for example "Auth login success".
///
/// Usage (pure Dart / dart test):
/// ```dart
/// import 'tc.dart';
///
/// void main() {
///   tcGroup('Auth', () {
///     tcTest(['TC-SY-001'], 'login success', () {
///       // ... assertions
///     });
///   });
/// }
/// ```
///
/// Usage (Flutter widget tests):
/// ```dart
/// import 'package:flutter_test/flutter_test.dart';
/// import 'tc.dart';
///
/// void main() {
///   tcTestWidgets(['TC-SY-001'], 'login form renders', (tester) async {
///     // ... pump + expect
///   });
/// }
/// ```
///
/// Sidecar path: `test/results/tc-map.jsonl` in the folder of the unit
/// (override via TC_SIDECAR env).
/// The Makefile `test` target truncates the sidecar before each run.

import 'dart:convert';
import 'dart:io';

import 'package:test/test.dart';

/// The file that gen_report.py reads. A relative path starts in the folder of
/// the unit. That is the nearest folder that has test/.report-config.json, going
/// up from the current folder. If there is none, it starts in the current folder.
String _sidecarPath() {
  var path = Platform.environment['TC_SIDECAR'] ?? '';
  if (path.isEmpty) path = 'test/results/tc-map.jsonl';
  if (File(path).isAbsolute) return path;
  for (var folder = Directory.current; ; folder = folder.parent) {
    if (File('${folder.path}/test/.report-config.json').existsSync()) {
      return '${folder.path}/$path';
    }
    if (folder.path == folder.parent.path) return path;
  }
}

/// The names of the groups around the test that is being registered.
final _groups = <String>[];

/// Writes the link of the test that has this description in the current groups.
void _record(String description, List<String> ids) {
  if (ids.isEmpty) return;
  final strict = const ['1', 'true', 'yes']
      .contains((Platform.environment['TC_SIDECAR_STRICT'] ?? '').toLowerCase());
  // Only the stack trace tells which test file this is. It has a URI, in which
  // a blank is %20.
  final uri = RegExp(r'file:\S+_test\.dart(?=:\d)').firstMatch('${StackTrace.current}');
  if (uri == null) {
    final message = '$ids is not linked to "$description": it is not in a file *_test.dart';
    if (strict) throw StateError(message);
    stderr.writeln(message);
    return;
  }
  final root = Directory.current.path;
  var file = Uri.parse(uri[0]!).toFilePath();
  if (file.startsWith(root + Platform.pathSeparator)) file = file.substring(root.length + 1);
  final test = '$file::${[..._groups, description].join(' ')}';
  final line = jsonEncode({'test': test, 'root': root, 'tc_ids': ids});
  try {
    final sidecar = File(_sidecarPath());
    sidecar.parent.createSync(recursive: true);
    // Test files run at the same time. With `FileMode.append`, one overwrites
    // the lines of another. With `>>` of the shell, each line stays whole.
    final append = Process.runSync('sh',
        ['-c', r'printf "%s\n" "$1" >> "$2"', 'sh', line, sidecar.path]);
    if (append.exitCode != 0) {
      throw FileSystemException('${append.stderr}', sidecar.path);
    }
  } catch (e) {
    if (strict) rethrow;
    // best-effort fallback (default)
  }
}

/// junitreport writes a skipped test without a reason as passed, and its case
/// would count as passed too.
dynamic _withReason(dynamic skip) => skip == true ? 'no reason given' : skip;

/// Wrapper around `group()` that keeps its name for the tests in it. In Flutter,
/// a group takes only `skip` and `retry`.
void tcGroup(
  String description,
  void Function() body, {
  String? testOn,
  Timeout? timeout,
  dynamic skip,
  dynamic tags,
  Map<String, dynamic>? onPlatform,
  int? retry,
}) {
  void inside() {
    _groups.add(description);
    try {
      return body();
    } finally {
      _groups.removeLast();
    }
  }

  // Pass on only what is set, because `group` of Flutter does not know the other options.
  Function.apply(group, [description, inside], {
    if (testOn != null) #testOn: testOn,
    if (timeout != null) #timeout: timeout,
    if (skip != null) #skip: _withReason(skip),
    if (tags != null) #tags: tags,
    if (onPlatform != null) #onPlatform: onPlatform,
    if (retry != null) #retry: retry,
  });
}

/// Wrapper around `test()` that links the test to one or more TC IDs.
void tcTest(
  List<String> tcIds,
  String description,
  dynamic Function() body, {
  Timeout? timeout,
  dynamic skip,
  dynamic tags,
  Map<String, dynamic>? onPlatform,
  int? retry,
}) {
  _record(description, tcIds);
  test(description, body,
      timeout: timeout,
      skip: _withReason(skip),
      tags: tags,
      onPlatform: onPlatform,
      retry: retry);
}

/// Flutter-only wrapper around `testWidgets`. In a Flutter project, remove the
/// `//` below, and at the top import `package:flutter_test/flutter_test.dart`
/// instead of `package:test/test.dart`.
//
// void tcTestWidgets(
//   List<String> tcIds,
//   String description,
//   WidgetTesterCallback body, {
//   bool? skip,
//   Timeout? timeout,
//   Duration? initialTimeout,
//   bool semanticsEnabled = true,
//   TestVariant<Object?> variant = const DefaultTestVariant(),
//   dynamic tags,
// }) {
//   // `testWidgets` does not take a reason for `skip`, `test` does.
//   if (skip == true) return tcTest(tcIds, description, () {}, skip: true, tags: tags);
//   for (final value in variant.values) {
//     final name = variant.describeValue(value);
//     _record(name.isEmpty ? description : '$description (variant: $name)', tcIds);
//   }
//   testWidgets(description, body,
//       timeout: timeout,
//       semanticsEnabled: semanticsEnabled,
//       variant: variant,
//       tags: tags);
// }
