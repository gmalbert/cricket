import unittest

from pipeline.reconcile_predictions import reconcile


class ReconcilePredictionTests(unittest.TestCase):
    def setUp(self):
        self.prediction = {
            "match_id": "event-1",
            "date": "2026-12-11",
            "team1": "Alpha",
            "team2": "Beta",
            "team1_win_prob": 0.62,
            "team2_win_prob": 0.38,
        }

    def test_forecast_is_logged_pending_then_settled_by_event_id(self):
        log, changed = reconcile([self.prediction], [], [], run_date="2026-12-11")
        self.assertEqual(changed, 1)
        self.assertEqual(len(log), 1)
        self.assertEqual(log[0]["settlement_status"], "pending")
        self.assertFalse(log[0]["settled"])

        schedule = [{
            "match_id": "event-1",
            "team1": "Alpha",
            "team2": "Beta",
            "matchEnded": True,
            "status": "Beta won by 4 wickets",
        }]
        log, changed = reconcile([], schedule, log, run_date="2026-12-12")
        self.assertEqual(changed, 1)
        self.assertEqual(log[0]["settlement_status"], "settled")
        self.assertEqual(log[0]["actual_winner"], "Beta")
        self.assertFalse(log[0]["correct"])

    def test_same_teams_different_event_id_stays_pending(self):
        log, _ = reconcile([self.prediction], [], [], run_date="2026-12-11")
        schedule = [{
            "match_id": "event-2",
            "team1": "Alpha",
            "team2": "Beta",
            "matchEnded": True,
            "status": "Alpha won by 6 runs",
        }]
        log, changed = reconcile([], schedule, log, run_date="2026-12-12")
        self.assertEqual(changed, 0)
        self.assertEqual(log[0]["settlement_status"], "pending")
        self.assertIsNone(log[0]["actual_winner"])

    def test_duplicate_event_ids_are_not_auto_settled(self):
        log, _ = reconcile([self.prediction], [], [], run_date="2026-12-11")
        schedule = [
            {"match_id": "event-1", "team1": "Alpha", "team2": "Beta", "matchEnded": True, "status": "Alpha won"},
            {"match_id": "event-1", "team1": "Alpha", "team2": "Beta", "matchEnded": True, "status": "Beta won"},
        ]
        log, changed = reconcile([], schedule, log, run_date="2026-12-12")
        self.assertEqual(changed, 0)
        self.assertEqual(log[0]["settlement_status"], "pending")

    def test_none_predictions_is_safe(self):
        log, changed = reconcile(None, None, [], run_date="2026-12-11")
        self.assertEqual(log, [])
        self.assertEqual(changed, 0)


if __name__ == "__main__":
    unittest.main()
