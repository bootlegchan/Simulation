from src.society.reflection_engine import ReflectionEngine
from src.ai.cognitive_planning import HTNPlanner
from src.world.perceptual_physics import PerceptualPhysicsEngine
from src.world.thermodynamics import ThermodynamicsEngine
from src.core.concurrency import DedicatedSimulationRunner, SnapshotStore, SimulationCommand, CommandType
from src.society.religion_doctrine import ReligionDoctrineEngine, ReligiousSect
from src.world.ecosystem import EcosystemEngine
from src.economy.riverine_logistics import RiverineLogisticsEngine
from src.society.epidemiology import EpidemiologyEngine
from src.society.ancillary_drive import AncillaryDriveEngine
from src.entities.child_development import ChildDevelopmentEngine
from src.world.construction import ConstructionEngine
from src.society.penal_labor import PenalLaborEngine
from src.entities.lifecycle_mortality import DemiseEngine

from enum import Enum
from pathlib import Path
from typing import Set, Any, Dict, List, Optional, Union

from src.core.clock import SimulationClock
from src.core.randomness import SeededRandom
from src.core.events import EventBus, DomainEvent
from src.core.context import WorldContext
from src.core.subsystem import SubsystemPipelineManager, TickStage
from src.configuration.loader import ContentLoader
from src.configuration.hot_reload import PackHotReloader
from src.api.local_interface import SimulationConnector, LocalVisualAPI
from src.economy.taxation import MunicipalTaxEngine
from src.economy.work_shifts import WorkplaceLaborDemandEngine
from src.economy.job_postings import DynamicJobPostingEngine
from src.society.arbitration_disputes import ArbitrationDisputeEngine, LawsuitRegistry
from src.society.affinity_link import AffinityLinkEngine, RelationshipStageRegistry
from src.world.prolonged_gatherings import GatheringRegistry
from src.society.joint_commitments import CommitmentRegistry, BilateralCommitmentEngine
from src.ai.elastic_working_memory import ElasticWorkingMemoryEngine
from src.society.household_economy import HouseholdEconomyEngine
from src.society.social_opinions import DirectionalOpinionEngine
from src.society.memory_grudges import MemoryGrudgeEngine
from src.world.climate import MicroClimateEngine
from src.world.urban_growth import UrbanGrowthEngine
from src.subsystems.cognitive import CognitiveAgentSubsystem
from src.subsystems.politics_and_justice import PoliticsAndJusticeSubsystem
from src.subsystems.information_and_communication import UnifiedInformationSubsystem
from src.subsystems.environment_and_weather import EnvironmentAndWeatherSubsystem
from src.subsystems.commodity_production import CommodityProductionSubsystem
from src.society.information_networks import UnifiedInformationEngine
from src.society.factions import FactionPoliticalEngine
from src.society.municipal_decrees import MunicipalDecreeEngine
from src.economy.supply_chain import CommoditySupplyChainEngine
from src.core.temporal_scheduler import HierarchicalTemporalScheduler
from src.society.social_clubs import SocialClubEngine
from src.society.fraternal_aid import FraternalAidEngine
from src.society.recreation_games import RecreationGameEngine
from src.society.dilemmas_and_statement import MoralDilemmaEngine
from src.society.life_goals import LifeGoalEngine
from src.society.epistemic_engine import EpistemicEngine
from src.ai.attentional_mindspace import AttentionalMindspaceEngine
from src.ai.desire_hierarchy import DesireHierarchyEngine
from src.ai.means_end_volition import MeansEndVolitionEngine

class LifecycleState(Enum):
    UNINITIALIZED = "UNINITIALIZED"
    INITIALIZING = "INITIALIZING"
    READY = "READY"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    STOPPED = "STOPPED"

class SimulationEngine:

    def __init__(self, data_dir: Union[str, Path]):
        self.data_dir = Path(data_dir)
        self.lifecycle_state = LifecycleState.UNINITIALIZED
        self.context = WorldContext(data_dir=self.data_dir)
        self.pipeline_manager = SubsystemPipelineManager()
        self.loader = ContentLoader(self.data_dir)
        self.hot_reloader: Optional[PackHotReloader] = None

    @property
    def clock(self) -> SimulationClock:
        return self.context.clock

    @property
    def random(self) -> SeededRandom:
        return self.context.random

    @property
    def event_bus(self) -> EventBus:
        return self.context.event_bus

    @property
    def settlements(self) -> Dict[str, Any]:
        return self.context.settlements

    @property
    def npcs(self) -> Dict[str, Any]:
        return self.context.npcs

    @property
    def objects(self) -> Dict[str, Any]:
        return self.context.objects

    @property
    def item_definitions(self) -> Dict[str, Any]:
        return self.context.item_definitions

    @property
    def micro_climate_engine(self) -> Any:
        return self.context.get_service("micro_climate_engine")

    @property
    def gathering_registry(self) -> Any:
        return self.context.get_service("gathering_registry")

    @property
    def commitment_registry(self) -> Any:
        return self.context.get_service("commitment_registry")

    @property
    def lawsuit_registry(self) -> Any:
        return self.context.get_service("lawsuit_registry")

    @property
    def relationship_stage_registry(self) -> Any:
        return self.context.get_service("relationship_stage_registry")

    @property
    def tax_engine(self) -> Any:
        return self.context.get_service("tax_engine")

    @property
    def job_posting_engine(self) -> Any:
        return self.context.get_service("job_posting_engine")

    @property
    def information_engine(self) -> Any:
        return self.context.get_service("unified_information_engine")

    @property
    def workplace_labor_demand_engine(self) -> Any:
        return self.context.get_service("workplace_labor_demand_engine")

    @property
    def temporal_scheduler(self) -> Any:
        return self.context.get_service("temporal_scheduler")

    @property
    def supply_chain_engine(self) -> Any:
        return self.context.get_service("supply_chain_engine")

    @property
    def faction_political_engine(self) -> Any:
        return self.context.get_service("faction_political_engine")

    @property
    def municipal_decree_engine(self) -> Any:
        return self.context.get_service("municipal_decree_engine")

    @property
    def epistemic_engine(self) -> Any:
        return self.context.get_service("epistemic_engine")

    @property
    def social_club_engine(self) -> Any:
        return self.context.get_service("social_club_engine")

    @property
    def fraternal_aid_engine(self) -> Any:
        return self.context.get_service("fraternal_aid_engine")

    @property
    def recreation_game_engine(self) -> Any:
        return self.context.get_service("recreation_game_engine")

    @property
    def moral_dilemma_engine(self) -> Any:
        return self.context.get_service("moral_dilemma_engine")

    @property
    def life_goal_engine(self) -> Any:
        return self.context.get_service("life_goal_engine")

    @property
    def attentional_mindspace_engine(self) -> Any:
        return self.context.get_service("attentional_mindspace_engine")

    @property
    def desire_hierarchy_engine(self) -> Any:
        return self.context.get_service("desire_hierarchy_engine")

    @property
    def means_end_volition_engine(self) -> Any:
        return self.context.get_service("means_end_volition_engine")

    @property
    def live_telemetry_engine(self) -> Any:
        return self.context.get_service("live_telemetry_engine")

    @property
    def habituation_engine(self) -> Any:
        return self.context.get_service("habituation_engine")

    @property
    def directional_opinion_engine(self) -> Any:
        return self.context.get_service("directional_opinion_engine")

    @property
    def urban_growth_engine(self) -> Any:
        return self.context.get_service("urban_growth_engine")

    @property
    def dynamic_daily_rhythm_engine(self) -> Any:
        return self.context.get_service("dynamic_daily_rhythm_engine")

    @property
    def micro_credit_engine(self) -> Any:
        return self.context.get_service("micro_credit_engine")

    def get_connector(self) -> SimulationConnector:
        return SimulationConnector(self)

    def get_visual_api(self) -> LocalVisualAPI:
        return LocalVisualAPI(self)

    def initialize(self, seed: Optional[int] = None, scenario_filename: Optional[str] = None, stochastic: bool = False) -> None:
        if scenario_filename is None:
            from src.configuration.settings import SettingsRegistry
            scenario_filename = SettingsRegistry.get_instance().get("simulation_config").get("simulation", {}).get("default_scenario_filename", "oakwood_baseline.json")
        self.lifecycle_state = LifecycleState.INITIALIZING
        from src.configuration.loader import VirtualTypeRegistries
        VirtualTypeRegistries.get_instance().registries.clear()
        if hasattr(self.context, "event_bus") and self.context.event_bus:
            self.context.event_bus.clear(clear_subscribers=True)
        self.context.random = SeededRandom.create_stochastic() if (stochastic or seed is None) else SeededRandom(seed=seed)
        self.context.clock = SimulationClock()

        self.context.register_service("tax_engine", MunicipalTaxEngine())
        self.context.register_service("arbitration_dispute_engine", ArbitrationDisputeEngine())
        self.context.register_service("lawsuit_registry", LawsuitRegistry.get_instance())
        self.context.register_service("affinity_link_engine", AffinityLinkEngine())
        self.context.register_service("relationship_stage_registry", RelationshipStageRegistry.get_instance())
        self.context.register_service("gathering_registry", GatheringRegistry.get_instance())
        self.context.register_service("commitment_registry", CommitmentRegistry.get_instance())
        self.context.register_service("bilateral_commitment_engine", BilateralCommitmentEngine())
        self.context.register_service("elastic_working_memory_engine", ElasticWorkingMemoryEngine())
        self.context.register_service("household_economy_engine", HouseholdEconomyEngine())
        self.context.register_service("directional_opinion_engine", DirectionalOpinionEngine())
        self.context.register_service("memory_grudge_engine", MemoryGrudgeEngine())
        clim_inst = MicroClimateEngine.get_instance()
        clim_inst.apply_seed_initialization(seed=self.context.random.seed, context=self.context)
        self.context.register_service("micro_climate_engine", clim_inst)
        self.context.register_service("weather_and_climate_engine", clim_inst)

        demise_inst = DemiseEngine.get_instance()
        demise_inst.demise_history.clear()
        demise_inst.total_deaths_count = 0
        self.context.register_service("demise_engine", demise_inst)
        self.context.register_service("urban_growth_engine", UrbanGrowthEngine())
        wl_inst = WorkplaceLaborDemandEngine.get_instance()
        wl_inst.active_requisitions.clear()
        wl_inst.surge_history.clear()
        self.context.register_service("workplace_labor_demand_engine", wl_inst)

        jp_inst = DynamicJobPostingEngine.get_instance()
        jp_inst.active_postings.clear()
        jp_inst.posting_history.clear()
        jp_inst._last_illicit_tick = -9999
        self.context.register_service("job_posting_engine", jp_inst)

        info_inst = UnifiedInformationEngine.get_instance()
        info_inst.active_items.clear()
        info_inst.item_history.clear()
        info_inst.npc_memory_traces.clear()
        info_inst.npc_knowledge_ledger.clear()
        info_inst.active_waves.clear()
        self.context.register_service("unified_information_engine", info_inst)

        sched_inst = HierarchicalTemporalScheduler.get_instance()
        sched_inst.clear()
        self.context.register_service("temporal_scheduler", sched_inst)

        sc_inst = CommoditySupplyChainEngine()
        sc_inst.reseed_stocks()
        self.context.register_service("supply_chain_engine", sc_inst)

        from src.economy.dynamic_benefits import DynamicMultiAttributeBenefitEngine
        dyn_ben_inst = DynamicMultiAttributeBenefitEngine.get_instance()
        dyn_ben_inst.clear()
        self.context.register_service("dynamic_benefit_engine", dyn_ben_inst)

        from src.core.event_sourcing import DeltaJournalEngine
        delta_inst = DeltaJournalEngine.get_instance()
        delta_inst.clear()
        self.context.register_service("delta_journal_engine", delta_inst)

        from src.core.randomness import PRNGDesyncWatchdog
        self.context.register_service("prng_desync_watchdog", PRNGDesyncWatchdog.get_instance())

        fact_inst = FactionPoliticalEngine.get_instance()
        fact_inst.factions.clear()
        fact_inst._load_from_settings()
        self.context.register_service("faction_political_engine", fact_inst)

        dec_inst = MunicipalDecreeEngine.get_instance()
        dec_inst.active_decrees.clear()
        dec_inst.decree_history.clear()
        self.context.register_service("municipal_decree_engine", dec_inst)

        club_inst = SocialClubEngine.get_instance()
        club_inst.clear()
        self.context.register_service("social_club_engine", club_inst)

        aid_inst = FraternalAidEngine.get_instance()
        aid_inst._load_from_settings()
        aid_inst.relief_history.clear()
        aid_inst.last_dues_tick = -9999
        self.context.register_service("fraternal_aid_engine", aid_inst)

        game_inst = RecreationGameEngine.get_instance()
        game_inst._load_from_settings()
        game_inst.contest_history.clear()
        self.context.register_service("recreation_game_engine", game_inst)

        dil_inst = MoralDilemmaEngine.get_instance()
        dil_inst.transgression_history.clear()
        dil_inst.confession_history.clear()
        self.context.register_service("moral_dilemma_engine", dil_inst)

        lg_inst = LifeGoalEngine.get_instance()
        lg_inst._load_from_settings()

        refl_inst = ReflectionEngine.get_instance()
        refl_inst.clear()
        self.context.register_service("reflection_engine", refl_inst)

        htn_inst = HTNPlanner.get_instance()
        self.context.register_service("htn_planner", htn_inst)

        perc_inst = PerceptualPhysicsEngine.get_instance()
        perc_inst.clear()
        self.context.register_service("perceptual_physics_engine", perc_inst)

        thermo_inst = ThermodynamicsEngine.get_instance()
        thermo_inst.clear()
        self.context.register_service("thermodynamics_engine", thermo_inst)
        lg_inst.agent_goals.clear()
        lg_inst.completed_milestones.clear()
        self.context.register_service("life_goal_engine", lg_inst)

        ep_inst = EpistemicEngine.get_instance()
        ep_inst.clear()
        self.context.register_service("epistemic_engine", ep_inst)

        mind_inst = AttentionalMindspaceEngine.get_instance()
        mind_inst.clear()
        self.context.register_service("attentional_mindspace_engine", mind_inst)

        desire_inst = DesireHierarchyEngine.get_instance()
        desire_inst.clear()
        self.context.register_service("desire_hierarchy_engine", desire_inst)

        volition_inst = MeansEndVolitionEngine.get_instance()
        volition_inst.clear()
        self.context.register_service("means_end_volition_engine", volition_inst)

        from src.diagnostics.live_telemetry import LiveTelemetryEngine
        self.context.register_service("live_telemetry_engine", LiveTelemetryEngine())
        from src.entities.daily_life_rhythms import DynamicDailyRhythmEngine
        self.context.register_service("dynamic_daily_rhythm_engine", DynamicDailyRhythmEngine.get_instance())
        from src.ai.cognitive_planning import HabituationEngine, SubjectiveCognitionEngine
        self.context.register_service("habituation_engine", HabituationEngine.get_instance())
        self.context.register_service("subjective_cognition_engine", SubjectiveCognitionEngine.get_instance())

        from src.society.civic import MunicipalTreasury, CivicElectionEngine
        self.context.municipal_treasury = MunicipalTreasury(balance=500.0)
        election_inst = CivicElectionEngine.get_instance()
        election_inst.clear()
        self.context.register_service("civic_election_engine", election_inst)

        from src.society.micro_credit import MicroCreditEngine
        credit_inst = MicroCreditEngine.get_instance()
        credit_inst.clear()
        from src.society.somatic_memory import SomaticMemoryEngine
        from src.society.cognitive_appraisal import CognitiveAppraisalEngine
        from src.society.override_leverage import OverrideLeverageEngine
        from src.core.spatial_kinematics import SpatialKinematicsEngine

        som_inst = SomaticMemoryEngine.get_instance()
        som_inst.somatic_index.clear()
        self.context.register_service("somatic_memory_engine", som_inst)

        appr_inst = CognitiveAppraisalEngine.get_instance()
        appr_inst.appraisal_history.clear()
        self.context.register_service("cognitive_appraisal_engine", appr_inst)

        coerc_inst = OverrideLeverageEngine.get_instance()
        coerc_inst.leverage_records.clear()
        self.context.register_service("override_leverage_engine", coerc_inst)

        kin_inst = SpatialKinematicsEngine.get_instance()
        kin_inst.transforms.clear()
        self.context.register_service("spatial_kinematics_engine", kin_inst)

        self.context.register_service("micro_credit_engine", credit_inst)

        ep_inst = EpidemiologyEngine.get_instance()
        ep_inst.clear()
        self.context.register_service("epidemiology_engine", ep_inst)

        vice_inst = AncillaryDriveEngine.get_instance()
        vice_inst.clear()
        self.context.register_service("ancillary_drive_engine", vice_inst)

        child_inst = ChildDevelopmentEngine.get_instance()
        child_inst.clear()
        self.context.register_service("child_development_engine", child_inst)

        const_inst = ConstructionEngine.get_instance()
        const_inst.clear()
        self.context.register_service("construction_engine", const_inst)

        penal_inst = PenalLaborEngine.get_instance()
        penal_inst.clear()
        self.context.register_service("penal_labor_engine", penal_inst)
        rel_inst = ReligionDoctrineEngine.get_instance()
        rel_inst.clear()
        self.context.register_service("religion_doctrine_engine", rel_inst)

        eco_inst = EcosystemEngine.get_instance()
        eco_inst.clear()
        self.context.register_service("ecosystem_engine", eco_inst)

        riv_inst = RiverineLogisticsEngine.get_instance()
        riv_inst.clear()
        self.context.register_service("riverine_logistics_engine", riv_inst)

        from src.society.group_coordination import GroupCoordinationEngine
        group_inst = GroupCoordinationEngine.get_instance()
        group_inst.clear()
        self.context.register_service("group_coordination_engine", group_inst)

        from src.world.field_diffusion import FieldDiffusionEngine
        field_inst = FieldDiffusionEngine.get_instance()
        field_inst.clear()
        self.context.register_service("field_diffusion_engine", field_inst)

        from src.society.culture_and_memetics import CultureAndMemeticsEngine
        cul_inst = CultureAndMemeticsEngine.get_instance()
        cul_inst.clear()
        self.context.register_service("culture_and_memetics_engine", cul_inst)

        loaded = self.pipeline_manager.load_pipeline_from_settings(self.context)
        if not loaded or not self.pipeline_manager.subsystems:
            self.pipeline_manager.register_subsystem(EnvironmentAndWeatherSubsystem())
            self.pipeline_manager.register_subsystem(CognitiveAgentSubsystem())
            self.pipeline_manager.register_subsystem(CommodityProductionSubsystem())
            self.pipeline_manager.register_subsystem(PoliticsAndJusticeSubsystem())
            self.pipeline_manager.register_subsystem(UnifiedInformationSubsystem())
            for sub in self.pipeline_manager.subsystems:
                sub.initialize(self.context)

        self.loader.load_content(scenario_filename)
        self._hydrate_context()
        self.lifecycle_state = LifecycleState.READY

    def _hydrate_context(self) -> None:
        from src.world.model import Settlement, Building, Room
        from src.entities.npc import NPC
        from src.entities.item import ItemDefinition
        from src.entities.object import InteractiveObject

        for s_id, s_data in self.loader.loaded_data.get("settlements", {}).items():
            self.context.settlements[s_id] = Settlement.from_dict(s_data)

        self.context.spatial_graph.build_graph(self.context.settlements)

        for n_id, n_data in self.loader.loaded_data.get("npcs", {}).items():
            self.context.npcs[n_id] = NPC.from_dict(n_data)

        for o_id, o_data in self.loader.loaded_data.get("objects", {}).items():
            self.context.objects[o_id] = InteractiveObject.from_dict(o_data)

        for i_id, i_data in self.loader.loaded_data.get("items", {}).items():
            self.context.item_definitions[i_id] = ItemDefinition.from_dict(i_data)

        hh_eng = self.context.get_service("household_economy_engine")
        if hh_eng:
            hh_eng.auto_discover_households(self.context.npcs)

        fact_eng = self.context.get_service("faction_political_engine")
        if fact_eng:
            fact_eng.auto_discover_members(self.context)
            for f_id, f_obj in fact_eng.factions.items():
                self.context.factions[f_id] = f_obj

        club_eng = self.context.get_service("social_club_engine")
        if club_eng:
            club_eng.auto_discover_members(self.context)

        aid_eng = self.context.get_service("fraternal_aid_engine")
        if aid_eng:
            aid_eng.auto_discover_members(self.context)

        lg_eng = self.context.get_service("life_goal_engine")
        if lg_eng:
            lg_eng.assign_goals(self.context)

        ep_eng = self.context.get_service("epistemic_engine")
        if ep_eng and hasattr(self.context, "spatial_graph"):
            central_hub = self.context.get_central_public_room() if hasattr(self.context, "get_central_public_room") else None
            for npc in self.context.npcs.values():
                known_locs = [loc for loc in (npc.home_location_id, npc.work_location_id, central_hub) if loc and loc in self.context.spatial_graph.adj_list]
                for loc in known_locs:
                    neighbors = list(self.context.spatial_graph.adj_list.get(loc, set()))
                    room_name = loc.replace("room_", "").replace("_", " ").title()
                    ep_eng.learn_spatial_landmark(npc, loc, room_name, neighbors, self.context, current_tick=self.clock.current_tick)

        cul_eng = self.context.get_service("culture_and_memetics_engine")
        if cul_eng:
            cul_eng.update_community_overton_window(self.context, tick=self.clock.current_tick)

    def start(self) -> None:
        self.clock.resume()
        self.lifecycle_state = LifecycleState.RUNNING

    def pause(self) -> None:
        self.clock.pause()
        self.lifecycle_state = LifecycleState.PAUSED

    def tick(self, count: int = 1) -> None:
        if self.lifecycle_state != LifecycleState.RUNNING:
            self.start()
        for _ in range(count):
            t = self.clock.advance_tick(1)
            self.pipeline_manager.dispatch_tick(t, self.context)

    def fast_forward(self, total_ticks: int, max_leap: int = 60) -> int:

        if self.lifecycle_state != LifecycleState.RUNNING:
            self.start()

        elapsed = 0
        scheduler: Optional[HierarchicalTemporalScheduler] = self.context.get_service("temporal_scheduler")

        while elapsed < total_ticks:
            remaining = total_ticks - elapsed
            next_event_tick = scheduler.peek_next_tick() if scheduler and scheduler.peek_next_tick() else None

            if next_event_tick is not None and next_event_tick > self.clock.current_tick:
                step = min(remaining, next_event_tick - self.clock.current_tick, max_leap)
            else:
                step = min(remaining, max_leap)

            step = max(1, step)
            t = self.clock.advance_tick(step)
            self.pipeline_manager.dispatch_tick(t, self.context, delta_ticks=step)
            elapsed += step

        return self.clock.current_tick

    def tick_adaptive(self, count: int = 1, max_leap: int = 60) -> int:

        return self.fast_forward(count, max_leap=max_leap)

    def mount_pack(self, pack_id: str) -> Dict[str, Any]:
        p_dir = self.data_dir / "packs" / pack_id
        res = self.loader.mount_pack_from_dir(p_dir, self.loader.loaded_data)
        self._hydrate_context()
        return res

    def get_agent_decision_tree(self, npc_id: str) -> Dict[str, Any]:

        return self.get_visual_api().get_agent_decision_tree(npc_id)

    def save_state(self, filepath: Optional[Union[str, Path]] = None) -> Dict[str, Any]:

        return self.get_visual_api().save_state(filepath)

    def load_state(self, source: Union[str, Path, Dict[str, Any]]) -> Dict[str, Any]:

        return self.get_visual_api().load_state(source)

    def start_threaded_runner(self, target_tps: float = 0.0, snapshot_interval_ticks: int = 1) -> DedicatedSimulationRunner:

        if not hasattr(self, "_runner") or self._runner is None:
            if not hasattr(self, "_snapshot_store") or self._snapshot_store is None:
                self._snapshot_store = SnapshotStore()
            self._runner = DedicatedSimulationRunner(self, self._snapshot_store)
        self._runner.target_tps = target_tps
        self._runner.snapshot_interval_ticks = snapshot_interval_ticks
        self._runner.start_runner()
        return self._runner

    def stop_threaded_runner(self, timeout: float = 5.0) -> None:

        if hasattr(self, "_runner") and self._runner is not None:
            self._runner.stop_runner(timeout=timeout)
            self._runner = None

    def enqueue_command(
        self,
        command_type: Union[CommandType, str],
        payload: Optional[Dict[str, Any]] = None,
        wait: bool = False,
        timeout: float = 5.0
    ) -> Dict[str, Any]:

        if hasattr(self, "_runner") and self._runner is not None:
            return self._runner.enqueue_command(command_type, payload=payload, wait=wait, timeout=timeout)
        from src.core.concurrency import SimulationCommand
        cmd = SimulationCommand(command_type=command_type, payload=payload or {})
        if not hasattr(self, "_runner_fallback"):
            from src.core.concurrency import DedicatedSimulationRunner, SnapshotStore
            self._runner_fallback = DedicatedSimulationRunner(self, SnapshotStore())
        return self._runner_fallback._execute_single_command(cmd)

    def is_threaded_runner_active(self) -> bool:

        return hasattr(self, "_runner") and self._runner is not None and self._runner.is_alive()

    def get_latest_snapshot(self) -> Optional[Dict[str, Any]]:

        if hasattr(self, "_snapshot_store") and self._snapshot_store is not None:
            return self._snapshot_store.get_latest()
        return self.get_visual_api().export_read_only_snapshot()

    def save_state_async(self, filepath: Union[str, Path]) -> Dict[str, Any]:

        if self.is_threaded_runner_active():
            return self.enqueue_command(CommandType.SAVE_STATE, payload={"filepath": str(filepath)})
        from src.core.state_serialization import StateSerializationEngine
        ser = StateSerializationEngine(self)
        return ser.save_to_file(filepath)
