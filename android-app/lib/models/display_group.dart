import '../l10n/relay_l10n.dart';
String displayGroup(String source, {bool merge = true}) {
  final key = source.toLowerCase().replaceAll(RegExp(r'[\s._-]+'), '');
  return merge && (key == 'codex' || key == 'chatgpt') ? 'ChatGPT / Codex' : source;
}
String sourceLabel(String source) => switch (source.toLowerCase()) {
  'codex' => tr('Codex 本地'), 'chatgpt' => tr('ChatGPT 网页'), _ => source,
};
