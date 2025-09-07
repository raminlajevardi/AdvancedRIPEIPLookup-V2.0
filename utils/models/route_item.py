from dataclasses import dataclass
from typing import List, Optional

@dataclass
class RouteItem:
    prefix: str
    next_hop: Optional[str]
    origin_as: Optional[int]
    path: Optional[str]
    communities: List[str]