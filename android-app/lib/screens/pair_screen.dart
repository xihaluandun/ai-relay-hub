import '../l10n/relay_l10n.dart';
import 'package:flutter/material.dart';
import 'package:mobile_scanner/mobile_scanner.dart';
import '../services/hub_client.dart';
import '../services/discovery.dart';

class PairScreen extends StatefulWidget {
  final HubClient hub;
  const PairScreen({super.key,required this.hub});
  @override State<PairScreen> createState()=>_PairScreenState();
}
class _PairScreenState extends State<PairScreen> {
  final address=TextEditingController(),code=TextEditingController();
  bool busy=false;String error='';final discovery=DiscoveryService();
  @override void initState(){super.initState();discovery.start((value){if(mounted&&address.text.isEmpty)setState(()=>address.text=value);}).catchError((_){ });}
  @override void dispose(){discovery.stop();address.dispose();code.dispose();super.dispose();}
  Future<void> submit() async {setState((){busy=true;error='';});try{await widget.hub.pair(address.text,code.text);}catch(_){if(mounted)setState(()=>error='连接或配对失败，请检查地址和配对码');}finally{if(mounted)setState(()=>busy=false);}}
  Future<void> scan() async {
    final value=await Navigator.of(context).push<String>(MaterialPageRoute(builder:(_)=>const ScannerScreen()));
    if(value==null)return;
    final u=Uri.tryParse(value);if(u==null||!['http','https'].contains(u.scheme)||u.host.isEmpty||u.queryParameters['code']==null){setState(()=>error='二维码格式不正确');return;}
    address.text=u.replace(path:'',query:'',fragment:'').toString();code.text=u.queryParameters['code']!;
  }
  @override Widget build(BuildContext context)=>Scaffold(body:Center(child:SingleChildScrollView(child:ConstrainedBox(constraints:const BoxConstraints(maxWidth:440),child:Padding(padding:const EdgeInsets.all(24),child:Column(mainAxisSize:MainAxisSize.min,crossAxisAlignment:CrossAxisAlignment.stretch,children:[const Align(alignment:Alignment.centerRight,child:LanguagePicker()),const Icon(Icons.hub_outlined,size:56,color:Colors.cyanAccent),const SizedBox(height:16),Text('灵枢台 · AI Relay Hub',textAlign:TextAlign.center,style:Theme.of(context).textTheme.headlineSmall),const SizedBox(height:20),TextField(controller:address,decoration:InputDecoration(labelText:tr('电脑连接地址'),hintText:tr('http://主机:端口'))),const SizedBox(height:12),TextField(controller:code,keyboardType:TextInputType.number,maxLength:6,decoration:InputDecoration(labelText:tr('6 位配对码'))),if(error.isNotEmpty)Text(tr(error),style:const TextStyle(color:Colors.orangeAccent)),FilledButton(onPressed:busy?null:submit,child:Text(tr(busy?'正在连接…':'配对连接'))),TextButton.icon(onPressed:scan,icon:const Icon(Icons.qr_code_scanner),label:Text(tr('扫描配对二维码')))]))))));
}
class ScannerScreen extends StatefulWidget {
  const ScannerScreen({super.key});
  @override State<ScannerScreen> createState()=>_ScannerScreenState();
}
class _ScannerScreenState extends State<ScannerScreen> {
  bool found=false;
  @override Widget build(BuildContext context)=>Scaffold(appBar:AppBar(title:Text(tr('扫描配对码'))),body:MobileScanner(onDetect:(capture){if(found)return;for(final barcode in capture.barcodes){final value=barcode.rawValue;if(value!=null){found=true;Navigator.of(context).pop(value);break;}}}));
}
