"""Social Network Graph and Relational Topology Analysis."""
from typing import Any, Dict, List, Optional, Set

class SocialNetwork:
    """Provides network graph analysis across bilateral bonds, opinions, households, and clubs."""

    @staticmethod
    def build_ego_network(npc_id: str, context: Any) -> Dict[str, Any]:
        """Builds an ego-network for a specific citizen."""
        nodes = []
        edges = []
        if not context or not hasattr(context, "npcs") or npc_id not in context.npcs:
            return {"center_npc_id": npc_id, "nodes": [], "edges": []}

        center = context.npcs[npc_id]
        nodes.append({"id": center.id, "name": center.name, "occupation": center.occupation, "is_center": True})
        connected_ids: Set[str] = set()

        # 1. Household cohabitants
        hh_eng = context.get_service("household_economy_engine") if hasattr(context, "get_service") else None
        if hh_eng and hasattr(hh_eng, "households"):
            for hh in hh_eng.households.values():
                if npc_id in hh.member_ids:
                    for mid in hh.member_ids:
                        if mid != npc_id and mid in context.npcs:
                            connected_ids.add(mid)
                            edges.append({"source": npc_id, "target": mid, "type": "COHABITANT", "strength": 80.0})

        # 2. AffinityTier bonds
        rom_eng = context.get_service("affinity_link_engine") if hasattr(context, "get_service") else None
        if rom_eng and hasattr(rom_eng, "bonds"):
            for b in rom_eng.bonds.values():
                if npc_id in (b.initiator_id, b.target_id):
                    pid = b.target_id if b.initiator_id == npc_id else b.initiator_id
                    if pid in context.npcs:
                        connected_ids.add(pid)
                        edges.append({"source": npc_id, "target": pid, "type": "ROMANTIC_BOND", "strength": round(b.affinity_metric_a, 1)})

        # 3. Opinions (Friends / Rivals)
        op_eng = context.get_service("directional_opinion_engine") if hasattr(context, "get_service") else None
        if op_eng:
            for other_id, other_npc in context.npcs.items():
                if other_id != npc_id and getattr(other_npc, "is_alive", True):
                    net = op_eng.get_net_opinion(npc_id, other_id, context=context)
                    if net >= 30.0:
                        connected_ids.add(other_id)
                        edges.append({"source": npc_id, "target": other_id, "type": "FRIEND", "strength": round(net, 1)})
                    elif net <= -25.0:
                        connected_ids.add(other_id)
                        edges.append({"source": npc_id, "target": other_id, "type": "RIVAL", "strength": round(net, 1)})

        for cid in connected_ids:
            cnpc = context.npcs[cid]
            nodes.append({"id": cnpc.id, "name": cnpc.name, "occupation": cnpc.occupation, "is_center": False})

        return {
            "center_npc_id": npc_id,
            "center_npc_name": center.name,
            "total_connections": len(edges),
            "nodes": nodes,
            "edges": edges
        }
