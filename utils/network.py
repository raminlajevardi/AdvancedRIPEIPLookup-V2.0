import requests
import paramiko
import time
import socket
from typing import List, Optional, Tuple
import ipaddress
import json
import telnetlib

def ssh_collect_output(host: str, username: str, password: str, commands: List[str], port: int = 22, timeout: int = 30, prompt_wait: float = 0.5) -> str:
    """Execute commands on a remote router via SSH and collect output."""
    try:
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        client.connect(hostname=host, port=port, username=username, password=password,
                       look_for_keys=False, allow_agent=False, timeout=timeout)
        try:
            chan = client.invoke_shell()
            chan.settimeout(timeout)
            output_chunks = []
            def send(cmd: str):
                if not cmd.endswith("\n"):
                    cmd += "\n"
                chan.send(cmd)
            send("terminal length 0")
            time.sleep(prompt_wait)
            while chan.recv_ready():
                output_chunks.append(chan.recv(65535).decode(errors="ignore"))
            for cmd in commands:
                send(cmd)
                last_read = time.time()
                while True:
                    time.sleep(0.1)
                    if chan.recv_ready():
                        chunk = chan.recv(65535).decode(errors="ignore")
                        output_chunks.append(chunk)
                        last_read = time.time()
                    else:
                        if time.time() - last_read > prompt_wait:
                            break
            return "".join(output_chunks)
        finally:
            client.close()
    except Exception as e:
        return f"SSH Error: {str(e)}"

def telnet_collect_output(host: str, username: str, password: str, commands: List[str], port: Optional[int] = None, timeout: int = 30, prompt_wait: float = 0.5) -> str:
    """Execute commands on a remote router via Telnet and collect output."""
    try:
        tn = telnetlib.Telnet(host, timeout=timeout)
        tn.read_until(b"Username:", timeout)
        tn.write(username.encode() + b"\n")
        if password:
            tn.read_until(b"Password:", timeout)
            tn.write(password.encode() + b"\n")
        tn.read_until(b">", timeout)
        tn.write(b"terminal length 0\n")
        time.sleep(prompt_wait)
        output_chunks = [tn.read_very_eager().decode(errors="ignore")]
        for cmd in commands:
            tn.write(cmd.encode() + b"\n")
            time.sleep(prompt_wait)
            last_read = time.time()
            while time.time() - last_read < prompt_wait:
                time.sleep(0.1)
                chunk = tn.read_very_eager().decode(errors="ignore")
                if chunk:
                    output_chunks.append(chunk)
                    last_read = time.time()
        return "".join(output_chunks)
    except Exception as e:
        return f"Telnet Error: {str(e)}"
    finally:
        tn.close()

def get_ripe_db_info(ip: str) -> dict:
    """Fetch information for an IP address or range from RIPE database."""
    url = f"https://rest.db.ripe.net/search.json?query-string={ip}&flags=no-filtering"
    headers = {"Accept": "application/json"}
    try:
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        data = response.json()
        objects = data.get("objects", {}).get("object", [])
        result = {
            "IP Address": ip,
            "inetnum": "",
            "netname": "",
            "country": "",
            "admin-c": "",
            "tech-c": "",
            "abuse-c": "",
            "status": "",
            "mnt-by": "",
            "created": "",
            "last-modified": "",
            "route": "",
            "descr": "",
            "origin": "",
            "org": ""
        }
        origins = set()
        routes = set()
        for obj in objects:
            obj_type = obj.get("type", "")
            attributes = obj.get("attributes", {}).get("attribute", [])
            if obj_type == "inetnum":
                for attr in attributes:
                    name = attr.get("name", "")
                    value = attr.get("value", "")
                    if name in ["inetnum", "netname", "country", "admin-c", "tech-c", "abuse-c", "status", "mnt-by", "created", "last-modified", "org"]:
                        if result[name]:
                            result[name] += f", {value}"
                        else:
                            result[name] = value
                    elif name == "descr":
                        if result["descr"]:
                            result["descr"] += f", {value}"
                        else:
                            result["descr"] = value
            elif obj_type == "route":
                for attr in attributes:
                    name = attr.get("name", "")
                    value = attr.get("value", "")
                    if name == "route":
                        routes.add(value)
                    elif name == "origin":
                        origins.add(value)
        if routes:
            result["route"] = ", ".join(sorted(routes))
        if origins:
            result["origin"] = ", ".join(sorted(origins))
        return result
    except Exception as e:
        return {"IP Address": ip, "error": str(e)}

def query_looking_glass_api(ip: str) -> dict:
    """Query Looking Glass API for routing information."""
    try:
        url = f"https://stat.ripe.net/data/looking-glass/data.json?resource={ip}"
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        return {"error": str(e)}

def get_more_specifics_ripe(prefix: str) -> List[Tuple[str, str]]:
    """Get more specific prefixes from RIPE database."""
    try:
        url = f"https://stat.ripe.net/data/routing-status/data.json?resource={prefix}"
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data = response.json()
        more_specifics = []
        for route in data.get("data", {}).get("more_specifics", []):
            prefix = route.get("prefix", "")
            origin = route.get("origin", "")
            more_specifics.append((prefix, origin))
        return more_specifics
    except Exception:
        return []

def get_asn_prefixes_bgpview(asn: str) -> List[str]:
    """Get prefixes for an ASN from BGPView API."""
    asn = str(asn).replace("AS", "").strip()
    try:
        url = f"https://api.bgpview.io/asn/{asn}/prefixes"
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data = response.json()
        prefixes = []
        for prefix in data.get("data", {}).get("ipv4_prefixes", []) + data.get("data", {}).get("ipv6_prefixes", []):
            prefixes.append(prefix.get("prefix", ""))
        return prefixes
    except Exception:
        return []

def check_rpki_validation(prefix: str, origin_as: str) -> dict:
    """Check RPKI validation status for a prefix and origin AS."""
    try:
        origin_as = origin_as.replace("AS", "") if origin_as else "0"
        url = f"https://stat.ripe.net/data/rpki-validation/data.json?resource={origin_as}&prefix={prefix}"
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data = response.json()["data"]
        return {"status": data.get("status", "unknown"), "validating_roas": data.get("validating_roas", [])}
    except Exception as e:
        return {"status": "error", "validating_roas": []}