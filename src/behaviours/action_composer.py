
from typing import Any, Dict, List, Optional
import copy

class ActionEffectComposer:

    @staticmethod
    def resolve_entity(name: str, scope: Dict[str, Any]) -> Any:
        if name in scope:
            return scope[name]
        if name == "actor":
            return scope.get("actor")
        if name == "target" or name == "victim":
            return scope.get("target") or scope.get("victim")
        if name == "observer":
            return scope.get("observer")
        return None

    @classmethod
    def execute_composed_effects(
        cls,
        effects_list: List[Dict[str, Any]],
        scope: Dict[str, Any],
        context: Any,
        tick: int = 0
    ) -> Dict[str, Any]:
        results = []
        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"

        for eff in effects_list:
            eff_type = str(eff.get("type", "")).lower()

            if eff_type == "transfer_gold":
                from_entity = cls.resolve_entity(eff.get("from", "victim"), scope)
                to_entity = cls.resolve_entity(eff.get("to", "actor"), scope)
                amt = float(eff.get("amount", 0.0))

                if from_entity and to_entity and hasattr(from_entity, "wealth") and hasattr(to_entity, "wealth"):
                    actual_amt = min(float(getattr(from_entity, "wealth", 0.0)), amt)
                    from_entity.wealth = round(from_entity.wealth - actual_amt, 2)
                    to_entity.wealth = round(to_entity.wealth + actual_amt, 2)
                    if hasattr(to_entity, "record_stat"):
                        to_entity.record_stat("career_earnings_gold", actual_amt)
                        to_entity.record_stat("trades_executed_count", 1)
                    if hasattr(from_entity, "record_stat"):
                        from_entity.record_stat("trades_executed_count", 1)
                    results.append({"effect": "transfer_gold", "transferred": actual_amt})

            elif eff_type == "adjust_feeling":
                ent = cls.resolve_entity(eff.get("entity", "observer"), scope)
                feeling = str(eff.get("feeling", "contentment"))
                delta = float(eff.get("delta", 0.0))
                if ent and hasattr(ent, "adjust_feeling"):
                    ent.adjust_feeling(feeling, delta)
                    results.append({"effect": "adjust_feeling", "feeling": feeling, "delta": delta})

            elif eff_type == "add_impression_tag":
                obs = cls.resolve_entity(eff.get("observer", "observer"), scope)
                tgt = cls.resolve_entity(eff.get("target", "actor"), scope)
                tag = str(eff.get("tag", ""))
                if obs and tgt and context:
                    from src.society.subjective_perception import SubjectivePerceptionEngine
                    subj_eng = SubjectivePerceptionEngine.get_instance()
                    imp = subj_eng.get_impression(obs.id, tgt.id)
                    if tag and tag not in imp.perceived_tags:
                        imp.perceived_tags.append(tag)
                    results.append({"effect": "add_impression_tag", "tag": tag})

            elif eff_type == "record_biography":
                ent = cls.resolve_entity(eff.get("entity", "actor"), scope)
                cat = str(eff.get("category", "GENERAL"))
                tmpl = str(eff.get("template", "{actor_name} performed action in {location_id}."))

                actor_obj = scope.get("actor")
                target_obj = scope.get("target") or scope.get("victim")
                loc_str = getattr(ent, "location_id", "town") if ent else "town"

                desc = tmpl.format(
                    actor_name=getattr(actor_obj, "name", "Actor") if actor_obj else "Actor",
                    target_name=getattr(target_obj, "name", "Target") if target_obj else "Target",
                    victim_name=getattr(target_obj, "name", "Victim") if target_obj else "Victim",
                    location_id=loc_str
                )
                if ent and hasattr(ent, "record_biographical_entry"):
                    ent.record_biographical_entry(tick, time_iso, cat, desc)
                    results.append({"effect": "record_biography", "category": cat, "desc": desc})

            elif eff_type == "publish_notice":
                headline = str(eff.get("headline", "Municipal Notice"))
                content = str(eff.get("content", ""))
                room_id = str(eff.get("room", "room_village_square"))
                if room_id in scope:
                    room_id = str(getattr(scope[room_id], "location_id", scope[room_id]))

                info_eng = context.get_service("unified_information_engine") if context and hasattr(context, "get_service") else None
                if info_eng and hasattr(info_eng, "publish_official_notice"):
                    info_eng.publish_official_notice(
                        headline=headline,
                        content=content,
                        category=eff.get("category", "PUBLIC_NOTICE"),
                        room_id=room_id,
                        tick=tick
                    )
                    results.append({"effect": "publish_notice", "headline": headline})

            elif eff_type == "register_grudge":
                bearer = cls.resolve_entity(eff.get("bearer", "victim"), scope)
                perpetrator = cls.resolve_entity(eff.get("perpetrator", "actor"), scope)
                category = str(eff.get("category", "GENERAL_GRUDGE"))

                grudge_eng = context.get_service("memory_grudge_engine") if context and hasattr(context, "get_service") else None
                if grudge_eng and hasattr(grudge_eng, "register_grudge") and bearer and perpetrator:
                    grudge_eng.register_grudge(bearer=bearer, perpetrator=perpetrator, category=category, current_tick=tick)
                    results.append({"effect": "register_grudge", "category": category})

            elif eff_type == "record_transgression":
                transgressor = cls.resolve_entity(eff.get("transgressor", "actor"), scope)
                t_type = str(eff.get("transgression_type", "THEFT"))
                victim_obj = cls.resolve_entity(eff.get("victim", "target"), scope)
                v_id = getattr(victim_obj, "id", None) if victim_obj else None

                dil_eng = context.get_service("moral_dilemma_engine") if context and hasattr(context, "get_service") else None
                if dil_eng and hasattr(dil_eng, "record_transgression") and transgressor:
                    dil_eng.record_transgression(transgressor, t_type, context, tick=tick, victim_id=v_id)
                    results.append({"effect": "record_transgression", "type": t_type})

            elif eff_type == "adjust_reputation":
                ent = cls.resolve_entity(eff.get("entity", "target"), scope)
                facet = str(eff.get("facet", "trustworthiness"))
                delta = float(eff.get("delta", 0.0))
                if ent and hasattr(ent, "social_profile"):
                    sp = getattr(ent, "social_profile", {}) or {}
                    facets = sp.setdefault("reputation_facets", {})
                    facets[facet] = max(0.0, min(100.0, round(facets.get(facet, 50.0) + delta, 2)))
                    results.append({"effect": "adjust_reputation", "facet": facet, "delta": delta})

        return {"executed_effects_count": len(results), "details": results}
