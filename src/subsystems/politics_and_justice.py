
from src.core.subsystem import ISimulationSubsystem, TickStage
from src.core.context import WorldContext
from src.society.factions import FactionPoliticalEngine
from src.society.municipal_decrees import MunicipalDecreeEngine

class PoliticsAndJusticeSubsystem(ISimulationSubsystem):
    subsystem_id = "subsystem_politics_and_justice"
    name = "Politics, Factions, and Justice Subsystem"
    tick_stage = TickStage.POST_TICK_MAINTENANCE
    tick_frequency = 1440
    execution_priority = 25
    is_enabled = True

    def __init__(self):
        self.faction_engine = FactionPoliticalEngine.get_instance()
        self.decree_engine = MunicipalDecreeEngine.get_instance()

    def initialize(self, context: WorldContext) -> None:
        context.register_service("faction_political_engine", self.faction_engine)
        context.register_service("municipal_decree_engine", self.decree_engine)
        self.faction_engine.auto_discover_members(context)

    def on_tick(self, tick: int, context: WorldContext) -> None:
        self.on_tick_adaptive(tick, context, delta_ticks=1)

    def on_tick_adaptive(self, tick: int, context: WorldContext, delta_ticks: int = 1) -> None:

        court_eng = context.get_service("arbitration_dispute_engine")
        is_court_due = tick > 0 and (
            tick % 2880 == 0 or (delta_ticks > 1 and (tick // 2880 != (tick - delta_ticks) // 2880))
        )
        if court_eng and court_eng.active_lawsuits and is_court_due:
            official_magistrate = context.find_npc_by_role(["magistrate", "mayor", "sheriff"])
            for suit_id in list(court_eng.active_lawsuits.keys()):
                rec = court_eng.active_lawsuits.get(suit_id)
                if not rec:
                    continue
                presiding = official_magistrate

                if presiding and (presiding.id == rec.plaintiff_id or presiding.id == rec.defendant_id):
                    presiding = None
                if not presiding and hasattr(context, "npcs") and context.npcs:

                    candidates = [
                        n for n in context.npcs.values()
                        if getattr(n, "is_alive", True) and n.id != rec.plaintiff_id and n.id != rec.defendant_id
                    ]
                    if candidates:
                        candidates.sort(key=lambda n: (
                            getattr(n, "age_ticks", 0),
                            float(getattr(n, "social_profile", {}).get("moral_values", {}).get("honor", 0.5))
                        ), reverse=True)
                        presiding = candidates[0]
                if presiding:
                    court_eng.conduct_court_trial(suit_id, presiding, context, tick)

        is_daily_due = tick > 0 and (
            tick % 1440 == 0 or (delta_ticks > 1 and (tick // 1440 != (tick - delta_ticks) // 1440))
        )
        if is_daily_due:

            self.decree_engine.process_daily_decree_cycles(context.npcs, tick, context=context)

            treasury = getattr(context, "municipal_treasury", None)
            if treasury and hasattr(treasury, "balance") and treasury.balance > 20.0:

                guards = [n for n in context.npcs.values() if getattr(n, "is_alive", True) and (n.has_capability("SECURITY") or getattr(n, "occupation", "") == "Town Guard")]
                if guards:
                    stipend_per_guard = round(min(2.0, 8.0 / len(guards)), 2)
                    for g in guards:
                        if treasury.balance >= stipend_per_guard:
                            treasury.balance = round(treasury.balance - stipend_per_guard, 2)
                            g.wealth = round(g.wealth + stipend_per_guard, 2)
                            if hasattr(g, "record_stat"):
                                g.record_stat("career_earnings_gold", stipend_per_guard)

                builders = [n for n in context.npcs.values() if getattr(n, "is_alive", True) and (n.has_capability("CARPENTRY") or n.has_capability("SMITHING") or any(k in (n.occupation or "").lower() for k in ("carpenter", "mason", "smith")))]
                if builders and treasury.balance >= 5.0:
                    maint_per_builder = round(min(2.5, 5.0 / len(builders)), 2)
                    for b in builders:
                        if treasury.balance >= maint_per_builder:
                            treasury.balance = round(treasury.balance - maint_per_builder, 2)
                            b.wealth = round(b.wealth + maint_per_builder, 2)
                            if hasattr(b, "record_stat"):
                                b.record_stat("career_earnings_gold", maint_per_builder)

                clerks = [n for n in context.npcs.values() if getattr(n, "is_alive", True) and any(k in (n.occupation or "").lower() for k in ("notary", "clerk", "magistrate", "judge", "scholar"))]
                if clerks and treasury.balance >= 2.0:
                    admin_per_clerk = round(min(1.0, 2.0 / len(clerks)), 2)
                    for c in clerks:
                        if treasury.balance >= admin_per_clerk:
                            treasury.balance = round(treasury.balance - admin_per_clerk, 2)
                            c.wealth = round(c.wealth + admin_per_clerk, 2)
                            if hasattr(c, "record_stat"):
                                c.record_stat("career_earnings_gold", admin_per_clerk)

            self.faction_engine.evaluate_daily_faction_agitation(self.faction_engine.factions, context.npcs, context, tick)
            self.faction_engine.process_daily_grievance_decay(self.faction_engine.factions)

        is_council_due = tick > 0 and (
            tick % 10080 == 0 or (delta_ticks > 1 and (tick // 10080 != (tick - delta_ticks) // 10080))
        )
        emergency_requested = getattr(self.decree_engine, "_emergency_council_requested", False)
        if is_council_due or emergency_requested:
            self.decree_engine.convene_town_council(context, tick)
            setattr(self.decree_engine, "_emergency_council_requested", False)
            self.decree_engine.convene_town_council(context, tick)

        elec_eng = context.get_service("civic_election_engine")
        if elec_eng and hasattr(elec_eng, "evaluate_periodic_elections"):
            elec_eng.evaluate_periodic_elections(context, tick)

        sc_eng = context.get_service("supply_chain_engine")
        if sc_eng and hasattr(sc_eng, "evaluate_guild_cartel_assembly"):
            sc_eng.evaluate_guild_cartel_assembly(context, tick)
