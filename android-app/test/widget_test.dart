import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:ai_relay_hub/l10n/relay_l10n.dart';
import 'package:ai_relay_hub/theme/relay_theme.dart';
import 'package:ai_relay_hub/screens/home_shell.dart';
import 'package:ai_relay_hub/services/hub_client.dart';
class FixtureHub extends HubClient {
  FixtureHub(){status='已连接';}
  @override bool get paired=>true;
  @override Future<dynamic> get(String path,[Map<String,String>? query]) async {
    if(path=='/api/history/sessions')return [{'id':'fixture','source_app':'gemini','session_id':'sample','title':'示例会话','native_group':'示例项目','unread':0}];
    if(path=='/api/collections')return [];
    if(path=='/api/ui-preferences')return {'merge_chatgpt_codex':true};
    if(path=='/api/history/messages')return [{'event_id':'m','markdown_text':'模拟消息','direction':'incoming'}];
    return [];
  }
}
void main(){
 setUp((){RelayLanguage.instance.preference='zh-CN';});
 test('deep space theme',(){final theme=relayTheme();expect(theme.scaffoldBackgroundColor,const Color(0xff070b14));});
 testWidgets('tablet layout loads and opens fixture session',(tester) async {
   tester.view.physicalSize=const Size(1024,768);tester.view.devicePixelRatio=1;
   addTearDown(tester.view.resetPhysicalSize);addTearDown(tester.view.resetDevicePixelRatio);
   final hub=FixtureHub();await tester.pumpWidget(MaterialApp(theme:relayTheme(),home:HomeShell(hub:hub)));await tester.pumpAndSettle();
   expect(find.text('AI 工具大厅'),findsOneWidget);expect(find.text('选择一个会话'),findsOneWidget);
   await tester.tap(find.text('gemini'));await tester.pumpAndSettle();await tester.tap(find.text('示例会话'));await tester.pumpAndSettle();
   expect(find.text('模拟消息'),findsOneWidget);await tester.pumpWidget(const SizedBox());hub.dispose();
 });
}
