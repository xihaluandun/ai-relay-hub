import ipaddress, socket
import psutil
from zeroconf import ServiceInfo, Zeroconf

def addresses():
    result = []
    for name, values in psutil.net_if_addrs().items():
        for val in values:
            if val.family != socket.AF_INET: continue
            ip = ipaddress.ip_address(val.address)
            if ip.is_loopback or ip.is_link_local or ip in ipaddress.ip_network((3323068416, 15)): continue
            kind = 'tailscale' if ip in ipaddress.ip_network((1681915904, 10)) else 'lan'
            result.append({'interface': name, 'address': str(ip), 'kind': kind})
    return result

def advertise(config):
    if not config.get('mdns', True): return None
    candidates = [a for a in addresses() if a['kind'] == 'lan' and (not config.get('interface') or config['interface'] in (a['address'], a['interface']))]
    if not candidates: return None
    z = None
    try:
        ips = [a['address'] for a in candidates]
        z = Zeroconf(interfaces=ips)
        info = ServiceInfo('_airelayhub._tcp.local.', 'AI-Relay-Hub._airelayhub._tcp.local.', addresses=[socket.inet_aton(i) for i in ips], port=int(config.get('port', 8765)))
        z.register_service(info)
        return z, info
    except Exception:
        if z:
            try: z.close()
            except Exception: pass
        return None
