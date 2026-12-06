import 'package:flutter_tts/flutter_tts.dart';
import '../l10n/relay_l10n.dart';
import 'package:shared_preferences/shared_preferences.dart';
class VoiceService {
 final FlutterTts _tts=FlutterTts();bool enabled=false;String style='bridge',template='';
 Future<void> load() async{final p=await SharedPreferences.getInstance();enabled=p.getBool('voice_enabled')??false;style=p.getString('voice_style')??'bridge';template=p.getString('voice_template')??'';await _tts.setLanguage(RelayLanguage.instance.locale);}
 Future<void> save() async{final p=await SharedPreferences.getInstance();await p.setBool('voice_enabled',enabled);await p.setString('voice_style',style);await p.setString('voice_template',template);}
 Future<void> speak(String app,{bool preview=false}) async{if(!enabled&&!preview)return;final text=style=='custom'?template:style=='fun'?'报告老板，{app} 有新消息！':style=='brief'?'{app} 有新消息。':'指挥官，{app} 已完成任务，请检阅！';await _tts.setLanguage(RelayLanguage.instance.locale);await _tts.speak(tr(text).replaceAll('{app}',app).replaceAll('{event}','新消息'));}
 Future<void> stop()=>_tts.stop();
}
