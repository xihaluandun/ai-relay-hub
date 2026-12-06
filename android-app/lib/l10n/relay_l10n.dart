import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'dart:convert';
import 'package:shared_preferences/shared_preferences.dart';

import 'en.dart';
export 'en.dart';
export 'zh.dart';

class RelayLanguage extends ChangeNotifier {
 static final RelayLanguage instance=RelayLanguage._(); RelayLanguage._();
 String preference='auto'; List<String> available=['zh-CN','en-US'];Map<String,String> words={};String wordsLocale='';
 String get locale {if(preference!='auto')return preference;final system=WidgetsBinding.instance.platformDispatcher.locale;final exact=system.toLanguageTag();if(available.contains(exact))return exact;return available.where((x)=>x.toLowerCase().startsWith('${system.languageCode.toLowerCase()}-')).firstOrNull??'en-US';}
 Future<void> _loadWords() async {wordsLocale=locale;try{final text=await rootBundle.loadString('lib/l10n/locales/$locale.json');words=Map<String,String>.from(jsonDecode(text) as Map);}catch(_){words=locale=='en-US'?english:{};}}
 Future<void> load() async {try{final manifest=await AssetManifest.loadFromAssetBundle(rootBundle);final found=manifest.listAssets().where((x)=>x.startsWith('lib/l10n/locales/')&&x.endsWith('.json')).map((x)=>x.split('/').last.replaceFirst('.json','')).toList();if(found.isNotEmpty)available=found;}catch(_){}final prefs=await SharedPreferences.getInstance();preference=prefs.getString('relay_language')??'auto';await _loadWords();notifyListeners();}
 Future<void> set(String value) async {preference=value;await _loadWords();notifyListeners();final prefs=await SharedPreferences.getInstance();await prefs.setString('relay_language',value);}
}
String tr(String text){final language=RelayLanguage.instance;return (language.wordsLocale==language.locale?language.words[text]:null)??(language.locale=='en-US'?english[text]:null)??text;}
class LanguagePicker extends StatelessWidget {
 const LanguagePicker({super.key});
 @override Widget build(BuildContext context)=>PopupMenuButton<String>(tooltip:tr('语言'),icon:const Icon(Icons.language),onSelected:RelayLanguage.instance.set,itemBuilder:(_)=>[PopupMenuItem(value:'auto',child:Text(tr('自动'))),for(final code in RelayLanguage.instance.available)PopupMenuItem(value:code,child:Text(code=='zh-CN'?'简体中文':code=='en-US'?'English':code))]);
}
