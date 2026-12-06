import 'dart:async';
import 'dart:convert';
import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;
import 'package:web_socket_channel/web_socket_channel.dart';
import 'auth_storage.dart';
import 'notify_service.dart';
import 'voice_service.dart';

class HubClient extends ChangeNotifier {
  String base = '', lan = '', token = '', deviceId = '', remote = '';
  final NotifyService notifications=NotifyService();final VoiceService voice=VoiceService();
  String status = '未连接';
  WebSocketChannel? _channel;
  StreamSubscription<dynamic>? _subscription;
  Timer? _retry;
  int _delay = 1;
  bool _closed = false;
  final List<Map<String, dynamic>> live = [];
  final Map<String, Map<String, dynamic>> queues = {};
  final Map<String, Map<String, dynamic>> pending = {};

  Future<void> restore() async {
    final saved = await AuthStorage.load();
    lan=saved['lan']!;base = lan; token = saved['token']!; deviceId = saved['device_id']!; remote = saved['remote']!;
    try{await notifications.initialize((id,decision){status='请打开对应会话查看并处理审批';notifyListeners();});await voice.load();}catch(_){}
    if (base.isNotEmpty && token.isNotEmpty) { connect(); }
  }
  bool get paired => token.isNotEmpty && base.isNotEmpty;
  Uri uri(String path, [Map<String, String>? params]) {
    final root = Uri.parse(base);
    return root.replace(path: path, queryParameters: params);
  }
  Future<void> pair(String address, String code) async {
    final u = Uri.parse(address.trim());
    if (!['http', 'https'].contains(u.scheme) || u.host.isEmpty || u.userInfo.isNotEmpty) { throw StateError('连接地址无效'); }
    base = u.replace(path: '', query: '', fragment: '').toString().replaceAll(RegExp(r'/$'), '');lan=base;
    final r = await http.post(uri('/api/auth/pair'), headers: {'Content-Type':'application/json'}, body: jsonEncode({'pairing_code':code.trim(), 'device_name':'Android'})).timeout(const Duration(seconds: 8));
    if (r.statusCode != 200) { throw StateError('配对失败，请检查配对码'); }
    final body = jsonDecode(r.body) as Map<String, dynamic>;
    token = body['token'] as String; deviceId = body['device_id'] as String;
    await AuthStorage.save({'token':token,'device_id':deviceId,'lan':base,'remote':remote});
    _closed = false; connect(); notifyListeners();
  }
  Future<dynamic> get(String path, [Map<String,String>? query]) async {
    final r = await http.get(uri(path, query), headers: {'Authorization':'Bearer $token'}).timeout(const Duration(seconds: 12));
    if (r.statusCode != 200) { throw StateError('请求失败 (${r.statusCode})'); }
    return jsonDecode(utf8.decode(r.bodyBytes));
  }
  Future<dynamic> post(String path, Map<String, dynamic> body) async {
    final r = await http.post(uri(path), headers: {'Authorization':'Bearer $token','Content-Type':'application/json'}, body: jsonEncode(body)).timeout(const Duration(seconds: 12));
    if (r.statusCode != 200) { throw StateError('请求失败 (${r.statusCode})'); }
    return jsonDecode(utf8.decode(r.bodyBytes));
  }
  Future<dynamic> patch(String path,Map<String,dynamic> body) async {
    final r=await http.patch(uri(path),headers:{'Authorization':'Bearer $token','Content-Type':'application/json'},body:jsonEncode(body)).timeout(const Duration(seconds:12));
    if(r.statusCode!=200)throw StateError('请求失败');return jsonDecode(utf8.decode(r.bodyBytes));
  }
  Future<dynamic> delete(String path) async {
    final r=await http.delete(uri(path),headers:{'Authorization':'Bearer $token'}).timeout(const Duration(seconds:12));
    if(r.statusCode!=200)throw StateError('请求失败');return jsonDecode(utf8.decode(r.bodyBytes));
  }
  Future<void> connect() async {
    if (_closed || !paired) { return; }
    _retry?.cancel(); status='连接中'; notifyListeners();
    try {
      final local = Uri.parse(base);
      final ws = local.replace(scheme: local.scheme == 'https' ? 'wss' : 'ws', path:'/ws',queryParameters:{'token':token});
      final channel = WebSocketChannel.connect(ws);
      await channel.ready.timeout(const Duration(seconds: 8));
      _channel=channel; _delay=1; status='已连接'; notifyListeners();
      _subscription=channel.stream.listen((data) {
        try {
          final e = Map<String,dynamic>.from(jsonDecode(data as String) as Map);
          if (e['type']=='queue_update') { queues[e['request_id'].toString()]=e; }
          if (e['type']=='queue_cancelled' || e['type']=='reply_ack') { queues.remove(e['request_id'].toString()); }
          if(e['type']=='queue_cancelled'||(e['type']=='reply_ack'&&e['code']!='DRAFT_CONFLICT')){pending.remove(e['request_id'].toString());}
          live.add(e);if(e['type']=='message_received'||e['type']=='approval_request'){notifications.event(e);voice.speak((e['source_app']??'AI').toString());}notifyListeners();
        } catch (_) { /* Ignore malformed events. */ }
      }, onDone:_disconnected, onError:(_)=>_disconnected());
      try {
        final data=await get('/api/remote-address') as Map<String,dynamic>;
        final address=data['url'];
        if (address is String && Uri.tryParse(address)?.scheme=='https') { remote=address; await AuthStorage.save({'remote':remote}); }
      } catch (_) { /* Remote address is optional. */ }
    } catch (_) { if(base==lan&&remote.isNotEmpty&&Uri.tryParse(remote)?.scheme=='https'){base=remote;}else if(base!=lan&&lan.isNotEmpty){base=lan;} _disconnected(); }
  }
  void _disconnected() {
    if (_closed) { return; }
    status='连接中断'; notifyListeners();
    _retry?.cancel(); _retry=Timer(Duration(seconds:_delay),connect); _delay=(_delay*2).clamp(1,30);
  }
  void send(Map<String,dynamic> value) {
    if (_channel == null || status!='已连接') { throw StateError('尚未连接'); }
    if(value['type']=='send_reply'&&value['request_id']!=null){pending[value['request_id'].toString()]=Map<String,dynamic>.from(value);}
    _channel!.sink.add(jsonEncode(value));
  }
  Future<void> unpair() async { _closed=true; _retry?.cancel(); await _subscription?.cancel(); await _channel?.sink.close(); await AuthStorage.clear(); token=''; base=''; notifyListeners(); }
  @override void dispose() { _closed=true; _retry?.cancel(); _subscription?.cancel(); _channel?.sink.close(); super.dispose(); }
}
