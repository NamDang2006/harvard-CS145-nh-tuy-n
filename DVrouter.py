####################################################
# DVrouter.py
# Name:
# HUID:
#####################################################

import json
from router import Router
from packet import Packet


class DVrouter(Router):
    """Distance vector routing protocol implementation.

    Add your own class fields and initialization code (e.g. to create forwarding table
    data structures). See the `Router` base class for docstrings of the methods to
    override.
    """

    INFINITY = 16

    def __init__(self, addr, heartbeat_time):
        Router.__init__(self, addr)  # Initialize base class - DO NOT REMOVE
        self.heartbeat_time = heartbeat_time
        self.last_time = 0
        self.neighbors = {}  # port -> (endpoint, cost)
        self.neighbor_dvs = {}  # endpoint -> {dst_addr: cost}
        self.dv = {self.addr: 0}  # dst_addr -> cost
        self.forwarding_table = {}  # dst_addr -> port

    def _recompute_dv(self):
        """Recompute distance vector and forwarding table using Bellman-Ford.

        Returns True if the distance vector or forwarding table changed.
        """
        new_dv = {self.addr: 0}
        new_ft = {}

        # Collect all known destinations
        destinations = set()
        for ep, _ in self.neighbors.values():
            destinations.add(ep)
        for ndv in self.neighbor_dvs.values():
            destinations.update(ndv.keys())
        destinations.discard(self.addr)

        for dst in destinations:
            best_cost = self.INFINITY
            best_port = None

            for port, (ep, link_cost) in self.neighbors.items():
                if ep == dst and link_cost < best_cost:
                    best_cost = link_cost
                    best_port = port
                ndv = self.neighbor_dvs.get(ep)
                if ndv and dst in ndv:
                    cost = link_cost + ndv[dst]
                    if cost < best_cost:
                        best_cost = cost
                        best_port = port

            if best_cost >= self.INFINITY:
                new_dv[dst] = self.INFINITY
            else:
                new_dv[dst] = best_cost
                new_ft[dst] = best_port

        changed = (new_dv != self.dv) or (new_ft != self.forwarding_table)
        self.dv = new_dv
        self.forwarding_table = new_ft
        return changed

    def _broadcast_dv(self):
        """Broadcast this router's distance vector to all neighbors with poisoned reverse."""
        for port, (ep, _) in self.neighbors.items():
            dv_to_send = {}
            for dst, cost in self.dv.items():
                if dst != self.addr and dst != ep and self.forwarding_table.get(dst) == port:
                    dv_to_send[dst] = self.INFINITY
                else:
                    dv_to_send[dst] = cost
            packet = Packet(Packet.ROUTING, self.addr, ep, json.dumps(dv_to_send))
            self.send(port, packet)

    def handle_packet(self, port, packet):
        """Process incoming packet."""
        if packet.is_traceroute:
            out_port = self.forwarding_table.get(packet.dst_addr)
            if out_port is not None:
                self.send(out_port, packet)
        else:
            if port not in self.neighbors:
                return
            sender = packet.src_addr
            if self.neighbors[port][0] != sender:
                return
            received_dv = json.loads(packet.content)
            if received_dv != self.neighbor_dvs.get(sender):
                self.neighbor_dvs[sender] = received_dv
                if self._recompute_dv():
                    self._broadcast_dv()

    def handle_new_link(self, port, endpoint, cost):
        """Handle new link."""
        self.neighbors[port] = (endpoint, cost)
        if endpoint not in self.neighbor_dvs:
            self.neighbor_dvs[endpoint] = {}
        self._recompute_dv()
        self._broadcast_dv()

    def handle_remove_link(self, port):
        """Handle removed link."""
        if port in self.neighbors:
            endpoint, _ = self.neighbors.pop(port)
            if all(ep != endpoint for ep, _ in self.neighbors.values()):
                self.neighbor_dvs.pop(endpoint, None)
        if self._recompute_dv():
            self._broadcast_dv()

    def handle_time(self, time_ms):
        """Handle current time."""
        if time_ms - self.last_time >= self.heartbeat_time:
            self.last_time = time_ms
            self._broadcast_dv()

    def __repr__(self):
        """Representation for debugging in the network visualizer."""
        return f"DVrouter(addr={self.addr}, dv={self.dv}, ft={self.forwarding_table})"
