import 'dart:convert';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import '../l10n/relay_l10n.dart';
class NotifyService {
 final _plugin=FlutterLocalNotificationsPlugin();bool ready=false;
 Future<void> initialize(void Function(String,String) onDecision) async {
  const settings=InitializationSettings(android:AndroidInitializationSettings('ic_launcher'));
  await _plugin.initialize(settings:settings,onDidReceiveNotificationResponse:(response){
   if(response.actionId!='review'||response.payload==null)return;
   try{final data=jsonDecode(response.payload!) as Map<String,dynamic>;final id=data['event_id'];if(id is String)onDecision(id,response.actionId!);}catch(_){}
  });
  await _plugin.resolvePlatformSpecificImplementation<AndroidFlutterLocalNotificationsPlugin>()?.requestNotificationsPermission();
  ready=true;
 }
 Future<void> event(Map<String,dynamic> event) async {
  if(!ready)return;final approval=event['type']=='approval_request';
  final details=AndroidNotificationDetails('relay_events',tr('AI Relay 通知'),importance:Importance.high,priority:Priority.high,actions:approval?[AndroidNotificationAction('review',tr('查看审批'),showsUserInterface:true)]:null);
  await _plugin.show(id:DateTime.now().millisecondsSinceEpoch.remainder(2147483647),title:'AI Relay Hub',body:tr(approval?'有审批等待处理':'有新消息'),payload:approval?jsonEncode({'event_id':event['event_id']}):null,notificationDetails:NotificationDetails(android:details));
 }
}
