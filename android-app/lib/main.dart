import 'package:flutter/material.dart';
import 'services/hub_client.dart';
import 'l10n/relay_l10n.dart';
import 'screens/pair_screen.dart';
import 'screens/home_shell.dart';
import 'theme/relay_theme.dart';

void main(){WidgetsFlutterBinding.ensureInitialized();runApp(const RelayApp());}
class RelayApp extends StatefulWidget {const RelayApp({super.key});@override State<RelayApp> createState()=>_RelayAppState();}
class _RelayAppState extends State<RelayApp>{late final HubClient hub;bool ready=false;
 @override void initState(){super.initState();hub=HubClient()..addListener(changed);RelayLanguage.instance.load();hub.restore().whenComplete((){if(mounted)setState(()=>ready=true);});}
 void changed(){if(mounted)setState((){});}
 @override void dispose(){hub.removeListener(changed);hub.dispose();super.dispose();}
 @override Widget build(BuildContext context)=>AnimatedBuilder(animation:RelayLanguage.instance,builder:(context,_)=>MaterialApp(key:ValueKey(RelayLanguage.instance.locale),title:'灵枢台 (AI Relay Hub)',theme:relayTheme(),debugShowCheckedModeBanner:false,home:!ready?const Scaffold(body:Center(child:CircularProgressIndicator())):hub.paired?HomeShell(hub:hub):PairScreen(hub:hub)));
}
