import asyncio
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.database import get_collection
from app.routes.crop_tracker import (
    EvaluateRainfallRequest,
    SensorOverrideRequest,
    StartTrackerRequest,
    evaluate_tracker_rainfall,
    get_tracker_schedule,
    mark_task_completed,
    override_tracker_sensor,
    start_crop_tracker,
)
from app.services.crop_schedule_engine import CropScheduleEngine
from app.services.rainfall_monitor import RainfallMonitor
from app.services.virtual_sensor_engine import VirtualSensorEngine


class TestCropTrackerRainfallSystem(unittest.TestCase):
    def setUp(self):
        self.user_a = {"_id": "test_farmer_a", "email": "a@test.com"}
        self.user_b = {"_id": "test_farmer_b", "email": "b@test.com"}
        self.today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        self.tomorrow = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%d")
        self.day2 = (datetime.now(timezone.utc) + timedelta(days=2)).strftime("%Y-%m-%d")

        # Clean test records for deterministic isolated tests
        for col_name in [
            CropScheduleEngine.TRACKERS_COL,
            CropScheduleEngine.SCHEDULES_COL,
            CropScheduleEngine.VERSIONS_COL,
            VirtualSensorEngine.COLLECTION,
            RainfallMonitor.EVENTS_COL,
            "notifications",
        ]:
            col = get_collection(col_name)
            if hasattr(col, "delete_many"):
                col.delete_many({"user_id": {"$in": ["test_farmer_a", "test_farmer_b"]}})
            else:
                col._write_data([x for x in col._read_data() if x.get("user_id") not in ("test_farmer_a", "test_farmer_b")])

    def _start(self, crop_id="groundnut_t1", crop_name="Groundnut", user=None, plant_date=None, soil="Red Sandy Loam"):
        u = user or self.user_a
        req = StartTrackerRequest(
            crop_name=crop_name,
            district="Thanjavur" if u == self.user_a else "Coimbatore",
            latitude=10.7870 if u == self.user_a else 11.0168,
            longitude=79.1378 if u == self.user_a else 76.9558,
            planting_date=plant_date or self.today,
            soil_type=soil,
            acres=2.0,
        )
        return asyncio.run(start_crop_tracker(crop_id, req, u))

    def test_01_rainfall_10mm_unchanged(self):
        self._start("c_test1")
        res = asyncio.run(evaluate_tracker_rainfall("c_test1", EvaluateRainfallRequest(rainfall_mm=10.0, event_date=self.today), self.user_a))
        self.assertFalse(res["triggered"])

    def test_02_rainfall_20mm_unchanged(self):
        self._start("c_test2")
        res = asyncio.run(evaluate_tracker_rainfall("c_test2", EvaluateRainfallRequest(rainfall_mm=20.0, event_date=self.today), self.user_a))
        self.assertFalse(res["triggered"])

    def test_03_rainfall_25mm_triggers_and_updates_moisture(self):
        self._start("c_test3")
        # pyrefly: ignore[unsupported-operation]
        before = VirtualSensorEngine.get_latest_reading("c_test3", "test_farmer_a")["soil_moisture_pct"]
        res = asyncio.run(evaluate_tracker_rainfall("c_test3", EvaluateRainfallRequest(rainfall_mm=25.0, event_date=self.today), self.user_a))
        self.assertTrue(res["triggered"])
        # pyrefly: ignore[bad-index]
        after = res["sensor_reading"]["soil_moisture_pct"]
        self.assertGreater(after, before)

    def test_04_rainfall_35mm_sufficient_postpones_irrigation(self):
        # Planting 4 days ago puts Day 5 life irrigation on tomorrow
        p_date = (datetime.now(timezone.utc) - timedelta(days=3)).strftime("%Y-%m-%d")
        self._start("c_test4", plant_date=p_date)
        res = asyncio.run(evaluate_tracker_rainfall("c_test4", EvaluateRainfallRequest(rainfall_mm=35.0, event_date=self.today), self.user_a))
        self.assertTrue(res["triggered"])
        # pyrefly: ignore[bad-index, not-iterable]
        postponed = [a for a in res["irrigation_adjustments"] if a["action"] == "postponed"]
        self.assertTrue(len(postponed) >= 1)

    def test_05_rainfall_25mm_insufficient_moisture_retains_irrigation(self):
        p_date = (datetime.now(timezone.utc) - timedelta(days=3)).strftime("%Y-%m-%d")
        self._start("c_test5", plant_date=p_date, soil="Black Cotton Clay")
        # Override moisture very low (8.0%) so 25mm won't reach optimal 25%
        asyncio.run(override_tracker_sensor("c_test5", SensorOverrideRequest(soil_moisture_pct=8.0), self.user_a))
        res = asyncio.run(evaluate_tracker_rainfall("c_test5", EvaluateRainfallRequest(rainfall_mm=25.0, event_date=self.today), self.user_a))
        self.assertTrue(res["triggered"])
        # pyrefly: ignore[bad-index, not-iterable]
        retained = [a for a in res["irrigation_adjustments"] if a["action"] == "retained_adjusted"]
        self.assertTrue(len(retained) >= 1)

    def test_06_heavy_rainfall_before_fertilizer_evaluates_leaching(self):
        # Planting 23 days ago puts Day 25 Urea top dressing within 2 days
        p_date = (datetime.now(timezone.utc) - timedelta(days=23)).strftime("%Y-%m-%d")
        self._start("c_test6", plant_date=p_date)
        res = asyncio.run(evaluate_tracker_rainfall("c_test6", EvaluateRainfallRequest(rainfall_mm=35.0, event_date=self.today), self.user_a))
        self.assertTrue(res["triggered"])
        # pyrefly: ignore[bad-index, not-iterable]
        postponed_fert = [f for f in res["fertilizer_adjustments"] if f["action"] == "postponed"]
        self.assertTrue(len(postponed_fert) >= 1)

    def test_07_duplicate_rainfall_event_prevented(self):
        self._start("c_test7")
        r1 = asyncio.run(evaluate_tracker_rainfall("c_test7", EvaluateRainfallRequest(rainfall_mm=30.0, event_date=self.today), self.user_a))
        r2 = asyncio.run(evaluate_tracker_rainfall("c_test7", EvaluateRainfallRequest(rainfall_mm=30.0, event_date=self.today), self.user_a))
        self.assertTrue(r1["triggered"])
        self.assertFalse(r2["triggered"])
        self.assertTrue(r2["duplicate"])

    def test_08_multiple_rainfall_events_no_duplicate_tasks(self):
        self._start("c_test8")
        orig_count = len(asyncio.run(get_tracker_schedule("c_test8", self.user_a))["tasks"])
        asyncio.run(evaluate_tracker_rainfall("c_test8", EvaluateRainfallRequest(rainfall_mm=28.0, event_date=self.today), self.user_a))
        asyncio.run(evaluate_tracker_rainfall("c_test8", EvaluateRainfallRequest(rainfall_mm=32.0, event_date=self.tomorrow), self.user_a))
        final_tasks = asyncio.run(get_tracker_schedule("c_test8", self.user_a))["tasks"]
        self.assertEqual(len(final_tasks), orig_count)

    def test_09_weather_api_unavailable_preserves_schedule(self):
        self._start("c_test9")
        with patch("app.routes.crop_tracker.WeatherService.get_forecast_weather", side_effect=RuntimeError("API down")):
            res = asyncio.run(evaluate_tracker_rainfall("c_test9", EvaluateRainfallRequest(), self.user_a))
        self.assertFalse(res["triggered"])
        self.assertTrue(res["weather_unavailable"])

    def test_10_completed_activity_never_rescheduled(self):
        self._start("c_test10")
        sched = asyncio.run(get_tracker_schedule("c_test10", self.user_a))
        first_irr = next(t for t in sched["tasks"] if t["activity_type"] == "watering")
        asyncio.run(mark_task_completed("c_test10", first_irr["task_id"], self.user_a))
        asyncio.run(evaluate_tracker_rainfall("c_test10", EvaluateRainfallRequest(rainfall_mm=40.0, event_date=self.today), self.user_a))
        sched_after = asyncio.run(get_tracker_schedule("c_test10", self.user_a))
        same_task = next(t for t in sched_after["tasks"] if t["task_id"] == first_irr["task_id"])
        self.assertEqual(same_task["status"], "completed")
        self.assertEqual(same_task["current_scheduled_date"], first_irr["current_scheduled_date"])

    def test_11_two_farmers_isolated_locations_and_schedules(self):
        self._start("c_shared_id", crop_name="Paddy", user=self.user_a)
        self._start("c_shared_id", crop_name="Black Gram", user=self.user_b)
        sa = asyncio.run(get_tracker_schedule("c_shared_id", self.user_a))
        sb = asyncio.run(get_tracker_schedule("c_shared_id", self.user_b))
        self.assertEqual(sa["tracker"]["district"], "Thanjavur")
        self.assertEqual(sb["tracker"]["district"], "Coimbatore")
        self.assertNotEqual(sa["tracker"]["total_days"], sb["tracker"]["total_days"])

    def test_12_manual_virtual_sensor_override(self):
        self._start("c_test12")
        res = asyncio.run(override_tracker_sensor("c_test12", SensorOverrideRequest(soil_moisture_pct=12.5, soil_ph=6.8), self.user_a))
        self.assertTrue(res["reading"]["is_simulated"])
        self.assertTrue(res["reading"]["is_manual_override"])
        self.assertEqual(res["reading"]["soil_moisture_pct"], 12.5)
        self.assertEqual(res["reading"]["soil_ph"], 6.8)


if __name__ == "__main__":
    unittest.main()
