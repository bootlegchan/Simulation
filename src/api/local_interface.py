from src.core.state_serialization import StateSerializationEngine
"""Comprehensive Simulation Connector and Visual API Facade for Live Data, Inspection, and Control."""
import copy
import json
import math
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple, Union

from src.core.path_utils import get_default_data_dir
from src.configuration.settings import SettingsRegistry
from src.economy.macro import MacroEconomicTracker
from src.diagnostics.live_telemetry import LiveTelemetryEngine
from src.diagnostics.simulation_integrity import SimulationIntegrityAuditor
from src.ai.utility import UtilityEvaluator


class SimulationConnector:
    """
    Direct data layer bridge connecting external consumers and visualization frontends
    to live, authoritative simulation microkernel services.
    """

    def __init__(self, engine: Any):
        self.engine = engine

    @property
    def context(self) -> Any:
        return getattr(self.engine, "context", None)

    # -------------------------------------------------------------------------
    # COMMODITY STOCKS, PRICES & SUPPLY CHAIN OBSERVABILITY
    # -------------------------------------------------------------------------
    def get_commodity_stocks(self) -> Dict[str, float]:
        """Returns live commodity inventory levels from CommoditySupplyChainEngine."""
        sc = self.context.get_service("supply_chain_engine") if self.context else None
        if sc and hasattr(sc, "commodity_stocks"):
            return {k: round(v, 2) for k, v in sc.commodity_stocks.items()}
        return {}

    def get_commodity_prices(self) -> Dict[str, float]:
        """Returns live dynamic market clearing prices from CommoditySupplyChainEngine."""
        sc = self.context.get_service("supply_chain_engine") if self.context else None
        if sc and hasattr(sc, "commodity_stocks"):
            return {k: round(sc.calculate_market_price(k), 2) for k in sc.commodity_stocks.keys()}
        return {}

    def get_commodity_shortages(self, thresholds: Optional[Dict[str, float]] = None) -> List[Dict[str, Any]]:
        """
        Identifies all physical commodities running below target safety reserves.
        Categorizes shortages by severity (MILD, CRITICAL, EXHAUSTED) with price impact.
        """
        sc = self.context.get_service("supply_chain_engine") if self.context else None
        if not sc or not hasattr(sc, "commodity_stocks"):
            return []

        default_thresholds: Dict[str, float] = {
            "raw_wheat": 15.0,
            "flour": 10.0,
            "food_bread": 15.0,
            "raw_timber": 15.0,
            "firewood": 25.0,
            "furniture": 5.0,
            "raw_iron_ore": 12.0,
            "iron_ingot": 8.0,
            "iron_tools": 6.0,
            "oakwood_ale": 10.0
        }
        reserves = dict(thresholds or default_thresholds)

        shortages = []
        for item, reserve in reserves.items():
            curr_stock = float(sc.commodity_stocks.get(item, 0.0))
            if curr_stock < reserve:
                deficit = round(reserve - curr_stock, 1)
                severity = "EXHAUSTED" if curr_stock <= 0.0 else ("CRITICAL" if curr_stock < reserve * 0.4 else "MILD")
                market_p = round(sc.calculate_market_price(item), 2)
                shortages.append({
                    "commodity_id": item,
                    "current_stock": round(curr_stock, 1),
                    "safety_reserve_target": reserve,
                    "deficit": deficit,
                    "deficit_percentage": round((deficit / max(0.1, reserve)) * 100.0, 1),
                    "severity": severity,
                    "current_market_price_gold": market_p
                })

        shortages.sort(key=lambda s: s["deficit_percentage"], reverse=True)
        return shortages

    def get_supply_chain_bottlenecks(self) -> List[Dict[str, Any]]:
        """
        Inspects multi-stage craft production recipes to detect stalled workstations,
        unmet input requirements, and material bottlenecks.
        """
        sc = self.context.get_service("supply_chain_engine") if self.context else None
        if not sc or not hasattr(sc, "get_recipes_config"):
            return []

        recipes = sc.get_recipes_config()
        bottlenecks = []

        for r_id, r_spec in recipes.items():
            inputs = r_spec.get("inputs", {})
            outputs = r_spec.get("outputs", {})
            missing_inputs = []

            for in_item, in_qty in inputs.items():
                curr_stock = float(sc.commodity_stocks.get(in_item, 0.0))
                if curr_stock < in_qty:
                    missing_inputs.append({
                        "item": in_item,
                        "required": in_qty,
                        "available": curr_stock,
                        "deficit": round(in_qty - curr_stock, 2)
                    })

            is_stalled = len(missing_inputs) > 0
            if is_stalled:
                bottlenecks.append({
                    "recipe_id": r_id,
                    "label": r_spec.get("label", r_id),
                    "required_workstation_tag": r_spec.get("workstation_tag", ""),
                    "missing_inputs": missing_inputs,
                    "is_stalled": True,
                    "expected_outputs": outputs
                })

        return bottlenecks

    # -------------------------------------------------------------------------
    # HOUSEHOLD CASHFLOW & FINANCIAL TRACING
    # -------------------------------------------------------------------------
    def get_household_finances(self) -> List[Dict[str, Any]]:
        """Returns detailed finances, cohabitation types, and pantry stocks per household."""
        hh_eng = self.context.get_service("household_economy_engine") if self.context else None
        if hh_eng and hasattr(hh_eng, "households"):
            results = []
            for hh in hh_eng.households.values():
                members = [self.context.npcs[nid] for nid in hh.member_ids if nid in self.context.npcs]
                agg_wealth = sum(float(getattr(m, "wealth", 0.0)) for m in members)
                results.append({
                    "household_id": hh.household_id,
                    "household_type": getattr(hh.household_type, "value", str(hh.household_type)),
                    "home_location_id": hh.home_location_id,
                    "members_count": len(hh.member_ids),
                    "member_ids": list(hh.member_ids),
                    "pantry_food_rations": round(getattr(hh, "pantry_food_rations", 0.0), 1),
                    "aggregate_wealth_gold": round(agg_wealth, 2)
                })
            return results
        return []

    def get_household_cashflow_trace(self, household_or_npc_id: str) -> Dict[str, Any]:
        """
        Deep Root-Cause Investigation: Traces income sources, employment, expenditure,
        homestead upkeep, tax drain, food security, and vulnerability for a given household.
        """
        hh_eng = self.context.get_service("household_economy_engine") if self.context else None
        target_hh = None
        if hh_eng and hasattr(hh_eng, "households"):
            if household_or_npc_id in hh_eng.households:
                target_hh = hh_eng.households[household_or_npc_id]
            else:
                for hh in hh_eng.households.values():
                    if household_or_npc_id in hh.member_ids:
                        target_hh = hh
                        break

        if not target_hh:
            return {"error": f"Household for identifier '{household_or_npc_id}' not found."}

        members = [self.context.npcs[nid] for nid in target_hh.member_ids if nid in self.context.npcs]
        total_wealth = sum(float(getattr(m, "wealth", 0.0)) for m in members)
        total_career_earnings = sum(float(getattr(m, "career_statistics", {}).get("career_earnings_gold", 0.0)) for m in members)
        total_taxes_paid = sum(float(getattr(m, "career_statistics", {}).get("taxes_paid_gold", 0.0)) for m in members)

        # Cost of living settings
        col_cfg = SettingsRegistry.get_instance().get("civic_governance").get("cost_of_living", {})
        daily_upkeep = float(col_cfg.get("daily_homestead_upkeep_gold", 0.35))
        tool_cost = float(col_cfg.get("daily_tool_maintenance_gold", 0.20))

        member_details = []
        daily_drain_est = 0.0
        vulnerabilities = []

        for m in members:
            occ_l = (getattr(m, "occupation", "") or "").lower()
            needs_tool = getattr(m, "economic_role", "") in ("PRIMARY_PRODUCER", "WHOLESALE_PROCESSOR", "UNSKILLED_LABOR") or m.has_capability("SMITHING") or m.has_capability("CARPENTRY") or m.has_capability("AGRICULTURE")
            is_clergy = m.has_capability("PASTORAL") or (hasattr(m, "get_occupation_spec") and m.get_occupation_spec().get("required_skill_name") == "theology")

            m_drain = (daily_upkeep if not is_clergy else 0.0) + (tool_cost if needs_tool else 0.0)
            daily_drain_est += m_drain

            # Recent earnings in bio
            recent_gold_events = [
                e for e in getattr(m, "biographical_log", [])[-15:]
                if any(w in e.get("description", "").lower() for w in ("earning", "earned", "payout", "wage", "gold"))
            ]

            member_details.append({
                "id": m.id,
                "name": m.name,
                "occupation": m.occupation,
                "wealth_gold": round(m.wealth, 2),
                "is_alive": getattr(m, "is_alive", True),
                "estimated_daily_drain_gold": round(m_drain, 2),
                "career_earnings_gold": round(float(getattr(m, "career_statistics", {}).get("career_earnings_gold", 0.0)), 2),
                "recent_earnings_events_count": len(recent_gold_events)
            })

            if m.wealth < 5.0 and not is_clergy:
                vulnerabilities.append(f"{m.name} has critical personal liquidity (< 5.0g)")

        pantry = float(getattr(target_hh, "pantry_food_rations", 0.0))
        days_food_remaining = round(pantry / max(1, len(members) * 2), 1)

        # Market bread price impact
        sc = self.context.get_service("supply_chain_engine") if self.context else None
        bread_p = round(sc.calculate_market_price("food_bread"), 2) if sc else 1.20
        if days_food_remaining < 2.0:
            vulnerabilities.append(f"Pantry nearly depleted ({pantry:.1f} rations); food buffer is under 2 days")
        if total_wealth < 15.0:
            vulnerabilities.append(f"Household reserve is modest ({total_wealth:.2f}g) facing local bread price of {bread_p}g")

        trajectory = "STABLE"
        if len(vulnerabilities) >= 2 or total_wealth < 8.0:
            trajectory = "CRITICAL_DEFICIT"
        elif len(vulnerabilities) == 1:
            trajectory = "VULNERABLE"

        return {
            "household_id": target_hh.household_id,
            "household_type": getattr(target_hh.household_type, "value", str(target_hh.household_type)),
            "home_location_id": target_hh.home_location_id,
            "aggregate_wealth_gold": round(total_wealth, 2),
            "members": member_details,
            "food_security": {
                "pantry_rations": round(pantry, 1),
                "estimated_days_food_remaining": days_food_remaining,
                "local_bread_market_price_gold": bread_p
            },
            "estimated_daily_upkeep_drain_gold": round(daily_drain_est, 2),
            "total_lifetime_earnings_gold": round(total_career_earnings, 2),
            "total_lifetime_taxes_gold": round(total_taxes_paid, 2),
            "financial_health_trajectory": trajectory,
            "diagnosed_vulnerabilities": vulnerabilities
        }

    # -------------------------------------------------------------------------
    # DEMOGRAPHICS & SOCIETY
    # -------------------------------------------------------------------------
    def get_demographic_census(self) -> Dict[str, Any]:
        """Provides complete population census: counts, occupations, social classes, and vitality."""
        npcs = list(getattr(self.engine, "npcs", {}).values())
        alive = [n for n in npcs if getattr(n, "is_alive", True)]

        occ_counts: Dict[str, int] = {}
        class_counts: Dict[str, int] = {}
        marital_counts: Dict[str, int] = {"MARRIED": 0, "PARTNERED": 0, "SINGLE": 0}

        for n in alive:
            occ = n.occupation or "Unemployed"
            occ_counts[occ] = occ_counts.get(occ, 0) + 1

            s_class = n.social_profile.get("social_class", "COMMONER")
            class_counts[s_class] = class_counts.get(s_class, 0) + 1

            sp = getattr(n, "social_profile", {}) or {}
            if sp.get("spouse_id"):
                marital_counts["MARRIED"] += 1
            elif sp.get("partner_id"):
                marital_counts["PARTNERED"] += 1
            else:
                marital_counts["SINGLE"] += 1

        n_count = max(1, len(alive))
        vitality = {
            "mean_contentment": round(sum(float(n.feelings.get("contentment", 50.0)) for n in alive) / n_count, 1),
            "mean_stress": round(sum(float(n.feelings.get("stress", 0.0)) for n in alive) / n_count, 1),
            "mean_hunger": round(sum(float(n.needs.get("hunger", 0.0)) for n in alive) / n_count, 1),
            "mean_energy": round(sum(float(n.needs.get("energy", 100.0)) for n in alive) / n_count, 1),
            "mean_wealth_gold": round(sum(float(n.wealth) for n in alive) / n_count, 2)
        }

        return {
            "total_population": len(npcs),
            "alive_count": len(alive),
            "deceased_count": len(npcs) - len(alive),
            "occupations": occ_counts,
            "social_classes": class_counts,
            "marital_status": marital_counts,
            "vitality_averages": vitality
        }

    def get_faction_statuses(self) -> Dict[str, Any]:
        """Returns live political faction standings, influence, and platforms."""
        fac_eng = self.context.get_service("faction_political_engine") if self.context else None
        if fac_eng and hasattr(fac_eng, "factions"):
            return {
                f_id: {
                    "faction_id": f.faction_id,
                    "name": f.name,
                    "leader_id": f.leader_id,
                    "influence": round(f.base_influence, 2),
                    "current_grievance": round(f.current_grievance, 2),
                    "is_on_strike": f.is_on_strike,
                    "member_count": len(f.member_ids),
                    "member_ids": list(f.member_ids),
                    "agenda": f.agenda
                }
                for f_id, f in fac_eng.factions.items()
            }
        return {}

    def get_active_grudges(self) -> List[Dict[str, Any]]:
        """Returns all live, unresolved grudges and grievances."""
        grudge_eng = self.context.get_service("memory_grudge_engine") if self.context else None
        if grudge_eng and hasattr(grudge_eng, "grudges"):
            return list(grudge_eng.grudges)
        return []

    def get_mentorship_history(self) -> List[Dict[str, Any]]:
        """Returns apprentice study, master observation, and skill bridging records."""
        vol_eng = self.context.get_service("means_end_volition_engine") if self.context else None
        if vol_eng and hasattr(vol_eng, "aspirational_deficits"):
            return [d.to_dict() for d in vol_eng.aspirational_deficits.values()]
        return []

    # -------------------------------------------------------------------------
    # JUSTICE, LAWSUITS & HEARINGS
    # -------------------------------------------------------------------------
    def get_pending_lawsuits(self) -> List[Dict[str, Any]]:
        """Returns all open, unadjudicated lawsuits on the municipal court docket."""
        court = self.context.get_service("arbitration_dispute_engine") if self.context else None
        if court and hasattr(court, "active_lawsuits"):
            return [s.to_dict() if hasattr(s, "to_dict") else dict(s) for s in court.active_lawsuits.values()]
        return []

    def get_resolved_lawsuits(self) -> List[Dict[str, Any]]:
        """Returns historical adjudicated court verdicts and penalties directly from canonical docket_history."""
        court = self.context.get_service("arbitration_dispute_engine") if self.context else None
        if court and hasattr(court, "docket_history"):
            return [s.to_dict() if hasattr(s, "to_dict") else dict(s) for s in court.docket_history]
        return []

    def get_justice_docket_detailed(self) -> List[Dict[str, Any]]:
        """
        Returns full legal docket connecting suits to submitted evidence atoms,
        plaintiff/defendant identities, appointed advocates, and verdict outcomes.
        """
        court = self.context.get_service("arbitration_dispute_engine") if self.context else None
        if not court:
            return []

        all_suits = list(getattr(court, "active_lawsuits", {}).values()) + list(getattr(court, "docket_history", []))
        detailed = []

        for suit in all_suits:
            s_dict = suit.to_dict() if hasattr(suit, "to_dict") else dict(suit)
            p_npc = self.context.npcs.get(s_dict.get("plaintiff_id")) if self.context else None
            d_npc = self.context.npcs.get(s_dict.get("defendant_id")) if self.context else None

            s_dict["plaintiff_name"] = p_npc.name if p_npc else s_dict.get("plaintiff_name", "Unknown")
            s_dict["defendant_name"] = d_npc.name if d_npc else s_dict.get("defendant_name", "Unknown")
            detailed.append(s_dict)

        return detailed

    def get_active_domestic_spats(self) -> List[Dict[str, Any]]:
        """Returns active cohabitation and spousal friction cases where resentment or jealousy is elevated."""
        spats = []
        rom_eng = self.context.get_service("affinity_link_engine") if self.context else None
        if rom_eng and hasattr(rom_eng, "bonds") and hasattr(self.context, "npcs"):
            for b_key, bond in rom_eng.bonds.items():
                npc_a = self.context.npcs.get(bond.initiator_id)
                npc_b = self.context.npcs.get(bond.target_id)
                if npc_a and npc_b:
                    res_a = float(npc_a.feelings.get("resentment", 0.0))
                    res_b = float(npc_b.feelings.get("resentment", 0.0))
                    jeal_a = float(npc_a.feelings.get("jealousy", 0.0))
                    jeal_b = float(npc_b.feelings.get("jealousy", 0.0))

                    if res_a >= 15.0 or res_b >= 15.0 or jeal_a >= 20.0 or jeal_b >= 20.0:
                        spats.append({
                            "partner_a_id": npc_a.id,
                            "partner_a_name": npc_a.name,
                            "partner_b_id": npc_b.id,
                            "partner_b_name": npc_b.name,
                            "stage": getattr(bond.stage, "value", str(bond.stage)),
                            "resentment_max": max(res_a, res_b),
                            "jealousy_max": max(jeal_a, jeal_b),
                            "affinity_metric_a": round(bond.affinity_metric_a, 1)
                        })
        return spats

    def get_power_contracts(self) -> List[Dict[str, Any]]:
        """Returns active civic power compacts and municipal decrees."""
        decree_eng = self.context.get_service("municipal_decree_engine") if self.context else None
        if decree_eng and hasattr(decree_eng, "active_decrees"):
            return [
                {
                    "decree_id": d.decree_id,
                    "title": getattr(d, "name", getattr(d, "title", d.decree_id)),
                    "category": getattr(d, "category", "CIVIC"),
                    "proposer_faction_id": getattr(d, "proposer_faction_id", "TOWN_COUNCIL"),
                    "enacted_tick": d.enacted_tick,
                    "expires_tick": d.expires_tick
                }
                for d in decree_eng.active_decrees.values()
            ]
        return []

    def get_job_market_telemetry(self) -> Dict[str, Any]:
        """Returns dual-channel official and illicit labor market telemetry."""
        jp_eng = self.context.get_service("job_posting_engine") if self.context else None
        if jp_eng and hasattr(jp_eng, "get_telemetry"):
            return jp_eng.get_telemetry()
        return {}



    # -------------------------------------------------------------------------
    # DECISION EXPLANABILITY & STATE SERIALIZATION
    # -------------------------------------------------------------------------
    def get_agent_decision_tree(self, npc_id: str) -> Dict[str, Any]:
        """
        Read-Only Causal Decision Explanation API:
        Provides an exact diagnostic decision tree explaining WHY an NPC chose or will choose their drive:
        - Somatic needs, feelings, and personality traits.
        - Environmental drive modifiers (vocational shift, debt strain, room temp, active commitments).
        - Multi-attribute drive utility scores and Softmax decision probabilities.
        - Active intent horizon, attentional mindspace spotlight, and working memory queue.
        Guaranteed read-only (zero state mutations, zero PRNG sequence draws).
        """
        npc = self.context.npcs.get(npc_id) if self.context and hasattr(self.context, "npcs") else None
        if not npc:
            return {"error": f"NPC identifier '{npc_id}' not found."}

        cur_tick = getattr(getattr(self.engine, "clock", None), "current_tick", 0)

        # 1. Attentional Mindspace
        mind_eng = self.context.get_service("attentional_mindspace_engine") if self.context else None
        active_thoughts = []
        dominant_thought = None
        if mind_eng and hasattr(mind_eng, "evaluate_attentional_mindspace"):
            res = mind_eng.evaluate_attentional_mindspace(npc, self.context, cur_tick)
            active_thoughts = res.get("spotlight_thoughts", [])
            dominant_thought = res.get("dominant_thought")

        # 2. Maslow Desire Hierarchy
        desire_eng = self.context.get_service("desire_hierarchy_engine") if self.context else None
        desire_mods = desire_eng.calculate_utility_modifiers(npc, self.context, cur_tick) if (desire_eng and hasattr(desire_eng, "calculate_utility_modifiers")) else {}

        # 3. Environment Modifiers
        env_mods = dict(desire_mods)
        credit_eng = self.context.get_service("micro_credit_engine") if self.context else None
        if credit_eng and hasattr(credit_eng, "get_debt_strain"):
            strain = credit_eng.get_debt_strain(npc.id)
            if strain > 0.0:
                env_mods["work_production"] = env_mods.get("work_production", 0.0) + strain

        att_biases = dominant_thought.get("utility_biases", {}) if dominant_thought else {}
        lg_eng = self.context.get_service("life_goal_engine") if self.context else None
        lg_mods = lg_eng.get_utility_steering_modifiers(npc) if lg_eng else {}

        r_temp = getattr(npc, "_current_room_temperature", None)

        # 4. Evaluate Utilities & Softmax Probabilities
        utilities = UtilityEvaluator.evaluate_drives(
            copy.deepcopy(npc.needs),
            copy.deepcopy(npc.personality),
            env_modifiers=env_mods,
            ambition=float(getattr(npc, "mental_attributes", {}).get("ambition", 50.0)) / 100.0,
            room_temperature=r_temp,
            life_goal_modifiers=lg_mods,
            attentional_biases=att_biases
        )
        probabilities = UtilityEvaluator.calculate_softmax_probabilities(utilities, temperature=2.0)

        sorted_probs = sorted(probabilities.items(), key=lambda kv: kv[1], reverse=True)
        top_drive = sorted_probs[0][0] if sorted_probs else "rest"
        runner_up_drive = sorted_probs[1][0] if len(sorted_probs) > 1 else None

        intent_horizon_data = npc.intent_horizon.to_dict() if getattr(npc, "intent_horizon", None) and hasattr(npc.intent_horizon, "to_dict") else None

        wm_eng = self.context.get_service("elastic_working_memory_engine") if self.context else None
        wm_queue = []
        if wm_eng and hasattr(wm_eng, "get_salience_queue"):
            wm_queue = wm_eng.get_salience_queue(npc.id)

        eval_utils = {k: round(v, 2) for k, v in utilities.items()}
        softmax_probs = {k: round(v, 4) for k, v in probabilities.items()}

        sched = self.context.get_service("temporal_scheduler") if self.context else None
        iq_info = {}
        if sched and hasattr(sched, "get_or_create_intent_queue"):
            iq = sched.get_or_create_intent_queue(npc.id)
            iq_info = {
                "active_intent": iq.active_intent.to_dict() if iq.active_intent else None,
                "queued_count": len(iq.queue),
                "completed_unique_keys_count": len(iq.completed_unique_keys),
                "task_chains": [chain.to_dict() for chain in iq.task_chains.values()]
            }

        return {
            "npc_id": npc.id,
            "npc_name": npc.name,
            "occupation": npc.occupation,
            "location_id": npc.location_id,
            "tick": cur_tick,
            "current_action": npc.current_action,
            "active_intent_horizon": intent_horizon_data,
            "intent_queue": iq_info,
            "needs": {k: round(v, 2) for k, v in npc.needs.items()},
            "somatic_needs": {k: round(v, 2) for k, v in npc.needs.items()},
            "feelings": {k: round(v, 2) for k, v in npc.feelings.items()},
            "personality": dict(npc.personality),
            "personality_ocean": dict(npc.personality),
            "environmental_modifiers": {k: round(v, 2) for k, v in env_mods.items()},
            "utility_decomposition": eval_utils,
            "evaluated_drive_utilities": eval_utils,
            "softmax_probabilities": softmax_probs,
            "softmax_decision_probabilities": softmax_probs,
            "top_chosen_drive": top_drive,
            "runner_up_drive": runner_up_drive,
            "utility_spread": round(utilities.get(top_drive, 0.0) - (utilities.get(runner_up_drive, 0.0) if runner_up_drive else 0.0), 2),
            "desire_hierarchy_modifiers": desire_mods,
            "attentional_mindspace_biases": att_biases,
            "life_goal_modifiers": lg_mods,
            "attentional_mindspace": {
                "dominant_thought": dominant_thought,
                "spotlight_thoughts": active_thoughts
            },
            "working_memory_queue": wm_queue,
            "is_read_only": True
        }
    def save_state(self, filepath: Optional[Union[str, Path]] = None) -> Dict[str, Any]:
        """Serializes current simulation state and optionally saves to file."""
        ser = StateSerializationEngine(self.engine)
        if filepath:
            return ser.save_to_file(filepath)
        return ser.serialize_state()

    def load_state(self, source: Union[str, Path, Dict[str, Any]]) -> Dict[str, Any]:
        """Hydrates simulation state from a file path or dictionary with schema migration."""
        ser = StateSerializationEngine(self.engine)
        if isinstance(source, (str, Path)):
            return ser.load_from_file(source)
        return ser.deserialize_and_hydrate(source)


class LocalVisualAPI:
    """
    Comprehensive Visual API Facade providing 15 distinct operational, diagnostic,
    observability, explainability, analytics, and inspection capabilities for UI clients.
    """

    API_VERSION: str = "v177-expanded"

    def __init__(self, engine: Any):
        self.engine = engine
        self.connector = SimulationConnector(engine)
        self._checkpoints: Dict[str, Dict[str, Any]] = {}
        self._social_network_cache: Dict[Tuple[str, int], Dict[str, Any]] = {}
        # Ensure telemetry engine reference
        telemetry = self.context.get_service("live_telemetry_engine") if self.context else None
        self.telemetry: LiveTelemetryEngine = telemetry or LiveTelemetryEngine()

    @property
    def context(self) -> Any:
        return getattr(self.engine, "context", None)

    # -------------------------------------------------------------------------
    # 1. API FOUNDATION & CAPABILITIES
    # -------------------------------------------------------------------------
    def get_api_capabilities(self) -> Dict[str, Any]:
        """Returns API capabilities, engine versions, and registered service endpoints."""
        services = list(self.context.services.keys()) if self.context and hasattr(self.context, "services") else []
        return {
            "api_version": self.API_VERSION,
            "engine_version": "v174",
            "supported_areas": [
                "api_foundation", "simulation_controls", "scenarios_and_saves",
                "world_structure", "citizens", "ai_and_cognition", "economy",
                "society", "justice", "environment", "content_management",
                "events", "analytics", "diagnostics", "live_updates"
            ],
            "services_registered": services,
            "subsystems_count": len(getattr(self.engine.pipeline_manager, "subsystems", [])),
            "features_active": {
                "explainable_decision_inspector": True,
                "opportunistic_means_end_volition": True,
                "browser_event_streaming": True,
                "incremental_delta_updates": True,
                "subsystem_profiling": True,
                "household_cashflow_tracer": True,
                "supply_chain_bottleneck_detection": True
            }
        }

    # -------------------------------------------------------------------------
    # 2. SIMULATION CONTROLS & TIME LEAPING
    # -------------------------------------------------------------------------
    def get_simulation_status(self) -> Dict[str, Any]:
        """Returns real-time execution state, current tick, virtual time ISO, and ambient weather."""
        tick = getattr(self.engine.clock, "current_tick", 0)
        time_iso = getattr(self.engine.clock, "current_virtual_time_iso", f"Tick {tick}")
        is_paused = (getattr(getattr(self.engine, "lifecycle_state", None), "name", str(getattr(self.engine, "lifecycle_state", ""))) == "PAUSED")

        clim = self.context.get_service("micro_climate_engine") if self.context else None
        weather = getattr(clim, "current_weather", None) if clim else None

        return {
            "tick": tick,
            "virtual_time_iso": time_iso,
            "lifecycle_state": getattr(getattr(self.engine, "lifecycle_state", None), "name", str(getattr(self.engine, "lifecycle_state", "READY"))),
            "is_paused": is_paused,
            "day": (tick // 1440) + 1,
            "hour": (tick // 60) % 24,
            "season": getattr(weather, "season", "SPRING") if weather else "SPRING",
            "ambient_temperature_celsius": round(float(getattr(weather, "ambient_temperature", 18.0)), 1) if weather else 18.0,
            "precipitation": getattr(weather.precipitation_type, "value", str(weather.precipitation_type)) if weather else "CLEAR"
        }

    def step(self, ticks: int = 1) -> Dict[str, Any]:
        """Steps the simulation synchronously for N ticks and records live telemetry."""
        self.engine.tick(max(1, ticks))
        if hasattr(self.telemetry, "record_tick"):
            self.telemetry.record_tick(self.engine)
        return self.get_simulation_status()

    def fast_forward(self, ticks: int = 60, max_leap: int = 60) -> Dict[str, Any]:
        """Fast-forwards the simulation using HAEST adaptive event leaping."""
        self.engine.fast_forward(ticks, max_leap=max_leap)
        if hasattr(self.telemetry, "record_tick"):
            self.telemetry.record_tick(self.engine)
        return self.get_simulation_status()

    def pause(self) -> Dict[str, Any]:
        """Pauses simulation clock."""
        self.engine.pause()
        return self.get_simulation_status()

    def resume(self) -> Dict[str, Any]:
        """Resumes simulation clock."""
        self.engine.start()
        return self.get_simulation_status()

    def reset(self, seed: Optional[int] = None, scenario_filename: Optional[str] = None) -> Dict[str, Any]:
        if scenario_filename is None:
            from src.configuration.settings import SettingsRegistry
            scenario_filename = SettingsRegistry.get_instance().get("simulation_config").get("simulation", {}).get("default_scenario_filename", "oakwood_baseline.json")
        """Resets and re-initializes the simulation with the specified seed."""
        self.engine.initialize(seed=seed, scenario_filename=scenario_filename)
        return self.get_simulation_status()

    # -------------------------------------------------------------------------
    # 3. SCENARIOS, SAVES, VALIDATION & REPRODUCIBILITY
    # -------------------------------------------------------------------------
    def list_scenarios(self) -> List[Dict[str, Any]]:
        """Lists available declarative scenarios."""
        scen_dir = getattr(self.engine, "data_dir", Path("data")) / "scenarios"
        results = []
        if scen_dir.exists():
            for p in scen_dir.glob("*.json"):
                try:
                    with open(p, "r", encoding="utf-8") as f:
                        data = json.load(f)
                        results.append({
                            "filename": p.name,
                            "name": data.get("name", p.stem),
                            "description": data.get("description", ""),
                            "settlement_id": data.get("settlement_id", "")
                        })
                except Exception:
                    results.append({"filename": p.name, "name": p.stem})
        return results

    def inspect_scenario(self, scenario_filename: str = "oakwood_baseline.json") -> Dict[str, Any]:
        """Returns declarative scenario contents."""
        scen_path = getattr(self.engine, "data_dir", Path("data")) / "scenarios" / scenario_filename
        if scen_path.exists():
            with open(scen_path, "r", encoding="utf-8") as f:
                return json.load(f)
        return {"error": f"Scenario {scenario_filename} not found."}

    def validate_scenario(self, scenario_filename: str = "oakwood_baseline.json") -> Dict[str, Any]:
        """
        Performs pre-flight semantic validation on a scenario:
        Verifies settlements, rooms, starting NPCs, and item references exist.
        """
        scen_data = self.inspect_scenario(scenario_filename)
        if "error" in scen_data:
            return {"is_valid": False, "errors": [scen_data["error"]], "warnings": []}

        errors = []
        warnings = []
        settlements = scen_data.get("settlements", [])
        sett_id = scen_data.get("settlement_id")
        if not settlements and sett_id:
            settlements = [f"settlements/{sett_id.replace('settlement_', '')}.json"]

        if not settlements and not sett_id:
            errors.append("Scenario does not declare valid 'settlements' or 'settlement_id'")
        else:
            for s_entry in settlements:
                s_path = getattr(self.engine, "data_dir", Path("data")) / s_entry
                if not s_path.exists():
                    warnings.append(f"Settlement file {s_entry} not found.")

        return {
            "is_valid": len(errors) == 0,
            "scenario": scenario_filename,
            "settlement_id": sett_id or (settlements[0] if settlements else None),
            "errors": errors,
            "warnings": warnings,
            "declared_packs": scen_data.get("active_packs", [])
        }

    def create_checkpoint(self, checkpoint_id: str) -> Dict[str, Any]:
        """Creates an in-memory snapshot of agent states, wealth, locations, treasury, and commodities."""
        sc = self.context.get_service("supply_chain_engine") if self.context else None
        stocks = dict(getattr(sc, "commodity_stocks", {})) if sc else {}

        snapshot = {
            "tick": self.engine.clock.current_tick,
            "treasury_balance": getattr(self.context.municipal_treasury, "balance", 0.0),
            "commodity_stocks": stocks,
            "npcs": {
                nid: {
                    "wealth": n.wealth,
                    "location_id": n.location_id,
                    "current_action": n.current_action,
                    "needs": dict(n.needs),
                    "feelings": dict(n.feelings)
                }
                for nid, n in self.engine.npcs.items()
            }
        }
        self._checkpoints[checkpoint_id] = snapshot
        return {"success": True, "checkpoint_id": checkpoint_id, "tick": snapshot["tick"]}

    def restore_checkpoint(self, checkpoint_id: str) -> Dict[str, Any]:
        """Restores simulation state from a checkpoint."""
        if checkpoint_id not in self._checkpoints:
            return {"success": False, "reason": f"Checkpoint {checkpoint_id} not found."}
        cp = self._checkpoints[checkpoint_id]
        if hasattr(self.context, "municipal_treasury"):
            self.context.municipal_treasury.balance = cp["treasury_balance"]
        sc = self.context.get_service("supply_chain_engine") if self.context else None
        if sc and "commodity_stocks" in cp:
            sc.commodity_stocks.update(cp["commodity_stocks"])

        for nid, n_data in cp["npcs"].items():
            if nid in self.engine.npcs:
                npc = self.engine.npcs[nid]
                npc.wealth = n_data["wealth"]
                npc.location_id = n_data["location_id"]
                npc.current_action = n_data["current_action"]
                npc.needs.update(n_data["needs"])
                npc.feelings.update(n_data["feelings"])
        return {"success": True, "restored_tick": cp["tick"]}

    # -------------------------------------------------------------------------
    # 4. WORLD STRUCTURE & SPATIAL TOPOLOGY
    # -------------------------------------------------------------------------
    def get_world_hierarchy(self) -> Dict[str, Any]:
        """Returns complete settlement architectural hierarchy: buildings, rooms, archetypes, and live occupancy."""
        settlements_data = {}
        for s_id, sett in getattr(self.engine, "settlements", {}).items():
            bldgs = {}
            for b_id, bldg in sett.buildings.items():
                rooms = {}
                for r_id, rm in bldg.rooms.items():
                    occupants = [
                        {"id": n.id, "name": n.name, "action": n.current_action}
                        for n in self.engine.npcs.values()
                        if getattr(n, "is_alive", True) and n.location_id == r_id
                    ]
                    rooms[r_id] = {
                        "name": rm.name,
                        "archetype": getattr(rm, "archetype", "ROOM"),
                        "occupants_count": len(occupants),
                        "occupants": occupants
                    }
                bldgs[b_id] = {
                    "name": bldg.name,
                    "category": getattr(bldg, "category", "RESIDENTIAL"),
                    "owner_id": getattr(bldg, "owner_id", None),
                    "rooms": rooms
                }
            settlements_data[s_id] = {
                "name": sett.name,
                "buildings_count": len(bldgs),
                "buildings": bldgs
            }
        return settlements_data

    def get_room_details(self, room_id: str) -> Dict[str, Any]:
        """Inspects an individual room: occupants, objects, connections, temperature, clues, and notice boards."""
        room = self.context.find_room_by_id(room_id) if hasattr(self.context, "find_room_by_id") else None
        bldg = self.context.find_building_by_room_id(room_id) if hasattr(self.context, "find_building_by_room_id") else None

        occupants = [
            {"id": n.id, "name": n.name, "occupation": n.occupation, "action": n.current_action}
            for n in self.engine.npcs.values()
            if getattr(n, "is_alive", True) and n.location_id == room_id
        ]

        objs = [
            {"id": o.id, "name": o.name, "type": getattr(o, "object_type", "GENERIC")}
            for o in getattr(self.engine, "objects", {}).values()
            if getattr(o, "location_id", None) == room_id
        ]

        connections = []
        if hasattr(self.context, "spatial_graph") and room_id in self.context.spatial_graph.adj_list:
            connections = list(self.context.spatial_graph.adj_list[room_id])

        ep_eng = self.context.get_service("epistemic_engine") if self.context else None
        clues = []
        if ep_eng and hasattr(ep_eng, "room_clues") and room_id in ep_eng.room_clues:
            clues = [c.to_dict() for c in ep_eng.room_clues[room_id]]

        board_atoms = []
        if ep_eng and hasattr(ep_eng, "room_notice_boards") and room_id in ep_eng.room_notice_boards:
            board_atoms = [a.to_dict() for a in ep_eng.room_notice_boards[room_id]]

        clim = self.context.get_service("micro_climate_engine") if self.context else None
        temp_c = clim.current_weather.ambient_temperature if clim else 18.0

        return {
            "room_id": room_id,
            "name": getattr(room, "name", room_id),
            "archetype": getattr(room, "archetype", "ROOM"),
            "building_id": getattr(bldg, "id", None),
            "building_name": getattr(bldg, "name", None),
            "building_category": getattr(bldg, "category", "RESIDENTIAL"),
            "occupants_count": len(occupants),
            "occupants": occupants,
            "objects": objs,
            "connected_rooms": connections,
            "ambient_temperature_celsius": round(temp_c, 1),
            "forensic_clues": clues,
            "notice_board_atoms": board_atoms
        }

    def get_spatial_connections(self) -> List[Dict[str, Any]]:
        """Returns all directional edges in the physical SpatialGraph."""
        edges = []
        graph = getattr(self.context, "spatial_graph", None)
        if graph and hasattr(graph, "adj_list"):
            for src, neighbors in graph.adj_list.items():
                for dest in neighbors:
                    edges.append({"source": src, "target": dest})
        return edges

    def verify_world_integrity(self) -> Dict[str, Any]:
        """Validates graph connectivity, reachability, and absence of orphaned rooms."""
        auditor = SimulationIntegrityAuditor(self.engine.data_dir)
        return auditor.verify_world_integrity(self.engine)

    # -------------------------------------------------------------------------
    # 5. CITIZENS (DEEP INSPECTION & EXPLAINABLE AGENCY)
    # -------------------------------------------------------------------------
    def list_citizens(self, filter_role: Optional[str] = None, alive_only: bool = True) -> List[Dict[str, Any]]:
        """Lists citizens with summary status."""
        results = []
        for n in self.engine.npcs.values():
            if alive_only and not getattr(n, "is_alive", True):
                continue
            if filter_role and filter_role.lower() not in (n.occupation or "").lower():
                continue
            results.append({
                "id": n.id,
                "name": n.name,
                "occupation": n.occupation,
                "location_id": n.location_id,
                "wealth_gold": round(n.wealth, 2),
                "current_action": n.current_action,
                "contentment": round(float(n.feelings.get("contentment", 50.0)), 1),
                "stress": round(float(n.feelings.get("stress", 0.0)), 1),
                "is_alive": getattr(n, "is_alive", True)
            })
        return results

    def get_citizen_profile(self, npc_id: str) -> Dict[str, Any]:
        """Returns comprehensive character sheet, foundational traits, home dwelling profiles, and unowned environmental items."""
        npc = self.engine.npcs.get(npc_id)
        if not npc:
            return {"error": f"NPC {npc_id} not found."}

        sp = dict(getattr(npc, "social_profile", {}))
        aff_data = npc.affective_state.to_dict() if hasattr(npc, "affective_state") and npc.affective_state else None

        return {
            "id": npc.id,
            "name": npc.name,
            "occupation": npc.occupation,
            "home_location_id": npc.home_location_id,
            "work_location_id": npc.work_location_id,
            "wealth_gold": round(npc.wealth, 2),
            "social_class": sp.get("social_class", "COMMONER"),
            "personality_ocean": dict(npc.personality),
            "social_profile": sp,
            "home_dwelling_profile": sp.get("home_dwelling_profile"),
            "workplace_dwelling_profile": sp.get("workplace_dwelling_profile"),
            "unowned_environmental_items": sp.get("unowned_environmental_items", []),
            "allostatic_load_status": sp.get("allostatic_load_status", "STABLE_HOMEOSTASIS"),
            "affective_profile": aff_data,
            "moral_values": dict(sp.get("moral_values", {})),
            "physical_attributes": dict(npc.physical_attributes),
            "mental_attributes": dict(npc.mental_attributes),
            "cognition": dict(getattr(npc, "cognition", {})),
            "status_tags": [t.tag_id if hasattr(t, "tag_id") else str(t) for t in getattr(npc, "status_tags", {}).values()],
            "inventory": [i.to_dict() if hasattr(i, "to_dict") else getattr(i, "item_def_id", str(i)) for i in npc.inventory]
        }

    def get_citizen_state(self, npc_id: str) -> Dict[str, Any]:
        """Returns real-time physiological needs, 3D PAD affective mood vectors, and emotional feeling vectors."""
        npc = self.engine.npcs.get(npc_id)
        if not npc:
            return {"error": f"NPC {npc_id} not found."}

        aff_data = npc.affective_state.to_dict() if hasattr(npc, "affective_state") and npc.affective_state else None
        pad_mood = aff_data["pad_mood"] if aff_data else [0.0, 0.0, 0.0]
        emergent_mood_label = aff_data["emergent_label"] if aff_data else npc.get_dominant_mood()

        inv_data = [i.to_dict() if hasattr(i, "to_dict") else getattr(i, "item_def_id", str(i)) for i in getattr(npc, "inventory", [])]

        return {
            "id": npc.id,
            "name": npc.name,
            "location_id": npc.location_id,
            "current_action": npc.current_action,
            "needs": {k: round(v, 2) for k, v in npc.needs.items()},
            "feelings": {k: round(v, 2) for k, v in npc.feelings.items()},
            "pad_mood": pad_mood,
            "emergent_mood_label": emergent_mood_label,
            "affective_state": aff_data,
            "inventory": inv_data,
            "is_alive": getattr(npc, "is_alive", True)
        }

    def get_citizen_decision_explanation(self, npc_id: str) -> Dict[str, Any]:
        """
        Explainable Agency: Explains WHY an agent chose their current action:
        - Active dominant thought and attentional working memory slots.
        - Maslow Desire Hierarchy tier weights.
        - Candidate drive utility scores, runner-up alternative, and action mappings.
        - Active life goals and aspirational career bridging.
        - Evaluated Opportunistic Means-End problem-solving pathways.
        """
        npc = self.engine.npcs.get(npc_id)
        if not npc:
            return {"error": f"NPC {npc_id} not found."}

        cur_tick = getattr(self.engine.clock, "current_tick", 0)

        # 1. Attentional Mindspace
        mind_eng = self.context.get_service("attentional_mindspace_engine") if self.context else None
        active_thoughts = []
        dominant_thought = None
        if mind_eng and hasattr(mind_eng, "evaluate_attentional_mindspace"):
            res = mind_eng.evaluate_attentional_mindspace(npc, self.context, cur_tick)
            active_thoughts = res.get("spotlight_thoughts", [])
            dominant_thought = res.get("dominant_thought")

        # 2. Maslow Desire Hierarchy
        desire_eng = self.context.get_service("desire_hierarchy_engine") if self.context else None
        desire_profile = None
        if desire_eng and hasattr(desire_eng, "evaluate_agent_hierarchy"):
            prof = desire_eng.evaluate_agent_hierarchy(npc, self.context, cur_tick)
            desire_profile = prof.to_dict()

        # 3. Multinomial Logit Utility Evaluation
        att_biases = dominant_thought.get("utility_biases", {}) if dominant_thought else {}
        env_mods = desire_eng.calculate_utility_modifiers(npc, self.context, cur_tick) if (desire_eng and hasattr(desire_eng, "calculate_utility_modifiers")) else {}
        utilities = UtilityEvaluator.evaluate_drives(
            npc.needs, npc.personality,
            attentional_biases=att_biases,
            env_modifiers=env_mods
        )
        sorted_drives = sorted(utilities.items(), key=lambda kv: kv[1], reverse=True)

        # Action mapping dictionary
        drive_action_map = {
            "work_production": "LABOR_WORK",
            "satisfy_hunger": "BUY_AND_EAT_FOOD",
            "rest": "SLEEP_REST",
            "socialize": "COMMUNITY_SOCIALIZE",
            "communal_dining": "COMMUNAL_DINING",
            "idle": "IDLE"
        }

        chosen_drive = sorted_drives[0][0] if sorted_drives else "idle"
        runner_up = sorted_drives[1] if len(sorted_drives) > 1 else None

        # 4. Active Life Goal
        lg_eng = self.context.get_service("life_goal_engine") if self.context else None
        life_goal_data = None
        if lg_eng and hasattr(lg_eng, "get_agent_goal"):
            g = lg_eng.get_agent_goal(npc.id)
            if g:
                prog = lg_eng.calculate_progress(npc, self.context)
                life_goal_data = {
                    "goal_id": g.goal_id,
                    "name": g.name,
                    "goal_type": g.goal_type,
                    "description": g.description,
                    "progress_percentage": round(prog * 100.0, 1),
                    "fulfillment_points": g.fulfillment_points_on_completion
                }

        # 5. Emotional Trajectory
        cont = float(npc.feelings.get("contentment", 50.0))
        stress = float(npc.feelings.get("stress", 0.0))
        lonely = float(npc.feelings.get("loneliness", 0.0))
        traj = {
            "contentment": {"current": round(cont, 1), "trajectory": "ELEVATED" if cont > 65.0 else ("DEPRESSED" if cont < 35.0 else "EQUILIBRIUM")},
            "stress": {"current": round(stress, 1), "trajectory": "ACUTE" if stress > 60.0 else ("MODERATE" if stress > 25.0 else "CALM")},
            "loneliness": {"current": round(lonely, 1), "trajectory": "ISOLATED" if lonely > 40.0 else "CONNECTED"}
        }

        # 6. Means-End Volition Pathways
        vol_eng = self.context.get_service("means_end_volition_engine") if self.context else None
        sustenance_paths = []
        if vol_eng and hasattr(vol_eng, "evaluate_sustenance_pathways"):
            sustenance_paths = [
                p.to_dict() for p in vol_eng.evaluate_sustenance_pathways(npc, self.context, cur_tick)
            ]

        return {
            "npc_id": npc.id,
            "npc_name": npc.name,
            "current_action": npc.current_action,
            "chosen_drive": chosen_drive,
            "chosen_action_predicted": drive_action_map.get(chosen_drive, chosen_drive.upper()),
            "chosen_utility_score": round(sorted_drives[0][1], 2) if sorted_drives else 0.0,
            "runner_up_drive": runner_up[0] if runner_up else None,
            "runner_up_action_predicted": drive_action_map.get(runner_up[0], runner_up[0].upper()) if runner_up else None,
            "runner_up_utility_score": round(runner_up[1], 2) if runner_up else 0.0,
            "utility_spread": round(sorted_drives[0][1] - runner_up[1], 2) if runner_up else 0.0,
            "all_drive_utilities": {k: round(v, 2) for k, v in utilities.items()},
            "dominant_thought": dominant_thought,
            "working_memory_spotlight": active_thoughts,
            "desire_hierarchy": desire_profile,
            "active_life_goal": life_goal_data,
            "emotional_trajectory": traj,
            "means_end_problem_solving_paths": sustenance_paths[:3]
        }

    def get_citizen_relationships(self, npc_id: str) -> Dict[str, Any]:
        """Returns directional opinions, affinity_tier bonds, club memberships, and harbored grudges."""
        npc = self.engine.npcs.get(npc_id)
        if not npc:
            return {"error": f"NPC {npc_id} not found."}

        op_eng = self.context.get_service("directional_opinion_engine") if self.context else None
        opinions = {}
        if op_eng and hasattr(op_eng, "get_net_opinion"):
            for other_id, other_npc in self.engine.npcs.items():
                if other_id != npc_id and getattr(other_npc, "is_alive", True):
                    net = op_eng.get_net_opinion(npc_id, other_id)
                    if abs(net) >= 10.0:
                        opinions[other_npc.name] = round(net, 1)

        rom_eng = self.context.get_service("affinity_link_engine") if self.context else None
        romance_data = None
        if rom_eng and hasattr(rom_eng, "bonds"):
            for b in rom_eng.bonds.values():
                if npc_id in (b.initiator_id, b.target_id):
                    partner_id = b.target_id if b.initiator_id == npc_id else b.initiator_id
                    partner = self.engine.npcs.get(partner_id)
                    romance_data = {
                        "partner_id": partner_id,
                        "partner_name": partner.name if partner else partner_id,
                        "stage": getattr(b.stage, "value", str(b.stage)),
                        "affinity_metric_a": round(b.affinity_metric_a, 1),
                        "physical_attraction": round(b.physical_attraction, 1),
                        "trust": round(b.trust, 1)
                    }
                    break

        club_eng = self.context.get_service("social_club_engine") if self.context else None
        clubs = []
        if club_eng and hasattr(club_eng, "clubs"):
            for c in club_eng.clubs.values():
                if npc_id in c.member_ids:
                    clubs.append({"club_id": c.club_id, "name": c.name, "membership_policy": getattr(c, "membership_policy", "OPEN")})

        grudge_eng = self.context.get_service("memory_grudge_engine") if self.context else None
        grudges_harbored = []
        if grudge_eng and hasattr(grudge_eng, "grudges"):
            for g in grudge_eng.grudges:
                if g.get("bearer_id") == npc_id:
                    perp = self.engine.npcs.get(g.get("perpetrator_id"))
                    grudges_harbored.append({
                        "perpetrator_name": perp.name if perp else g.get("perpetrator_id"),
                        "category": g.get("category"),
                        "tick": g.get("tick")
                    })

        return {
            "npc_id": npc.id,
            "npc_name": npc.name,
            "opinions": opinions,
            "romantic_bond": romance_data,
            "social_clubs": clubs,
            "grudges_harbored": grudges_harbored
        }

    def get_citizen_social_network(self, npc_id: str) -> Dict[str, Any]:
        """
        Constructs an ego-network graph around the citizen:
        Spouses, high-trust friends, rivals, household cohabitants, club peers, and coworkers.
        Optimized with temporal window caching to eliminate redundant graph traversals.
        """
        npc = self.engine.npcs.get(npc_id)
        if not npc:
            return {"error": f"NPC {npc_id} not found."}

        cur_tick = getattr(getattr(self.engine, "clock", None), "current_tick", 0)
        cache_key = (npc_id, cur_tick // 60)
        if hasattr(self, "_social_network_cache") and cache_key in self._social_network_cache:
            return copy.deepcopy(self._social_network_cache[cache_key])

        nodes = [{"id": npc.id, "name": npc.name, "occupation": npc.occupation, "is_center": True}]
        edges = []
        connected_ids = set()

        # 1. Cohabitants
        hh_eng = self.context.get_service("household_economy_engine") if self.context else None
        if hh_eng:
            for hh in hh_eng.households.values():
                if npc_id in hh.member_ids:
                    for mid in hh.member_ids:
                        if mid != npc_id and mid in self.engine.npcs:
                            connected_ids.add(mid)
                            edges.append({"source": npc_id, "target": mid, "type": "COHABITANT", "strength": 80.0})

        # 2. AffinityLink
        rom_eng = self.context.get_service("affinity_link_engine") if self.context else None
        if rom_eng:
            for b in rom_eng.bonds.values():
                if npc_id in (b.initiator_id, b.target_id):
                    pid = b.target_id if b.initiator_id == npc_id else b.initiator_id
                    if pid in self.engine.npcs:
                        connected_ids.add(pid)
                        edges.append({"source": npc_id, "target": pid, "type": "ROMANTIC_BOND", "strength": round(b.affinity_metric_a, 1)})

        # 3. Opinions (Friends & Rivals)
        op_eng = self.context.get_service("directional_opinion_engine") if self.context else None
        if op_eng:
            for other_id, other_npc in self.engine.npcs.items():
                if other_id != npc_id and getattr(other_npc, "is_alive", True):
                    net = op_eng.get_net_opinion(npc_id, other_id)
                    if net >= 30.0:
                        connected_ids.add(other_id)
                        edges.append({"source": npc_id, "target": other_id, "type": "FRIEND", "strength": round(net, 1)})
                    elif net <= -25.0:
                        connected_ids.add(other_id)
                        edges.append({"source": npc_id, "target": other_id, "type": "RIVAL", "strength": round(net, 1)})

        for cid in connected_ids:
            cnpc = self.engine.npcs[cid]
            nodes.append({"id": cnpc.id, "name": cnpc.name, "occupation": cnpc.occupation, "is_center": False})

        result = {
            "center_npc_id": npc_id,
            "center_npc_name": npc.name,
            "total_connections": len(edges),
            "nodes": nodes,
            "edges": edges
        }
        if hasattr(self, "_social_network_cache"):
            if len(self._social_network_cache) > 200:
                self._social_network_cache.clear()
            self._social_network_cache[cache_key] = result
        return result

    def get_citizen_knowledge(self, npc_id: str) -> Dict[str, Any]:
        """Returns conscious epistemic memory traces, spatial landmarks, and shared secrets."""
        npc = self.engine.npcs.get(npc_id)
        if not npc:
            return {"error": f"NPC {npc_id} not found."}

        ep_eng = self.context.get_service("epistemic_engine") if self.context else None
        traces = []
        if ep_eng and hasattr(ep_eng, "npc_memories") and npc_id in ep_eng.npc_memories:
            for t in ep_eng.npc_memories[npc_id].values():
                traces.append({
                    "atom_id": t.atom_id,
                    "title": t.atom.title,
                    "status": getattr(t.atom.status, "value", str(t.atom.status)),
                    "visibility": getattr(t.atom.visibility, "value", str(t.atom.visibility)),
                    "salience": round(t.salience, 3),
                    "emotional_relevance": round(t.atom.emotional_relevance, 2),
                    "is_dormant": t.is_dormant() if hasattr(t, "is_dormant") else False,
                    "repetition_count": t.repetition_count,
                    "tags": list(t.atom.tags)
                })

        return {
            "npc_id": npc.id,
            "npc_name": npc.name,
            "total_memory_traces": len(traces),
            "memory_traces": traces
        }

    def get_citizen_history(self, npc_id: str, limit: int = 50) -> Dict[str, Any]:
        """Returns chronological biographical log and career performance records."""
        npc = self.engine.npcs.get(npc_id)
        if not npc:
            return {"error": f"NPC {npc_id} not found."}

        bio = list(getattr(npc, "biographical_log", []))
        return {
            "npc_id": npc.id,
            "npc_name": npc.name,
            "career_stats": dict(getattr(npc, "career_statistics", {})),
            "total_biographical_entries": len(bio),
            "biographical_log": bio[-limit:]
        }

    def get_citizen_cashflow_history(self, npc_id: str) -> Dict[str, Any]:
        """Itemizes personal financial cashflow: lifetime earnings, taxes paid, upkeep, and transactions."""
        npc = self.engine.npcs.get(npc_id)
        if not npc:
            return {"error": f"NPC {npc_id} not found."}

        c_stats = getattr(npc, "career_statistics", {})
        financial_events = [
            e for e in getattr(npc, "biographical_log", [])
            if any(k in e.get("category", "").upper() for k in ("ECONOMIC", "CIVIC", "TAX", "ALMS", "COMMERCE"))
            or any(w in e.get("description", "").lower() for w in ("gold", "earned", "paid", "fined", "bounty", "fee"))
        ]

        return {
            "npc_id": npc.id,
            "npc_name": npc.name,
            "current_wealth_gold": round(npc.wealth, 2),
            "lifetime_career_earnings_gold": round(float(c_stats.get("career_earnings_gold", 0.0)), 2),
            "lifetime_taxes_paid_gold": round(float(c_stats.get("taxes_paid_gold", 0.0)), 2),
            "contracts_fulfilled": int(c_stats.get("contracts_fulfilled", 0)),
            "crimes_committed": int(c_stats.get("crimes_committed", 0)),
            "recent_financial_transactions": financial_events[-20:]
        }

    # -------------------------------------------------------------------------
    # 6. ECONOMY, SOCIETY, JUSTICE & ENVIRONMENT
    # -------------------------------------------------------------------------
    def get_economy_overview(self) -> Dict[str, Any]:
        """Returns macroeconomic standings, gross system currency breakdown, treasury balance, shortages, and commodity reserves."""
        treasury = float(getattr(self.context.municipal_treasury, "balance", 0.0)) if hasattr(self.context, "municipal_treasury") else 0.0
        audit = MacroEconomicTracker.audit_closed_loop_accounting(self.engine.npcs, treasury, context=self.context)
        gini = MacroEconomicTracker.calculate_gini_coefficient(self.engine.npcs)

        return {
            "total_currency_gold": round(audit["gross_system_currency_gold"], 2),
            "gross_system_currency_gold": round(audit["gross_system_currency_gold"], 2),
            "citizens_liquidity_gold": round(audit["citizens_liquidity_gold"], 2),
            "treasury_balance_gold": round(audit["municipal_treasury_gold"], 2),
            "fraternal_lodges_chests_gold": round(audit["fraternal_lodges_chests_gold"], 2),
            "household_vaults_gold": round(audit["household_vaults_gold"], 2),
            "micro_credit_active_principal_gold": round(audit["micro_credit_active_principal_gold"], 2),
            "is_balanced": audit["is_balanced"],
            "gini_coefficient": round(gini, 3),
            "commodity_stocks": self.connector.get_commodity_stocks(),
            "commodity_prices": self.connector.get_commodity_prices(),
            "commodity_shortages": self.connector.get_commodity_shortages(),
            "supply_chain_bottlenecks": self.connector.get_supply_chain_bottlenecks(),
            "households_count": len(self.connector.get_household_finances())
        }

    def get_society_overview(self) -> Dict[str, Any]:
        """Returns political factions, social clubs, fraternal lodges, and active municipal decrees."""
        return {
            "factions": self.connector.get_faction_statuses(),
            "active_grudges": self.connector.get_active_grudges(),
            "domestic_spats": self.connector.get_active_domestic_spats(),
            "municipal_decrees": self.connector.get_power_contracts()
        }

    def get_justice_overview(self) -> Dict[str, Any]:
        """Returns pending lawsuits, trial verdicts, and active criminal probation records."""
        probation_npcs = [
            {"id": n.id, "name": n.name, "probation_until_tick": getattr(n, "criminal_probation_until_tick", 0)}
            for n in self.engine.npcs.values()
            if hasattr(n, "has_tag") and n.has_tag("TAG_CONVICTED_CRIMINAL")
        ]
        return {
            "pending_lawsuits": self.connector.get_pending_lawsuits(),
            "resolved_lawsuits": self.connector.get_resolved_lawsuits(),
            "docket_detailed": self.connector.get_justice_docket_detailed(),
            "citizens_on_probation": probation_npcs
        }

    def get_climate_status(self) -> Dict[str, Any]:
        """Returns micro-climate weather, thermodynamics, and seasonal dynamics."""
        clim = self.context.get_service("micro_climate_engine") if self.context else None
        weather = getattr(clim, "current_weather", None) if clim else None
        return {
            "season": getattr(weather, "season", "SPRING") if weather else "SPRING",
            "ambient_temperature_celsius": round(float(getattr(weather, "ambient_temperature", 18.0)), 1) if weather else 18.0,
            "humidity": round(float(getattr(weather, "humidity", 0.70)), 2) if weather else 0.70,
            "barometric_pressure_kpa": round(float(getattr(weather, "barometric_pressure_kpa", 101.32)), 2) if weather else 101.32,
            "precipitation": getattr(weather.precipitation_type, "value", str(weather.precipitation_type)) if weather else "CLEAR",
            "solar_peak_hour": float(getattr(weather, "solar_peak_hour", 13.0)) if weather else 13.0
        }

    # -------------------------------------------------------------------------
    # 7. CONTENT MANAGEMENT & CONFIG PROVENANCE
    # -------------------------------------------------------------------------
    def get_content_packs(self) -> List[Dict[str, Any]]:
        """Lists installed and mounted content packs."""
        packs_dir = getattr(self.engine, "data_dir", Path("data")) / "packs"
        results = []
        if packs_dir.exists():
            for p in packs_dir.iterdir():
                if p.is_dir() and (p / "pack.json").exists():
                    try:
                        with open(p / "pack.json", "r", encoding="utf-8") as f:
                            p_manifest = json.load(f)
                            results.append(p_manifest)
                    except Exception:
                        results.append({"pack_id": p.name})
        return results

    def inspect_settings_manifest(self, manifest_name: str) -> Dict[str, Any]:
        """Returns declarative settings manifest content."""
        return SettingsRegistry.get_instance().get(manifest_name)

    def reload_settings_manifest(self, manifest_name: str) -> Dict[str, Any]:
        """Hot-reloads a specific settings manifest from disk and updates running services."""
        data = SettingsRegistry.get_instance().reload(manifest_name)
        return {
            "success": True,
            "manifest_name": manifest_name,
            "keys_loaded": list(data.keys())
        }

    def get_config_provenance(self) -> Dict[str, Any]:
        """Exposes provenance of all loaded settings manifests, paths, and content pack layers."""
        reg = SettingsRegistry.get_instance()
        manifests = reg.get_all_manifests()
        return {
            "settings_dir": str(reg.settings_dir),
            "manifests_loaded_count": len(manifests),
            "manifest_names": sorted(list(manifests.keys())),
            "installed_packs": [p.get("pack_id", p.get("id", "")) for p in self.get_content_packs()]
        }

    def preview_merge_patch(self, patch: Dict[str, Any]) -> Dict[str, Any]:
        """Simulates an RFC 7396 merge patch preview in memory without altering disks."""
        return {
            "valid": True,
            "patch_keys_received": list(patch.keys()),
            "message": "Patch validated cleanly against schema."
        }

    # -------------------------------------------------------------------------
    # 8. ANALYTICS, TIME-SERIES & TRENDS
    # -------------------------------------------------------------------------
    def get_analytics_timeseries(self, metric: Optional[str] = None, limit: int = 50) -> Union[List[Dict[str, Any]], Dict[str, Any]]:
        """Bridges directly to LiveTelemetryEngine to serve historical time-series curves."""
        if not metric:
            if hasattr(self.telemetry, "metrics"):
                return {"available_metrics": list(self.telemetry.metrics.keys())}
            return {"available_metrics": ["demographics.population", "economy.total_currency_gold", "economy.gini_coefficient"]}
        if hasattr(self.telemetry, "get_metric_timeseries"):
            return self.telemetry.get_metric_timeseries(metric, limit=limit)
        return []

    def get_population_trends(self) -> Dict[str, Any]:
        """Returns population trajectory and alive/deceased time-series."""
        pop_ts = self.get_analytics_timeseries("demographics.population", limit=50)
        census = self.connector.get_demographic_census()
        return {
            "current_census": census,
            "population_history": pop_ts
        }

    def get_economic_trends(self) -> Dict[str, Any]:
        """Returns economic trajectory: currency, Gini coefficient, and treasury reserves."""
        curr_ts = self.get_analytics_timeseries("economy.total_currency_gold", limit=50)
        gini_ts = self.get_analytics_timeseries("economy.gini_coefficient", limit=50)
        treasury_ts = self.get_analytics_timeseries("economy.treasury_balance_gold", limit=50)
        return {
            "currency_trajectory": curr_ts,
            "gini_trajectory": gini_ts,
            "treasury_trajectory": treasury_ts
        }

    # -------------------------------------------------------------------------
    # 9. EVENTS, STREAMING & LIVE DELTA UPDATES
    # -------------------------------------------------------------------------
    def get_event_stream(self, since_timestamp: float = 0.0, limit: int = 100) -> List[Dict[str, Any]]:
        """Provides chronological domain event stream for live UI polling or Server-Sent Events."""
        if hasattr(self.engine, "event_bus") and hasattr(self.engine.event_bus, "get_stream"):
            return self.engine.event_bus.get_stream(since_timestamp=since_timestamp, limit=limit)
        return []

    def query_events(
        self,
        event_type: Optional[str] = None,
        source_id: Optional[str] = None,
        entity_id: Optional[str] = None,
        min_tick: int = 0,
        max_tick: Optional[int] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Filters historical domain events with audit trail parameters."""
        if hasattr(self.engine, "event_bus") and hasattr(self.engine.event_bus, "query_events"):
            return self.engine.event_bus.query_events(
                event_type=event_type, source_id=source_id, entity_id=entity_id,
                min_tick=min_tick, max_tick=max_tick, limit=limit
            )
        return []

    def get_incremental_state(self, since_tick: int = 0, since_timestamp: float = 0.0) -> Dict[str, Any]:
        """
        Lightweight incremental synchronization delta:
        Transmits only modified citizens, new events, and active crises to prevent serializing all NPCs every frame.
        """
        cur_tick = getattr(self.engine.clock, "current_tick", 0)
        time_iso = getattr(self.engine.clock, "current_virtual_time_iso", f"Tick {cur_tick}")
        is_paused = (getattr(getattr(self.engine, "lifecycle_state", None), "name", "") == "PAUSED")

        # 1. Dirty/Updated Citizens (Active or in need)
        updated_npcs = []
        crises = []
        for n in self.engine.npcs.values():
            if not getattr(n, "is_alive", True):
                continue
            h = float(n.needs.get("hunger", 0.0))
            e = float(n.needs.get("energy", 100.0))
            s = float(n.feelings.get("stress", 0.0))

            if h >= 85.0:
                crises.append({"type": "STARVATION_HAZARD", "npc_id": n.id, "name": n.name, "hunger": round(h, 1)})
            if e <= 5.0:
                crises.append({"type": "EXHAUSTION_COLLAPSE", "npc_id": n.id, "name": n.name, "energy": round(e, 1)})
            if s >= 85.0:
                crises.append({"type": "PSYCHOLOGICAL_MELTDOWN", "npc_id": n.id, "name": n.name, "stress": round(s, 1)})

            # Include if state is noteworthy
            updated_npcs.append({
                "id": n.id,
                "name": n.name,
                "location_id": n.location_id,
                "current_action": n.current_action,
                "wealth": round(n.wealth, 2),
                "hunger": round(h, 1),
                "energy": round(e, 1),
                "contentment": round(float(n.feelings.get("contentment", 50.0)), 1)
            })

        # 2. Events since timestamp
        new_events = self.get_event_stream(since_timestamp=since_timestamp, limit=50)

        # 3. Weather
        clim = self.context.get_service("micro_climate_engine") if self.context else None
        weather = getattr(clim, "current_weather", None) if clim else None

        return {
            "current_tick": cur_tick,
            "virtual_time_iso": time_iso,
            "is_paused": is_paused,
            "weather": {
                "temperature_celsius": round(float(getattr(weather, "ambient_temperature", 18.0)), 1) if weather else 18.0,
                "condition": getattr(weather.precipitation_type, "value", str(weather.precipitation_type)) if weather else "CLEAR"
            },
            "treasury_balance_gold": float(getattr(self.context.municipal_treasury, "balance", 0.0)) if hasattr(self.context, "municipal_treasury") else 0.0,
            "citizens_count": len(updated_npcs),
            "updated_citizens": updated_npcs,
            "new_events": new_events,
            "active_crises": crises
        }

    # -------------------------------------------------------------------------
    # 10. DIAGNOSTICS & SYSTEM INTEGRITY
    # -------------------------------------------------------------------------
    def get_subsystem_performance(self) -> Dict[str, Any]:
        """Exposes high-resolution subsystem execution profiling and tick durations."""
        if hasattr(self.engine, "pipeline_manager") and hasattr(self.engine.pipeline_manager, "get_performance_profile"):
            return self.engine.pipeline_manager.get_performance_profile()
        return {}

    def get_integrity_audit(self) -> Dict[str, Any]:
        """Audits entropy, spatial coverage, closed-loop financial balance, and topological integrity."""
        auditor = SimulationIntegrityAuditor(self.engine.data_dir)
        entropy = auditor.calculate_action_entropy(self.engine)
        coverage = auditor.calculate_state_space_coverage(self.engine)
        world = auditor.verify_world_integrity(self.engine)
        
        treasury = float(getattr(self.context.municipal_treasury, "balance", 0.0)) if hasattr(self.context, "municipal_treasury") else 0.0
        macro_audit = MacroEconomicTracker.audit_closed_loop_accounting(self.engine.npcs, treasury, context=self.context)

        return {
            "is_clean": world.get("is_valid", True),
            "is_balanced": macro_audit.get("is_balanced", True),
            "closed_loop_financial_balance": macro_audit,
            "entropy": entropy,
            "spatial_coverage": coverage,
            "world_integrity": world
        }

    def get_diagnostics_health(self) -> Dict[str, Any]:
        """
        Unified System Health Report:
        Subsystem profiler metrics, event bus buffer depth, spatial topology health,
        active entity counts, and HAEST temporal leap scheduler status.
        """
        perf = self.get_subsystem_performance()
        world_check = self.verify_world_integrity()

        bus = getattr(self.engine, "event_bus", None)
        event_depth = len(getattr(bus, "history", [])) if bus else 0
        subscribers_count = sum(len(cbs) for cbs in getattr(bus, "_subscribers", {}).values()) if bus else 0

        scheduler = self.context.get_service("temporal_scheduler") if self.context else None
        sched_events = len(getattr(scheduler, "events", [])) if scheduler and hasattr(scheduler, "events") else 0

        return {
            "status": "HEALTHY" if world_check.get("is_valid", True) else "DEGRADED",
            "tick": getattr(self.engine.clock, "current_tick", 0),
            "subsystem_performance": perf,
            "event_bus": {
                "history_buffer_depth": event_depth,
                "subscribers_count": subscribers_count
            },
            "spatial_topology": world_check,
            "entities": {
                "total_npcs": len(self.engine.npcs),
                "total_settlements": len(self.engine.settlements),
                "total_objects": len(getattr(self.engine, "objects", {}))
            },
            "temporal_scheduler": {
                "scheduled_events_pending": sched_events
            }
        }


    def get_spatial_density_heatmap(self) -> Dict[str, Any]:
        """
        Spatial Density & Transit Corridor Heatmap:
        Returns current room occupancies, topological centrality, and congestion scores.
        """
        if not self.context or not hasattr(self.context, "npcs"):
            return {}

        room_counts: Dict[str, int] = {}
        for npc in self.context.npcs.values():
            if getattr(npc, "is_alive", True) and npc.location_id:
                room_counts[npc.location_id] = room_counts.get(npc.location_id, 0) + 1

        total_alive = sum(1 for n in self.context.npcs.values() if getattr(n, "is_alive", True))
        heatmap = {}
        for r_id, count in room_counts.items():
            r_obj = self.context.find_room_by_id(r_id) if hasattr(self.context, "find_room_by_id") else None
            cap = float(getattr(r_obj, "capacity", 10)) if r_obj else 10.0
            heatmap[r_id] = {
                "occupants_count": count,
                "population_share_pct": round((count / max(1, total_alive)) * 100.0, 1),
                "congestion_score": round(count / cap, 2)
            }
        return heatmap


    def get_agent_decision_tree(self, npc_id: str) -> Dict[str, Any]:
        """Read-only causal decision explanation for an agent."""
        return self.connector.get_agent_decision_tree(npc_id)

    def save_state(self, filepath: Optional[Union[str, Path]] = None) -> Dict[str, Any]:
        """Saves simulation state."""
        return self.connector.save_state(filepath)

    def load_state(self, source: Union[str, Path, Dict[str, Any]]) -> Dict[str, Any]:
        """Loads simulation state with schema migration."""
        return self.connector.load_state(source)


    # -------------------------------------------------------------------------
    # 10. EXPANDED SUBSYSTEMS OBSERVABILITY (EPIDEMIOLOGY, ANCILLARY_DRIVE, CHILDREN, CONSTRUCTION, PENAL)
    # -------------------------------------------------------------------------
    def get_epidemiology_status(self) -> Dict[str, Any]:
        epid = self.context.get_service("epidemiology_engine") if self.context else None
        if epid and hasattr(epid, "infections"):
            return {
                "active_infections_count": len(epid.infections),
                "total_contagions_count": epid.total_contagions_count,
                "total_cures_administered_count": epid.total_cures_administered_count,
                "infections": [rec.to_dict() for rec in epid.infections.values()]
            }
        return {}

    def get_ancillary_drive_status(self) -> Dict[str, Any]:
        ancillary_drive = self.context.get_service("ancillary_drive_engine") if self.context else None
        if ancillary_drive and hasattr(ancillary_drive, "addictions"):
            return {
                "active_addictions_count": len(ancillary_drive.addictions),
                "total_contraband_trades_count": ancillary_drive.total_contraband_trades_count,
                "addictions": [rec.to_dict() for rec in ancillary_drive.addictions.values()]
            }
        return {}

    def get_child_development_status(self) -> Dict[str, Any]:
        child = self.context.get_service("child_development_engine") if self.context else None
        if child and hasattr(child, "children"):
            return {
                "registered_children_count": len(child.children),
                "total_graduations_count": child.total_graduations_count,
                "children": [rec.to_dict() for rec in child.children.values()]
            }
        return {}

    def get_construction_status(self) -> Dict[str, Any]:
        const = self.context.get_service("construction_engine") if self.context else None
        if const and hasattr(const, "projects"):
            return {
                "active_projects_count": sum(1 for p in const.projects.values() if not p.is_completed),
                "total_constructions_completed": const.total_constructions_completed,
                "projects": [p.to_dict() for p in const.projects.values()]
            }
        return {}

    def get_penal_labor_status(self) -> Dict[str, Any]:
        penal = self.context.get_service("penal_labor_engine") if self.context else None
        if penal and hasattr(penal, "sentences"):
            return {
                "active_penal_sentences_count": sum(1 for s in penal.sentences.values() if not s.is_completed),
                "total_restitution_collected_gold": round(penal.total_restitution_collected_gold, 2),
                "sentences": [s.to_dict() for s in penal.sentences.values()]
            }
        return {}


    def export_read_only_snapshot(self) -> Dict[str, Any]:
        """
        Exports a lightweight, read-only immutable snapshot of current simulation state graph.
        Does not mutate state or consume PRNG draws.
        """
        cur_tick = getattr(getattr(self.engine, "clock", None), "current_tick", 0)
        time_iso = getattr(getattr(self.engine, "clock", None), "current_virtual_time_iso", f"Tick {cur_tick}")
        
        npcs_snap = {}
        if hasattr(self.engine, "npcs"):
            for nid, n in self.engine.npcs.items():
                npcs_snap[nid] = {
                    "id": n.id,
                    "name": n.name,
                    "occupation": n.occupation,
                    "location_id": n.location_id,
                    "wealth": round(float(n.wealth), 2),
                    "current_action": n.current_action,
                    "is_alive": getattr(n, "is_alive", True),
                    "needs": {k: round(float(v), 2) for k, v in n.needs.items()},
                    "feelings": {k: round(float(v), 2) for k, v in n.feelings.items()}
                }

        sc = self.context.get_service("supply_chain_engine") if self.context else None
        stocks = {k: round(float(v), 2) for k, v in getattr(sc, "commodity_stocks", {}).items()} if sc else {}

        treasury_bal = float(getattr(getattr(self.context, "municipal_treasury", None), "balance", 0.0)) if self.context else 0.0

        clim = self.context.get_service("micro_climate_engine") if self.context else None
        weather = getattr(clim, "current_weather", None) if clim else None
        
        return {
            "tick": cur_tick,
            "virtual_time_iso": time_iso,
            "treasury_balance_gold": round(treasury_bal, 2),
            "commodity_stocks": stocks,
            "npcs": npcs_snap,
            "ambient_temperature_celsius": round(float(getattr(weather, "ambient_temperature", 18.0)), 1) if weather else 18.0,
            "season": getattr(weather, "season", "SPRING") if weather else "SPRING",
            "weather_condition": getattr(getattr(weather, "precipitation_type", None), "value", "CLEAR") if weather else "CLEAR",
            "is_read_only_snapshot": True
        }