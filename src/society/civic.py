"""Civic Offices, Democratic Elections, and Municipal Treasury."""
from dataclasses import dataclass, field
import uuid
from typing import Any, Dict, List, Optional
from src.configuration.settings import SettingsRegistry

@dataclass
class CivicOffice:
    office_id: str
    title: str
    incumbent_id: Optional[str] = None

@dataclass
class CivicElectionRecord:
    election_id: str
    office_id: str
    office_title: str
    winner_id: str
    winner_name: str
    votes_received: int
    total_votes_cast: int
    runner_up_name: Optional[str]
    tick: int

    def to_dict(self) -> Dict[str, Any]:
        return {
            "election_id": self.election_id,
            "office_id": self.office_id,
            "office_title": self.office_title,
            "winner_id": self.winner_id,
            "winner_name": self.winner_name,
            "votes_received": self.votes_received,
            "total_votes_cast": self.total_votes_cast,
            "runner_up_name": self.runner_up_name,
            "tick": self.tick
        }

class MunicipalTreasury:
    def __init__(self, balance: float = 500.0):
        self.balance: float = round(float(balance), 2)

    def withdraw_funds(self, amount: float) -> bool:
        if self.balance >= amount:
            self.balance = round(self.balance - amount, 2)
            return True
        return False

class CivicElectionEngine:
    """
    Democratic Civic Election Engine.
    Coordinates periodic town-wide elections for Mayor and Magistrate offices.
    Citizens vote based on interpersonal affinities, moral alignment, and faction solidarity.
    """
    _instance: Optional["CivicElectionEngine"] = None

    @classmethod
    def get_instance(cls) -> "CivicElectionEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.offices: Dict[str, CivicOffice] = {
            "office_mayor": CivicOffice("office_mayor", "Mayor"),
            "office_magistrate": CivicOffice("office_magistrate", "Magistrate")
        }
        self.election_history: List[CivicElectionRecord] = []
        self.last_election_tick: int = -9999
        self.total_elections_held: int = 0

    def clear(self) -> None:
        self.election_history.clear()
        self.last_election_tick = -9999
        self.total_elections_held = 0
        self.offices["office_mayor"].incumbent_id = None
        self.offices["office_magistrate"].incumbent_id = None

    def evaluate_periodic_elections(self, context: Any, current_tick: int) -> List[Dict[str, Any]]:
        """
        Dispatches democratic town elections every 30 days (43,200 ticks).
        All living citizens evaluate candidate platforms and cast Secret Ballots.
        """
        if current_tick < 43200:
            return []
        if self.last_election_tick != -9999 and (current_tick - self.last_election_tick < 43200):
            return []

        self.last_election_tick = current_tick
        if not hasattr(context, "npcs") or not context.npcs:
            return []

        living_npcs = [n for n in context.npcs.values() if getattr(n, "is_alive", True)]
        if len(living_npcs) < 5:
            return []

        # Candidate Pool: Citizens with age >= 20 years (28,800 ticks) and good moral standing
        all_candidates = sorted(
            living_npcs,
            key=lambda n: (
                float(getattr(n, "social_profile", {}).get("moral_values", {}).get("honor", 0.5)),
                float(getattr(n, "wealth", 0.0))
            ),
            reverse=True
        )[:8]

        if len(all_candidates) < 2:
            return []

        op_eng = context.get_service("directional_opinion_engine") if hasattr(context, "get_service") else None
        info_eng = context.get_service("unified_information_engine") if hasattr(context, "get_service") else None
        public_plaza = context.get_central_public_room() if hasattr(context, "get_central_public_room") else "room_village_square"
        time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {current_tick}"

        results = []
        elected_winner_ids = set()

        for office_id, office in self.offices.items():
            office_candidates = [c for c in all_candidates if c.id not in elected_winner_ids]
            if not office_candidates:
                continue

            vote_tallies: Dict[str, int] = {c.id: 0 for c in office_candidates}

            # Ballot Casting
            for voter in living_npcs:
                voter_faction = None
                fact_eng = context.get_service("faction_political_engine")
                if fact_eng and hasattr(fact_eng, "factions"):
                    for f in fact_eng.factions.values():
                        if voter.id in f.member_ids:
                            voter_faction = f
                            break

                best_cand = office_candidates[0]
                best_score = -9999.0

                for cand in office_candidates:
                    if cand.id == voter.id:
                        score = 100.0 # Vote for self if candidate
                    else:
                        score = op_eng.get_net_opinion(voter.id, cand.id, context=context) if op_eng else 20.0
                        cand_honor = float(getattr(cand, "social_profile", {}).get("moral_values", {}).get("honor", 0.5))
                        score += cand_honor * 30.0

                        # Faction solidarity
                        if voter_faction and cand.id in voter_faction.member_ids:
                            score += 25.0

                        # Incumbent stability
                        if cand.id == office.incumbent_id:
                            score += 15.0

                    if score > best_score:
                        best_score = score
                        best_cand = cand

                vote_tallies[best_cand.id] += 1

            # Tally Result
            sorted_tallies = sorted(vote_tallies.items(), key=lambda x: x[1], reverse=True)
            winner_id, winner_votes = sorted_tallies[0]
            winner_npc = context.npcs[winner_id]
            runner_up_npc = context.npcs.get(sorted_tallies[1][0]) if len(sorted_tallies) > 1 else None

            elected_winner_ids.add(winner_id)

            # Swear in winner
            office.incumbent_id = winner_id
            winner_npc.occupation = office.title
            winner_npc.civic_role = office.title

            record = CivicElectionRecord(
                election_id=f"elec_{uuid.uuid4().hex[:8]}",
                office_id=office_id,
                office_title=office.title,
                winner_id=winner_id,
                winner_name=winner_npc.name,
                votes_received=winner_votes,
                total_votes_cast=len(living_npcs),
                runner_up_name=runner_up_npc.name if runner_up_npc else None,
                tick=current_tick
            )
            self.election_history.append(record)
            self.total_elections_held += 1

            winner_npc.record_biographical_entry(
                current_tick, time_iso, "CIVIC_ELECTION_VICTORY",
                f"Elected democratically as {office.title} of Oakwood with {winner_votes}/{len(living_npcs)} votes cast.",
                {"office": office.title, "votes": winner_votes}
            )

            if info_eng:
                from src.society.information_networks import InformationChannelType
                info_eng.publish_item(
                    channel=InformationChannelType.CIVIC_NOTICES,
                    topic="DEMOCRATIC_ELECTION_RESULT",
                    headline=f"Democratic Election Result: {winner_npc.name} Elected {office.title}",
                    content=f"Following town-wide civic elections, {winner_npc.name} was democratically elected as {office.title} ({winner_votes} votes cast).",
                    target_location_id=public_plaza,
                    current_tick=current_tick,
                    custom_duration=10080
                )

            results.append(record.to_dict())

        return results

    def evaluate_institutional_solvency_and_devolution(self, context: Any, current_tick: int) -> Dict[str, Any]:
        """Evaluates Municipal Treasury solvency; triggers watch default and slum devolution if insolvent."""
        treasury = getattr(context, "municipal_treasury", None)
        if not treasury:
            return {"insolvent": False, "slum_districts": []}
        
        is_insolvent = treasury.balance < 50.0
        slum_rooms: List[str] = []
        if is_insolvent and hasattr(context, "spatial_graph") and hasattr(context.spatial_graph, "rooms"):
            for room_id, room in context.spatial_graph.rooms.items():
                if getattr(room, "archetype", "") in ("ALLEYWAY", "SQUATTER", "RUIN", "OUTSKIRTS"):
                    setattr(room, "territoriality_tag", "SQUATTER_SLUM")
                    slum_rooms.append(room_id)
        return {"insolvent": is_insolvent, "treasury_balance": treasury.balance, "slum_rooms": slum_rooms}
