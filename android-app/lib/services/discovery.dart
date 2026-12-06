import 'package:nsd/nsd.dart';
class DiscoveryService {
  Discovery? _discovery;
  Future<void> start(void Function(String) onAddress) async {
    _discovery=await startDiscovery('_airelayhub._tcp',ipLookupType:IpLookupType.any);
    _discovery!.addServiceListener((service,status){
      if(status!=ServiceStatus.found||service.port==null)return;
      final addresses=service.addresses;
      final host=(addresses!=null&&addresses.isNotEmpty)?addresses.first.address:service.host;
      if(host!=null&&host.isNotEmpty){final value=host.contains(':')?'[$host]':host;onAddress('http://$value:${service.port}');}
    });
  }
  Future<void> stop() async {if(_discovery!=null){await stopDiscovery(_discovery!);_discovery=null;}}
}
