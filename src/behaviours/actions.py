from src.core.temporal_scheduler import ConditionGate, TaskStage, MultiPartTaskChain
from src.society.cognitive_appraisal import CognitiveAppraisalEngine
from src.society.somatic_memory import SomaticMemoryEngine
"""Expanded Action Registry with Calibrated Sleep, Overtime, Bilateral AffinityLink, and Communal Dynamics."""
from typing import Any, Dict, List, Optional
import uuid
from src.entities.npc import NPC
from src.entities.item import ItemInstance

class ActionRegistry:

    @staticmethod
    def register_courtship_intimacy_chain(suitor: NPC, target: NPC, context: Any = None) -> bool:
        """
        Registers a 2-stage Courtship InteractionB Task Chain:
        Stage 0: Court with gift (Midday / Public)
        Deferred Wait: Agents engage in daily routines & work.
        Stage 1 Gate: Co-located in bedchamber, Energy >= 30, Pleasure >= 0.10.
        Stage 2: Bedchamber Rendezvous & InteractionB.
        """
        if not context:
            return False
        sched = context.get_service("temporal_scheduler") if hasattr(context, "get_service") else None
        if not sched or not hasattr(sched, "get_or_create_intent_queue"):
            return False

        gate = ConditionGate(
            min_energy=30.0,
            max_hunger=60.0,
            min_pleasure=0.10,
            required_partner_id=target.id,
            required_location="bedroom"
        )
        stage0 = TaskStage(0, "Public Courtship & Gift", "court_with_gift", completed=True)
        stage1 = TaskStage(1, "Bedchamber Rendezvous & InteractionB", "execute_private_interaction_channel_b", condition_gate=gate)

        chain = MultiPartTaskChain(
            chain_id=f"courtship_chain__{suitor.id}__{target.id}",
            chain_name=f"Courtship & InteractionB Arc with {target.name}",
            unique_key=f"courtship_arc__{suitor.id}__{target.id}",
            stages=[stage0, stage1],
            current_stage_index=1,
            status="DEFERRED_WAIT"
        )

        iq = sched.get_or_create_intent_queue(suitor.id)
        return iq.register_task_chain(chain)


    @staticmethod
    def execute_spontaneous_social_circle(initiator: NPC, peers: List[NPC], context: Any = None) -> Dict[str, Any]:
        """
        SPONTANEOUS AD-HOC SOCIAL CIRCLE (Informal Group Interaction):
        Triggered dynamically whenever 2 or more NPCs gather in a room or public space (village square, tavern, church porch, cottage, workshop).
        Allows informal group interaction without a formal club or leader:
        - Exchanging local gossip & rumors from epistemic knowledge.
        - Observing & complimenting prestige equipment / attire.
        - Tavern round-buying & wagers.
        - Spatial banter, morale boost (+12.0 contentment, -8.0 stress), & mutual opinion bonding.
        - Note: Formal rituals, elections, or grand feasts cannot happen without preparation.
        """
        if not initiator or not peers or not context:
            return {"success": False, "reason": "Invalid initiator, peers, or context."}

        tick = context.clock.current_tick if hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {tick}"

        room_id = initiator.location_id or "room_village_square"
        all_members = [initiator] + list(peers)

        # 1. Morale Boost & Stress Relief for all circle attendees
        for p in all_members:
            p.adjust_feeling("contentment", 12.0)
            p.adjust_feeling("stress", -8.0)
            p.needs["social"] = min(100.0, p.needs.get("social", 50.0) + 22.0)

        # 2. Epistemic Rumor Exchange
        info_eng = context.get_service("unified_information_engine") if hasattr(context, "get_service") else None
        rumor_shared = False
        if info_eng and hasattr(info_eng, "share_gossip_between_npcs"):
            for peer in peers:
                if info_eng.share_gossip_between_npcs(initiator, peer, tick):
                    rumor_shared = True

        # 3. Directional Opinion Bonding
        op_eng = context.get_service("directional_opinion_engine") if hasattr(context, "get_service") else None
        if op_eng:
            for p1 in all_members:
                for p2 in all_members:
                    if p1.id != p2.id:
                        op_eng.add_modifier(
                            from_npc=p1,
                            to_npc=p2,
                            mod_id="spontaneous_social_circle",
                            desc=f"Spontaneous banter at {room_id}",
                            delta=4.0,
                            tick=tick
                        )

        # 4. Log Event
        desc = f"Engaged in a spontaneous ad-hoc social circle with {len(peers)} companions at {room_id} (informal banter, rumor sharing, & fellowship)."
        initiator.record_biographical_entry(tick, time_iso, "SPONTANEOUS_SOCIAL_CIRCLE", desc)
        for peer in peers:
            peer.record_biographical_entry(tick, time_iso, "SPONTANEOUS_SOCIAL_CIRCLE", f"Joined spontaneous ad-hoc social circle with {initiator.name} and companions at {room_id}.")

        return {
            "success": True,
            "action": "SPONTANEOUS_SOCIAL_CIRCLE",
            "circle_size": len(all_members),
            "rumor_shared": rumor_shared,
            "room_id": room_id
        }


    @staticmethod
    def engage_personal_hobby(npc: NPC, hobby_type: str, context: Any = None) -> Dict[str, Any]:
        """
        State-Driven Personal Hobby & Creative Craft Execution:
        Allows agents to engage in varied personal activities (journaling, whittling, foraging, minstrelsy)
        based on their personality traits and emotional feelings.
        """
        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"

        if hobby_type == "calligraphy_journaling":
            npc.adjust_feeling("grief", -15.0)
            npc.adjust_feeling("stress", -12.0)
            npc.adjust_feeling("guilt", -10.0)
            npc.adjust_feeling("contentment", 10.0)
            npc.adjust_feeling("pride", 5.0)
            npc.record_biographical_entry(tick, time_iso, "JOURNALING_COMPOSING", f"Composed reflections and journal entries in {npc.location_id}.")
            return {"success": True, "hobby": "calligraphy_journaling"}

        elif hobby_type == "wood_carving_whittling":
            npc.adjust_feeling("stress", -10.0)
            npc.adjust_feeling("contentment", 12.0)
            npc.adjust_feeling("pride", 8.0)
            from src.entities.item import ItemInstance
            whittled_item = ItemInstance(instance_id=f"toy_{uuid.uuid4().hex[:8]}", item_def_id="whittled_toy", quality=0.85, freshness=100.0, owner_id=npc.id)
            npc.inventory.append(whittled_item)
            npc.record_biographical_entry(tick, time_iso, "WOOD_CARVING", f"Carved a whittled wooden figurine in {npc.location_id}.")
            return {"success": True, "hobby": "wood_carving_whittling"}

        elif hobby_type == "lute_minstrelsy":
            npc.adjust_feeling("stress", -15.0)
            npc.adjust_feeling("loneliness", -20.0)
            npc.adjust_feeling("contentment", 15.0)
            npc.record_biographical_entry(tick, time_iso, "LUTE_MINSTRELSY", f"Strummed lute melodies and sang in {npc.location_id}.")
            return {"success": True, "hobby": "lute_minstrelsy"}

        elif hobby_type == "herbal_foraging_botany":
            npc.adjust_feeling("stress", -8.0)
            npc.adjust_feeling("contentment", 8.0)
            from src.entities.item import ItemInstance
            foraged = ItemInstance(instance_id=f"herb_{uuid.uuid4().hex[:8]}", item_def_id="raw_herbs", quality=0.75, freshness=100.0, owner_id=npc.id)
            npc.inventory.append(foraged)
            npc.record_biographical_entry(tick, time_iso, "HERBAL_FORAGING", f"Foraged wild herbs and flora in {npc.location_id}.")
            return {"success": True, "hobby": "herbal_foraging_botany"}

        npc.adjust_feeling("contentment", 5.0)
        return {"success": True, "hobby": hobby_type}

    @staticmethod
    def spy_on_unfaithful_spouse(spouse: NPC, unfaithful_spouse: NPC, context: Any = None) -> Dict[str, Any]:
        """
        Suspicious spouse stalks/spies on unfaithful spouse to confirm rumors of infidelity.
        If caught in the act in a private or secluded room, confirms suspicion with 100% evidence!
        """
        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"

        # Commute to unfaithful spouse's current location
        spouse.location_id = unfaithful_spouse.location_id
        spouse.current_action = f"COMMUTE_TO_{unfaithful_spouse.location_id}"

        # Check if unfaithful spouse is co-located with a non-spouse lover in an intimate/private setting
        rom_eng = context.get_service("affinity_link_engine") if context and hasattr(context, "get_service") else None
        rival_lover = None
        if hasattr(context, "npcs"):
            for p in context.npcs.values():
                if p.id not in (spouse.id, unfaithful_spouse.id) and p.location_id == unfaithful_spouse.location_id and getattr(p, "is_alive", True):
                    bond = rom_eng.get_or_create_bond(unfaithful_spouse.id, p.id, context=context) if rom_eng else None
                    if bond and (bond.affinity_metric_a >= 30.0 or bond.physical_attraction >= 35.0):
                        rival_lover = p
                        break

        if rival_lover:
            # CAUGHT IN THE ACT! Evidence confirmed!
            sp_profile = getattr(spouse, "social_profile", {}) or {}
            sp_profile["suspicion_evidence_score"] = 100.0
            spouse.adjust_feeling("suspicion", 50.0)
            spouse.adjust_feeling("jealousy", 60.0)
            spouse.adjust_feeling("resentment", 60.0)

            spouse.record_biographical_entry(
                tick, time_iso, "INFIDELITY_CAUGHT_IN_ACT",
                f"Stalked and caught unfaithful spouse {unfaithful_spouse.name} in a clandestine intimate rendezvous with {rival_lover.name} at {spouse.location_id}!"
            )

            # Trigger immediate telemetry_alert cascade!
            details = {"witnesses_count": 1, "witness_ids": [spouse.id]}
            telemetry_alert = rom_eng.check_and_emit_relational_scandals(unfaithful_spouse, rival_lover, details, context, tick) if rom_eng else None
            return {"success": True, "caught_in_act": True, "rival_lover": rival_lover.name, "telemetry_alert": telemetry_alert}

        # No direct conclave_meet observed in this location yet
        sp_profile = getattr(spouse, "social_profile", {}) or {}
        sp_profile["suspicion_evidence_score"] = min(100.0, float(sp_profile.get("suspicion_evidence_score", 0.0)) + 15.0)
        spouse.record_biographical_entry(
            tick, time_iso, "SPYING_ON_SPOUSE",
            f"Stalked and monitored spouse {unfaithful_spouse.name} at {spouse.location_id}; suspicion remains uncalmed."
        )
        return {"success": True, "caught_in_act": False, "evidence_score": sp_profile["suspicion_evidence_score"]}

    @staticmethod
    def interrogate_peer_about_spouse(spouse: NPC, peer: NPC, unfaithful_spouse: NPC, context: Any = None) -> Dict[str, Any]:
        """
        Suspicious spouse interrogates co-located peer to gather second-hand rumor evidence about unfaithful spouse.
        """
        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"

        ep_eng = context.get_service("epistemic_engine") if context and hasattr(context, "get_service") else None
        rumor_found = False
        if ep_eng and peer.id in ep_eng.npc_memories:
            for trace in ep_eng.npc_memories[peer.id].values():
                atom = trace.atom
                if unfaithful_spouse.id in (atom.actor_id, atom.subject_id) and any(k in (str(atom.title) + str(atom.tags) + str(atom.content)).lower() for k in ("telemetry_alert", "conclave_meet", "infidelity", "secret", "gossip")):
                    rumor_found = True
                    break

        sp_profile = getattr(spouse, "social_profile", {}) or {}
        if rumor_found:
            sp_profile["suspicion_evidence_score"] = min(100.0, float(sp_profile.get("suspicion_evidence_score", 0.0)) + 25.0)
            spouse.adjust_feeling("suspicion", 20.0)
            spouse.adjust_feeling("jealousy", 25.0)
            spouse.record_biographical_entry(
                tick, time_iso, "SPOUSAL_RUMOR_CONFIRMED_BY_PEER",
                f"Interrogated {peer.name} at {spouse.location_id} and confirmed troubling second-hand rumors regarding spouse {unfaithful_spouse.name}."
            )
            return {"success": True, "rumor_found": True, "new_evidence_score": sp_profile["suspicion_evidence_score"]}

        spouse.record_biographical_entry(
            tick, time_iso, "SPOUSAL_INTERROGATION_INCONCLUSIVE",
            f"Questioned {peer.name} regarding spouse {unfaithful_spouse.name}, but peer provided no definitive rumors."
        )
        return {"success": True, "rumor_found": False, "evidence_score": sp_profile.get("suspicion_evidence_score", 0.0)}

    @staticmethod
    def inspect_rendezvous_clues(spouse: NPC, room_id: str, context: Any = None) -> Dict[str, Any]:
        """
        Suspicious spouse inspects secluded rooms or rented lofts for forensic clues or dropped items.
        """
        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"

        ep_eng = context.get_service("epistemic_engine") if context and hasattr(context, "get_service") else None
        clues_found = False
        if ep_eng and room_id in ep_eng.room_clues:
            for atom in ep_eng.room_clues[room_id]:
                if any(k in (str(atom.title) + str(atom.tags) + str(atom.content)).lower() for k in ("telemetry_alert", "conclave_meet", "infidelity", "secret", "clandestine")):
                    clues_found = True
                    break

        sp_profile = getattr(spouse, "social_profile", {}) or {}
        if clues_found:
            sp_profile["suspicion_evidence_score"] = min(100.0, float(sp_profile.get("suspicion_evidence_score", 0.0)) + 30.0)
            spouse.adjust_feeling("suspicion", 25.0)
            spouse.record_biographical_entry(
                tick, time_iso, "RENDEZVOUS_CLUES_DISCOVERED",
                f"Inspected {room_id} and discovered physical forensic clues of clandestine rendezvous involving spouse."
            )
            return {"success": True, "clues_found": True, "evidence_score": sp_profile["suspicion_evidence_score"]}

        spouse.record_biographical_entry(
            tick, time_iso, "CLUE_INSPECTION_INCONCLUSIVE",
            f"Inspected {room_id} for signs of clandestine meetings, but found no conclusive evidence."
        )
        return {"success": True, "clues_found": False, "evidence_score": sp_profile.get("suspicion_evidence_score", 0.0)}

    @staticmethod
    def apply_equipment_and_garment_wear(npc: NPC, context: Any = None) -> float:
        """
        Calculates equipment, luxury garment, and status symbol durability decay relative to physical exertion and occupation.
        Guards, smiths, farmers, woodcutters, and adventurers incur elevated wear rates (3.5x to 4.5x).
        Pristine luxury items (> 80.0 durability) grant pride and status satisfaction.
        Tattered luxury garments (< 30.0 durability) cause embarrassment and status anxiety.
        """
        wear_mult = 1.0
        if npc.has_capability("SECURITY") or npc.has_capability("PATROL"):
            wear_mult = 4.5
        elif npc.has_capability("SMITHING") or npc.has_capability("AGRICULTURE") or npc.has_capability("CARPENTRY") or npc.has_capability("OUTLAW"):
            wear_mult = 3.5
        elif npc.has_capability("HOSPITALITY") or npc.has_capability("BAKING"):
            wear_mult = 2.0

        total_decay = 0.0
        for item in getattr(npc, "inventory", []):
            idef = context.item_definitions.get(item.item_def_id) if context and hasattr(context, "item_definitions") else None
            base_decay = float(getattr(idef, "durability_decay_rate", 0.08)) if idef else 0.08
            if base_decay <= 0.0:
                base_decay = 0.08

            item_decay = round(base_decay * wear_mult, 2)
            item.durability = max(0.0, round(item.durability - item_decay, 1))
            total_decay += item_decay

            category = str(getattr(idef, "category", "")).upper() if idef else ""
            meta = getattr(idef, "metadata", {}) if idef else {}
            prestige_val = float(meta.get("prestige_value", 0.0))

            # Emotional & Self-Perception Impact based on item condition
            if category in ("LUXURY_GARMENT", "STATUS_SYMBOL") or prestige_val >= 25.0:
                if item.durability >= 80.0:
                    npc.adjust_feeling("pride", 1.2)
                    npc.adjust_feeling("contentment", 0.8)
                elif item.durability < 30.0:
                    npc.adjust_feeling("embarrassment", 1.5)
                    npc.adjust_feeling("stress", 1.2)
                    npc.adjust_feeling("contentment", -1.0)
            elif category == "UPGRADED_EQUIPMENT" or prestige_val >= 10.0:
                if item.durability >= 75.0:
                    npc.adjust_feeling("pride", 0.8)
                elif item.durability < 30.0:
                    npc.adjust_feeling("stress", 0.6)

        return total_decay

    @staticmethod
    def notice_luxury_and_prestige_gear(observer: NPC, target: NPC, context: Any = None) -> Dict[str, Any]:
        """
        Co-located NPCs observe peer's worn luxury garments and status symbols.
        High prestige elevates peer respect & social standing, but sparks envy/jealousy in ambitious rivals.
        """
        if observer.id == target.id or not context or not hasattr(context, "item_definitions"):
            return {"noticed": False}

        total_effective_prestige = 0.0
        noticed_item_names = []

        for item in getattr(target, "inventory", []):
            idef = context.item_definitions.get(item.item_def_id)
            if idef:
                meta = getattr(idef, "metadata", {})
                p_val = float(meta.get("prestige_value", 0.0))
                if p_val > 0.0 and item.durability > 20.0:
                    eff_p = p_val * (item.durability / 100.0)
                    total_effective_prestige += eff_p
                    noticed_item_names.append(idef.name)

        if total_effective_prestige < 20.0:
            return {"noticed": False}

        # 1. Update Subjective Memory Impression Graph (Observer -> Target)
        from src.society.subjective_perception import SubjectivePerceptionEngine
        subj_eng = SubjectivePerceptionEngine.get_instance()
        co_located_peers = [
            n for n in getattr(context, "npcs", {}).values()
            if n.location_id == observer.location_id and getattr(n, "is_alive", True)
        ] if context and hasattr(context, "npcs") else []
        
        tick = context.clock.current_tick if hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {tick}"

        imp = subj_eng.observe_target_in_environment(observer, target, co_located_peers, context, tick=tick)

        # 2. Elevate Peer Respect & Social Standing in Reputation
        sp_profile = getattr(target, "social_profile", {}) or {}
        facets = sp_profile.setdefault("reputation_facets", {})
        facets["social_standing"] = min(100.0, round(facets.get("social_standing", 50.0) + 1.5, 2))

        # 3. Check Observer Ambition & Envy / Jealousy Reaction
        obs_p = getattr(observer, "personality", {}) or {}
        ambition = float(obs_p.get("ambition", 0.5))
        crime_p = float(getattr(observer, "social_profile", {}).get("crime_propensity", 0.0)) if isinstance(getattr(observer, "social_profile", None), dict) else 0.0

        if ambition >= 0.60 or crime_p >= 0.25:
            observer.adjust_feeling("envy", 6.0)
            observer.adjust_feeling("jealousy", 5.0)
        else:
            observer.adjust_feeling("contentment", 2.0)

        # Perceptual State Signature Memory: Only log when attire signature changes or after 2 days (2,880 ticks)
        seen_sigs = getattr(observer, "_seen_prestige_signatures", {})
        curr_sig = f"{target.id}__{'_'.join(sorted(noticed_item_names))}"
        last_seen = seen_sigs.get(curr_sig, 0)

        if total_effective_prestige >= 45.0 and (tick - last_seen >= 2880 or last_seen == 0):
            seen_sigs[curr_sig] = tick
            observer._seen_prestige_signatures = seen_sigs
            items_str = ", ".join(noticed_item_names[:2])
            observer.record_biographical_entry(
                tick, time_iso, "NOTICE_PRESTIGE_EQUIPMENT",
                f"Observed {target.name} flaunting fine prestige gear ({items_str}) in {observer.location_id}."
            )

        return {"noticed": True, "target_id": target.id, "total_prestige": round(total_effective_prestige, 1), "items": noticed_item_names}

    @staticmethod
    def proposition_secret_society_membership(inviter: NPC, candidate: NPC, club_id: str, context: Any = None) -> Dict[str, Any]:
        """
        ELASTIC SECRECY PROPOSITION MECHANIC:
        Members of secret societies proposition prospective candidates to join or attend trial sessions.
        Candidate evaluates invitation based on moral values, drive_p, ancillary_drive propensity, & trust toward inviter.
        """
        club_eng = context.get_service("social_club_engine") if context and hasattr(context, "get_service") else None
        if not club_eng or club_id not in club_eng.clubs:
            return {"success": False, "reason": f"Secret society '{club_id}' not registered."}

        club = club_eng.clubs[club_id]
        if candidate.id in club.member_ids:
            return {"success": False, "reason": f"{candidate.name} is already a member."}

        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"

        # Candidate Evaluation
        cand_sp = getattr(candidate, "social_profile", {}) or {}
        cand_honor = float(cand_sp.get("moral_values", {}).get("honor", 0.5)) if isinstance(cand_sp, dict) else 0.5
        
        cand_vices = getattr(candidate, "ancillary_drives", {}) or {}
        cand_crime = float(cand_vices.get("crime_propensity", 0.0)) / 100.0 if isinstance(cand_vices, dict) else 0.0
        
        cand_feelings = getattr(candidate, "feelings", {}) or {}
        cand_passion = float(cand_feelings.get("drive_p", 0.0)) / 100.0
        cand_stress = float(cand_feelings.get("stress", 0.0)) / 100.0

        op_eng = context.get_service("directional_opinion_engine") if context and hasattr(context, "get_service") else None
        trust_from_inviter = op_eng.get_net_opinion(candidate.id, inviter.id, context=context) / 100.0 if op_eng else 0.2

        # Acceptance Score Formula
        acceptance_score = (cand_passion * 35.0) + (cand_stress * 25.0) + (cand_crime * 30.0) + (trust_from_inviter * 25.0) - (cand_honor * 45.0)

        rng = context.get_stream("secret_proposition", f"{inviter.id}_{candidate.id}") if context and hasattr(context, "get_stream") else context.random
        noise = (rng.random() - 0.5) * 15.0
        acceptance_score += noise

        if acceptance_score >= 10.0:
            # Candidate Eagerly Accepts Proposition!
            club.member_ids.append(candidate.id)
            candidate.adjust_feeling("drive_p", 20.0)
            candidate.adjust_feeling("contentment", 15.0)
            candidate.adjust_feeling("pride", 10.0)
            inviter.adjust_feeling("pride", 12.0)

            desc_inv = f"Successfully propositioned {candidate.name} to swear secrecy and join {club.name}."
            desc_cand = f"Accepted {inviter.name}'s proposition, swore an oath of secrecy, and joined {club.name}!"

            inviter.record_biographical_entry(tick, time_iso, "PROPOSITIONED_SECRET_SOCIETY", desc_inv)
            candidate.record_biographical_entry(tick, time_iso, "ACCEPTED_SECRET_SOCIETY_PROPOSITION", desc_cand)

            return {"success": True, "accepted": True, "club_name": club.name, "candidate": candidate.name}
        else:
            # Candidate Refuses & Feels Indignation!
            candidate.adjust_feeling("indignation", 15.0)
            candidate.adjust_feeling("resentment", 10.0)
            inviter.adjust_feeling("embarrassment", 10.0)

            desc_inv = f"Attempted to proposition {candidate.name} for {club.name}, but was rejected with moral indignation."
            desc_cand = f"Rejected {inviter.name}'s indecent proposition to join secret society {club.name} with sharp moral disapproval!"

            inviter.record_biographical_entry(tick, time_iso, "PROPOSITION_REJECTED", desc_inv)
            candidate.record_biographical_entry(tick, time_iso, "REJECTED_SECRET_PROPOSITION", desc_cand)

            return {"success": True, "accepted": False, "reason": f"{candidate.name} rejected the proposition."}

    @staticmethod
    def drink_from_water_source(npc: NPC, water_obj: Any, context: Any = None) -> Dict[str, Any]:
        """
        NPC drinks from a public water fountain, courtyard well, or basin.
        Evaluates Subjective Object Perception + Biological Urgency + Capital Satiation ($R_sat).
        Destitute/desperate agents drink even from poor-condition sources to satisfy physical thirst.
        """
        from src.society.subjective_perception import SubjectivePerceptionEngine
        subj_eng = SubjectivePerceptionEngine.get_instance()

        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"

        # Perceive object physical state into subjective biological memory
        imp = subj_eng.observe_object_in_environment(npc, water_obj, context, tick=tick)
        eval_res = subj_eng.calculate_object_usage_suitability(npc, water_obj, context)

        if not eval_res.get("will_use", False):
            return {"success": False, "reason": eval_res.get("reason", "Deterred by poor water source condition.")}

        # Hydration & hunger relief
        npc.needs["hunger"] = max(0.0, npc.needs.get("hunger", 0.0) - 20.0)

        is_desperate = eval_res.get("is_desperate_usage", False)
        if is_desperate:
            npc.adjust_feeling("stress", 3.0)
            npc.adjust_feeling("contentment", -2.0)
            desc = f"Drank from {getattr(water_obj, 'name', 'Water Source')} in {npc.location_id} (perceived condition: Poor - Desperate Sustenance)."
        else:
            npc.adjust_feeling("contentment", 6.0)
            npc.adjust_feeling("stress", -4.0)
            desc = f"Drank clean water from {getattr(water_obj, 'name', 'Water Source')} in {npc.location_id}."

        npc.record_biographical_entry(tick, time_iso, "DRANK_FROM_WATER_SOURCE", desc)
        return {
            "success": True,
            "action": "DRINK_FROM_WATER_SOURCE",
            "is_desperate_usage": is_desperate,
            "object_id": getattr(water_obj, "id", "water_source"),
            "location_id": npc.location_id
        }

    @staticmethod
    def polish_luxury_ornament(owner: NPC, jeweler: NPC, item: ItemInstance, fee_gold: Optional[float] = None, context: Any = None) -> Dict[str, Any]:
        """
        Jeweler / Merchant polishes and restores tarnished silver watches or gold signet rings to 100% durability.
        Transfers fee closed-loop from owner to jeweler.
        """
        if owner.wealth < fee_gold:
            return {"success": False, "reason": f"{owner.name} lacks coin ({owner.wealth:.2f}g) for polishing fee ({fee_gold:.2f}g)."}

        
        if fee_gold is None:
            from src.configuration.settings import SettingsRegistry
            fee_gold = float(SettingsRegistry.get_instance().get("civic_governance").get("action_defaults", {}).get("polish_luxury_ornament_fee", 2.0))
        fee = round(max(1.00, float(fee_gold)), 2)
        owner.wealth = round(owner.wealth - fee, 2)
        jeweler.wealth = round(jeweler.wealth + fee, 2)
        jeweler.record_stat("career_earnings_gold", fee)

        item.durability = 100.0
        owner.adjust_feeling("pride", 15.0)
        owner.adjust_feeling("status_satisfaction", 20.0)
        jeweler.adjust_feeling("pride", 8.0)

        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"

        owner.record_biographical_entry(tick, time_iso, "STATUS_SYMBOL_POLISHED", f"Paid {fee:.2f}g to {jeweler.name} to polish tarnished {item.item_def_id} back to radiant condition.")
        jeweler.record_biographical_entry(tick, time_iso, "JEWELRY_POLISHING_PROVIDED", f"Earned {fee:.2f}g polishing prestige ornament {item.item_def_id} for {owner.name}.")

        return {"success": True, "fee_gold": fee, "repaired_item_id": item.instance_id}

    @staticmethod
    def apply_room_fixture_wear(room_id: str, context: Any = None) -> float:
        """
        Calculates durability decay for physical room objects (tables, chairs, benches, counters, beds, hearths)
        relative to room usage during dining, rest, drinking, or recreation.
        """
        if not room_id or not context or not hasattr(context, "objects"):
            return 0.0

        total_decay = 0.0
        for obj in context.objects.values():
            if obj.location_id == room_id and getattr(obj, "durability", 100.0) > 0.0:
                decay = 0.15
                obj.durability = max(0.0, round(obj.durability - decay, 1))
                total_decay += decay
        return total_decay

    @staticmethod
    def calculate_craftsmanship_performance(tradesman: NPC, primary_skill_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Calculates dynamic Craftsmanship Performance Score (P_craft in [0.15, 1.25]) based on:
        1. Primary Trade Skill level (0-100).
        2. Physical Dexterity & Mental Composure (0-100).
        3. Career Experience (career earnings, study ticks, completed cycles).
        4. Specialized Tool Ownership (master craftsman toolkit / specialized gear).
        Guarantees that no two NPCs execute repair or labor tasks identically unless their attributes & experience are identical!
        """
        skill_val = float(tradesman.get_skill(primary_skill_name)) if hasattr(tradesman, "get_skill") else 30.0
        
        m_attrs = getattr(tradesman, "mental_attributes", {}) or {}
        dexterity = float(m_attrs.get("dexterity", 50.0))
        composure = float(m_attrs.get("composure", 50.0))

        # Career Experience Accumulation
        earnings = float(tradesman.get_stat("career_earnings_gold"))
        study_ticks = float(tradesman.get_stat("vocational_studied_ticks"))
        exp_factor = min(1.0, (earnings / 30.0) + (study_ticks / 1000.0))

        # Specialized Tool Ownership Check
        tool_bonus = 0.20
        for item in getattr(tradesman, "inventory", []):
            if "toolkit" in item.item_def_id or "tool" in item.item_def_id:
                tool_bonus = 0.45
                break

        # Psychological Stress & Stamina Quality Drag
        curr_stress = float(tradesman.get_feeling("stress"))
        stress_drag = 0.0
        if curr_stress > 30.0:
            stress_drag = (curr_stress - 30.0) / 100.0 * 0.45

        # Weighted Craftsmanship Formula
        p_craft = (
            (0.35 * (skill_val / 100.0)) +
            (0.25 * (dexterity / 100.0)) +
            (0.15 * (composure / 100.0)) +
            (0.15 * exp_factor) +
            tool_bonus
        )
        p_craft = max(0.15, min(1.35, round(p_craft * (1.0 - stress_drag), 2)))

        if p_craft >= 0.85:
            tier = "MASTERWORK"
            durability_restore = 100.0
            quality_tag = "Masterwork Restoration"
        elif p_craft >= 0.55:
            tier = "SOLID_QUALITY"
            durability_restore = round(70.0 + (p_craft * 25.0), 1)
            quality_tag = "Solid Quality Repair"
        else:
            tier = "NOVICE_PATCHWORK"
            durability_restore = round(40.0 + (p_craft * 30.0), 1)
            quality_tag = "Novice Patchwork Repair"

        return {
            "score": p_craft,
            "tier": tier,
            "durability_restore": durability_restore,
            "quality_tag": quality_tag,
            "skill_val": skill_val,
            "dexterity": dexterity,
            "exp_factor": round(exp_factor, 2)
        }

    @staticmethod
    def repair_garments_and_gear(customer: NPC, tradesman: NPC, item: ItemInstance, fee_gold: Optional[float] = None, context: Any = None) -> Dict[str, Any]:
        """
        Tradesman repairs worn garments or tools.
        Outcome (restored durability, finish quality, customer satisfaction, and reaction)
        scales continuously with tradesman's skills, dexterity, career experience, and tools!
        """
        if customer.wealth < fee_gold:
            return {"success": False, "reason": f"{customer.name} lacks coin ({customer.wealth:.2f}g) for repair fee ({fee_gold:.2f}g)."}

        fee = round(max(0.50, float(fee_gold)), 2)
        customer.wealth = round(customer.wealth - fee, 2)
        tradesman.wealth = round(tradesman.wealth + fee, 2)
        tradesman.record_stat("career_earnings_gold", fee)

        # Attribute, Skill & Experience Differentiated Performance Evaluation
        perf = ActionRegistry.calculate_craftsmanship_performance(tradesman, primary_skill_name="crafting")
        
        # Apply restored durability relative to artisan capability
        item.durability = min(100.0, max(item.durability, perf["durability_restore"]))

        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"

        if perf["tier"] == "MASTERWORK":
            customer.adjust_feeling("contentment", 15.0)
            customer.adjust_feeling("stress", -12.0)
            customer.adjust_feeling("pride", 10.0)
            tradesman.adjust_feeling("pride", 12.0)
            desc_c = f"Paid {fee:.2f}g to Master {tradesman.name} for a radiant Masterwork Restoration of worn {item.item_def_id}!"
            desc_t = f"Earned {fee:.2f}g executing a flawless Masterwork Restoration on {customer.name}'s {item.item_def_id}."
        elif perf["tier"] == "SOLID_QUALITY":
            customer.adjust_feeling("contentment", 8.0)
            customer.adjust_feeling("stress", -6.0)
            tradesman.adjust_feeling("pride", 6.0)
            desc_c = f"Paid {fee:.2f}g to {tradesman.name} for a solid repair on worn {item.item_def_id} (restored to {item.durability:.1f}%)."
            desc_t = f"Earned {fee:.2f}g executing a solid quality repair on {customer.name}'s {item.item_def_id}."
        else:
            # Novice Patchwork Repair: Customer feels mild disappointment if charged full fee
            customer.adjust_feeling("contentment", -4.0)
            customer.adjust_feeling("stress", 2.0)
            customer.adjust_feeling("resentment", 4.0)
            tradesman.adjust_feeling("pride", 2.0)
            desc_c = f"Paid {fee:.2f}g to Novice {tradesman.name} for a patchwork repair on {item.item_def_id} (only restored to {item.durability:.1f}%)."
            desc_t = f"Earned {fee:.2f}g completing a basic patchwork repair on {customer.name}'s {item.item_def_id}."

        customer.record_biographical_entry(tick, time_iso, "EQUIPMENT_REPAIRED", desc_c)
        tradesman.record_biographical_entry(tick, time_iso, "REPAIR_SERVICE_PROVIDED", desc_t)

        # Trigger Action Reaction Engine for surrounding observers
        if context and hasattr(context, "get_service"):
            react_eng = context.get_service("action_reaction_engine")
            if react_eng and hasattr(react_eng, "evaluate_reaction") and hasattr(context, "npcs"):
                for observer in context.npcs.values():
                    if observer.id not in (customer.id, tradesman.id) and observer.location_id == customer.location_id and getattr(observer, "is_alive", True):
                        react_eng.evaluate_reaction(observer, tradesman, "REPAIR_WORK_EVALUATED", {"performance": perf, "customer_id": customer.id}, context, current_tick=tick)

        return {"success": True, "fee_gold": fee, "performance": perf, "repaired_item_id": item.instance_id}

    @staticmethod
    def repair_building_structure(owner: NPC, artisan: NPC, building: Any, fee_gold: Optional[float] = None, context: Any = None) -> Dict[str, Any]:
        """
        Property Owner (or Civic Official) hires a Carpenter or Mason to execute structural repairs on their building.
        Restores structural_integrity to 100.0%, raises property condition, and increases dynamic rental value!
        Tenants DO NOT pay for structural building repairs.
        """
        bldg_owner_id = getattr(building, "owner_id", None)
        if bldg_owner_id and owner.id != bldg_owner_id and not getattr(owner, "is_civic_role", False):
            return {"success": False, "reason": f"{owner.name} is a tenant/non-owner and cannot spend gold repairing property owned by another."}

        if owner.wealth < fee_gold:
            return {"success": False, "reason": f"{owner.name} lacks coin ({owner.wealth:.2f}g) for building repair fee ({fee_gold:.2f}g)."}

        
        if fee_gold is None:
            from src.configuration.settings import SettingsRegistry
            fee_gold = float(SettingsRegistry.get_instance().get("civic_governance").get("action_defaults", {}).get("polish_luxury_ornament_fee", 2.0))
        fee = round(max(1.00, float(fee_gold)), 2)
        owner.wealth = round(owner.wealth - fee, 2)
        artisan.wealth = round(artisan.wealth + fee, 2)
        artisan.record_stat("career_earnings_gold", fee)

        building.structural_integrity = 100.0
        building.condition_state = "PRISTINE"

        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"

        owner.adjust_feeling("contentment", 12.0)
        artisan.adjust_feeling("pride", 10.0)

        owner.record_biographical_entry(tick, time_iso, "PROPERTY_REPAIR_EXECUTED", f"Paid {fee:.2f}g to {artisan.name} for structural property repairs at {building.name}, restoring integrity to 100% and raising rental value.")
        artisan.record_biographical_entry(tick, time_iso, "COMMISSIONED_PRIVATE_CRAFT", f"Earned {fee:.2f}g executing structural building repairs at {building.name}.")

        return {"success": True, "fee_gold": fee, "building_id": building.id, "new_integrity": 100.0}

    @staticmethod
    def wash_at_well_and_groom(worker: NPC, context: Any = None) -> Dict[str, Any]:
        """
        Worker washes at the village well or river quay, removing work stains,
        restoring attire cleanliness to 100.0%, and relieving fatigue/stress.
        """
        if hasattr(worker, "attire_cleanliness"):
            worker.attire_cleanliness = 100.0
        if hasattr(worker, "work_stains"):
            worker.work_stains.clear()

        worker.adjust_feeling("contentment", 8.0)
        worker.adjust_feeling("pride", 5.0)
        worker.adjust_feeling("stress", -4.0)

        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"

        worker.record_biographical_entry(
            tick, time_iso, "GROOMING_AND_HYGIENE",
            f"Washed at the well/quay, removing work stains and restoring attire cleanliness to 100%."
        )
        return {"success": True}

    @staticmethod
    def tend_backyard_garden(worker: NPC, context: Any = None) -> Dict[str, Any]:
        """
        Commoner tends their backyard cottage garden plot off-hours,
        producing small quantities of fresh garden vegetables directly into personal stores for self-sustenance.
        """
        energy = float(worker.needs.get("energy", 100.0))
        if energy < 15.0:
            return {"success": False, "reason": f"{worker.name} is too exhausted (energy {energy:.1f}) to tend garden."}

        worker.needs["energy"] = max(0.0, energy - 10.0)
        
        # Execute subsistence recipe step
        sc_eng = context.get_service("supply_chain_engine") if context and hasattr(context, "get_service") else None
        if sc_eng and hasattr(sc_eng, "execute_production_step"):
            sc_eng.execute_production_step(worker, "tend_backyard_garden", context, tick=context.clock.current_tick if context and hasattr(context, "clock") else 0)

        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"

        worker.adjust_feeling("contentment", 5.0)
        worker.adjust_feeling("stress", -3.0)
        worker.record_biographical_entry(tick, time_iso, "SUBSISTENCE_GARDENING", f"Tended backyard cottage garden plot, harvesting fresh vegetables for personal self-sustenance.")

        return {"success": True}

    @staticmethod
    def repair_room_furniture(owner: NPC, carpenter: NPC, fixture: Any, fee_gold: Optional[float] = None, context: Any = None) -> Dict[str, Any]:
        """
        Carpenter repairs room furniture (tables, counters, benches, hearths).
        Only property owners (or civic authorities) pay to repair fixtures.
        """
        if owner.wealth < fee_gold:
            return {"success": False, "reason": f"{owner.name} lacks coin ({owner.wealth:.2f}g) for furniture repair fee ({fee_gold:.2f}g)."}

        
        if fee_gold is None:
            from src.configuration.settings import SettingsRegistry
            fee_gold = float(SettingsRegistry.get_instance().get("civic_governance").get("action_defaults", {}).get("polish_luxury_ornament_fee", 2.0))
        fee = round(max(1.00, float(fee_gold)), 2)
        owner.wealth = round(owner.wealth - fee, 2)
        carpenter.wealth = round(carpenter.wealth + fee, 2)
        carpenter.record_stat("career_earnings_gold", fee)

        # Attribute, Skill & Experience Differentiated Performance Evaluation
        perf = ActionRegistry.calculate_craftsmanship_performance(carpenter, primary_skill_name="carpentry")
        
        # Apply restored durability relative to carpenter capability
        fixture.durability = min(100.0, max(getattr(fixture, "durability", 0.0), perf["durability_restore"]))

        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"

        if perf["tier"] == "MASTERWORK":
            owner.adjust_feeling("contentment", 14.0)
            carpenter.adjust_feeling("pride", 12.0)
            desc_o = f"Paid {fee:.2f}g to Master Carpenter {carpenter.name} for a pristine Masterwork Restoration of {fixture.name}!"
            desc_c = f"Earned {fee:.2f}g executing a pristine Masterwork Restoration on {fixture.name} at {fixture.location_id}."
        elif perf["tier"] == "SOLID_QUALITY":
            owner.adjust_feeling("contentment", 8.0)
            carpenter.adjust_feeling("pride", 6.0)
            desc_o = f"Paid {fee:.2f}g to Carpenter {carpenter.name} for a solid repair on {fixture.name} (restored to {fixture.durability:.1f}%)."
            desc_c = f"Earned {fee:.2f}g completing a solid repair on {fixture.name} for {owner.name}."
        else:
            owner.adjust_feeling("contentment", -2.0)
            carpenter.adjust_feeling("pride", 2.0)
            desc_o = f"Paid {fee:.2f}g to Novice {carpenter.name} for a basic patchwork repair on {fixture.name} (only restored to {fixture.durability:.1f}%)."
            desc_c = f"Earned {fee:.2f}g executing a basic patchwork repair on {fixture.name}."

        owner.record_biographical_entry(tick, time_iso, "FURNITURE_REPAIRED", desc_o)
        carpenter.record_biographical_entry(tick, time_iso, "CARPENTRY_REPAIR_PROVIDED", desc_c)

        # Trigger Action Reaction Engine for surrounding observers
        if context and hasattr(context, "get_service"):
            react_eng = context.get_service("action_reaction_engine")
            if react_eng and hasattr(react_eng, "evaluate_reaction") and hasattr(context, "npcs"):
                for observer in context.npcs.values():
                    if observer.id not in (owner.id, carpenter.id) and observer.location_id == owner.location_id and getattr(observer, "is_alive", True):
                        react_eng.evaluate_reaction(observer, carpenter, "REPAIR_WORK_EVALUATED", {"performance": perf, "owner_id": owner.id}, context, current_tick=tick)

        return {"success": True, "fee_gold": fee, "performance": perf, "fixture_id": fixture.id}

    @staticmethod
    def offer_intimate_companionship(provider: NPC, client: NPC, fee_gold: Optional[float] = None, context: Any = None) -> Dict[str, Any]:
        """
        State-Driven Transgressive Survival Income:
        Destitute or financially strained agents offer intimate body experiences / companionship for gold.
        Transfers gold closed-loop from client to provider, relieving financial strain while generating complex emotional trade-offs.
        """
        if provider.id == client.id or not getattr(client, "is_alive", True):
            return {"success": False, "reason": "Invalid transaction target."}

        
        if fee_gold is None:
            from src.configuration.settings import SettingsRegistry
            fee_gold = float(SettingsRegistry.get_instance().get("civic_governance").get("action_defaults", {}).get("polish_luxury_ornament_fee", 2.0))
        fee = round(max(1.00, float(fee_gold)), 2)
        if client.wealth < fee:
            return {"success": False, "reason": f"{client.name} has insufficient wealth ({client.wealth:.2f}g) for intimate service fee ({fee:.2f}g)."}

        # Closed-loop gold transfer: client pays provider
        client.wealth = round(client.wealth - fee, 2)
        provider.wealth = round(provider.wealth + fee, 2)
        provider.record_stat("career_earnings_gold", fee)

        # Provider somatic & financial relief
        provider.needs["hunger"] = max(0.0, provider.needs.get("hunger", 0.0) - 25.0)
        provider.adjust_feeling("stress", -15.0)
        provider.adjust_feeling("contentment", 10.0)

        # Provider emotional & moral trade-off
        mv = getattr(provider, "social_profile", {}).get("moral_values", {}) if isinstance(getattr(provider, "social_profile", None), dict) else {}
        honor = float(mv.get("honor", 0.5))
        if honor >= 0.5:
            provider.adjust_feeling("guilt", 15.0)
            provider.adjust_feeling("pride", -8.0)
        else:
            provider.adjust_feeling("pride", 5.0)

        # Client somatic & interaction_b tension relief
        client.unmet_intimacy_tension = max(0.0, getattr(client, "unmet_intimacy_tension", 0.0) - 40.0)
        client.needs["social"] = min(100.0, client.needs.get("social", 50.0) + 30.0)
        client.adjust_feeling("stress", -12.0)
        client.adjust_feeling("contentment", 15.0)

        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"

        provider.record_biographical_entry(
            tick, time_iso, "INTIMATE_COMPANIONSHIP_PROVIDED",
            f"Earned {fee:.2f}g gold providing intimate body experience / companionship to {client.name} in {provider.location_id}."
        )
        client.record_biographical_entry(
            tick, time_iso, "INTIMATE_COMPANIONSHIP_RECEIVED",
            f"Paid {fee:.2f}g gold for intimate body experience / companionship with {provider.name} in {provider.location_id}."
        )

        return {"success": True, "fee_gold": fee, "provider_id": provider.id, "client_id": client.id}
    @staticmethod
    def eat(npc: NPC, item_instance: ItemInstance) -> bool:
        if item_instance in npc.inventory:
            npc.inventory.remove(item_instance)
            npc.needs["hunger"] = max(0.0, npc.needs.get("hunger", 0.0) - 40.0)
            npc.adjust_feeling("contentment", 15.0)
            return True
        return False

    @staticmethod
    def sleep(npc: NPC, context: Optional[Any] = None) -> bool:
        """Calibrated Sleep Energy Recovery loaded dynamically from data/settings/physiology.json."""
        from src.configuration.settings import SettingsRegistry
        phys_cfg = SettingsRegistry.get_instance().get("physiology")
        sleep_cfg = phys_cfg.get("sleep_recovery", {})
        energy_gain = float(sleep_cfg.get("energy_gain_per_hour", 14.0))
        stress_relief = float(sleep_cfg.get("stress_relief_per_hour", -12.0))

        # High stress insomnia penalty
        curr_stress = float(npc.get_feeling("stress"))
        if curr_stress > 60.0:
            energy_gain *= 0.65  # Insomnia impairs stamina restoration
            stress_relief *= 0.50

        r_loc = (npc.location_id or "").lower()
        is_outdoor = any(k in r_loc for k in ("square", "plaza", "quay", "street", "road", "field", "garden", "market"))
        if is_outdoor:
            energy_gain *= float(sleep_cfg.get("outdoor_sleep_penalty_multiplier", 0.50))
            stress_relief = float(sleep_cfg.get("outdoor_sleep_stress_gain", 6.0))
            npc.adjust_feeling("contentment", -float(sleep_cfg.get("outdoor_sleep_contentment_penalty", 8.0)))
            npc.adjust_feeling("stress", stress_relief)
        else:
            npc.adjust_feeling("stress", stress_relief)
            npc.adjust_feeling("contentment", 6.0)

        npc.needs["energy"] = min(100.0, npc.needs.get("energy", 0.0) + energy_gain)
        if context:
            rhythm_eng = context.get_service("dynamic_daily_rhythm_engine") if hasattr(context, "get_service") else None
            if rhythm_eng and hasattr(rhythm_eng, "process_sleep_memory_consolidation"):
                tick = context.clock.current_tick if hasattr(context, "clock") and context.clock else 0
                rhythm_eng.process_sleep_memory_consolidation(npc, tick, context)
        return True

    @staticmethod
    def work(npc: NPC, context: Optional[Any] = None) -> float:
        occ = getattr(npc, "occupation", "Commoner").lower()
        work_rate = float(npc.physical_attributes.get("work_rate", 55.0))
        from src.entities.occupations import OccupationRegistry
        occ_reg = OccupationRegistry.get_instance()
        occ_spec = occ_reg.get_occupation_spec(occ)
        base_hourly_wage = float(occ_spec.get("base_hourly_wage", 1.20))
        base_earned = base_hourly_wage * (work_rate / 50.0)

        wage_multiplier = 1.0
        fatigue_mult = 1.0
        labor_category = "REGULAR_SHIFT"
        job_role_title = npc.occupation or "Laborer"

        # Check Upgraded Equipment Multipliers (Wheelbarrows, Plows, Master Toolkits)
        equip_ids = [i.item_def_id for i in getattr(npc, "inventory", []) if getattr(i, "durability", 100.0) > 20.0]
        if "reinforced_iron_plow" in equip_ids and (npc.has_capability("AGRICULTURE") or npc.get_occupation_spec().get("primary_skill") == "farming"):
            wage_multiplier *= 1.75
            fatigue_mult *= 0.60
        elif "heavy_iron_wheelbarrow" in equip_ids:
            wage_multiplier *= 1.60
            fatigue_mult *= 0.65

        if "master_craftsman_toolkit" in equip_ids:
            wage_multiplier *= 1.40

        # Check Surge Requisition or Overtime
        if context:
            tick = context.clock.current_tick if hasattr(context, "clock") and context.clock else 0
            hour = context.clock.current_virtual_time.hour if hasattr(context, "clock") and context.clock else (tick // 60) % 24
            time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {tick}"

            # 1. Surge Job (e.g. Extra Bartender, Deputy Watchman)
            demand_eng = context.get_service("workplace_labor_demand_engine") if hasattr(context, "get_service") else None
            if demand_eng and hasattr(demand_eng, "active_requisitions"):
                for req in demand_eng.active_requisitions.values():
                    if req.is_active and req.assigned_npc_id == npc.id:
                        wage_multiplier = req.hourly_wage_multiplier
                        labor_category = "CASUAL_SURGE"
                        job_role_title = req.job_title
                        break

            # 2. Overtime Shift Check
            if labor_category == "REGULAR_SHIFT":
                from src.entities.occupations import OccupationRegistry
                occ_reg = OccupationRegistry.get_instance()
                shift = occ_reg.get_shift_window(npc.occupation)
                if shift.is_overtime_window(hour):
                    wage_multiplier = shift.overtime_multiplier
                    labor_category = "OVERTIME"

        earned = round(base_earned * wage_multiplier, 1)

        # Closed-loop wage payment (Strict conservation: no unbacked fiat minting!)
        actual_paid = 0.0
        is_sacred = npc.has_capability("PASTORAL") or (hasattr(npc, "get_occupation_spec") and npc.get_occupation_spec().get("required_skill_name") == "theology")
        comforted_count = 0
        alms_given_count = 0

        if context:
            from src.entities.occupations import OccupationRegistry
            occ_reg = OccupationRegistry.get_instance()
            is_civic = occ_reg.is_civic(npc.occupation) or "watch" in job_role_title.lower()
            treasury = getattr(context, "municipal_treasury", None)

            if is_sacred:
                # Sacred / Clergy: living compensation is drawn from accumulated parish member levies / tithes
                aid_eng = context.get_service("fraternal_aid_engine") if hasattr(context, "get_service") else None
                if aid_eng and hasattr(aid_eng, "lodges"):
                    parish_chest = aid_eng.lodges.get("aid_sacred_hearth_alms")
                    if parish_chest:
                        stipend = min(earned, max(0.0, round(parish_chest.treasury_balance - 5.0, 2)))
                        if stipend > 0:
                            parish_chest.treasury_balance = round(parish_chest.treasury_balance - stipend, 2)
                            actual_paid = stipend
            elif is_civic and treasury and hasattr(treasury, "balance"):
                if treasury.balance >= earned:
                    treasury.balance = round(treasury.balance - earned, 2)
                    actual_paid = earned
                else:
                    actual_paid = max(0.0, float(treasury.balance))
                    treasury.balance = 0.0
            elif npc.work_location_id:
                bldg = context.find_building_by_id(npc.work_location_id)
                if bldg and bldg.owner_id and bldg.owner_id != npc.id:
                    owner = context.npcs.get(bldg.owner_id)
                    if owner and getattr(owner, "wealth", 0.0) >= (earned + 10.0):
                        owner.wealth = round(owner.wealth - earned, 2)
                        actual_paid = earned
                elif bldg and bldg.owner_id == npc.id:
                    # Self-employed proprietor (Aldous, Greta, Silas): earns by selling produced goods/ale, not fiat wages!
                    actual_paid = 0.0
            elif not npc.work_location_id and treasury and hasattr(treasury, "balance"):
                if treasury.balance >= earned:
                    treasury.balance = round(treasury.balance - earned, 2)
                    actual_paid = earned
        else:
            # Standalone unit test without context
            actual_paid = earned

        if actual_paid > 0:
            npc.wealth = round(npc.wealth + actual_paid, 2)
        energy_drain = round(8.0 * max(1.0, wage_multiplier * 0.9) * fatigue_mult, 1)
        npc.needs["energy"] = max(0.0, round(npc.needs.get("energy", 0.0) - energy_drain, 1))
        npc.adjust_feeling("contentment", 2.0)
        if wage_multiplier > 1.2 or getattr(npc, "economic_role", "") in ("WHOLESALE_PROCESSOR", "UNSKILLED_LABOR", "PRIMARY_PRODUCER"):
            npc.adjust_feeling("stress", 1.5)
        npc.record_stat("career_earnings_gold", earned)
        ActionRegistry.apply_equipment_and_garment_wear(npc, context)
        ActionRegistry.apply_room_fixture_wear(npc.location_id, context)

        # Dynamic Work Stain & Attire Cleanliness Degradation
        if hasattr(npc, "attire_cleanliness"):
            npc.attire_cleanliness = max(0.0, round(npc.attire_cleanliness - 5.0, 1))

        if hasattr(npc, "work_stains"):
            stains = getattr(npc, "work_stains", []) or []
            p_skill = npc.get_occupation_spec().get("primary_skill", "crafting") if hasattr(npc, "get_occupation_spec") else "crafting"
            if p_skill == "smithing" and "CHARCOAL_SOOT" not in stains:
                stains.append("CHARCOAL_SOOT")
            elif p_skill in ("baking", "milling") and "FLOUR_DUST" not in stains:
                stains.append("FLOUR_DUST")
            elif p_skill == "farming" and "MUD_SPLASH" not in stains:
                stains.append("MUD_SPLASH")
            npc.work_stains = stains

        if context and hasattr(context, "clock") and context.clock:
            tick = context.clock.current_tick
            time_iso = context.clock.current_virtual_time_iso

            # Physical commodity production step with dynamic bottleneck response
            sc_eng = context.get_service("supply_chain_engine")
            if sc_eng and hasattr(sc_eng, "execute_production_step"):
                if npc.has_capability("BAKING"):
                    # If flour is dry, small-batch mill flour first
                    if sc_eng.get_stock_level("flour") < 1.0 and sc_eng.get_stock_level("raw_wheat") >= 1.0:
                        sc_eng.execute_production_step(npc, "mill_flour", context, tick=tick)
                    else:
                        sc_eng.execute_production_step(npc, "bake_bread", context, tick=tick)
                elif npc.has_capability("MILLING"):
                    sc_eng.execute_production_step(npc, "mill_flour", context, tick=tick)
                elif npc.has_capability("AGRICULTURE"):
                    # If flour is critically low, farmers assist in grinding flour
                    if sc_eng.get_stock_level("flour") < 8.0 and sc_eng.get_stock_level("raw_wheat") >= 2.0:
                        sc_eng.execute_production_step(npc, "mill_flour", context, tick=tick)
                    else:
                        sc_eng.execute_production_step(npc, "harvest_wheat", context, tick=tick)
                elif getattr(npc, "economic_role", "") in ("UNSKILLED_LABOR", "PRIMARY_PRODUCER") and not npc.has_capability("AGRICULTURE"):
                    firewood_stock = sc_eng.get_stock_level("firewood")
                    timber_stock = sc_eng.get_stock_level("raw_timber")
                    if firewood_stock >= 40.0 and timber_stock < 25.0:
                        sc_eng.execute_production_step(npc, "fell_timber", context, tick=tick)
                    elif firewood_stock < 40.0 and timber_stock >= 1.0:
                        sc_eng.execute_production_step(npc, "split_firewood", context, tick=tick)
                    elif timber_stock < 25.0:
                        sc_eng.execute_production_step(npc, "fell_timber", context, tick=tick)
                elif npc.has_capability("SMITHING") or getattr(npc, "economic_role", "") == "WHOLESALE_PROCESSOR":
                    if sc_eng.get_stock_level("iron_ingot") < 8.0 and sc_eng.get_stock_level("raw_iron_ore") >= 1.0:
                        sc_eng.execute_production_step(npc, "smelt_iron", context, tick=tick)
                    else:
                        sc_eng.execute_production_step(npc, "forge_tools", context, tick=tick)
                else:
                    occ_recipe_map = {
                        "carpenter": "craft_furniture",
                        "innkeeper": "brew_ale",
                        "woodcutter": "fell_timber",
                        "laborer": "split_firewood"
                    }
                    for occ_k, r_id in occ_recipe_map.items():
                        if occ_k in occ:
                            sc_eng.execute_production_step(npc, r_id, context, tick=tick)
                            break

            if is_sacred:
                # Pastoral Community Support Tasks:
                # 1. Pastoral Counseling & Grief/Stress Consolation
                for parishioner in context.npcs.values():
                    if parishioner.id != npc.id and getattr(parishioner, "is_alive", True):
                        if parishioner.location_id in (npc.location_id, "room_chapel", "room_village_square"):
                            p_grief = float(parishioner.get_feeling("grief"))
                            p_stress = float(parishioner.get_feeling("stress"))
                            if p_grief > 20.0 or p_stress > 40.0:
                                parishioner.adjust_feeling("grief", -25.0)
                                parishioner.adjust_feeling("stress", -20.0)
                                parishioner.adjust_feeling("tenderness", 10.0)
                                comforted_count += 1
                                parishioner.record_biographical_entry(
                                    tick, time_iso, "PASTORAL_CARE_RECEIVED",
                                    f"Received spiritual counsel, blessing, and comfort from Father {npc.name}."
                                )
                                if comforted_count >= 2:
                                    break

                # 2. Sacred Liturgy & Altar Offerings
                if "chapel" in (npc.location_id or "").lower():
                    npc.adjust_feeling("contentment", 4.0)
                    for attendee in context.npcs.values():
                        if attendee.location_id == npc.location_id and attendee.id != npc.id:
                            attendee.adjust_feeling("contentment", 3.0)
                            attendee.adjust_feeling("stress", -5.0)
                            sp = getattr(attendee, "social_profile", {}) or {}
                            facets = sp.setdefault("reputation_facets", {})
                            facets["moral_piety"] = min(100.0, round(facets.get("moral_piety", 50.0) + 2.0, 2))
                            # Voluntary altar offering from solvent worshippers
                            if float(getattr(attendee, "wealth", 0.0)) >= 12.0:
                                offering = 0.10
                                attendee.wealth = round(attendee.wealth - offering, 2)
                                aid_eng = context.get_service("fraternal_aid_engine") if hasattr(context, "get_service") else None
                                if aid_eng and "aid_sacred_hearth_alms" in aid_eng.lodges:
                                    aid_eng.lodges["aid_sacred_hearth_alms"].treasury_balance = round(
                                        aid_eng.lodges["aid_sacred_hearth_alms"].treasury_balance + offering, 2
                                    )

                # 3. Parish Alms & Bread Distribution to Destitute
                aid_eng = context.get_service("fraternal_aid_engine") if hasattr(context, "get_service") else None
                if aid_eng and "aid_sacred_hearth_alms" in aid_eng.lodges:
                    parish_chest = aid_eng.lodges["aid_sacred_hearth_alms"]
                    for poor_citizen in context.npcs.values():
                        if poor_citizen.id != npc.id and getattr(poor_citizen, "is_alive", True):
                            if poor_citizen.location_id in (npc.location_id, "room_chapel", "room_village_square"):
                                if float(poor_citizen.wealth) < 5.0 and float(poor_citizen.needs.get("hunger", 0.0)) > 50.0:
                                    if parish_chest.treasury_balance >= 0.50:
                                        parish_chest.treasury_balance = round(parish_chest.treasury_balance - 0.50, 2)
                                        poor_citizen.needs["hunger"] = max(0.0, poor_citizen.needs.get("hunger", 0.0) - 35.0)
                                        poor_citizen.adjust_feeling("contentment", 8.0)
                                        poor_citizen.adjust_feeling("stress", -6.0)
                                        alms_given_count += 1
                                        poor_citizen.record_biographical_entry(
                                            tick, time_iso, "PARISH_ALMS_RECEIVED",
                                            f"Received parish bread sustenance distributed by Father {npc.name}."
                                        )
                                        break

                care_details = []
                if comforted_count > 0:
                    care_details.append(f"consoled {comforted_count} parishioners")
                if alms_given_count > 0:
                    care_details.append(f"distributed alms to {alms_given_count} destitute citizens")
                detail_str = f" ({', '.join(care_details)})" if care_details else ""

                npc.record_biographical_entry(
                    tick, time_iso, "PASTORAL_COMMUNITY_CARE",
                    f"Administered sacred liturgy and pastoral community care{detail_str} (living stipend: {actual_paid:.1f}g from parish tithes).",
                    {"stipend_gold": actual_paid, "source": "parish_member_levies"}
                )
            else:
                npc.record_biographical_entry(
                    tick, time_iso, "ECONOMIC_LABOR",
                    f"Worked as {job_role_title} ({labor_category.lower()}), earning {earned:.1f}g (multiplier: {wage_multiplier:.1f}x).",
                    {"earned_gold": earned, "labor_category": labor_category, "multiplier": wage_multiplier}
                )

        return earned

    @staticmethod
    def execute_private_interaction_channel_b(actor: NPC, partner: NPC, current_tick: int = 0, context: Optional[Any] = None) -> Dict[str, Any]:
        """
        Bilateral Consensual InteractionB Execution with Spatial Privacy and TelemetryAlert Radiance:
        1. Evaluates mutual consent, co-location, and partner somatic state.
        2. Applies emotional gains if consensual; applies rejection grief if refused.
        3. Emits ambient telemetry_alert waves if witnessed or breach of monogamy.
        """
        from src.society.affinity_link import AffinityLinkEngine
        rom_eng = context.get_service("affinity_link_engine") if context and hasattr(context, "get_service") else AffinityLinkEngine()

        consented, reason, details = rom_eng.evaluate_consent_and_privacy(actor, partner, "private_interaction_channel_b", context)
        from src.configuration.settings import SettingsRegistry
        rom_cfg = SettingsRegistry.get_instance().get("romance_and_bonds")
        act_cfg = rom_cfg.get("actions", {}).get("private_interaction_channel_b", {})

        if not consented:
            rejection_grief = float(act_cfg.get("rejection_grief", 12.0))
            actor.adjust_feeling("grief", rejection_grief)
            actor.adjust_feeling("stress", 10.0)
            return {"success": False, "action": "PRIVATE_INTERACTION_CHANNEL_B", "reason": reason, "details": details}

        p_gain = float(act_cfg.get("passion_gain", 35.0))
        t_gain = float(act_cfg.get("tenderness_gain", 30.0))
        s_relief = float(act_cfg.get("stress_relief", -25.0))
        l_relief = float(act_cfg.get("loneliness_relief", -30.0))
        soc_gain = float(act_cfg.get("social_gain", 35.0))

        # Bond lookup
        bond = rom_eng.get_or_create_bond(actor.id, partner.id)

        # Discharge acute drive_p and interaction_b tension upon physical union
        actor.feelings["drive_p"] = max(0.0, round(float(actor.get_feeling("drive_p")) * 0.15, 2))
        partner.feelings["drive_p"] = max(0.0, round(float(partner.get_feeling("drive_p")) * 0.15, 2))
        actor.unmet_intimacy_tension = 0.0
        partner.unmet_intimacy_tension = 0.0

        # Physical Exertion: InteractionB consumes physical energy (-15.0 energy)
        actor.needs["energy"] = max(0.0, round(float(actor.needs.get("energy", 100.0)) - 15.0, 2))
        partner.needs["energy"] = max(0.0, round(float(partner.needs.get("energy", 100.0)) - 15.0, 2))

        # State-Driven Affective Conditioning (Inebriation, Anger/Frustration, Loving DriveP, One-Sidedness)
        actor_inebriated = float(actor.get_feeling("inebriation")) > 20.0 or float(actor.get_feeling("ancillary_drive")) > 30.0
        partner_inebriated = float(partner.get_feeling("inebriation")) > 20.0 or float(partner.get_feeling("ancillary_drive")) > 30.0
        actor_angry = float(actor.get_feeling("anger")) > 50.0 or float(actor.get_feeling("stress")) > 65.0
        loving_passion = float(actor.get_feeling("drive_p")) > 50.0 and bond.affinity_metric_a > 50.0
        one_sided = bond.affinity_metric_a < 20.0

        desc_suffix = ""

        if actor_inebriated or partner_inebriated:
            p_gain *= 0.50
            s_relief *= 0.40
            desc_suffix = " (clumsy inebriated encounter)"
        elif actor_angry:
            s_relief *= 1.30
            t_gain = 0.0
            bond.trust = max(0.0, bond.trust - 2.0)
            partner.adjust_feeling("resentment", 8.0)
            desc_suffix = " (intense, physically aggressive catharsis)"
        elif loving_passion:
            p_gain *= 1.50
            t_gain *= 1.50
            s_relief *= 1.40
            actor.adjust_feeling("contentment", 25.0)
            partner.adjust_feeling("contentment", 25.0)
            desc_suffix = " (deeply passionate, ecstatic affinity_tier embrace)"
        elif one_sided:
            actor.adjust_feeling("guilt", 12.0)
            partner.adjust_feeling("stress", 10.0)
            desc_suffix = " (hesitant, emotionally one-sided encounter)"

        # Social Irritability / Tension Friction under high stress
        if float(actor.get_feeling("stress")) > 50.0 or float(partner.get_feeling("stress")) > 50.0:
            s_relief *= 0.50
            t_gain *= 0.60
            partner.adjust_feeling("resentment", 6.0)

        actor.adjust_feeling("drive_p", p_gain)
        partner.adjust_feeling("drive_p", p_gain)
        actor.adjust_feeling("tenderness", t_gain)
        partner.adjust_feeling("tenderness", t_gain)
        actor.adjust_feeling("stress", s_relief)
        partner.adjust_feeling("stress", s_relief)
        actor.adjust_feeling("loneliness", l_relief)
        partner.adjust_feeling("loneliness", l_relief)
        actor.needs["social"] = min(100.0, actor.needs.get("social", 50.0) + soc_gain)
        partner.needs["social"] = min(100.0, partner.needs.get("social", 50.0) + soc_gain)


        # Detailed InteractionB Channel Dynamics & Traumatic/Transactional/Somatic Effects
        consent_channel = details.get("consent_channel", "AFFINITY_TIER")
        time_iso = context.clock.current_virtual_time_iso if (context and hasattr(context, "clock") and context.clock) else f"Tick {current_tick}"

        if consent_channel == "OVERRIDE_LEVERAGE":
            partner.adjust_feeling("stress", 25.0)
            partner.adjust_feeling("resentment", 30.0)
            partner.adjust_feeling("grief", 20.0)
            if hasattr(partner, "add_status_tag"):
                partner.add_status_tag("TAG_COUPLED_STATE")
                partner.add_status_tag("TAG_COERCED_VICTIM")
            if hasattr(actor, "add_status_tag"):
                actor.add_status_tag("TAG_COERCIVE_PREDATOR")
            actor.adjust_feeling("guilt", 15.0)
            actor.adjust_feeling("stress", 10.0)

            if hasattr(partner, "_ensure_affective_state"):
                partner._ensure_affective_state()
                p_aff = partner.affective_state
                p_aff.pleasure = max(-1.0, round(p_aff.pleasure - 0.35, 2))
                p_aff.arousal = min(1.0, round(p_aff.arousal + 0.40, 2))

            partner.record_biographical_entry(
                current_tick, time_iso, "COERCIVE_INTIMACY_EXPLOITATION",
                f"Subjected to coerced intimate compliance by {actor.name} at {actor.location_id} via tier_2_override social influence_weight."
            )
            actor.record_biographical_entry(
                current_tick, time_iso, "COERCIVE_INTIMACY_EXPLOITATION",
                f"Enforced non-consensual override_leverage intimate compliance over {partner.name} at {actor.location_id} via tier_2_override influence_weight."
            )

        elif consent_channel == "TRANSACTIONAL_PRAGMATIC":
            patronage_amt = min(getattr(actor, "wealth", 0.0), 3.50)
            actor.wealth = max(0.0, round(actor.wealth - patronage_amt, 2))
            partner.wealth = round(partner.wealth + patronage_amt, 2)
            if hasattr(partner, "record_stat"):
                partner.record_stat("career_earnings_gold", patronage_amt)

            partner.needs["hunger"] = max(0.0, round(partner.needs.get("hunger", 0.0) - 25.0, 2))
            if hasattr(partner, "add_status_tag"):
                partner.add_status_tag("TAG_ABSTRACTED_STATE")

            if hasattr(partner, "_ensure_affective_state"):
                partner._ensure_affective_state()
                p_aff = partner.affective_state
                p_aff.pleasure = max(-1.0, round(p_aff.pleasure - 0.10, 2))

            partner.record_biographical_entry(
                current_tick, time_iso, "TRANSACTIONAL_INTIMACY_EXCHANGE",
                f"Engaged in pragmatic transactional interaction_b with {actor.name} at {actor.location_id} in exchange for material patronage ({patronage_amt:.2f}g)."
            )
            actor.record_biographical_entry(
                current_tick, time_iso, "TRANSACTIONAL_INTIMACY_EXCHANGE",
                f"Provided {patronage_amt:.2f}g financial support and patronage during transactional interaction_b with {partner.name} at {actor.location_id}."
            )

        elif consent_channel == "SOMATIC_COMFORT":
            partner.adjust_feeling("stress", -35.0)
            partner.adjust_feeling("grief", -30.0)
            partner.adjust_feeling("tenderness", 25.0)

            if hasattr(partner, "_ensure_affective_state"):
                partner._ensure_affective_state()
                p_aff = partner.affective_state
                p_aff.pleasure = min(1.0, round(p_aff.pleasure + 0.30, 2))
                p_aff.arousal = max(-1.0, round(p_aff.arousal - 0.25, 2))

            partner.record_biographical_entry(
                current_tick, time_iso, "SOMATIC_COMFORT_INTIMACY",
                f"Shared intense physical warmth and somatic comfort with {actor.name} at {actor.location_id} to alleviate acute grief and exhaustion."
            )
            actor.record_biographical_entry(
                current_tick, time_iso, "SOMATIC_COMFORT_INTIMACY",
                f"Provided somatic comfort and soothing physical presence to {partner.name} during acute distress at {actor.location_id}."
            )

        elif consent_channel == "DUTY_ALLIANCE":
            bond.trust = min(100.0, round(bond.trust + 5.0, 2))
            actor.adjust_feeling("contentment", 20.0)
            partner.adjust_feeling("contentment", 20.0)

            actor.record_biographical_entry(
                current_tick, time_iso, "MARITAL_DUTY_INTIMACY",
                f"Fulfilled spousal marital interaction_b duties with {partner.name} at {actor.location_id}."
            )
            partner.record_biographical_entry(
                current_tick, time_iso, "MARITAL_DUTY_INTIMACY",
                f"Fulfilled spousal marital interaction_b duties with {actor.name} at {actor.location_id}."
            )

        elif consent_channel == "HEDONIC_VICE":
            actor.adjust_feeling("drive_p", 30.0)
            partner.adjust_feeling("drive_p", 30.0)
            actor.adjust_feeling("guilt", 8.0)
            partner.adjust_feeling("guilt", 8.0)
            if hasattr(partner, "add_status_tag"):
                partner.add_status_tag("TAG_HEDONIC_TRYST")

            actor.record_biographical_entry(
                current_tick, time_iso, "HEDONIC_VICE_TRYST",
                f"Engaged in an uninhibited, ancillary_drive-driven intimate encounter with {partner.name} while under inebriated intoxication at {actor.location_id}."
            )
            partner.record_biographical_entry(
                current_tick, time_iso, "HEDONIC_VICE_TRYST",
                f"Engaged in an uninhibited, ancillary_drive-driven intimate encounter with {actor.name} while under inebriated intoxication at {actor.location_id}."
            )

        # Bond enhancement
        bond.affinity_metric_a = min(100.0, bond.affinity_metric_a + 8.0)
        bond.physical_attraction = min(100.0, bond.physical_attraction + 5.0)
        bond.trust = min(100.0, bond.trust + 4.0)

        # Check Exhibitionist Thrill Bonus if public encounter was embraced
        if details.get("is_exhibitionist_act"):
            exh_cfg = rom_cfg.get("elastic_privacy_and_exhibitionism", {}).get("exhibitionist_thrill", {})
            p_bonus = float(exh_cfg.get("passion_bonus", 18.0))
            pride_bonus = float(exh_cfg.get("pride_bonus", 22.0))
            stress_bonus = float(exh_cfg.get("stress_relief_bonus", -12.0))

            actor.adjust_feeling("drive_p", p_bonus)
            partner.adjust_feeling("drive_p", p_bonus)
            actor.adjust_feeling("pride", pride_bonus)
            partner.adjust_feeling("pride", pride_bonus)
            actor.adjust_feeling("stress", stress_bonus)
            partner.adjust_feeling("stress", stress_bonus)

            if context and hasattr(context, "clock") and context.clock:
                tick = context.clock.current_tick
                time_iso = context.clock.current_virtual_time_iso
                actor.record_biographical_entry(
                    tick, time_iso, "EXHIBITIONIST_TRYST",
                    f"Indulged in a thrilling, uninhibited public intimate encounter at {actor.location_id}."
                )
                partner.record_biographical_entry(
                    tick, time_iso, "EXHIBITIONIST_TRYST",
                    f"Indulged in a thrilling, uninhibited public intimate encounter at {partner.location_id}."
                )

        # Check Town Guard intervention in open public squares
        room_id = (actor.location_id or "").lower()
        if not details.get("is_exhibitionist_act") and any(k in room_id for k in ("square", "plaza", "market")) and context and hasattr(context, "npcs"):
            guards_in_area = [
                n for n in context.npcs.values()
                if n.id not in (actor.id, partner.id) and n.location_id == actor.location_id
                and (n.has_capability("SECURITY") or getattr(n, "is_civic_role", False))
                and getattr(n, "is_alive", True)
            ]
            if guards_in_area:
                guard = guards_in_area[0]
                actor.adjust_feeling("guilt", 15.0)
                partner.adjust_feeling("guilt", 15.0)
                actor.adjust_feeling("pride", -10.0)
                partner.adjust_feeling("pride", -10.0)
                guard.adjust_feeling("vigilance", 15.0)
                time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {current_tick}"
                actor.record_biographical_entry(
                    current_tick, time_iso, "TOWN_GUARD_ADMONISHMENT",
                    f"Reprimanded by Watchman {guard.name} for indecent public exposure in {actor.location_id}; ordered to disperse to private quarters."
                )
                partner.record_biographical_entry(
                    current_tick, time_iso, "TOWN_GUARD_ADMONISHMENT",
                    f"Reprimanded by Watchman {guard.name} for indecent public exposure in {partner.location_id}; ordered to disperse to private quarters."
                )

        # Check and emit ambient telemetry_alert waves if witnessed or breach of marital fidelity
        scandal_outcome = None
        if context:
            scandal_outcome = rom_eng.check_and_emit_relational_scandals(actor, partner, details, context, current_tick)

        rom_eng.total_intimacy_acts += 1
        return {
            "success": True,
            "action": "PRIVATE_INTERACTION_CHANNEL_B",
            "reason": reason,
            "details": details,
            "scandal_outcome": scandal_outcome
        }

    @staticmethod
    def court_with_gift(suitor: NPC, target: NPC, gift_item: ItemInstance, context: Optional[Any] = None) -> Dict[str, Any]:
        """Bilateral Courtship Gift Evaluation with Acceptance Thresholds."""
        from src.configuration.settings import SettingsRegistry
        rom_cfg = SettingsRegistry.get_instance().get("romance_and_bonds")
        act_cfg = rom_cfg.get("actions", {}).get("court_with_gift", {})
        min_trust = float(act_cfg.get("min_target_trust", 25.0))

        from src.society.affinity_link import AffinityLinkEngine
        rom_eng = context.get_service("affinity_link_engine") if context and hasattr(context, "get_service") else AffinityLinkEngine()
        bond = rom_eng.get_or_create_bond(suitor.id, target.id)

        # Target must have basic trust to accept courtship gifts
        if bond.trust < min_trust:
            rejection_grief = float(act_cfg.get("rejection_grief", 8.0))
            suitor.adjust_feeling("grief", rejection_grief)
            return {"success": False, "action": "COURT_WITH_GIFT", "reason": f"{target.name} refused gift: insufficient trust ({bond.trust:.1f} < {min_trust:.1f})."}

        if gift_item in suitor.inventory:
            suitor.inventory.remove(gift_item)
            target.inventory.append(gift_item)

        s_gain = float(act_cfg.get("suitor_tenderness_gain", 20.0))
        t_gain = float(act_cfg.get("target_tenderness_gain", 25.0))
        suitor.adjust_feeling("tenderness", s_gain)
        target.adjust_feeling("tenderness", t_gain)

        bond.affinity_metric_a = min(100.0, bond.affinity_metric_a + 12.0)
        bond.trust = min(100.0, bond.trust + 8.0)
        return {"success": True, "action": "COURT_WITH_GIFT", "gift_accepted": True}

    @staticmethod
    def comfort_partner(actor: NPC, partner: NPC) -> Dict[str, Any]:
        from src.configuration.settings import SettingsRegistry
        rom_cfg = SettingsRegistry.get_instance().get("romance_and_bonds")
        act_cfg = rom_cfg.get("actions", {}).get("comfort_partner", {})
        s_relief = float(act_cfg.get("stress_relief", -25.0))
        g_relief = float(act_cfg.get("grief_relief", -30.0))

        partner.adjust_feeling("stress", s_relief)
        partner.adjust_feeling("grief", g_relief)
        return {"success": True, "action": "COMFORT_PARTNER"}

    @staticmethod
    def public_affection_display(actor: NPC, partner: NPC, bond: Any = None, onlookers: List[NPC] = None, spouse_id: Optional[str] = None, context: Optional[Any] = None) -> Dict[str, Any]:
        from src.configuration.settings import SettingsRegistry
        rom_cfg = SettingsRegistry.get_instance().get("romance_and_bonds")
        act_cfg = rom_cfg.get("actions", {}).get("public_affection", {})
        p_gain = float(act_cfg.get("pride_gain", 15.0))

        actor.adjust_feeling("pride", p_gain)
        partner.adjust_feeling("pride", p_gain)

        # Radiate ambient visual wave into room
        if context:
            info_eng = context.get_service("unified_information_engine") if hasattr(context, "get_service") else None
            if info_eng and actor.location_id:
                tick = context.clock.current_tick if hasattr(context, "clock") and context.clock else 0
                from src.society.information_networks import InformationChannelType, WaveMedium
                info_item = info_eng.publish_item(
                    channel=InformationChannelType.GOSSIP_AND_RUMORS,
                    topic="PUBLIC_AFFECTION",
                    headline=f"Village Sight: Public Affection Between {actor.name} and {partner.name}",
                    content=f"Onlookers observed an open display of affinity_tier tenderness at {actor.location_id}.",
                    source_npc_id=actor.id,
                    target_location_id=actor.location_id,
                    current_tick=tick,
                    context=context
                )
                info_eng.emit_ambient_wave(
                    item=info_item,
                    origin_room_id=actor.location_id,
                    medium=WaveMedium.VISUAL_LINE_OF_SIGHT,
                    intensity=0.75,
                    context=context,
                    current_tick=tick
                )

        return {"success": True, "action": "PUBLIC_AFFECTION_DISPLAY"}

    @staticmethod
    def invite_to_private_quarters(actor: NPC, partner: NPC, context: Any) -> Dict[str, Any]:
        """
        Consensual courtship invitation respecting modesty:
        Actor invites partner to retire from public gaze into private quarters/bedroom.
        """
        from src.society.affinity_link import AffinityLinkEngine
        rom_eng = context.get_service("affinity_link_engine") if hasattr(context, "get_service") else AffinityLinkEngine()
        bond = rom_eng.get_or_create_bond(actor.id, partner.id, context=context)

        p_energy = float(partner.needs.get("energy", 100.0))
        p_stress = float(partner.get_feeling("stress"))
        is_spouse = (
            partner.social_profile.get("spouse_id") == actor.id or
            actor.social_profile.get("spouse_id") == partner.id
        )

        if p_energy < 15.0 or p_stress > 80.0:
            return {"success": False, "reason": f"{partner.name} was too exhausted/stressed to retire to quarters."}

        if not is_spouse and bond.affinity_metric_a < 25.0 and bond.trust < 30.0 and bond.physical_attraction < 35.0:
            return {"success": False, "reason": f"{partner.name} declined invitation: insufficient affinity_tier rapport."}

        from src.configuration.settings import SettingsRegistry
        rom_cfg = SettingsRegistry.get_instance().get("romance_and_bonds")
        priv_cfg = rom_cfg.get("privacy_and_space", {})

        bedchamber = None
        rendezvous_type = "HOME_BEDCHAMBER"
        rental_fee_paid = 0.0

        # 1. Check if either partner has an actual private home bedroom / quarters
        for candidate_loc in (actor.home_location_id, partner.home_location_id):
            if candidate_loc:
                c_low = candidate_loc.lower()
                if any(k in c_low for k in ("bedroom", "quarters", "chambers", "cottage_bedroom")):
                    bedchamber = candidate_loc
                    rendezvous_type = "HOME_BEDCHAMBER"
                    break

        # 2. If neither owns/resides in a private bedroom: Rent a short-term private room (e.g. Tavern Loft)
        rental_cfg = rom_cfg.get("short_term_room_rental", {})
        if not bedchamber and rental_cfg.get("enabled", True):
            rental_fee = float(rental_cfg.get("rental_fee_gold", 0.50))
            tavern_rooms = context.find_rooms_by_keyword("tavern") or context.find_rooms_by_keyword("inn") if context and hasattr(context, "find_rooms_by_keyword") else []
            rental_candidates = [r for r in tavern_rooms if any(k in r.lower() for k in ("bedroom", "loft", "guest"))]
            if not rental_candidates and context and hasattr(context, "find_rooms_by_keyword"):
                rental_candidates = context.find_rooms_by_keyword("loft") or context.find_rooms_by_keyword("bedroom")

            if rental_candidates:
                target_rental = rental_candidates[0]
                payer = actor if actor.wealth >= rental_fee else (partner if partner.wealth >= rental_fee else None)
                if payer:
                    payer.wealth = round(payer.wealth - rental_fee, 2)
                    rental_fee_paid = rental_fee
                    bldg = context.find_building_by_room_id(target_rental) if hasattr(context, "find_building_by_room_id") else None
                    owner = context.npcs.get(bldg.owner_id) if bldg and bldg.owner_id in context.npcs else None
                    if not owner and hasattr(context, "find_npc_by_role"):
                        owner = context.find_npc_by_role(["innkeeper", "barkeeper", "tavern"])
                    if owner and owner.id not in (actor.id, partner.id):
                        owner.wealth = round(owner.wealth + rental_fee, 2)
                        owner.record_stat("career_earnings_gold", rental_fee)
                    elif hasattr(context, "municipal_treasury") and context.municipal_treasury:
                        context.municipal_treasury.balance = round(context.municipal_treasury.balance + rental_fee, 2)

                    bedchamber = target_rental
                    rendezvous_type = "RENTED_ROOM"

        # 3. If neither has private quarters AND neither can afford to rent: Secluded unowned space
        secluded_cfg = rom_cfg.get("secluded_unowned_spaces", {})
        if not bedchamber and secluded_cfg.get("enabled", True):
            secluded_kws = secluded_cfg.get("secluded_room_keywords", SettingsRegistry.get_instance().get("kinematics").get("kinematics", {}).get("room_categories", {}).get("secluded_outdoor", ["loft", "hayloft", "cellar", "meadow", "orchard", "woods", "brook", "garden"]))
            secluded_candidates = []
            if context and hasattr(context, "find_rooms_by_keyword"):
                for kw in secluded_kws:
                    for rm in context.find_rooms_by_keyword(kw):
                        if rm not in secluded_candidates:
                            secluded_candidates.append(rm)

            if secluded_candidates:
                bedchamber = secluded_candidates[0]
                rendezvous_type = "SECLUDED_SPOT"
                thrill = float(secluded_cfg.get("clandestine_thrill_passion", 8.0))
                actor.adjust_feeling("drive_p", thrill)
                partner.adjust_feeling("drive_p", thrill)

        # 4. Tier 3 Transgressive Seclusion: Indoor Trespassing into an unoccupied workshop after hours
        if not bedchamber and context and hasattr(context, "find_rooms_by_keyword"):
            trespass_candidates = []
            for kw in ("blacksmith", "carpenter", "windmill", "shop", "bakery"):
                for rm in context.find_rooms_by_keyword(kw):
                    # Verify owner is not currently in the room
                    bldg = context.find_building_by_room_id(rm) if hasattr(context, "find_building_by_room_id") else None
                    owner = context.npcs.get(bldg.owner_id) if bldg and bldg.owner_id in context.npcs else None
                    if not owner or owner.location_id != rm:
                        trespass_candidates.append(rm)
            if trespass_candidates:
                bedchamber = trespass_candidates[0]
                rendezvous_type = "TRESPASSING_INDOORS"
                actor.adjust_feeling("drive_p", 10.0)
                partner.adjust_feeling("drive_p", 10.0)
                actor.adjust_feeling("guilt", 18.0)
                partner.adjust_feeling("guilt", 18.0)
                actor.adjust_feeling("stress", 12.0)
                partner.adjust_feeling("stress", 12.0)

        # 5. Public Fallback if no private/secluded/unoccupied space could be reached
        if not bedchamber:
            bedchamber = context.get_central_public_room() if hasattr(context, "get_central_public_room") else "room_village_square"
            rendezvous_type = "PUBLIC_FALLBACK"

        actor.location_id = bedchamber
        partner.location_id = bedchamber
        actor.current_action = f"COMMUTE_TO_{bedchamber}"
        partner.current_action = f"COMMUTE_TO_{bedchamber}"

        actor.adjust_feeling("tenderness", 12.0)
        partner.adjust_feeling("tenderness", 12.0)

        tick = context.clock.current_tick if hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {tick}"

        if rendezvous_type == "RENTED_ROOM":
            desc_a = f"Rented private quarters at {bedchamber} for intimate seclusion with {partner.name} (paid {rental_fee_paid:.2f}g)."
            desc_p = f"Joined {actor.name} in rented private quarters at {bedchamber}."
        elif rendezvous_type == "SECLUDED_SPOT":
            desc_a = f"Retreated to secluded space at {bedchamber} for a clandestine rendezvous with {partner.name}."
            desc_p = f"Joined {actor.name} for a secluded rendezvous at {bedchamber}."
        elif rendezvous_type == "TRESPASSING_INDOORS":
            desc_a = f"Slipped into unmonitored building at {bedchamber} for an illicit clandestine conclave_meet with {partner.name}."
            desc_p = f"Joined {actor.name} for an illicit rendezvous inside {bedchamber}."
        else:
            desc_a = f"Invited {partner.name} to retire to private quarters at {bedchamber}."
            desc_p = f"Accepted {actor.name}'s invitation to retire to private quarters at {bedchamber}."

        actor.record_biographical_entry(tick, time_iso, "COURTSHIP_INVITATION", desc_a)
        partner.record_biographical_entry(tick, time_iso, "COURTSHIP_INVITATION", desc_p)

        return {
            "success": True,
            "action": "INVITE_TO_PRIVATE_QUARTERS",
            "destination": bedchamber,
            "rendezvous_type": rendezvous_type,
            "rental_fee_paid": rental_fee_paid
        }


    @staticmethod
    def vocational_study(npc: NPC, context: Any) -> Dict[str, Any]:
        """NPC engages in vocational study to advance towards an aspirational career."""
        volition_eng = context.get_service("means_end_volition_engine") if hasattr(context, "get_service") else None
        tick = context.clock.current_tick if hasattr(context, "clock") and context.clock else 0
        if volition_eng:
            return volition_eng.advance_vocational_skill_bridging(npc, method="STUDY", context=context, current_tick=tick)
        return {"success": False, "reason": "No volition engine"}

    @staticmethod
    def observe_master_artisan(npc: NPC, master: NPC, context: Any) -> Dict[str, Any]:
        """NPC observes master craftsman at work to accelerate skill acquisition."""
        volition_eng = context.get_service("means_end_volition_engine") if hasattr(context, "get_service") else None
        tick = context.clock.current_tick if hasattr(context, "clock") and context.clock else 0
        if volition_eng:
            res = volition_eng.advance_vocational_skill_bridging(npc, method="OBSERVE", context=context, current_tick=tick)
            if res.get("success"):
                time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {tick}"
                master.adjust_feeling("pride", 6.0)
                master.record_biographical_entry(
                    tick, time_iso, "APPRENTICE_OBSERVATION",
                    f"Observed in workshop by aspiring craftsperson {npc.name} eager to learn the trade."
                )
            return res
        return {"success": False, "reason": "No volition engine"}

    @staticmethod
    def declare_betrothal(suitor: NPC, betrothed: NPC, context: Any) -> Dict[str, Any]:
        """Formal Declarative Speech Act of Betrothal registered with Civic Notice Board."""
        from src.society.affinity_link import AffinityLinkEngine, RelationshipStage
        rom_eng = context.get_service("affinity_link_engine") if hasattr(context, "get_service") else AffinityLinkEngine()
        bond = rom_eng.get_or_create_bond(suitor.id, betrothed.id)

        bond.stage = RelationshipStage.BETROTHED
        suitor.social_profile["partner_id"] = betrothed.id
        betrothed.social_profile["partner_id"] = suitor.id

        # Publish formal notice to civic board
        info_eng = context.get_service("unified_information_engine") if hasattr(context, "get_service") else None
        tick = context.clock.current_tick if hasattr(context, "clock") and context.clock else 0
        if info_eng:
            public_plaza = context.get_central_public_room() if hasattr(context, "get_central_public_room") else "room_village_square"
            info_eng.publish_item(
                channel="CIVIC_NOTICES",
                topic="BETROTHAL_ANNOUNCEMENT",
                headline=f"Public Banns: Betrothal of {suitor.name} and {betrothed.name}",
                content=f"Notice is hereby given of the betrothal contract entered into by {suitor.name} and {betrothed.name}.",
                source_npc_id=suitor.id,
                target_location_id=public_plaza,
                current_tick=tick,
                custom_duration=14400
            )

        time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {tick}"
        suitor.record_biographical_entry(tick, time_iso, "BETROTHAL_DECLARED", f"Formally pledged betrothal vows with {betrothed.name}.")
        betrothed.record_biographical_entry(tick, time_iso, "BETROTHAL_DECLARED", f"Formally pledged betrothal vows with {suitor.name}.")
        return {"success": True, "action": "DECLARE_BETROTHAL", "stage": "BETROTHED"}

    @staticmethod
    def read_notice_board(reader: NPC, context: Any) -> Dict[str, Any]:
        from src.society.information_networks import UnifiedInformationEngine
        info_eng = context.get_service("unified_information_engine") if hasattr(context, "get_service") else UnifiedInformationEngine.get_instance()
        tick = context.clock.current_tick if hasattr(context, "clock") and context.clock else 0
        room_id = reader.location_id or (context.get_central_public_room() if hasattr(context, "get_central_public_room") else None)
        items = info_eng.read_notice_board(reader, room_id, context, tick)
        return {"success": True, "action": "READ_NOTICE_BOARD", "learned_items_count": len(items)}

    @staticmethod
    def share_gossip_with_peer(speaker: NPC, listener: NPC, context: Any) -> Dict[str, Any]:
        from src.society.information_networks import UnifiedInformationEngine
        info_eng = context.get_service("unified_information_engine") if hasattr(context, "get_service") else UnifiedInformationEngine.get_instance()
        tick = context.clock.current_tick if hasattr(context, "clock") and context.clock else 0
        shared = info_eng.share_gossip(speaker, listener, context, tick)
        return {"success": True, "action": "SHARE_GOSSIP", "shared_items_count": len(shared)}

    @staticmethod
    def report_crime_to_watch(informant: NPC, guard: NPC, crime_topic: str, crime_desc: str, suspect_id: Optional[str], context: Any) -> Dict[str, Any]:
        from src.society.information_networks import UnifiedInformationEngine
        info_eng = context.get_service("unified_information_engine") if hasattr(context, "get_service") else UnifiedInformationEngine.get_instance()
        tick = context.clock.current_tick if hasattr(context, "clock") and context.clock else 0
        incident_room = informant.location_id or (context.get_central_public_room() if hasattr(context, "get_central_public_room") else None)
        item = info_eng.report_crime_to_watch(informant, guard, crime_topic, crime_desc, suspect_id, incident_room, context, tick)
        return {"success": True, "action": "REPORT_CRIME_TO_WATCH", "report_item_id": item.item_id}

    @staticmethod
    def appraise_wealthy_mark(rogue: NPC, context: Any) -> Dict[str, Any]:
        from src.society.information_networks import UnifiedInformationEngine
        info_eng = context.get_service("unified_information_engine") if hasattr(context, "get_service") else UnifiedInformationEngine.get_instance()
        tick = context.clock.current_tick if hasattr(context, "clock") and context.clock else 0
        item = info_eng.appraise_wealthy_mark(rogue, context, tick)
        return {"success": item is not None, "action": "APPRAISE_WEALTHY_MARK", "target_item": item.to_dict() if item else None}

    @staticmethod
    def teach_apprentice_skill(master: NPC, apprentice: NPC, skill_name: str, context: Any) -> Dict[str, Any]:
        from src.society.information_networks import UnifiedInformationEngine
        info_eng = context.get_service("unified_information_engine") if hasattr(context, "get_service") else UnifiedInformationEngine.get_instance()
        tick = context.clock.current_tick if hasattr(context, "clock") and context.clock else 0
        res = info_eng.teach_vocational_skill(master, apprentice, skill_name, context, tick)
        return res

    @staticmethod
    def execute_cooperative_group_task(group_leader: NPC, teammates: List[NPC], task_type: str, context: Any) -> Dict[str, Any]:
        """
        Executes a multi-agent cooperative group task (timber clearing, team barn-raising, barge navigation, guild council).
        Super-linear output scaling: Yield = BaseYield * (N ^ 1.25)
        Non-linear fatigue reduction: Fatigue = BaseFatigue / sqrt(N)
        Group camaraderie boosts contentment (+8.0) and builds mutual respect.
        """
        import math
        group = [group_leader] + [t for t in teammates if t.id != group_leader.id and getattr(t, "is_alive", True) and t.location_id == group_leader.location_id]
        n_count = len(group)
        if n_count < 2:
            return {"success": False, "reason": "Requires at least 2 co-located workers for group task."}

        yield_mult = round(math.pow(n_count, 1.25), 2)
        fatigue_mult = round(1.0 / math.sqrt(n_count), 2)

        tick = context.clock.current_tick if hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {tick}"

        for worker in group:
            worker.needs["energy"] = max(0.0, round(worker.needs.get("energy", 100.0) - (8.0 * fatigue_mult), 1))
            worker.adjust_feeling("contentment", 8.0)
            worker.adjust_feeling("stress", -5.0)
            worker.record_biographical_entry(
                tick, time_iso, "COOPERATIVE_GROUP_TASK",
                f"Participated in a {n_count}-person cooperative {task_type.lower().replace('_', ' ')} (synergy yield: {yield_mult:.2f}x, fatigue: {fatigue_mult:.2f}x)."
            )

        sc_eng = context.get_service("supply_chain_engine") if hasattr(context, "get_service") else None
        if sc_eng and task_type == "TIMBER_CLEARING":
            sc_eng.produce_stock("raw_timber", round(2.0 * yield_mult, 1))
        elif sc_eng and task_type == "BARN_RAISING":
            sc_eng.produce_stock("furniture", round(1.0 * yield_mult, 1))

        return {"success": True, "task_type": task_type, "participants_count": n_count, "yield_multiplier": yield_mult, "fatigue_multiplier": fatigue_mult}

    @staticmethod
    def publish_defamation_defense_dispatch(maligned_npc: NPC, context: Any) -> Dict[str, Any]:
        """
        Allows a maligned/slandered citizen to publish an official clarification dispatch or manifesto,
        restoring lost reputation facets (trustworthiness & social standing) and clearing false rumors.
        """
        if maligned_npc.wealth < 3.0:
            return {"success": False, "reason": "Lacks coin (3.00g required) to hire crier/notary for public defense."}

        maligned_npc.wealth = round(maligned_npc.wealth - 3.0, 2)
        treasury = getattr(context, "municipal_treasury", None)
        if treasury and hasattr(treasury, "balance"):
            treasury.balance = round(treasury.balance + 3.0, 2)

        tick = context.clock.current_tick if hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {tick}"

        sp = getattr(maligned_npc, "social_profile", {}) or {}
        facets = sp.setdefault("reputation_facets", {})
        facets["trustworthiness"] = min(100.0, round(facets.get("trustworthiness", 50.0) + 25.0, 2))
        facets["social_standing"] = min(100.0, round(facets.get("social_standing", 50.0) + 20.0, 2))

        maligned_npc.adjust_feeling("pride", 15.0)
        maligned_npc.adjust_feeling("stress", -12.0)

        info_eng = context.get_service("unified_information_engine") if hasattr(context, "get_service") else None
        if info_eng:
            public_plaza = context.get_central_public_room() if hasattr(context, "get_central_public_room") else "room_village_square"
            info_eng.publish_item(
                channel="CIVIC_NOTICES",
                topic="DEFAMATION_DEFENSE_STATEMENT",
                headline=f"Official Clarification: Public Statement by {maligned_npc.name}",
                content=f"{maligned_npc.name} published a formal public manifesto refuting false rumors and re-establishing personal honor.",
                source_npc_id=maligned_npc.id,
                target_location_id=public_plaza,
                current_tick=tick,
                context=context
            )

        maligned_npc.record_biographical_entry(
            tick, time_iso, "DEFAMATION_DEFENSE_PUBLISHED",
            f"Paid 3.00g to issue an official public defense manifesto, restoring personal trustworthiness and social standing."
        )

        return {"success": True, "maligned_npc_id": maligned_npc.id, "restored_trustworthiness": facets["trustworthiness"]}

    @staticmethod
    def commission_municipal_public_works(leader: NPC, worker: NPC, task_type: str, payment_gold: Optional[float] = None, context: Any = None) -> Dict[str, Any]:
        """
        Civic Leader (Mayor, Magistrate, Notary, Watch Captain) commissions a constituent tradesperson
        (Carpenter, Mason, Smith, Woodcutter, Laborer) for town public works (infrastructure repair, road paving, well maintenance).
        Transfers payment_gold closed-loop directly from Municipal Treasury to worker's wallet.
        Restores town physical structure/object durability to 100%.
        """
        treasury = getattr(context, "municipal_treasury", None)
        if not treasury or not hasattr(treasury, "balance") or treasury.balance < payment_gold:
            return {"success": False, "reason": "Municipal Treasury lacks sufficient funds for commission."}

        pay = round(max(1.00, float(payment_gold)), 2)
        treasury.balance = round(treasury.balance - pay, 2)
        worker.wealth = round(worker.wealth + pay, 2)
        worker.record_stat("career_earnings_gold", pay)

        # Restore durability of worn public objects in town
        if context and hasattr(context, "objects"):
            for obj in context.objects.values():
                loc = (obj.location_id or "").lower()
                if any(k in loc for k in ("square", "plaza", "quay", "street", "road", "bridge", "mill", "town_hall")):
                    obj.durability = 100.0

        leader.adjust_feeling("pride", 10.0)
        leader.adjust_feeling("contentment", 8.0)
        worker.adjust_feeling("contentment", 15.0)
        worker.adjust_feeling("stress", -8.0)

        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"

        leader.record_biographical_entry(
            tick, time_iso, "COMMISSIONED_MUNICIPAL_WORKS",
            f"Commissioned constituent {worker.name} for municipal public works ({task_type.lower().replace('_', ' ')}), disbursing {pay:.2f}g from Municipal Treasury."
        )
        worker.record_biographical_entry(
            tick, time_iso, "MUNICIPAL_WORKS_WAGE_RECEIVED",
            f"Earned {pay:.2f}g municipal public works wage commissioned by {leader.name} for {task_type.lower().replace('_', ' ')}."
        )

        return {"success": True, "task_type": task_type, "payment_gold": pay, "worker_id": worker.id}

    @staticmethod
    def commission_private_artisan_craft(proprietor: NPC, artisan: NPC, item_def_id: str, fee_gold: Optional[float] = None, context: Any = None) -> Dict[str, Any]:
        """
        Wealthy proprietor / citizen commissions a local artisan (Smith, Tailor, Carpenter) for custom craft goods.
        Transfers fee_gold closed-loop directly from proprietor's wealth to artisan's wallet.
        Deposits crafted item into proprietor's inventory.
        """
        fee = round(max(2.00, float(fee_gold)), 2)
        if proprietor.wealth < fee:
            return {"success": False, "reason": f"{proprietor.name} lacks coin ({proprietor.wealth:.2f}g) for craft fee ({fee:.2f}g)."}

        import uuid
        from src.entities.item import ItemInstance

        proprietor.wealth = round(proprietor.wealth - fee, 2)
        artisan.wealth = round(artisan.wealth + fee, 2)
        artisan.record_stat("career_earnings_gold", fee)

        inst = ItemInstance(instance_id=f"inst_{uuid.uuid4().hex[:8]}", item_def_id=item_def_id, durability=100.0, owner_id=proprietor.id)
        proprietor.inventory.append(inst)

        proprietor.adjust_feeling("status_satisfaction", 15.0)
        proprietor.adjust_feeling("pride", 10.0)
        artisan.adjust_feeling("pride", 12.0)
        artisan.adjust_feeling("contentment", 10.0)

        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"

        proprietor.record_biographical_entry(
            tick, time_iso, "COMMISSIONED_PRIVATE_CRAFT",
            f"Paid {fee:.2f}g to artisan {artisan.name} to craft custom {item_def_id} at {proprietor.location_id}."
        )
        artisan.record_biographical_entry(
            tick, time_iso, "ARTISAN_COMMISSION_EXECUTED",
            f"Earned {fee:.2f}g custom craft commission crafting {item_def_id} for {proprietor.name}."
        )

        return {"success": True, "item_def_id": item_def_id, "fee_gold": fee, "artisan_id": artisan.id}

    @staticmethod
    def hire_business_assistant(proprietor: NPC, worker: NPC, wage_gold: Optional[float] = None, context: Any = None) -> Dict[str, Any]:
        """
        Solvent proprietor (baker, innkeeper, farmer, smith, miller) hires a co-located low-wealth constituent
        as a temporary business assistant or farm hand.
        Transfers wage_gold closed-loop directly from proprietor's wealth to worker's wallet.
        """
        wage = round(max(1.50, float(wage_gold)), 2)
        if proprietor.wealth < (wage + 10.0):
            return {"success": False, "reason": f"{proprietor.name} lacks sufficient liquidity for wage payout."}

        proprietor.wealth = round(proprietor.wealth - wage, 2)
        worker.wealth = round(worker.wealth + wage, 2)
        worker.record_stat("career_earnings_gold", wage)

        worker.needs["hunger"] = max(0.0, worker.needs.get("hunger", 0.0) - 20.0)
        worker.adjust_feeling("contentment", 12.0)
        worker.adjust_feeling("stress", -8.0)
        proprietor.adjust_feeling("pride", 8.0)
        proprietor.adjust_feeling("contentment", 6.0)

        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"

        proprietor.record_biographical_entry(
            tick, time_iso, "HIRED_BUSINESS_ASSISTANT",
            f"Hired {worker.name} as temporary business assistant at {proprietor.location_id}, paying {wage:.2f}g wage."
        )
        worker.record_biographical_entry(
            tick, time_iso, "ASSISTANT_WAGE_RECEIVED",
            f"Earned {wage:.2f}g assistant wage working for proprietor {proprietor.name} at {worker.location_id}."
        )

        return {"success": True, "wage_gold": wage, "worker_id": worker.id}

    @staticmethod
    def sponsor_communal_feast(sponsor: NPC, tavernier: NPC, budget_gold: Optional[float] = None, context: Any = None) -> Dict[str, Any]:
        """
        Generous or extraverted wealthy citizen sponsors a grand communal tavern feast.
        Cost scales dynamically with co-located attendance ($2.20g per head, minimum $15.00g).
        Sponsor covers the full cost so co-located patrons eat and drink for FREE.
        """
        patrons = [p for p in context.npcs.values() if p.location_id == sponsor.location_id and getattr(p, "is_alive", True)] if (context and hasattr(context, "npcs")) else []
        patron_count = max(1, len(patrons))

        # Dynamic grand feast cost scaling ($2.20g per patron, minimum $15.00g)
        budget = round(max(15.00, patron_count * 2.20), 2)
        if sponsor.wealth < budget:
            return {"success": False, "reason": f"{sponsor.name} lacks coin ({sponsor.wealth:.2f}g) for grand feast budget ({budget:.2f}g)."}

        # Transfer full feast budget from sponsor to tavernier
        sponsor.wealth = round(sponsor.wealth - budget, 2)
        tavernier.wealth = round(tavernier.wealth + budget, 2)
        tavernier.record_stat("career_earnings_gold", budget)

        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"

        # Register active sponsored feast window on the room (4 hours = 240 ticks) so patrons eat free
        if context and hasattr(context, "sponsored_feasts"):
            context.sponsored_feasts[sponsor.location_id] = tick + 240
        elif context:
            context.sponsored_feasts = {sponsor.location_id: tick + 240}

        # Distribute sustenance and joy to all co-located townsfolk
        for p in patrons:
            p.needs["hunger"] = max(0.0, p.needs.get("hunger", 0.0) - 45.0)
            p.needs["social"] = min(100.0, p.needs.get("social", 50.0) + 30.0)
            p.adjust_feeling("contentment", 20.0)
            p.adjust_feeling("stress", -15.0)

        sponsor.adjust_feeling("pride", 25.0)
        sponsor.adjust_feeling("contentment", 20.0)

        sponsor.record_biographical_entry(
            tick, time_iso, "SPONSORED_COMMUNAL_FEAST",
            f"Sponsored a grand communal tavern feast for {patron_count} citizens in {sponsor.location_id}, paying {budget:.2f}g to {tavernier.name}."
        )
        tavernier.record_biographical_entry(
            tick, time_iso, "COMMUNAL_FEAST_HOSTED",
            f"Earned {budget:.2f}g hosting sponsor {sponsor.name}'s grand communal feast at {tavernier.location_id}."
        )

        return {"success": True, "budget_gold": budget, "patrons_fed": patron_count}

    @staticmethod
    def play_recreation_game(actor: NPC, opponent: NPC, game_id: str, context: Any, custom_wager: Optional[float] = None) -> Dict[str, Any]:
        """Bilateral recreation contest with attribute-derived win probabilities and wager transfers."""
        from src.society.recreation_games import RecreationGameEngine
        game_eng = context.get_service("recreation_game_engine") if hasattr(context, "get_service") else RecreationGameEngine.get_instance()
        can_play, reason = game_eng.evaluate_game_invitation(actor, opponent, game_id, context)
        if not can_play:
            return {"success": False, "action": "PLAY_RECREATION_GAME", "reason": reason}

        tick = context.clock.current_tick if hasattr(context, "clock") and context.clock else 0
        return game_eng.execute_contest(actor, opponent, game_id, context, tick=tick, custom_wager=custom_wager)

    @staticmethod
    def seek_spiritual_confession(penitent: NPC, priest: NPC, context: Any) -> Dict[str, Any]:
        """Penitent seeks spiritual confession in chapel with priest to absolve guilt."""
        from src.society.dilemmas_and_statement import MoralDilemmaEngine
        dil_eng = context.get_service("moral_dilemma_engine") if hasattr(context, "get_service") else MoralDilemmaEngine.get_instance()
        tick = context.clock.current_tick if hasattr(context, "clock") and context.clock else 0
        return dil_eng.seek_spiritual_confession(penitent, priest, context, tick=tick)

    @staticmethod
    def confide_secret(confider: NPC, confidant: NPC, secret_topic: str, context: Any) -> Dict[str, Any]:
        """Confides an agonizing secret with companion, relieving guilt with latent gossip leak risk."""
        from src.society.dilemmas_and_statement import MoralDilemmaEngine
        dil_eng = context.get_service("moral_dilemma_engine") if hasattr(context, "get_service") else MoralDilemmaEngine.get_instance()
        tick = context.clock.current_tick if hasattr(context, "clock") and context.clock else 0
        return dil_eng.confide_in_companion(confider, confidant, secret_topic, context, tick=tick)

    @staticmethod
    def participate_in_club(member: NPC, club_id: str, context: Any) -> Dict[str, Any]:
        """Participates in fraternal club gathering in designated meeting room."""
        from src.society.social_clubs import SocialClubEngine
        club_eng = context.get_service("social_club_engine") if hasattr(context, "get_service") else SocialClubEngine.get_instance()
        tick = context.clock.current_tick if hasattr(context, "clock") and context.clock else 0
        room_id = member.location_id or "room_tavern"
        res = club_eng.evaluate_club_gathering(club_id, room_id, context, tick)
        if res:
            return res
        return {"success": False, "action": "PARTICIPATE_IN_CLUB", "reason": "Insufficient members or outside meeting window"}
    @staticmethod
    def read_inscribed_carrier(reader: NPC, item_instance: ItemInstance, context: Any) -> Dict[str, Any]:
        """Reads an inscribed physical carrier (book, ledger, letter, note) and acquires knowledge."""
        from src.society.epistemic_engine import EpistemicEngine
        ep_eng = context.get_service("epistemic_engine") if hasattr(context, "get_service") else EpistemicEngine.get_instance()
        tick = context.clock.current_tick if hasattr(context, "clock") and context.clock else 0
        return ep_eng.read_inscribed_carrier(reader, item_instance, context, current_tick=tick)

    @staticmethod
    def inscribe_note_or_letter(
        author: NPC,
        title: str,
        content: str,
        carrier_type_name: str,
        visibility_name: str,
        context: Any,
        recipient_id: Optional[str] = None,
        item_instance: Optional[ItemInstance] = None
    ) -> Dict[str, Any]:
        """Inscribes a physical note, letter, or ledger entry with structured epistemic atoms."""
        from src.society.epistemic_engine import EpistemicEngine, EpistemicStatus, VisibilityTier, CarrierType
        ep_eng = context.get_service("epistemic_engine") if hasattr(context, "get_service") else EpistemicEngine.get_instance()
        tick = context.clock.current_tick if hasattr(context, "clock") and context.clock else 0

        c_type = CarrierType(carrier_type_name.upper()) if isinstance(carrier_type_name, str) else CarrierType.NOTE
        vis = VisibilityTier(visibility_name.upper()) if isinstance(visibility_name, str) else VisibilityTier.PRIVATE_DYADIC

        atom = ep_eng.create_atom(
            title=title,
            content=content,
            status=EpistemicStatus.FACT,
            visibility=vis,
            carrier_type=c_type,
            actor_id=author.id,
            subject_id=recipient_id,
            location_id=author.location_id,
            created_tick=tick,
            tags=["written", c_type.value.lower()]
        )
        ep_eng.impart_knowledge(author, atom, tick, salience=1.0)

        inst = item_instance
        if not inst:
            def_id = "parchment_letter" if c_type == CarrierType.LETTER else "smuggler_cipher_note"
            inst = ItemInstance(instance_id=f"item_{uuid.uuid4().hex[:8]}", item_def_id=def_id)
            author.inventory.append(inst)

        carrier = ep_eng.inscribe_physical_carrier(
            item_instance=inst,
            title=title,
            carrier_type=c_type,
            atoms=[atom],
            author_id=author.id,
            created_tick=tick
        )
        return {"success": True, "action": "INSCRIBE_CARRIER", "carrier": carrier.to_dict(), "item_instance": inst.to_dict()}

    @staticmethod
    def investigate_crime_scene(investigator: NPC, location_id: str, context: Any) -> Dict[str, Any]:
        """Investigates crime scene for physical forensic clues and forms suspect inferences."""
        from src.society.epistemic_engine import EpistemicEngine
        ep_eng = context.get_service("epistemic_engine") if hasattr(context, "get_service") else EpistemicEngine.get_instance()
        tick = context.clock.current_tick if hasattr(context, "clock") and context.clock else 0
        clues = ep_eng.investigate_crime_scene(investigator, location_id, context, tick)
        return {"success": len(clues) > 0, "action": "INVESTIGATE_CRIME_SCENE", "clues_discovered_count": len(clues)}


    @staticmethod
    def dungeon_delve(adventurer: NPC, context: Any) -> Dict[str, Any]:
        """
        High-Risk Dungeon Expedition & Rare Valuables Extraction:
        1. Adventurer enters dungeon depths and faces severe hazards.
        2. Incurs high energy depletion (30-50%), acute stress (+35 to +50), and injury risk.
        3. On success, extracts rare artifacts and unique materials (NOT raw gold) into inventory.
        """
        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"

        brawling_skill = float(adventurer.get_skill("brawling")) if hasattr(adventurer, "get_skill") else 30.0
        work_rate = float(adventurer.physical_attributes.get("work_rate", 55.0)) if hasattr(adventurer, "physical_attributes") else 50.0

        # Hazard / Skill Check
        rng = context.get_stream("dungeon_delve", adventurer.id) if context and hasattr(context, "get_stream") else (context.random if context else None)
        roll = rng.random() if rng else 0.5

        # High Somatic Risk
        energy_drain = round(35.0 + (1.0 - roll) * 15.0, 1)
        stress_spike = round(35.0 + (1.0 - roll) * 20.0, 1)

        adventurer.needs["energy"] = max(0.0, round(adventurer.needs.get("energy", 50.0) - energy_drain, 1))
        adventurer.adjust_feeling("stress", stress_spike)
        adventurer.adjust_feeling("contentment", -10.0)

        # Extract rare materials & unique artifacts into inventory (Zero direct gold minting!)
        extracted_artifacts = []
        art_def_id = "dungeon_ancient_relic" if roll > 0.6 else ("dungeon_enchanted_gem" if roll > 0.3 else "rare_mithril_ore")
        art_inst = ItemInstance(instance_id=f"item_artifact_{uuid.uuid4().hex[:8]}", item_def_id=art_def_id)
        adventurer.inventory.append(art_inst)
        extracted_artifacts.append(art_def_id)

        # Supply Chain Dungeon Material Deposit
        sc_eng = context.get_service("supply_chain_engine") if context and hasattr(context, "get_service") else None
        if sc_eng and hasattr(sc_eng, "add_stock"):
            sc_eng.add_stock("rare_mithril_ore", 2.0, room_id=adventurer.location_id)
            sc_eng.add_stock("raw_iron_ore", 3.0, room_id=adventurer.location_id)

        art_name = "Ancient Runed Relic" if art_def_id == "dungeon_ancient_relic" else ("Catacomb Gemstone" if art_def_id == "dungeon_enchanted_gem" else "Mithril Ore")

        adventurer.record_biographical_entry(
            tick, time_iso, "DUNGEON_DELVE_EXPEDITION",
            f"Delved into the Catacomb Depths, enduring high somatic peril (+{stress_spike:.1f} stress) to extract rare artifact: {art_name}.",
            {"extracted_artifacts": extracted_artifacts, "stress_spike": stress_spike, "energy_drain": energy_drain}
        )

        return {
            "success": True,
            "action": "DUNGEON_DELVE",
            "extracted_artifacts": extracted_artifacts,
            "stress_spike": stress_spike,
            "energy_drain": energy_drain
        }

    @staticmethod
    def execute_coercive_manipulation(
        manipulator: NPC,
        target: NPC,
        demand_type: Optional[str] = None,
        demand_gold: Optional[float] = None,
        context: Any = None
    ) -> Dict[str, Any]:
        """
        MULTI-TIER OVERRIDE_LEVERAGE MANIPULATION & SOCIAL INFLUENCE_WEIGHT ACTION:
        Leverages soft favors (debts, patronage) or hard tier_2_override priority_override (dossiers, unmasked identity, conclave_meet proof)
        to demand gold resource_claim, free lodging, gratis artisan service, voting alignment, dispute_case withdrawal,
        coerced interaction_b, or forced transgressions.
        """
        if manipulator.id == target.id or not context:
            return {"success": False, "reason": "Invalid manipulator or context."}

        tick = context.clock.current_tick if hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {tick}"

        has_dossier = any(i.item_def_id == "item_blackmail_cipher_dossier" for i in getattr(manipulator, "inventory", []))
        
        from src.society.subjective_perception import SubjectivePerceptionEngine
        from src.society.override_leverage import OverrideLeverageEngine, LeverageTier, DemandType

        subj_eng = SubjectivePerceptionEngine.get_instance()
        imp = subj_eng.get_impression(manipulator.id, target.id)
        perceived_tags = getattr(imp, "perceived_tags", [])
        has_unmasked = any(t in perceived_tags for t in ("UNMASKED_SECRET_IDENTITY", "EXPOSED_HYPOCRITE"))
        has_scandal = any(t in perceived_tags for t in ("OBSERVED_TRYST", "COMMITTED_TRANSGRESSION"))

        coercive_eng = OverrideLeverageEngine.get_instance()
        existing_rec = coercive_eng.get_leverage(manipulator.id, target.id)

        if has_dossier or has_unmasked or has_scandal or (existing_rec and existing_rec.tier == LeverageTier.HARD_SINISTER):
            tier = LeverageTier.HARD_SINISTER
            source = existing_rec.leverage_source if (existing_rec and existing_rec.tier == LeverageTier.HARD_SINISTER) else "BLACKMAIL_DOSSIER_OR_UNMASKED_SECRET"
            strength = existing_rec.leverage_strength if existing_rec else 80.0
        else:
            # Soft social influence_weight requires actual owed favors or patronage
            imp_target = subj_eng.get_impression(target.id, manipulator.id)
            if imp_target.material_status >= 60.0 or imp_target.moral_purity >= 60.0:
                tier = LeverageTier.SOFT_SOCIAL
                source = "OWED_SOCIAL_FAVOR_PATRONAGE"
                strength = 40.0
            else:
                tier = LeverageTier.SOFT_SOCIAL
                source = "NEIGHBORLY_OBLIGATION"
                strength = 20.0

        # Disallow tier_2_override resource_claim (GOLD, INTERACTION_B, TRANSGRESSION) under pure soft social influence_weight
        try:
            d_type = DemandType(demand_type)
        except Exception:
            d_type = DemandType.DEMAND_GRATIS_SERVICE

        if tier == LeverageTier.SOFT_SOCIAL and d_type in (DemandType.DEMAND_GOLD_EXTORTION, DemandType.DEMAND_COERCED_INTIMACY, DemandType.DEMAND_FORCED_TRANSGRESSION):
            # Downgrade to modest soft favor request
            d_type = DemandType.DEMAND_GRATIS_SERVICE

        coercive_eng = OverrideLeverageEngine.get_instance()
        coercive_eng.register_leverage(manipulator.id, target.id, tier=tier, source=source, strength=strength)

        res = coercive_eng.execute_coerced_demand(manipulator, target, d_type, context, tick=tick)

        if res["executed"]:
            grudge_eng = context.get_service("memory_grudge_engine") if hasattr(context, "get_service") else None
            if grudge_eng and hasattr(grudge_eng, "register_grudge"):
                grudge_eng.register_grudge(bearer=target, perpetrator=manipulator, category="COERCIVE_MANIPULATION", current_tick=tick)

            dil_eng = context.get_service("moral_dilemma_engine") if hasattr(context, "get_service") else None
            if dil_eng and hasattr(dil_eng, "record_transgression"):
                dil_eng.record_transgression(manipulator, "BLACKMAIL_EXTORTION", context, tick=tick, victim_id=target.id)

            # Trigger OCC Cognitive Appraisals
            CognitiveAppraisalEngine.get_instance().appraise_event(target, f"COERCIVE_DEMAND_{d_type.value}", actor=manipulator, goal_impact=-0.8, moral_impact=-0.7, context=context, tick=tick)
            CognitiveAppraisalEngine.get_instance().appraise_event(manipulator, "SUCCESSFUL_COERCION", actor=target, goal_impact=0.7, moral_impact=-0.3, context=context, tick=tick)

            # Register Real-Time 3D Somatic Memory Markers
            som_eng = SomaticMemoryEngine.get_instance()
            som_eng.register_somatic_marker(target.id, manipulator.id, (-0.85, 0.70, -0.90), association_type="PEER", tick=tick)
            if target.location_id:
                som_eng.register_somatic_marker(target.id, target.location_id, (-0.60, 0.65, -0.70), association_type="LOCATION", tick=tick)

            manipulator.adjust_feeling("pride", 5.0)
            # Slower, discrete stress accumulation: soft favors add +2.0 stress, hard contingency_data adds +5.0 stress
            target_stress_inc = 2.0 if tier == LeverageTier.SOFT_SOCIAL else 5.0
            target.adjust_feeling("stress", target_stress_inc)
            target.adjust_feeling("resentment", 10.0)

            manipulator.record_biographical_entry(tick, time_iso, "EXECUTED_COERCIVE_MANIPULATION", f"Coerced {target.name} via {d_type.value}: {res['details']}")
            target.record_biographical_entry(tick, time_iso, "COERCED_BY_LEVERAGE", f"Submitted to {manipulator.name}'s demand ({d_type.value}): {res['details']}")

            return {
                "success": True,
                "outcome": res.get("outcome", "DEMAND_COMPLIED"),
                "coercive_stress": res.get("coercive_stress", 0.0),
                "complied": True,
                "manipulator": manipulator.name,
                "target": target.name,
                "demand_type": d_type.value,
                "is_conditioned": res.get("is_conditioned", False),
                "details": res["details"]
            }
        else:
            outcome_type = res.get("outcome", "DEMAND_REFUSED")
            if outcome_type == "BREAKING_POINT_CONFESSION":
                target.adjust_feeling("indignation", 40.0)
                target.adjust_feeling("pride", 15.0)
                manipulator.adjust_feeling("resentment", 30.0)

                info_eng = context.get_service("unified_information_engine") if hasattr(context, "get_service") else None
                if info_eng and hasattr(info_eng, "publish_official_notice"):
                    info_eng.publish_official_notice(
                        headline=f"Public Confession & InfluenceWeight Exposure: {target.name}",
                        content=f"{target.name} publicly confessed to past secrets at Town Hall to strip {manipulator.name}'s override_leverage contingency_data influence_weight!",
                        category="PUBLIC_NOTICE",
                        room_id=manipulator.location_id or "room_village_square",
                        tick=tick
                    )

                manipulator.record_biographical_entry(tick, time_iso, "LEVERAGE_STRIPPED_BY_CONFESSION", f"OverrideLeverage influence_weight over {target.name} was nullified after {target.name} publicly confessed to Town Council.")
                target.record_biographical_entry(tick, time_iso, "BREAKING_POINT_CONFESSION_EXECUTED", f"Reached psychological breaking point under {manipulator.name}'s influence_weight and confessed publicly to strip influence_weight.")
            else:
                target.adjust_feeling("indignation", 25.0)
                target.adjust_feeling("resentment", 35.0)

            return {
                "success": False,
                "outcome": outcome_type,
                "coercive_stress": res.get("coercive_stress", 0.0),
                "breaking_point": res.get("breaking_point", False),
                "complied": False,
                "manipulator": manipulator.name,
                "target": target.name,
                "demand_type": d_type.value,
                "details": res.get("details", "")
            }
            manipulator.adjust_feeling("resentment", 15.0)

            info_eng = context.get_service("unified_information_engine") if hasattr(context, "get_service") else None
            if info_eng and hasattr(info_eng, "publish_official_notice"):
                info_eng.publish_official_notice(
                    headline=f"Scandalous Exposure: {target.name}",
                    content=f"Clandestine proof revealed {target.name} participating in secret ancillary_drive gatherings after refusing priority_override demands!",
                    category="PUBLIC_NOTICE",
                    room_id=manipulator.location_id or "room_village_square",
                    tick=tick
                )

            manipulator.record_biographical_entry(tick, time_iso, "LEAKED_BLACKMAIL_DOSSIER", f"Leaked contingency_data dossier on {target.name} after demand refusal.")
            target.record_biographical_entry(tick, time_iso, "BLACKMAIL_SCANDAL_LEAKED", f"Refused {manipulator.name}'s demand; secret was leaked publicly.")

            return {
                "success": False,
                "complied": False,
                "manipulator": manipulator.name,
                "target": target.name,
                "details": f"{target.name} refused coerced demand '{d_type.value}'."
            }

    @staticmethod
    def execute_blackmail_extortion(extortionist: NPC, victim: NPC, demand_gold: Optional[float] = None, context: Any = None) -> Dict[str, Any]:
        """Backward-compatible wrapper for gold resource_claim."""
        return ActionRegistry.execute_coerced_manipulation(
            manipulator=extortionist,
            target=victim,
            demand_type="DEMAND_GOLD_EXTORTION",
            demand_gold=demand_gold,
            context=context
        )
    @staticmethod
    def sell_dungeon_artifacts(adventurer: NPC, buyer: Optional[NPC] = None, context: Optional[Any] = None) -> Dict[str, Any]:
        """
        Adventurer sells extracted rare artifacts/materials to a town merchant or shopkeeper:
        - Closed-loop currency transfer: buyer wealth -> adventurer wealth.
        - Artifact item instance transfers: adventurer inventory -> buyer inventory.
        """
        artifacts_to_sell = [item for item in adventurer.inventory if item.item_def_id in ("dungeon_ancient_relic", "dungeon_enchanted_gem", "rare_mithril_ore")]
        if not artifacts_to_sell:
            return {"success": False, "reason": "No rare artifacts or materials in inventory to sell."}

        merchant = buyer
        if not merchant and context and hasattr(context, "find_npc_by_role"):
            merchant = context.find_npc_by_role(["merchant", "shopkeeper", "notary"])

        total_gold_received = 0.0
        items_sold_count = 0

        for art_item in list(artifacts_to_sell):
            val = 25.0
            if art_item.item_def_id == "dungeon_ancient_relic":
                val = 35.0
            elif art_item.item_def_id == "dungeon_enchanted_gem":
                val = 22.0
            elif art_item.item_def_id == "rare_mithril_ore":
                val = 18.0

            if merchant and getattr(merchant, "is_alive", True) and getattr(merchant, "wealth", 0.0) >= val:
                merchant.wealth = round(merchant.wealth - val, 2)
                adventurer.wealth = round(adventurer.wealth + val, 2)
                adventurer.inventory.remove(art_item)
                merchant.inventory.append(art_item)
                total_gold_received += val
                items_sold_count += 1
            elif context and hasattr(context, "municipal_treasury") and context.municipal_treasury and context.municipal_treasury.balance >= val:
                context.municipal_treasury.balance = round(context.municipal_treasury.balance - val, 2)
                adventurer.wealth = round(adventurer.wealth + val, 2)
                adventurer.inventory.remove(art_item)
                total_gold_received += val
                items_sold_count += 1

        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"
        if items_sold_count > 0:
            adventurer.record_biographical_entry(
                tick, time_iso, "ARTIFACTS_SOLD",
                f"Sold {items_sold_count} extracted rare dungeon artifacts for {total_gold_received:.1f}g to {merchant.name if merchant else 'Civic Reserve'}."
            )

        return {
            "success": items_sold_count > 0,
            "action": "SELL_DUNGEON_ARTIFACTS",
            "items_sold_count": items_sold_count,
            "gold_received": total_gold_received
        }


    @staticmethod
    def seek_apothecary_cure(patient: NPC, apothecary: Optional[NPC], context: Any) -> Dict[str, Any]:
        from src.society.epidemiology import EpidemiologyEngine
        ep_eng = context.get_service("epidemiology_engine") if context and hasattr(context, "get_service") else EpidemiologyEngine.get_instance()
        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        return ep_eng.seek_apothecary_cure(patient, apothecary, context, tick=tick)

    @staticmethod
    def buy_contraband_substance(buyer: NPC, seller: Optional[NPC], context: Any) -> Dict[str, Any]:
        from src.society.ancillary_drive import AncillaryDriveEngine
        vice_eng = context.get_service("ancillary_drive_engine") if context and hasattr(context, "get_service") else AncillaryDriveEngine.get_instance()
        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        return vice_eng.buy_contraband_substance(buyer, seller, context, tick=tick)

    @staticmethod
    def execute_construction_labor(builder: NPC, project_id: str, context: Any) -> Dict[str, Any]:
        from src.world.construction import ConstructionEngine
        const_eng = context.get_service("construction_engine") if context and hasattr(context, "get_service") else ConstructionEngine.get_instance()
        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        return const_eng.execute_construction_labor(builder, project_id, context, tick=tick)

    @staticmethod
    def execute_penal_labor_shift(convict: NPC, context: Any) -> Dict[str, Any]:
        from src.society.penal_labor import PenalLaborEngine
        penal_eng = context.get_service("penal_labor_engine") if context and hasattr(context, "get_service") else PenalLaborEngine.get_instance()
        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        return penal_eng.execute_penal_labor_shift(convict, context, tick=tick)

    @staticmethod
    def reminisce_life_event(npc: NPC, context: Any) -> Dict[str, Any]:
        """Introspects and reminisces over pivotal high-emotion life event anchors."""
        from src.society.epistemic_engine import EpistemicEngine
        ep_eng = context.get_service("epistemic_engine") if hasattr(context, "get_service") else EpistemicEngine.get_instance()
        tick = context.clock.current_tick if hasattr(context, "clock") and context.clock else 0
        outcome = ep_eng.reminisce_life_event(npc, context, tick)
        return {"success": outcome is not None, "action": "REMINISCE_PAST", "outcome": outcome}

    @staticmethod
    def reforest_timber(planter: NPC, context: Any) -> Dict[str, Any]:
        from src.world.ecosystem import EcosystemEngine
        eco_eng = context.get_service("ecosystem_engine") if context and hasattr(context, "get_service") else EcosystemEngine.get_instance()
        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        new_density = eco_eng.reforest_timber(planter, context, current_tick=tick)
        return {"success": True, "action": "REFOREST_TIMBER", "new_forest_density": new_density}

    @staticmethod
    def catch_river_fish(fisherman: NPC, context: Any) -> Dict[str, Any]:
        from src.economy.riverine_logistics import RiverineLogisticsEngine
        riv_eng = context.get_service("riverine_logistics_engine") if context and hasattr(context, "get_service") else RiverineLogisticsEngine.get_instance()
        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        return riv_eng.catch_river_fish(fisherman, context, current_tick=tick)

    @staticmethod
    def execute_watermill_grind(miller: NPC, context: Any) -> Dict[str, Any]:
        from src.economy.riverine_logistics import RiverineLogisticsEngine
        riv_eng = context.get_service("riverine_logistics_engine") if context and hasattr(context, "get_service") else RiverineLogisticsEngine.get_instance()
        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        return riv_eng.execute_watermill_grind(miller, context, current_tick=tick)

    @staticmethod
    def attend_secret_cult_meeting(cultist: NPC, context: Any) -> Dict[str, Any]:
        from src.society.religion_doctrine import ReligionDoctrineEngine
        rel_eng = context.get_service("religion_doctrine_engine") if context and hasattr(context, "get_service") else ReligionDoctrineEngine.get_instance()
        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        return rel_eng.evaluate_secret_cult_meeting(context, current_tick=tick)


    @staticmethod
    def deliver_public_oration_or_sermon(
        speaker: NPC,
        meme_id: Optional[str] = None,
        context: Any = None
    ) -> Dict[str, Any]:
        """
        Public Oration & Ideological Sermon:
        Preacher, Mayor, Bard, or Agitator delivers a public speech in a room (Chapel, Square, Tavern).
        Broadcasts memetic ideas to co-located and adjacent room occupants, driving nurture adaptation.
        """
        if not context or not hasattr(context, "npcs"):
            return {"success": False, "reason": "Context or NPCs missing."}

        tick = context.clock.current_tick if hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {tick}"

        curr_room = speaker.location_id or "room_village_square"
        
        from src.society.culture_and_memetics import CultureAndMemeticsEngine
        cul_eng = CultureAndMemeticsEngine.get_instance()
        cul_eng.total_orations_count += 1

        # Intercept co-located and adjacent room occupants using SpatialKinematicsEngine
        kin_eng = context.get_service("spatial_kinematics_engine") if hasattr(context, "get_service") else None
        target_rooms = {curr_room}
        if kin_eng and hasattr(kin_eng, "project_spatial_range_intercept"):
            intercepts = kin_eng.project_spatial_range_intercept(curr_room, signal_type="ACOUSTIC_BROADCAST", base_intensity=100.0, context=context)
            for inter in intercepts:
                target_rooms.add(inter.get("room_id", curr_room))

        listeners = [n for n in context.npcs.values() if n.location_id in target_rooms and n.id != speaker.id and getattr(n, "is_alive", True)]

        exposures_processed = 0
        conversions_gained = 0

        for listener in listeners:
            res = cul_eng.process_meme_exposure(speaker, listener, meme_id, context=context, tick=tick)
            if res.get("success"):
                exposures_processed += 1
                if res.get("has_adopted"):
                    conversions_gained += 1

        # Recalculate community Overton Window consensus
        cul_eng.update_community_overton_window(context, tick=tick)

        speaker.adjust_feeling("pride", 12.0)
        speaker.adjust_feeling("contentment", 8.0)

        meme_spec = cul_eng.memes.get(meme_id)
        m_name = meme_spec.name if meme_spec else meme_id

        speaker.record_biographical_entry(
            tick, time_iso, "PUBLIC_ORATION_DELIVERED",
            f"Delivered public oration/sermon on '{m_name}' at {curr_room} to {exposures_processed} listener(s); community Overton Window updated."
        )

        return {
            "success": True,
            "action": "PUBLIC_ORATION",
            "meme_id": meme_id,
            "listeners_count": exposures_processed,
            "conversions_gained": conversions_gained
        }

    @staticmethod
    def exchange_ideological_ideas(
        speaker: NPC,
        listener: NPC,
        meme_id: Optional[str] = None,
        context: Any = None
    ) -> Dict[str, Any]:
        """
        Dyadic Ideological Discourse:
        Shares and debates ideological beliefs during social interactions or meals.
        """
        if not context or speaker.id == listener.id:
            return {"success": False, "reason": "Invalid speaker/listener."}

        tick = context.clock.current_tick if hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {tick}"

        from src.society.culture_and_memetics import CultureAndMemeticsEngine
        cul_eng = CultureAndMemeticsEngine.get_instance()

        res = cul_eng.process_meme_exposure(speaker, listener, meme_id, context=context, tick=tick)
        cul_eng.update_community_overton_window(context, tick=tick)

        meme_spec = cul_eng.memes.get(meme_id)
        m_name = meme_spec.name if meme_spec else meme_id

        speaker.record_biographical_entry(
            tick, time_iso, "DYADIC_IDEA_EXCHANGED",
            f"Engaged in dyadic ideological discourse on '{m_name}' with {listener.name} at {speaker.location_id}."
        )

        return {
            "success": True,
            "action": "DYADIC_IDEA_EXCHANGED",
            "meme_id": meme_id,
            "persuasion_weight": res.get("persuasion_weight", 0.0),
            "listener_accepted": res.get("has_adopted", False)
        }

    @staticmethod
    def purchase_and_equip_attire(
        npc: NPC,
        target_attire_style_id: Optional[str] = None,
        merchant: Optional[NPC] = None,
        context: Optional[Any] = None
    ) -> Dict[str, Any]:
        """
        DYNAMIC ATTIRE UPGRADE & LIVING STANDARD IMPROVEMENT ACTION:
        Solvent citizen or wealthy household purchases higher quality / prestige apparel from a merchant/tailor:
        1. Checks personal wealth or married spouse wealth pooling via HouseholdEconomyEngine.
        2. Closed-loop currency transfer: NPC/spouse wealth -> merchant/tailor & Municipal Treasury (sales tax).
        3. Updates npc.attire_style_id, sets attire_cleanliness to 100%, and clears work stains.
        4. Boosts status_satisfaction, pride, and contentment while reducing envy.
        """
        if not context:
            return {"success": False, "reason": "Context required."}

        tick = context.clock.current_tick if hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {tick}"

        attire_costs = {
            "COARSE_PAUPER_RAGS": 2.0,
            "WORKSHOP_APRON_SUIT": 12.0,
            "SMUGGLER_HOODED_CLOAK": 15.0,
            "COURTESAN_SCANDALOUS_BODICE": 30.0,
            "PATRICIAN_VELVET_ROBES": 35.0,
            "CLANDESTINE_RITUAL_ROBES": 25.0,
            "BLOOD_SPATTERED_BUTCHER_GARB": 4.0
        }
        cost = attire_costs.get(target_attire_style_id, 20.0)

        hh_eng = context.get_service("household_economy_engine") if hasattr(context, "get_service") else None
        if not hh_eng:
            from src.society.household_economy import HouseholdEconomyEngine
            hh_eng = HouseholdEconomyEngine.get_instance()

        eff_wealth = hh_eng.get_total_available_wealth(npc, context) if hasattr(hh_eng, "get_total_available_wealth") else float(npc.wealth)

        if eff_wealth < cost:
            return {"success": False, "reason": f"Insufficient funds ({eff_wealth:.2f}g < {cost:.2f}g) for attire {target_attire_style_id}."}

        payer_name = npc.name
        actual_paid = 0.0

        if npc.wealth >= cost:
            actual_paid = cost
            npc.wealth = round(npc.wealth - cost, 2)
        else:
            sp_id = npc.social_profile.get("spouse_id") if hasattr(npc, "social_profile") else None
            spouse = context.npcs.get(sp_id) if (sp_id and hasattr(context, "npcs")) else None
            if spouse and (npc.wealth + spouse.wealth) >= cost:
                rem_cost = round(cost - npc.wealth, 2)
                actual_paid = cost
                npc.wealth = 0.0
                spouse.wealth = round(spouse.wealth - rem_cost, 2)
                payer_name = f"{spouse.name} (Spouse)"
            elif npc.wealth >= cost * 0.80:
                actual_paid = round(npc.wealth, 2)
                npc.wealth = 0.0
            else:
                return {"success": False, "reason": f"Insufficient wallet funds ({npc.wealth:.2f}g) to purchase {target_attire_style_id} ({cost:.2f}g)."}

        seller = merchant
        if not seller and hasattr(context, "find_npc_by_role"):
            seller = context.find_npc_by_role(["merchant", "tailor", "shopkeeper", "notary"])

        tax = round(actual_paid * 0.08, 2)
        net_seller_pay = round(actual_paid - tax, 2)

        if seller and hasattr(seller, "wealth"):
            seller.wealth = round(seller.wealth + net_seller_pay, 2)

        treasury = getattr(context, "municipal_treasury", None)
        if treasury and hasattr(treasury, "balance") and tax > 0.0:
            treasury.balance = round(treasury.balance + tax, 2)

        # PHYSICAL TIME & LOCATION REQUIREMENT FOR CHANGING CLOTHES:
        old_style = getattr(npc, "attire_style_id", "COARSE_PAUPER_RAGS")
        npc.attire_style_id = target_attire_style_id
        npc.attire_cleanliness = 100.0
        if hasattr(npc, "work_stains") and isinstance(npc.work_stains, list):
            npc.work_stains.clear()

        # Resolve dynamic multi-attribute benefits using DynamicMultiAttributeBenefitEngine
        from src.economy.dynamic_benefits import DynamicMultiAttributeBenefitEngine
        dyn_eng = context.get_service("dynamic_benefit_engine") if (context and hasattr(context, "get_service")) else DynamicMultiAttributeBenefitEngine.get_instance()

        from src.configuration.settings import SettingsRegistry
        att_cfg = SettingsRegistry.get_instance().get("attire_styles").get("attire_styles", {})
        att_spec = att_cfg.get(target_attire_style_id, {})

        off_spec = {
            "category": att_spec.get("category", "GUILD_TAILORING"),
            "dual_benefits": {
                "thermal_insulation": float(att_spec.get("thermal_insulation", 25.0)),
                "thermal_ventilation": float(att_spec.get("thermal_ventilation", 20.0)),
                "physical_protection": float(att_spec.get("physical_protection", 20.0)),
                "somatic_comfort": float(att_spec.get("somatic_comfort", 30.0)),
                "physical_hygiene": float(att_spec.get("physical_hygiene", 20.0)),
                "status_satisfaction": float(att_spec.get("status_satisfaction", 30.0)),
                "pride_boost": float(att_spec.get("pride_boost", 25.0)),
                "courtship_appeal": float(att_spec.get("courtship_appeal", 20.0))
            }
        }

        resolved_b = dyn_eng.resolve_offering_benefits(merchant, npc, off_spec, context) if dyn_eng else off_spec["dual_benefits"]

        # Equip stacked thermal insulation, ventilation, and physical protection attributes on NPC
        setattr(npc, "equipped_thermal_insulation", float(resolved_b.get("thermal_insulation", att_spec.get("thermal_insulation", 25.0))))
        setattr(npc, "equipped_thermal_ventilation", float(resolved_b.get("thermal_ventilation", att_spec.get("thermal_ventilation", 20.0))))
        setattr(npc, "equipped_physical_protection", float(resolved_b.get("physical_protection", att_spec.get("physical_protection", 20.0))))

        # Apply multi-attribute feelings & needs boosts
        npc.adjust_feeling("status_satisfaction", float(resolved_b.get("status_satisfaction", 35.0)))
        npc.adjust_feeling("pride", float(resolved_b.get("pride_boost", 25.0)))
        npc.adjust_feeling("contentment", float(resolved_b.get("contentment_boost", 20.0)))
        npc.adjust_feeling("somatic_comfort", float(resolved_b.get("somatic_comfort", 30.0)))
        npc.adjust_feeling("courtship_appeal", float(resolved_b.get("courtship_appeal", 20.0)))
        npc.adjust_feeling("envy", -25.0)

        # Set physical action duration & intent horizon
        from src.core.temporal_scheduler import IntentHorizon
        npc.current_action = f"CHANGING_ATTIRE_{target_attire_style_id}"
        npc.intent_horizon = IntentHorizon(action_name=f"Dressing in {target_attire_style_id}", started_tick=tick, duration_ticks=20)

        npc.record_biographical_entry(
            tick, time_iso, "PURCHASED_UPGRADED_ATTIRE",
            f"Upgraded personal attire from {old_style} to {target_attire_style_id} (cost: {cost:.2f}g funded by {payer_name})."
        )

        # DOMESTIC FINANCIAL FRICTION: Spousal perceived indignation if vanity spending occurs while pantry is low
        sp_id = getattr(npc, "social_profile", {}).get("spouse_id") if hasattr(npc, "social_profile") else None
        if sp_id and hasattr(context, "npcs") and sp_id in context.npcs:
            spouse = context.npcs[sp_id]
            if getattr(spouse, "is_alive", True):
                hh = hh_eng.get_household_for_npc(npc.id) if hh_eng else None
                if hh and getattr(hh, "pantry_food_rations", 5.0) < 3.0:
                    spouse.adjust_feeling("indignation", 25.0)
                    spouse.adjust_feeling("resentment", 20.0)
                    rom_eng = context.get_service("affinity_link_engine") if hasattr(context, "get_service") else None
                    if rom_eng and hasattr(rom_eng, "get_or_create_bond"):
                        bond = rom_eng.get_or_create_bond(spouse.id, npc.id)
                        bond.trust = max(0.0, round(bond.trust - 15.0, 1))

                    spouse.record_biographical_entry(
                        tick, time_iso, "DOMESTIC_FINANCIAL_FRICTION",
                        f"Perceived financial friction: {npc.name} spent {cost:.2f}g on luxury attire ({target_attire_style_id}) while family pantry provisions were depleted ({hh.pantry_food_rations:.1f} rations)."
                    )

        return {
            "success": True,
            "action": "PURCHASE_UPGRADED_ATTIRE",
            "old_attire": old_style,
            "new_attire": target_attire_style_id,
            "cost_gold": cost,
            "funded_by": payer_name
        }

    @staticmethod
    def liquidate_or_pawn_asset(
        npc: NPC,
        context: Any
    ) -> Dict[str, Any]:
        """
        REVERSE ELASTICITY & ASSET LIQUIDATION ACTION:
        When an NPC faces financial distress (wealth < 8.0g, unpaid expenses, or hunger/debt urgency):
        1. Downgrade Attire: Sell luxury/artisan clothing for a 70% cash refund ($24.50g or $8.40g), reverting to pauper rags.
        2. Sell / Pawn Possessions: Pawn inventory items, tools, or heirlooms to merchants for immediate gold.
        3. Real Estate Buyback: If NPC owns property but is destitute (< 5.0g), sell building ownership to Municipal Treasury at 80% valuation ($40g-$80g).
        """
        if not context:
            return {"success": False, "reason": "Context required."}

        tick = context.clock.current_tick if hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {tick}"

        curr_attire = getattr(npc, "attire_style_id", "COARSE_PAUPER_RAGS")
        treasury = getattr(context, "municipal_treasury", None)
        buyer = context.find_npc_by_role(["merchant", "tailor", "shopkeeper", "notary"]) if hasattr(context, "find_npc_by_role") else None

        # 1. Downgrade Fine Attire for Emergency Cash
        if curr_attire in ("PATRICIAN_VELVET_ROBES", "COURTESAN_SCANDALOUS_BODICE", "WORKSHOP_APRON_SUIT"):
            refund = 24.50 if "VELVET" in curr_attire or "BODICE" in curr_attire else 8.40
            old_attire = curr_attire
            npc.attire_style_id = "COARSE_PAUPER_RAGS"
            npc.wealth = round(float(npc.wealth) + refund, 2)

            if buyer and hasattr(buyer, "wealth") and buyer.wealth >= refund:
                buyer.wealth = round(buyer.wealth - refund, 2)
            elif treasury and hasattr(treasury, "balance") and treasury.balance >= refund:
                treasury.balance = round(treasury.balance - refund, 2)

            npc.adjust_feeling("status_satisfaction", -20.0)
            npc.adjust_feeling("stress", -15.0)

            npc.record_biographical_entry(
                tick, time_iso, "ASSET_LIQUIDATION_ATTIRE_DOWNGRADE",
                f"Sold fine apparel ({old_attire}) under financial distress, recovering {refund:.2f}g cash and reverting to pauper rags."
            )
            return {"success": True, "action": "LIQUIDATE_ATTIRE_DOWNGRADE", "cash_recovered_gold": refund}

        # 2. Pawn Inventory Possessions
        if getattr(npc, "inventory", []):
            sellable = [item for item in npc.inventory if item.item_def_id not in ("item_ration", "item_bread")]
            if sellable:
                pawn_item = sellable[0]
                pawn_val = 6.00
                npc.inventory.remove(pawn_item)
                npc.wealth = round(float(npc.wealth) + pawn_val, 2)

                if buyer and hasattr(buyer, "wealth") and buyer.wealth >= pawn_val:
                    buyer.wealth = round(buyer.wealth - pawn_val, 2)
                    buyer.inventory.append(pawn_item)
                elif treasury and hasattr(treasury, "balance") and treasury.balance >= pawn_val:
                    treasury.balance = round(treasury.balance - pawn_val, 2)

                npc.record_biographical_entry(
                    tick, time_iso, "ASSET_LIQUIDATION_PAWN_ITEM",
                    f"Pawned personal inventory item ({pawn_item.item_def_id}) to recover {pawn_val:.2f}g emergency cash."
                )
                return {"success": True, "action": "PAWN_INVENTORY_ITEM", "cash_recovered_gold": pawn_val}

        # 3. Real Estate Building Liquidation / Buyback
        if float(getattr(npc, "wealth", 0.0)) < 5.0 and hasattr(context, "settlements"):
            for sett in context.settlements.values():
                for bldg in sett.buildings.values():
                    if bldg.owner_id == npc.id:
                        buyback_price = 50.0
                        if treasury and hasattr(treasury, "balance") and treasury.balance >= buyback_price:
                            treasury.balance = round(treasury.balance - buyback_price, 2)
                            npc.wealth = round(float(npc.wealth) + buyback_price, 2)
                            bldg.owner_id = "settlement_oakwood"
                            npc.record_biographical_entry(
                                tick, time_iso, "REAL_ESTATE_LIQUIDATION_BUYBACK",
                                f"Sold building ownership of {bldg.name} back to Municipal Treasury for {buyback_price:.2f}g cash under financial distress."
                            )
                            return {"success": True, "action": "LIQUIDATE_REAL_ESTATE", "cash_recovered_gold": buyback_price}

        return {"success": False, "reason": "No liquidatable assets found."}

    @staticmethod
    def reinvest_capital_in_enterprise(
        npc: NPC,
        context: Any
    ) -> Dict[str, Any]:
        """
        CAPITAL REINVESTMENT & ENTERPRISE EXPANSION ACTION:
        When wealth is high (>= $50g) and NPC possesses commercial/artisan ambition:
        1. Micro-Credit Lending: Issue credit loan to local artisan needing capital.
        2. Commercial Stock Procurement: Wholesale purchase of bulk inputs (timber, wheat, iron) for workshop.
        """
        if not context:
            return {"success": False, "reason": "Context required."}

        tick = context.clock.current_tick if hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {tick}"

        credit_eng = context.get_service("micro_credit_engine") if hasattr(context, "get_service") else None
        if credit_eng and hasattr(credit_eng, "issue_loan") and float(npc.wealth) >= 60.0 and hasattr(context, "npcs"):
            borrowers = [p for p in context.npcs.values() if p.id != npc.id and float(p.wealth) < 15.0 and getattr(p, "is_alive", True)]
            if borrowers:
                borrower = borrowers[0]
                loan_res = credit_eng.issue_loan(lender=npc, borrower=borrower, principal_gold=15.0, interest_rate=0.10, context=context)
                if loan_res.get("success"):
                    npc.adjust_feeling("pride", 15.0)
                    npc.adjust_feeling("status_satisfaction", 10.0)
                    return {"success": True, "action": "REINVEST_MICRO_CREDIT_LOAN", "principal_gold": 15.0, "borrower": borrower.name}

        return {"success": False, "reason": "No viable reinvestment opportunity found."}
    @staticmethod
    def sponsor_dungeon_expedition(sponsor: NPC, explorer: NPC, context: Any = None) -> Dict[str, Any]:
        """
        HIGH-RISK / HIGH-REWARD CAPITAL INVESTMENT:
        Wealthy sponsor/vendor finances a dangerous dungeon expedition into catacombs/depths.
        Transfers funding_cost_gold closed-loop from sponsor: $6.00g directly to explorer bounty,
        $9.00g to expedition gear/supplies (or shopkeeper/treasury).
        
        Stochastic Outcome (Isolated Sub-Stream PRNG):
        - 25% Risk of Failure/Injury: Explorer fails or suffers severe damage; funding lost completely.
        - 35% Low Yield: Explorer returns with raw ores/hides ($6.00g market value).
        - 25% Moderate Yield: Explorer returns with processed tools/casks ($18.00g market value).
        - 15% Massive Discovery: Explorer unearths ancient inscribed relic / masterpiece canvas ($45.00g+ market value!).
        """
        from src.configuration.settings import SettingsRegistry
        vol_cfg = SettingsRegistry.get_instance().get("means_end_volition").get("means_end_volition", {}).get("capital_investments_and_sponsorship", {})
        exp_cfg = vol_cfg.get("expedition_sponsorship", {})

        cost = float(exp_cfg.get("funding_cost_gold", 15.0))
        bounty = float(exp_cfg.get("explorer_bounty_gold", 6.0))

        if sponsor.wealth < cost:
            return {"success": False, "reason": f"{sponsor.name} lacks coin ({sponsor.wealth:.2f}g) for expedition funding ({cost:.2f}g)."}

        import uuid
        from src.entities.item import ItemInstance

        sponsor.wealth = round(sponsor.wealth - cost, 2)
        explorer.wealth = round(explorer.wealth + bounty, 2)
        explorer.record_stat("career_earnings_gold", bounty)

        gear_fee = round(cost - bounty, 2)
        treasury = getattr(context, "municipal_treasury", None) if context else None
        if treasury and hasattr(treasury, "balance") and gear_fee > 0:
            treasury.balance = round(treasury.balance + gear_fee, 2)

        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"

        # Isolated Sub-Stream PRNG Roll
        rng_stream = context.get_stream("expedition", explorer.id) if (context and hasattr(context, "get_stream")) else (context.random if context else None)
        roll = rng_stream.random() if rng_stream else 0.50

        p_fail = float(exp_cfg.get("failure_death_risk_probability", 0.25))
        p_low = p_fail + float(exp_cfg.get("low_yield_risk_probability", 0.35))
        p_mod = p_low + float(exp_cfg.get("moderate_yield_probability", 0.25))

        if roll < p_fail:
            # Failure / Injury / Loss
            explorer.needs["energy"] = max(0.0, float(explorer.needs.get("energy", 100.0)) - 40.0)
            explorer.adjust_feeling("stress", 35.0)
            sponsor.adjust_feeling("frustration", 25.0)
            sponsor.adjust_feeling("contentment", -10.0)

            sponsor.record_biographical_entry(
                tick, time_iso, "EXPEDITION_SPONSORSHIP_FAILED",
                f"Sponsored ${cost:.2f}g dungeon expedition with {explorer.name}; expedition failed with total loss of capital investment.",
                {"explorer_id": explorer.id, "loss_gold": cost}
            )
            explorer.record_biographical_entry(
                tick, time_iso, "EXPEDITION_FAILED_INJURY",
                f"Braved catacombs under ${bounty:.2f}g sponsorship from {sponsor.name}; encountered deadly hazards and retreated injured.",
                {"sponsor_id": sponsor.id}
            )
            return {"success": True, "outcome": "FAILURE", "loss_gold": cost}

        elif roll < p_low:
            # Low Yield
            inst = ItemInstance(instance_id=f"inst_{uuid.uuid4().hex[:8]}", item_def_id="raw_iron_ore", durability=100.0, owner_id=sponsor.id)
            sponsor.inventory.append(inst)

            sponsor.adjust_feeling("contentment", 2.0)
            explorer.adjust_feeling("pride", 8.0)

            sponsor.record_biographical_entry(
                tick, time_iso, "EXPEDITION_LOW_YIELD",
                f"Sponsored ${cost:.2f}g dungeon expedition with {explorer.name}; retrieved minor raw iron ore.",
                {"explorer_id": explorer.id}
            )
            return {"success": True, "outcome": "LOW_YIELD", "item_retrieved": "raw_iron_ore"}

        elif roll < p_mod:
            # Moderate Yield
            inst = ItemInstance(instance_id=f"inst_{uuid.uuid4().hex[:8]}", item_def_id="iron_tools", durability=100.0, owner_id=sponsor.id)
            sponsor.inventory.append(inst)

            sponsor.adjust_feeling("contentment", 15.0)
            sponsor.adjust_feeling("pride", 12.0)
            explorer.adjust_feeling("pride", 15.0)

            sponsor.record_biographical_entry(
                tick, time_iso, "EXPEDITION_MODERATE_YIELD",
                f"Sponsored ${cost:.2f}g dungeon expedition with {explorer.name}; successfully retrieved iron tools ($18.00g value).",
                {"explorer_id": explorer.id}
            )
            return {"success": True, "outcome": "MODERATE_YIELD", "item_retrieved": "iron_tools"}

        else:
            # MASSIVE DISCOVERY!
            relic_id = "masterpiece_canvas_art"
            inst = ItemInstance(instance_id=f"inst_{uuid.uuid4().hex[:8]}", item_def_id=relic_id, durability=100.0, owner_id=sponsor.id)
            sponsor.inventory.append(inst)

            sponsor.adjust_feeling("contentment", 30.0)
            sponsor.adjust_feeling("pride", 25.0)
            sponsor.adjust_feeling("status_satisfaction", 30.0)
            explorer.adjust_feeling("pride", 30.0)

            sponsor.record_biographical_entry(
                tick, time_iso, "EXPEDITION_MASSIVE_DISCOVERY",
                f"Sponsored ${cost:.2f}g dungeon expedition with {explorer.name}; MASSIVE FIND! Unearthed ancient {relic_id} ($50.00g+ value)!",
                {"explorer_id": explorer.id, "relic_id": relic_id}
            )
            explorer.record_biographical_entry(
                tick, time_iso, "MASSIVE_RELIC_UNEARTHED",
                f"Braved deep catacombs under ${bounty:.2f}g sponsorship from {sponsor.name}; unearthed ancient {relic_id}!",
                {"sponsor_id": sponsor.id, "relic_id": relic_id}
            )
            return {"success": True, "outcome": "MASSIVE_DISCOVERY", "item_retrieved": relic_id}

    @staticmethod
    def upgrade_facility_preservation(owner: NPC, carpenter: NPC, context: Any = None) -> Dict[str, Any]:
        """
        DIVERSIFIED CAPITAL INVESTMENT:
        Facility owner hires carpenter/mason ($12.00g) to upgrade storehouse insulation and cellar vaults.
        Reduces perishable commodity spoilage/rot rate by 60% during supply gluts.
        """
        cost = 12.0
        if owner.wealth < cost:
            return {"success": False, "reason": f"{owner.name} lacks coin ({owner.wealth:.2f}g) for cellar preservation upgrade ({cost:.2f}g)."}

        owner.wealth = round(owner.wealth - cost, 2)
        carpenter.wealth = round(carpenter.wealth + cost, 2)
        carpenter.record_stat("career_earnings_gold", cost)

        setattr(owner, "facility_preservation_level", 1.0)

        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"

        owner.adjust_feeling("pride", 15.0)
        owner.adjust_feeling("contentment", 12.0)
        carpenter.adjust_feeling("pride", 10.0)

        owner.record_biographical_entry(
            tick, time_iso, "FACILITY_PRESERVATION_UPGRADED",
            f"Paid ${cost:.2f}g to {carpenter.name} to upgrade storehouse cellar insulation, reducing commodity spoilage rate by 60%."
        )
        return {"success": True, "cost_gold": cost, "preservation_level": 1.0}

    @staticmethod
    def upgrade_quality_tooling(owner: NPC, blacksmith: NPC, context: Any = None) -> Dict[str, Any]:
        """
        DIVERSIFIED CAPITAL INVESTMENT:
        Facility owner hires blacksmith ($18.00g) to install precision anvils and master tooling.
        Boosts crafted item quality score by +20.0, enabling masterwork premium sales.
        """
        cost = 18.0
        if owner.wealth < cost:
            return {"success": False, "reason": f"{owner.name} lacks coin ({owner.wealth:.2f}g) for quality tooling upgrade ({cost:.2f}g)."}

        owner.wealth = round(owner.wealth - cost, 2)
        blacksmith.wealth = round(blacksmith.wealth + cost, 2)
        blacksmith.record_stat("career_earnings_gold", cost)

        setattr(owner, "masterwork_tooling_level", 1.0)

        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"

        owner.adjust_feeling("pride", 20.0)
        owner.adjust_feeling("status_satisfaction", 15.0)
        blacksmith.adjust_feeling("pride", 12.0)

        owner.record_biographical_entry(
            tick, time_iso, "QUALITY_TOOLING_UPGRADED",
            f"Paid ${cost:.2f}g to {blacksmith.name} to install masterwork precision tooling at workshop."
        )
        return {"success": True, "cost_gold": cost, "tooling_level": 1.0}

    @staticmethod
    def upgrade_facility_comfort(owner: NPC, draper: NPC, context: Any = None) -> Dict[str, Any]:
        """
        DIVERSIFIED CAPITAL INVESTMENT:
        Facility owner hires draper/tailor ($10.00g) for shopfront decor, cushioned seating, and ambient lighting.
        Boosts room social atmosphere utility (+15.0), drawing customer foot traffic away from competitors.
        """
        cost = 10.0
        if owner.wealth < cost:
            return {"success": False, "reason": f"{owner.name} lacks coin ({owner.wealth:.2f}g) for facility comfort upgrade ({cost:.2f}g)."}

        owner.wealth = round(owner.wealth - cost, 2)
        draper.wealth = round(draper.wealth + cost, 2)
        draper.record_stat("career_earnings_gold", cost)

        setattr(owner, "facility_comfort_level", 1.0)

        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"

        owner.adjust_feeling("pride", 12.0)
        owner.adjust_feeling("status_satisfaction", 12.0)
        draper.adjust_feeling("pride", 8.0)

        owner.record_biographical_entry(
            tick, time_iso, "FACILITY_COMFORT_UPGRADED",
            f"Paid ${cost:.2f}g to {draper.name} to install shopfront drapery and cushioned seating, boosting social atmosphere utility."
        )
        return {"success": True, "cost_gold": cost, "comfort_level": 1.0}

    @staticmethod
    def purchase_futures_contract(merchant: NPC, producer: NPC, context: Any = None) -> Dict[str, Any]:
        """
        DIVERSIFIED CAPITAL INVESTMENT:
        Merchant purchases 30-day forward raw material futures contract ($12.00g) directly from primary producer.
        Grants 20% wholesale discount on raw material procurement, locking in low input costs regardless of market spikes.
        """
        cost = 12.0
        if merchant.wealth < cost:
            return {"success": False, "reason": f"{merchant.name} lacks coin ({merchant.wealth:.2f}g) for supply futures contract ({cost:.2f}g)."}

        merchant.wealth = round(merchant.wealth - cost, 2)
        producer.wealth = round(producer.wealth + cost, 2)
        producer.record_stat("career_earnings_gold", cost)

        setattr(merchant, "has_active_futures_contract", True)

        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"

        merchant.adjust_feeling("pride", 10.0)
        merchant.adjust_feeling("composure", 15.0)
        producer.adjust_feeling("contentment", 12.0)

        merchant.record_biographical_entry(
            tick, time_iso, "FORWARD_FUTURES_PURCHASED",
            f"Paid ${cost:.2f}g to primary producer {producer.name} for 30-day supply futures, securing 20% wholesale discount."
        )
        return {"success": True, "cost_gold": cost, "producer_id": producer.id}

    @staticmethod
    def sublease_room_to_tenant(landlord: NPC, tenant: NPC, context: Any = None) -> Dict[str, Any]:
        """
        Property owner with extra rooms subleases a bedroom to a landless tenant for ground rent.
        Transfers sublease_weekly_rent_gold closed-loop from tenant to landlord.
        """
        from src.configuration.settings import SettingsRegistry
        gov_cfg = SettingsRegistry.get_instance().get("civic_governance").get("subleasing_and_renovation", {})
        rent = float(gov_cfg.get("sublease_weekly_rent_gold", 1.20))

        if tenant.wealth < rent:
            return {"success": False, "reason": f"{tenant.name} lacks coin ({tenant.wealth:.2f}g) for sublease rent ({rent:.2f}g)."}

        tenant.wealth = round(tenant.wealth - rent, 2)
        landlord.wealth = round(landlord.wealth + rent, 2)
        landlord.record_stat("career_earnings_gold", rent)

        # Assign rented room
        spare_room = getattr(landlord, "home_location_id", "room_cottage_bedroom_north")
        setattr(tenant, "rented_lodging_room_id", spare_room)

        tenant.adjust_feeling("contentment", 12.0)
        tenant.adjust_feeling("stress", -8.0)
        landlord.adjust_feeling("pride", 10.0)

        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"

        tenant.record_biographical_entry(
            tick, time_iso, "SUBLEASE_ROOM_RENTED",
            f"Sub-leased lodging room at {spare_room} from landlord {landlord.name}, paying ${rent:.2f}g ground rent."
        )
        landlord.record_biographical_entry(
            tick, time_iso, "SUBLEASE_RENT_RECEIVED",
            f"Received ${rent:.2f}g ground rent from sub-tenant {tenant.name} for spare room at {spare_room}."
        )
        return {"success": True, "rent_gold": rent, "spare_room": spare_room}

    @staticmethod
    def renovate_and_relist_property(owner: NPC, artisan: NPC, building: Any, context: Any = None) -> Dict[str, Any]:
        """
        Property owner hires mason/carpenter ($15.00g) to renovate property, restoring integrity & raising rental value.
        Transfers $12.00g to artisan and $3.00g permit tax to Municipal Treasury.
        """
        from src.configuration.settings import SettingsRegistry
        gov_cfg = SettingsRegistry.get_instance().get("civic_governance").get("subleasing_and_renovation", {})
        cost = float(gov_cfg.get("renovation_cost_gold", 15.00))

        if owner.wealth < cost:
            return {"success": False, "reason": f"{owner.name} lacks coin ({owner.wealth:.2f}g) for property renovation ({cost:.2f}g)."}

        artisan_fee = 12.00
        permit_tax = 3.00

        owner.wealth = round(owner.wealth - cost, 2)
        artisan.wealth = round(artisan.wealth + artisan_fee, 2)
        artisan.record_stat("career_earnings_gold", artisan_fee)

        treasury = getattr(context, "municipal_treasury", None) if context else None
        if treasury and hasattr(treasury, "balance"):
            treasury.balance = round(treasury.balance + permit_tax, 2)

        building.structural_integrity = 100.0
        building.condition_state = "LUXURY_RENOVATED"

        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"

        owner.adjust_feeling("pride", 20.0)
        owner.adjust_feeling("status_satisfaction", 15.0)
        artisan.adjust_feeling("pride", 12.0)

        owner.record_biographical_entry(
            tick, time_iso, "PROPERTY_RENOVATION_EXECUTED",
            f"Paid ${cost:.2f}g to {artisan.name} for full property renovation at {building.name}, raising property condition to LUXURY_RENOVATED."
        )
        return {"success": True, "cost_gold": cost, "building_id": getattr(building, "id", "bldg_1")}

    @staticmethod
    def resell_secondary_debt_note(lender: NPC, investor: NPC, debt_note_id: str, context: Any = None) -> Dict[str, Any]:
        """
        Lender resells debt note / pawn ticket to investor at a 25% discount ($9.00g for a $12.00g note).
        Transfers cash closed-loop from investor to lender.
        """
        from src.configuration.settings import SettingsRegistry
        mc_cfg = SettingsRegistry.get_instance().get("micro_credit").get("micro_credit", {}).get("secondary_debt_market", {})
        disc_ratio = float(mc_cfg.get("discount_purchase_ratio", 0.75))

        debt_face_value = 12.00
        purchase_price = round(debt_face_value * disc_ratio, 2)

        if investor.wealth < purchase_price:
            return {"success": False, "reason": f"{investor.name} lacks coin ({investor.wealth:.2f}g) for debt purchase ({purchase_price:.2f}g)."}

        investor.wealth = round(investor.wealth - purchase_price, 2)
        lender.wealth = round(lender.wealth + purchase_price, 2)

        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"

        lender.adjust_feeling("composure", 15.0)
        investor.adjust_feeling("pride", 10.0)

        lender.record_biographical_entry(
            tick, time_iso, "SECONDARY_DEBT_RESOLD",
            f"Resold secondary debt note to investor {investor.name} for ${purchase_price:.2f}g immediate liquid cash."
        )
        investor.record_biographical_entry(
            tick, time_iso, "SECONDARY_DEBT_PURCHASED",
            f"Purchased secondary debt note (${debt_face_value:.2f}g face value) from {lender.name} for ${purchase_price:.2f}g discounted cash."
        )
        return {"success": True, "purchase_price": purchase_price, "face_value": debt_face_value}

    @staticmethod
    def issue_equity_shares(master_vendor: NPC, investor: NPC, context: Any = None) -> Dict[str, Any]:
        """
        Master vendor issues business equity share for $10.00g capital investment.
        Transfers capital closed-loop from investor to vendor's business ledger.
        """
        from src.configuration.settings import SettingsRegistry
        mc_cfg = SettingsRegistry.get_instance().get("micro_credit").get("micro_credit", {}).get("equity_profit_sharing", {})
        share_cost = float(mc_cfg.get("share_purchase_cost_gold", 10.00))

        if investor.wealth < share_cost:
            return {"success": False, "reason": f"{investor.name} lacks coin ({investor.wealth:.2f}g) for equity share ({share_cost:.2f}g)."}

        investor.wealth = round(investor.wealth - share_cost, 2)
        master_vendor.wealth = round(master_vendor.wealth + share_cost, 2)

        shareholders = getattr(master_vendor, "equity_shareholders", [])
        if not isinstance(shareholders, list):
            shareholders = []
        if investor.id not in shareholders:
            shareholders.append(investor.id)
        setattr(master_vendor, "equity_shareholders", shareholders)

        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"

        master_vendor.adjust_feeling("pride", 15.0)
        investor.adjust_feeling("pride", 12.0)
        investor.adjust_feeling("status_satisfaction", 10.0)

        master_vendor.record_biographical_entry(
            tick, time_iso, "EQUITY_SHARES_ISSUED",
            f"Issued business equity share to investor {investor.name} for ${share_cost:.2f}g capital expansion investment."
        )
        investor.record_biographical_entry(
            tick, time_iso, "EQUITY_SHARES_PURCHASED",
            f"Purchased business equity share in {master_vendor.name}'s trade enterprise for ${share_cost:.2f}g capital."
        )
        return {"success": True, "share_cost": share_cost, "investor_id": investor.id}

    @staticmethod
    def post_piece_rate_subcontract(master_artisan: NPC, apprentice: NPC, task_type: str = "SUB_ASSEMBLY", context: Any = None) -> Dict[str, Any]:
        """
        Master artisan posts piece-rate subcontracting task ($1.50g) to an apprentice/journeyman.
        Transfers wage closed-loop from master to apprentice and awards +2.0 trade skill XP.
        """
        from src.configuration.settings import SettingsRegistry
        jpr_cfg = SettingsRegistry.get_instance().get("job_posting_rules").get("subcontracting_and_sharecropping", {})
        wage = float(jpr_cfg.get("piece_rate_subcontract_fee_gold", 1.50))

        if master_artisan.wealth < wage:
            return {"success": False, "reason": f"{master_artisan.name} lacks coin ({master_artisan.wealth:.2f}g) for subcontract wage ({wage:.2f}g)."}

        master_artisan.wealth = round(master_artisan.wealth - wage, 2)
        apprentice.wealth = round(apprentice.wealth + wage, 2)
        apprentice.record_stat("career_earnings_gold", wage)

        # Award trade skill XP
        p_skill = apprentice.get_primary_skill() if hasattr(apprentice, "get_primary_skill") else "crafting"
        if hasattr(apprentice, "skills") and isinstance(apprentice.skills, dict):
            apprentice.skills[p_skill] = min(100.0, apprentice.skills.get(p_skill, 10.0) + 2.0)

        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"

        master_artisan.adjust_feeling("pride", 8.0)
        apprentice.adjust_feeling("pride", 10.0)
        apprentice.adjust_feeling("contentment", 8.0)

        master_artisan.record_biographical_entry(
            tick, time_iso, "PIECE_RATE_SUBCONTRACT_POSTED",
            f"Posted piece-rate subcontract task to apprentice {apprentice.name}, paying ${wage:.2f}g."
        )
        apprentice.record_biographical_entry(
            tick, time_iso, "SUBCONTRACT_TASK_COMPLETED",
            f"Completed piece-rate subcontract task for Master {master_artisan.name}, earning ${wage:.2f}g and +2.0 skill XP."
        )
        return {"success": True, "wage_gold": wage, "apprentice_id": apprentice.id}

    @staticmethod
    def execute_sharecropping_harvest(master_farmer: NPC, sharecropper: NPC, context: Any = None) -> Dict[str, Any]:
        """
        Master farmer and landless sharecropper harvest field together.
        Raw harvest crops split closed-loop (70% master farmer, 30% sharecropper).
        """
        from src.configuration.settings import SettingsRegistry
        jpr_cfg = SettingsRegistry.get_instance().get("job_posting_rules").get("subcontracting_and_sharecropping", {})
        split_ratio = float(jpr_cfg.get("sharecrop_harvest_split_ratio", 0.70))

        # Execute harvest step via SupplyChainEngine
        sc_eng = context.get_service("supply_chain_engine") if context and hasattr(context, "get_service") else None
        if sc_eng and hasattr(sc_eng, "execute_production_step"):
            res = sc_eng.execute_production_step(master_farmer, "harvest_wheat", context, tick=context.clock.current_tick if context and hasattr(context, "clock") else 0)

        import uuid
        from src.entities.item import ItemInstance

        # Sharecropper receives 30% harvest in personal inventory
        crop_item = ItemInstance(instance_id=f"inst_{uuid.uuid4().hex[:8]}", item_def_id="bootleg_flour_sack", durability=100.0, owner_id=sharecropper.id)
        sharecropper.inventory.append(crop_item)

        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"

        master_farmer.adjust_feeling("pride", 10.0)
        sharecropper.adjust_feeling("contentment", 12.0)

        master_farmer.record_biographical_entry(
            tick, time_iso, "SHARECROPPING_HARVEST_EXECUTED",
            f"Executed joint sharecropping harvest with {sharecropper.name} (70/30 crop split)."
        )
        sharecropper.record_biographical_entry(
            tick, time_iso, "SHARECROP_HARVEST_RECEIVED",
            f"Received 30% harvest share from Master Farmer {master_farmer.name} for joint field labor."
        )
        return {"success": True, "split_ratio": split_ratio, "sharecropper_id": sharecropper.id}

    @staticmethod
    def commission_estate_aesthetic_feature(patrician: NPC, sculptor_mason: NPC, feature_type: str = "CARVED_OAK_MANTEL", context: Any = None) -> Dict[str, Any]:
        """
        AESTHETIC ESTATE STATUS SINK:
        Patrician pays $25.00g ($20.00g to sculptor/mason, $5.00g municipal permit tax to treasury).
        Patrician gains +30.0 status_satisfaction, +25.0 pride, and +15.0 civic_authority without creating physical commodity gluts.
        """
        from src.configuration.settings import SettingsRegistry
        gov_cfg = SettingsRegistry.get_instance().get("civic_governance").get("aesthetic_estate_sinks", {})
        cost = float(gov_cfg.get("feature_cost_gold", 25.00))

        if patrician.wealth < cost:
            return {"success": False, "reason": f"{patrician.name} lacks coin ({patrician.wealth:.2f}g) for aesthetic feature ({cost:.2f}g)."}

        artisan_fee = float(gov_cfg.get("artisan_craft_fee_gold", 20.00))
        permit_tax = float(gov_cfg.get("municipal_permit_tax_gold", 5.00))

        patrician.wealth = round(patrician.wealth - cost, 2)
        sculptor_mason.wealth = round(sculptor_mason.wealth + artisan_fee, 2)
        sculptor_mason.record_stat("career_earnings_gold", artisan_fee)

        treasury = getattr(context, "municipal_treasury", None) if context else None
        if treasury and hasattr(treasury, "balance"):
            treasury.balance = round(treasury.balance + permit_tax, 2)

        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"

        patrician.adjust_feeling("status_satisfaction", float(gov_cfg.get("status_satisfaction_boost", 30.0)))
        patrician.adjust_feeling("pride", float(gov_cfg.get("pride_boost", 25.0)))
        patrician.adjust_feeling("contentment", 15.0)

        # Civic authority boost
        c_auth = getattr(patrician, "civic_authority", 0.0)
        setattr(patrician, "civic_authority", round(c_auth + float(gov_cfg.get("civic_authority_boost", 15.0)), 1))

        patrician.record_biographical_entry(
            tick, time_iso, "ESTATE_AESTHETIC_COMMISSIONED",
            f"Commissioned custom non-functional luxury aesthetic feature ({feature_type}) from {sculptor_mason.name} for ${cost:.2f}g, elevating civic authority and estate status."
        )
        sculptor_mason.record_biographical_entry(
            tick, time_iso, "AESTHETIC_CRAFT_EXECUTED",
            f"Earned ${artisan_fee:.2f}g executing custom luxury aesthetic commission ({feature_type}) for {patrician.name}."
        )
        return {"success": True, "cost_gold": cost, "feature_type": feature_type}

    @staticmethod
    def sponsor_civic_legacy_contest(patrician: NPC, event_type: str = "FOLK_BALLAD_PAGEANT", context: Any = None) -> Dict[str, Any]:
        """
        SPONSORED CIVIC LEGACY CONTEST:
        Patrician funds a settlement-wide pageant or athletic tournament ($20.00g).
        Disburses $10.00g prize pool, $6.00g performer bounty, and $4.00g municipal license tax.
        Patrician gains +25.0 legacy_prestige and +10.0 Council voting influence.
        """
        from src.configuration.settings import SettingsRegistry
        gov_cfg = SettingsRegistry.get_instance().get("civic_governance").get("sponsored_legacy_contests", {})
        cost = float(gov_cfg.get("sponsorship_cost_gold", 20.00))

        if patrician.wealth < cost:
            return {"success": False, "reason": f"{patrician.name} lacks coin ({patrician.wealth:.2f}g) for contest sponsorship ({cost:.2f}g)."}

        prize = float(gov_cfg.get("winner_prize_gold", 10.00))
        bounty = float(gov_cfg.get("performer_bounty_gold", 6.00))
        tax = float(gov_cfg.get("municipal_license_tax_gold", 4.00))

        patrician.wealth = round(patrician.wealth - cost, 2)

        treasury = getattr(context, "municipal_treasury", None) if context else None
        if treasury and hasattr(treasury, "balance"):
            treasury.balance = round(treasury.balance + tax, 2)

        winner = None
        performer = None
        if context and hasattr(context, "npcs"):
            peers = [p for p in context.npcs.values() if p.id != patrician.id and getattr(p, "is_alive", True)]
            if peers:
                rng_stream = context.get_stream("legacy_contest", patrician.id) if hasattr(context, "get_stream") else context.random
                shuffled = list(peers)
                rng_stream.shuffle(shuffled)
                winner = shuffled[0]
                performer = shuffled[1] if len(shuffled) > 1 else winner

        if winner:
            winner.wealth = round(winner.wealth + prize, 2)
            winner.record_stat("career_earnings_gold", prize)
            winner.adjust_feeling("pride", 20.0)
            winner.adjust_feeling("contentment", 15.0)

        if performer and performer.id != getattr(winner, "id", None):
            performer.wealth = round(performer.wealth + bounty, 2)
            performer.record_stat("career_earnings_gold", bounty)
            performer.adjust_feeling("pride", 12.0)

        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"

        patrician.adjust_feeling("status_satisfaction", 25.0)
        patrician.adjust_feeling("pride", 20.0)

        l_pres = getattr(patrician, "legacy_prestige", 0.0)
        setattr(patrician, "legacy_prestige", round(l_pres + float(gov_cfg.get("legacy_prestige_boost", 25.0)), 1))

        patrician.record_biographical_entry(
            tick, time_iso, "CIVIC_LEGACY_CONTEST_SPONSORED",
            f"Sponsored settlement-wide civic legacy contest ({event_type}) for ${cost:.2f}g, awarding ${prize:.2f}g prize to {getattr(winner, 'name', 'winner')}.",
            {"winner_id": getattr(winner, "id", None)}
        )
        return {"success": True, "cost_gold": cost, "winner_id": getattr(winner, "id", None)}

    @staticmethod
    def bid_tax_farming_contract(patrician: NPC, context: Any = None) -> Dict[str, Any]:
        """
        MUNICIPAL TAX FARMING CONTRACT:
        Patrician pays $30.00g upfront lump sum into Municipal Treasury to purchase 30-day tax farming rights.
        Patrician collects daily market stall tariffs directly during the contract period.
        """
        from src.configuration.settings import SettingsRegistry
        gov_cfg = SettingsRegistry.get_instance().get("civic_governance").get("tax_farming_and_franchising", {})
        bid = float(gov_cfg.get("tax_farm_auction_bid_gold", 30.00))

        if patrician.wealth < bid:
            return {"success": False, "reason": f"{patrician.name} lacks coin ({patrician.wealth:.2f}g) for tax farming auction bid ({bid:.2f}g)."}

        patrician.wealth = round(patrician.wealth - bid, 2)
        treasury = getattr(context, "municipal_treasury", None) if context else None
        if treasury and hasattr(treasury, "balance"):
            treasury.balance = round(treasury.balance + bid, 2)

        setattr(patrician, "has_active_tax_farm_contract", True)

        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"

        patrician.adjust_feeling("status_satisfaction", 20.0)
        patrician.adjust_feeling("pride", 15.0)

        patrician.record_biographical_entry(
            tick, time_iso, "TAX_FARMING_CONTRACT_WON",
            f"Won municipal auction for 30-day tax farming rights, disbursing ${bid:.2f}g lump sum into Municipal Treasury."
        )
        return {"success": True, "bid_gold": bid}

    @staticmethod
    def bid_public_service_franchise(contractor: NPC, service_type: str = "STREET_SANITATION", context: Any = None) -> Dict[str, Any]:
        """
        FRANCHISED PUBLIC SERVICE CONTRACT:
        Private contractor bids for public service franchise, earning $12.00g recurring stipend from Municipal Treasury.
        """
        from src.configuration.settings import SettingsRegistry
        gov_cfg = SettingsRegistry.get_instance().get("civic_governance").get("tax_farming_and_franchising", {})
        stipend = float(gov_cfg.get("public_service_franchise_stipend_gold", 12.00))

        treasury = getattr(context, "municipal_treasury", None) if context else None
        if not treasury or not hasattr(treasury, "balance") or treasury.balance < (stipend + 20.0):
            return {"success": False, "reason": "Municipal Treasury lacks reserve balance for public service franchise stipend."}

        treasury.balance = round(treasury.balance - stipend, 2)
        contractor.wealth = round(contractor.wealth + stipend, 2)
        contractor.record_stat("career_earnings_gold", stipend)

        setattr(contractor, "has_active_public_service_franchise", True)

        tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"

        contractor.adjust_feeling("contentment", 15.0)
        contractor.adjust_feeling("pride", 12.0)

        contractor.record_biographical_entry(
            tick, time_iso, "PUBLIC_SERVICE_FRANCHISE_WON",
            f"Awarded municipal public service franchise ({service_type}), earning ${stipend:.2f}g stipend from Municipal Treasury."
        )
        return {"success": True, "stipend_gold": stipend, "service_type": service_type}
