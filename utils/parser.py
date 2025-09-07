# Updated parser.py
from typing import List
import re
import ipaddress
from .models.route_item import RouteItem

def get_classful_mask(prefix: str) -> str:
    try:
        parts = prefix.split('.')
        first = int(parts[0])
        if 1 <= first <= 126:
            return '/8'
        elif 128 <= first <= 191:
            return '/16'
        elif 192 <= first <= 223:
            return '/24'
        else:
            return ''
    except:
        return ''

def parse_text_bgp(text: str, vendor: str, afi: str) -> List[RouteItem]:
    """Parse BGP text output into a list of RouteItem objects."""
    routes = []
    lines = text.splitlines()
    prefix = None
    next_hop = None
    origin_as = None
    path = ""
    communities = []
    in_route = False
    status_pattern = r'^[sdh\*\>irSmbfxac\s]+'

    for original_line in lines:
        line = original_line.strip()
        # Skip irrelevant lines
        if not line or line.startswith("BGP table version") or line.startswith("Status codes:") or line.startswith("Load for") or line.startswith("Time source") or '#' in line or 'Edge-Router' in line:
            continue
        # Handle community lines (can appear multiple times for a route)
        if line.startswith("Community:"):
            community_str = line.replace("Community:", "").strip()
            if community_str:
                communities.extend(re.split(r'\s+', community_str))
            continue
        # Only process lines with * or > (main route lines)
        if re.search(r'[\*>]', original_line):
            # Save the current route before starting a new one
            if in_route and prefix:
                routes.append(RouteItem(prefix=prefix, next_hop=next_hop, origin_as=origin_as, path=path, communities=communities))
                communities = []  # Reset communities for the next route
                in_route = False
            line_no_status = re.sub(status_pattern, '', original_line).strip()
            if not line_no_status:
                continue
            tokens = re.split(r'\s+', line_no_status)
            if len(tokens) < 2:
                continue
            new_prefix = tokens[0]
            # Handle prefix without CIDR
            if '/' not in new_prefix:
                if afi == 'ipv4' and '.' in new_prefix:
                    mask = get_classful_mask(new_prefix)
                    if mask:
                        new_prefix += mask
                elif afi == 'ipv6' and ':' in new_prefix:
                    new_prefix += '/128'  # Assume /128 for single IPv6 addresses
            try:
                ipaddress.ip_network(new_prefix)
            except ValueError:
                continue
            prefix = new_prefix
            next_hop = tokens[1] if len(tokens) > 1 else ''
            path_tokens = tokens[2:] if len(tokens) > 2 else []
            # Collect numeric tokens
            path_list = [t for t in path_tokens if t.isdigit()]
            # Check for origin code
            origin_code = path_tokens[-1] if path_tokens and path_tokens[-1] in ('i', 'e', '?') else None
            # Determine path and origin
            if path_list:
                last = int(path_list[-1])
                if last == 0 or last == 32768:
                    origin_as = -1
                    path = ''
                else:
                    pre_count = min(3, len(path_list) - 1)  # Skip up to 3 tokens (Metric, LocPrf, Weight)
                    path_values = path_list[pre_count:]
                    origin_as = int(path_values[-1]) if path_values else -1
                    path = ' '.join(path_values)
            else:
                origin_as = -1
                path = ''
            in_route = True
    # Save the last route if exists
    if in_route and prefix:
        routes.append(RouteItem(prefix=prefix, next_hop=next_hop, origin_as=origin_as, path=path, communities=communities))
    return routes

def match_community(communities: List[str], pattern: str) -> bool:
    """Check if any community matches the given pattern."""
    pattern = pattern.strip()
    if ":" not in pattern:
        return any(c.strip() == pattern for c in communities)
    asn, value = pattern.split(":", 1)
    pattern_normalized = f"{asn}:{value}"
    if value == "*":
        return any(c.strip().startswith(f"{asn}:") for c in communities)
    return any(c.strip() == pattern_normalized for c in communities)