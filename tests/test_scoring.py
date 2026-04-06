import unittest

from app.services.scoring import choose_recommended_crop, clamp_score, penalty_for_range, risk_label


class ScoringTests(unittest.TestCase):
    def test_risk_label(self) -> None:
        self.assertEqual(risk_label(20), "low")
        self.assertEqual(risk_label(60), "medium")
        self.assertEqual(risk_label(90), "high")

    def test_penalty_for_range(self) -> None:
        self.assertEqual(penalty_for_range(6.5, 6.0, 7.5, 20), 0)
        self.assertGreater(penalty_for_range(4.5, 6.0, 7.5, 20), 0)

    def test_clamp_score(self) -> None:
        self.assertEqual(clamp_score(-10), 0)
        self.assertEqual(clamp_score(140), 100)

    def test_choose_recommended_crop(self) -> None:
        self.assertEqual(choose_recommended_crop(140, 28, 40), "Paddy")
        self.assertEqual(choose_recommended_crop(10, 36, 40), "Millets")
        self.assertEqual(choose_recommended_crop(10, 28, 15), "Pulses")


if __name__ == "__main__":
    unittest.main()
