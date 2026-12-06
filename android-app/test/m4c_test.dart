import 'package:flutter_test/flutter_test.dart';
import 'package:ai_relay_hub/l10n/relay_l10n.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:ai_relay_hub/models/display_group.dart';
import 'package:ai_relay_hub/widgets/sci_fi_folder.dart';
void main(){
 TestWidgetsFlutterBinding.ensureInitialized();
 test('language preference persists',() async {SharedPreferences.setMockInitialValues({});await RelayLanguage.instance.set('en-US');RelayLanguage.instance.preference='auto';await RelayLanguage.instance.load();expect(RelayLanguage.instance.available,containsAll(['zh-CN','en-US']));expect(RelayLanguage.instance.preference,'en-US');expect(tr('配对连接'),'Connect and pair');RelayLanguage.instance.preference='zh-CN';});
 test('language keys and English voice template',(){expect(chinese.keys.toSet(),english.keys.toSet());RelayLanguage.instance.preference='en-US';expect(tr('指挥官，{app} 已完成任务，请检阅！'), 'Commander, {app} has finished the task.');RelayLanguage.instance.preference='zh-CN';});
 test('merged labels preserve distinct origins and switch',(){expect(displayGroup('codex'), 'ChatGPT / Codex');expect(displayGroup('chatgpt'),'ChatGPT / Codex');expect(displayGroup('codex',merge:false),'codex');expect(sourceLabel('codex'),'Codex 本地');expect(FilePickerViewMode.values.length,4);});
}
