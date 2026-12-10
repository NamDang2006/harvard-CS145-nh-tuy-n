####################################################
# LSrouter.py
# Name:
# HUID:
#####################################################

import heapq
import json
from router import Router
from packet import Packet


class LSrouter(Router):
    """Link state routing protocol implementation.

    Add your own class fields and initialization code (e.g. to create forwarding table
    data structures). See the `Router` base class for docstrings of the methods to
    override.
    """

    def __init__(self, addr, heartbeat_time):
        Router.__init__(self, addr)  # Initialize base class - DO NOT REMOVE
        self.heartbeat_time = heartbeat_time
        self.last_time = 0
        self.seq_num = 0
        self.neighbors = {}  # port -> (endpoint, cost)
        self.lsa_db = {self.addr: (0, {})}  # router_addr -> (seq_num, {neighbor: cost})
        self.forwarding_table = {}  # dst_addr -> port

    def _update_own_lsa(self):
        """Increment sequence number and update this router's entry in lsa_db."""
        self.seq_num += 1
        links = {}
        for ep, cost in self.neighbors.values():
            if ep not in links or cost < links[ep]:
                links[ep] = cost
        self.lsa_db[self.addr] = (self.seq_num, links)

    def _run_dijkstra(self):
        """Compute shortest paths from self.addr using Dijkstra's algorithm."""
        dist = {self.addr: 0}
        first_hop = {}
        pq = [(0, self.addr)]

        while pq:
            d, u = heapq.heappop(pq)
            if d > dist.get(u, float("inf")):
                continue
            if u not in self.lsa_db:
                continue
            _, links = self.lsa_db[u]
            for v, weight in links.items():
                nd = d + weight
                if nd < dist.get(v, float("inf")):
                    dist[v] = nd
                    first_hop[v] = v if u == self.addr else first_hop[u]
                    heapq.heappush(pq, (nd, v))

        addr_to_port = {}
        for port, (ep, cost) in self.neighbors.items():
            if ep not in addr_to_port or cost < self.neighbors[addr_to_port[ep]][1]:
                addr_to_port[ep] = port

        new_ft = {}
        for dst, fh in first_hop.items():
            if fh in addr_to_port:
                new_ft[dst] = addr_to_port[fh]
        self.forwarding_table = new_ft

    def _broadcast_lsa(self, origin, seq, links, exclude_port=None):
        """Flood an LSA to all neighbors except exclude_port."""
        content = json.dumps({"origin": origin, "seq": seq, "links": links})
        for port, (ep, _) in self.neighbors.items():
            if port != exclude_port:
                packet = Packet(Packet.ROUTING, self.addr, ep, content)
                self.send(port, packet)

    def _broadcast_own_lsa(self):
        """Broadcast this router's current LSA to all neighbors."""
        seq, links = self.lsa_db[self.addr]
        self._broadcast_lsa(self.addr, seq, links)

    def handle_packet(self, port, packet):
        """Process incoming packet."""
        if packet.is_traceroute:
            out_port = self.forwarding_table.get(packet.dst_addr)
            if out_port is not None:
                self.send(out_port, packet)
        else:
            lsa = json.loads(packet.content)
            origin = lsa["origin"]
            seq = lsa["seq"]
            links = lsa["links"]

            if origin == self.addr:
                return

            prev = self.lsa_db.get(origin)
            if prev is None or seq > prev[0]:
                self.lsa_db[origin] = (seq, links)
                self._run_dijkstra()
                self._broadcast_lsa(origin, seq, links, exclude_port=port)

    def handle_new_link(self, port, endpoint, cost):
        """Handle new link."""
        self.neighbors[port] = (endpoint, cost)
        self._update_own_lsa()
        self._run_dijkstra()
        self._broadcast_own_lsa()

    def handle_remove_link(self, port):
        """Handle removed link."""
        if port in self.neighbors:
            self.neighbors.pop(port)
        self._update_own_lsa()
        self._run_dijkstra()
        self._broadcast_own_lsa()

    def handle_time(self, time_ms):
        """Handle current time."""
        if time_ms - self.last_time >= self.heartbeat_time:
            self.last_time = time_ms
            self._update_own_lsa()
            self._broadcast_own_lsa()

    def __repr__(self):
        """Representation for debugging in the network visualizer."""
        return f"LSrouter(addr={self.addr}, seq={self.seq_num}, ft={self.forwarding_table})"
