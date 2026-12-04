
import unittest
from pathlib import Path
from src.core.path_utils import get_default_data_dir
from src.simulation.engine import SimulationEngine

class TestAdvancedDataLayerAndObservability(unittest.TestCase):
    def setUp(self):
        self.data_dir = get_default_data_dir()
        self.engine = SimulationEngine(self.data_dir)
        self.engine.initialize(seed=42)
        self.connector = self.engine.get_connector()
        self.api = self.engine.get_visual_api()

    def test_01_commodity_shortages_and_supply_chain_bottlenecks(self):

        sc = self.engine.supply_chain_engine

        sc.commodity_stocks["flour"] = 1.0

        shortages = self.connector.get_commodity_shortages()
        self.assertIsInstance(shortages, list)
        self.assertTrue(any(s["commodity_id"] == "flour" for s in shortages))

        flour_shortage = next(s for s in shortages if s["commodity_id"] == "flour")
        self.assertIn("deficit", flour_shortage)
        self.assertIn(flour_shortage["severity"], ("CRITICAL", "EXHAUSTED", "MILD"))
        self.assertGreater(flour_shortage["current_market_price_gold"], 0.0)

        bottlenecks = self.connector.get_supply_chain_bottlenecks()
        self.assertIsInstance(bottlenecks, list)

    def test_02_household_cashflow_root_cause_investigation(self):

        self.engine.tick(60)

        hh_list = self.connector.get_household_finances()
        self.assertGreater(len(hh_list), 0)
        hh_id = hh_list[0]["household_id"]

        trace = self.connector.get_household_cashflow_trace(hh_id)
        self.assertEqual(trace["household_id"], hh_id)
        self.assertIn("aggregate_wealth_gold", trace)
        self.assertIn("food_security", trace)
        self.assertIn("pantry_rations", trace["food_security"])
        self.assertIn("local_bread_market_price_gold", trace["food_security"])
        self.assertIn("estimated_daily_upkeep_drain_gold", trace)
        self.assertIn("financial_health_trajectory", trace)
        self.assertIn(trace["financial_health_trajectory"], ("STABLE", "VULNERABLE", "CRITICAL_DEFICIT"))

        member_id = trace["members"][0]["id"]
        trace_by_npc = self.connector.get_household_cashflow_trace(member_id)
        self.assertEqual(trace_by_npc["household_id"], hh_id)

    def test_03_demographic_census_and_detailed_justice_docket(self):

        census = self.connector.get_demographic_census()
        self.assertGreater(census["total_population"], 40)
        self.assertEqual(census["total_population"], census["alive_count"] + census["deceased_count"])
        self.assertIn("occupations", census)
        self.assertIn("social_classes", census)
        self.assertIn("marital_status", census)
        self.assertIn("vitality_averages", census)

        docket = self.connector.get_justice_docket_detailed()
        self.assertIsInstance(docket, list)

    def test_04_citizen_explainable_decision_with_life_goals_and_trajectory(self):

        self.engine.tick(60)
        exp = self.api.get_citizen_decision_explanation("npc_aldous")

        self.assertEqual(exp["npc_id"], "npc_aldous")
        self.assertIn("chosen_action_predicted", exp)
        self.assertIn("emotional_trajectory", exp)
        self.assertIn("contentment", exp["emotional_trajectory"])

        self.assertIn("active_life_goal", exp)
        if exp["active_life_goal"]:
            self.assertIn("goal_id", exp["active_life_goal"])
            self.assertIn("progress_percentage", exp["active_life_goal"])

    def test_05_citizen_cashflow_history_and_social_network_graph(self):

        self.engine.tick(60)

        cashflow = self.api.get_citizen_cashflow_history("npc_aldous")
        self.assertEqual(cashflow["npc_id"], "npc_aldous")
        self.assertIn("current_wealth_gold", cashflow)
        self.assertIn("lifetime_career_earnings_gold", cashflow)
        self.assertIn("recent_financial_transactions", cashflow)

        net = self.api.get_citizen_social_network("npc_aldous")
        self.assertEqual(net["center_npc_id"], "npc_aldous")
        self.assertGreaterEqual(net["total_connections"], 1)
        self.assertIn("nodes", net)
        self.assertIn("edges", net)

    def test_06_incremental_delta_synchronization(self):

        self.engine.tick(30)
        delta = self.api.get_incremental_state(since_tick=0, since_timestamp=0.0)

        self.assertIn("current_tick", delta)
        self.assertIn("weather", delta)
        self.assertIn("updated_citizens", delta)
        self.assertIn("active_crises", delta)
        self.assertGreater(len(delta["updated_citizens"]), 0)

    def test_07_scenario_validation_and_config_provenance(self):

        val = self.api.validate_scenario("oakwood_baseline.json")
        self.assertTrue(val["is_valid"])

        prov = self.api.get_config_provenance()
        self.assertGreater(prov["manifests_loaded_count"], 10)
        self.assertIn("physiology", prov["manifest_names"])

        reload_res = self.api.reload_settings_manifest("physiology")
        self.assertTrue(reload_res["success"])
        self.assertIn("sleep_recovery", reload_res["keys_loaded"])

    def test_08_diagnostics_health_report_and_analytics_trends(self):

        self.engine.tick(60)

        health = self.api.get_diagnostics_health()
        self.assertIn(health["status"], ("HEALTHY", "DEGRADED"))
        self.assertIn("subsystem_performance", health)
        self.assertIn("event_bus", health)
        self.assertIn("spatial_topology", health)
        self.assertIn("entities", health)

        pop_trends = self.api.get_population_trends()
        self.assertIn("current_census", pop_trends)

        econ_trends = self.api.get_economic_trends()
        self.assertIn("currency_trajectory", econ_trends)

if __name__ == "__main__":
    unittest.main()
