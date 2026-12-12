"""SSRF guard: only public internet addresses, checked after DNS and on every redirect."""
from __future__ import annotations

import asyncio
import ipaddress
import socket
from urllib.parse import urlsplit

BLOCKED_HOST_SUFFIXES = (".local", ".localhost", ".internal", ".lan", ".home", ".intranet", ".corp")


class SSRFError(Exception):
    pass


def ip_is_public(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.ipv4_mapped:
            return ip_is_public(ip.ipv4_mapped)
        if ip.sixtofour:
            return ip_is_public(ip.sixtofour)
        if ip.teredo:
            return False
        if ip in ipaddress.ip_network("64:ff9b::/96"):  # NAT64 -> check embedded v4
            return ip_is_public(ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF))
    if (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved
            or ip.is_unspecified or not ip.is_global):
        return False
    if isinstance(ip, ipaddress.IPv4Address) and ip in ipaddress.ip_network("100.64.0.0/10"):
        return False  # carrier-grade NAT
    return True


def check_url_syntax(url: str, allowed_ports: list[int]) -> tuple[str, str, int]:
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https"):
        raise SSRFError("Sadece http ve https adresleri okunabilir.")
    if parts.username or parts.password:
        raise SSRFError("Kullanıcı adı/parola içeren URL'lere izin verilmiyor.")
    host = (parts.hostname or "").rstrip(".").lower()
    if not host:
        raise SSRFError("Geçersiz URL.")
    try:
        port = parts.port or (443 if parts.scheme == "https" else 80)
    except ValueError as e:
        raise SSRFError("Geçersiz port.") from e
    if allowed_ports and port not in allowed_ports:
        raise SSRFError(f"Bu porta izin verilmiyor: {port}")
    if host == "localhost" or host.endswith(BLOCKED_HOST_SUFFIXES):
        raise SSRFError("Yerel ağ adreslerine erişim engellendi.")
    return parts.scheme, host, port


async def resolve_public(host: str, port: int, resolver=None, allow_networks: list[str] | None = None) -> list[str]:
    """Resolve host; every resolved address must be public. Returns the IPs."""
    try:
        ip = ipaddress.ip_address(host.strip("[]"))
        ips = [ip]
    except ValueError:
        if resolver is not None:
            raw = await resolver(host)
        else:
            loop = asyncio.get_running_loop()
            try:
                infos = await loop.getaddrinfo(host, port, type=socket.SOCK_STREAM)
            except socket.gaierror as e:
                raise SSRFError(f"Alan adı çözümlenemedi: {host}") from e
            raw = [i[4][0] for i in infos]
        ips = [ipaddress.ip_address(str(a).split("%")[0]) for a in raw]
    if not ips:
        raise SSRFError(f"Alan adı çözümlenemedi: {host}")
    allowed = [ipaddress.ip_network(n, strict=False) for n in (allow_networks or [])]
    for ip in ips:
        if any(ip in n for n in allowed if n.version == ip.version):
            continue
        if not ip_is_public(ip):
            raise SSRFError("Yerel ağ / iç IP adreslerine erişim engellendi.")
    return [str(i) for i in ips]
