#!/usr/bin/env python3
"""Probe for local control of a Govee Wi-Fi bulb (e.g. H6008) that has no "LAN Control" switch.

It stands in for Govee's cloud on your own network, so you can learn two things without
opening the bulb or sniffing Wi-Fi:

  1. Which servers the bulb contacts  (the DNS log below).
  2. Whether the bulb checks the server's identity (TLS).

Why #2 decides everything:
  * If the bulb does NOT verify the certificate (common on cheap bulbs), a local fake cloud
    can impersonate Govee and drive the bulb with NO Govee account and NO internet.
  * If the bulb DOES verify it, you cannot stand in for the cloud without the bulb's own
    client certificate, which lives inside the bulb -> that needs opening it. Not worth it.

How to run it (on the Proxmox LXC, as root -- it binds ports 53/443/8883):

    sudo python3 bulb-probe.py            # add --ip <this-machine-ip> if it guesses wrong

Then make the BULB use this machine for DNS:
  * Easiest: in your router, give the bulb a fixed IP and set its DNS server to this machine,
    or add a DNS override so Govee's host points here. (Every router words this differently.)
  * Leave it running a few minutes, then switch the bulb off and on at the wall.

Read the log. The lines that matter say DNS (who it looked up) and TLS (whether it trusted
our fake cert). The last line is the verdict.

Needs: python3 and the `openssl` command (Debian/Proxmox have it) for a throwaway certificate.
Nothing is installed or changed on your system; it only listens.
"""
from __future__ import annotations

import argparse
import socket
import ssl
import struct
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

# AWS IoT offers this ALPN protocol on 443 so MQTT can share the HTTPS port; a Govee bulb
# that uses 443 expects it. Offering it makes our fake server look like the real endpoint.
AWS_IOT_ALPN = "x-amzn-mqtt-ca"

seen_names: set[str] = set()
tls_result: dict[str, str] = {}      # host:port -> "trusted" | "refused"
_lock = threading.Lock()


def log(kind: str, msg: str) -> None:
    print(f"{time.strftime('%H:%M:%S')}  {kind:4}  {msg}", flush=True)


def my_ip(guess: str | None) -> str:
    if guess:
        return guess
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))          # no packet sent; just picks the outgoing interface
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def make_cert() -> tuple[str, str]:
    """A throwaway self-signed cert/key in a temp dir, via the openssl command."""
    d = Path(tempfile.mkdtemp(prefix="bulb-probe-"))
    crt, key = d / "cert.pem", d / "key.pem"
    subprocess.run(
        ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "3650",
         "-subj", "/CN=iot.amazonaws.com", "-keyout", str(key), "-out", str(crt)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return str(crt), str(key)


# ------------------------------------------------------------------ DNS (one tiny server)
def dns_name(data: bytes, off: int) -> tuple[str, int]:
    labels = []
    while True:
        n = data[off]
        if n == 0:
            return ".".join(labels), off + 1
        off += 1
        labels.append(data[off:off + n].decode("ascii", "replace"))
        off += n


def dns_reply(query: bytes, ip: str) -> bytes | None:
    if len(query) < 12:
        return None
    (qid,) = struct.unpack("!H", query[:2])
    name, end = dns_name(query, 12)
    qtype, qclass = struct.unpack("!HH", query[end:end + 4])
    with _lock:
        fresh = name not in seen_names
        seen_names.add(name)
    if fresh:
        log("DNS", f"the bulb looked up  {name}")
    if qtype != 1:                            # only A records get our address
        return None
    header = struct.pack("!HHHHHH", qid, 0x8180, 1, 1, 0, 0)
    question = query[12:end + 4]
    answer = b"\xc0\x0c" + struct.pack("!HHIH", 1, 1, 30, 4) + socket.inet_aton(ip)
    return header + question + answer


def dns_server(ip: str, port: int) -> None:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("", port))
    while True:
        try:
            data, addr = s.recvfrom(2048)
            r = dns_reply(data, ip)
            if r:
                s.sendto(r, addr)
        except OSError:
            return


# ------------------------------------------------------------------ TLS probe listeners
def tls_server(port: int, crt: str, key: str) -> None:
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(crt, key)
    try:
        ctx.set_alpn_protocols([AWS_IOT_ALPN, "mqtt"])
    except NotImplementedError:
        pass
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("", port))
    srv.listen(5)
    while True:
        try:
            raw, addr = srv.accept()
        except OSError:
            return
        threading.Thread(target=_handle_tls, args=(ctx, raw, addr, port), daemon=True).start()


def _handle_tls(ctx: ssl.SSLContext, raw: socket.socket, addr, port: int) -> None:
    who = addr[0]
    try:
        tls = ctx.wrap_socket(raw, server_side=True)
    except ssl.SSLError as e:
        with _lock:
            tls_result[f"{who}:{port}"] = "refused"
        log("TLS", f"{who}:{port}  handshake REFUSED -> the bulb checks the certificate ({e.reason or e})")
        raw.close()
        return
    with _lock:
        tls_result[f"{who}:{port}"] = "trusted"
    log("TLS", f"{who}:{port}  handshake COMPLETED -> the bulb TRUSTED our fake cert (good: local control is possible)")
    try:
        tls.settimeout(5)
        data = tls.recv(512)
        if data:
            log("DATA", f"{who}:{port}  first {len(data)} bytes: {data[:64].hex()}")
            if data[:1] == b"\x10":
                log("DATA", f"{who}:{port}  that is an MQTT CONNECT packet (as expected for AWS IoT)")
    except OSError:
        pass
    finally:
        tls.close()


def verdict() -> str:
    with _lock:
        results = set(tls_result.values())
    if "trusted" in results:
        return ("VERDICT: the bulb accepted our stand-in server. A local fake cloud can control it "
                "with no Govee account. Worth building.")
    if "refused" in results:
        return ("VERDICT: the bulb refused our stand-in server (it checks the certificate). Local "
                "control over Wi-Fi is not possible without opening the bulb. Use the Govee API key.")
    return ("VERDICT: no TLS connection arrived. The bulb never used this machine for DNS (fix the "
            "router/DNS step), or it talks to a server this probe didn't cover.")


def run(ip: str, dns_port: int, ports: list[int]) -> None:
    crt, key = make_cert()
    threading.Thread(target=dns_server, args=(ip, dns_port), daemon=True).start()
    for p in ports:
        threading.Thread(target=tls_server, args=(p, crt, key), daemon=True).start()
    log("INFO", f"standing in for the cloud at {ip} (DNS :{dns_port}, TLS {ports}). Point the bulb's DNS here.")
    log("INFO", "Ctrl-C to stop and print the verdict.")
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        pass
    print("\n" + verdict())


# ------------------------------------------------------------------ self-test
def self_test() -> int:
    """No bulb, no root: prove the DNS answer, the cert, and that an un-verifying client
    (what a cheap bulb is) completes the handshake and is recorded as 'trusted'."""
    ip = "127.0.0.1"
    crt, key = make_cert()
    dp, tp = 15353, 18883
    threading.Thread(target=dns_server, args=(ip, dp), daemon=True).start()
    threading.Thread(target=tls_server, args=(tp, crt, key), daemon=True).start()
    time.sleep(0.3)

    # DNS: an A query for a Govee-looking host must come back pointing at us
    q = struct.pack("!HHHHHH", 0x1234, 0x0100, 1, 0, 0, 0)
    for part in b"aqm3wd1qlc3dy-ats.iot.us-east-1.amazonaws.com".split(b"."):
        q += bytes([len(part)]) + part
    q += b"\x00" + struct.pack("!HH", 1, 1)
    c = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    c.settimeout(3)
    c.sendto(q, (ip, dp))
    reply, _ = c.recvfrom(2048)
    assert reply[-4:] == socket.inet_aton(ip), "DNS did not answer with our IP"
    assert "aqm3wd1qlc3dy-ats.iot.us-east-1.amazonaws.com" in seen_names, "DNS name not logged"

    # TLS: a client that does NOT verify (the bulb we hope for) -> handshake completes
    cctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    cctx.check_hostname = False
    cctx.verify_mode = ssl.CERT_NONE
    with socket.create_connection((ip, tp), timeout=3) as sock:
        with cctx.wrap_socket(sock, server_hostname="iot.amazonaws.com") as t:
            t.send(b"\x10\x00")                 # a stub MQTT CONNECT
    time.sleep(0.3)
    assert tls_result.get(f"{ip}:{tp}") == "trusted", f"handshake not recorded trusted: {tls_result}"
    assert "Worth building" in verdict()

    # TLS: a client that DOES verify against the system store -> handshake refused (self-signed)
    tls_result.clear()
    vctx = ssl.create_default_context()
    try:
        with socket.create_connection((ip, tp), timeout=3) as sock:
            with vctx.wrap_socket(sock, server_hostname="iot.amazonaws.com"):
                pass
        assert False, "a verifying client should have refused the self-signed cert"
    except ssl.SSLError:
        pass
    time.sleep(0.3)
    assert tls_result.get(f"{ip}:{tp}") == "refused", f"verifying client not recorded refused: {tls_result}"
    assert "not possible" in verdict()
    print("self-test OK")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ip", help="this machine's LAN address (guessed if omitted)")
    ap.add_argument("--dns-port", type=int, default=53)
    ap.add_argument("--ports", type=int, nargs="+", default=[8883, 443], help="TLS ports to stand in on")
    ap.add_argument("--self-test", action="store_true", help="check the probe itself; no bulb or root needed")
    a = ap.parse_args(argv)
    if a.self_test:
        return self_test()
    run(my_ip(a.ip), a.dns_port, a.ports)
    return 0


if __name__ == "__main__":
    sys.exit(main())
