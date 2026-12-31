import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import fetch_rss  # noqa: E402
import newsroom_config  # noqa: E402

CATEGORY = {"label": "卵・食品開発", "focus": "食品の商品開発"}


def real(n):
    return [{"id": f"real-{i}", "category": "egg", "source_type": "rss"} for i in range(n)]


class MinimumArticlesTests(unittest.TestCase):
    """A slow news day publishes real articles only (2026-12-30: egg had 7)."""

    def test_setting_is_off_by_default_and_validated(self):
        with mock.patch.dict("os.environ", {"NEWSROOM_MIN_ARTICLES": ""}):
            self.assertIsNone(newsroom_config.minimum_articles_per_category())
        with mock.patch.dict("os.environ", {"NEWSROOM_MIN_ARTICLES": "5"}):
            self.assertEqual(newsroom_config.minimum_articles_per_category(), 5)
        for bad in ("0", "11", "five"):
            with mock.patch.dict("os.environ", {"NEWSROOM_MIN_ARTICLES": bad}), self.assertRaises(ValueError):
                newsroom_config.minimum_articles_per_category()

    def test_legacy_mode_still_pads_to_ten_with_samples(self):
        with mock.patch.dict("os.environ", {"NEWSROOM_MIN_ARTICLES": ""}):
            result = fetch_rss.complete_category("egg", CATEGORY, real(7))
        self.assertEqual(len(result), 10)
        self.assertEqual(sum(1 for a in result if a["source_type"] == "fallback"), 3)

    def test_minimum_mode_keeps_only_real_articles(self):
        with mock.patch.dict("os.environ", {"NEWSROOM_MIN_ARTICLES": "5"}):
            result = fetch_rss.complete_category("egg", CATEGORY, real(7))
        self.assertEqual([a["id"] for a in result], [f"real-{i}" for i in range(7)])

    def test_full_category_is_untouched_in_both_modes(self):
        for value in ("", "5"):
            with mock.patch.dict("os.environ", {"NEWSROOM_MIN_ARTICLES": value}):
                self.assertEqual(len(fetch_rss.complete_category("egg", CATEGORY, real(12))), 12)


if __name__ == "__main__":
    unittest.main()


class MinimumArticlesValidationTests(unittest.TestCase):
    def run_validate(self, per_category, minimum):
        import tempfile
        import validate_newsroom

        articles = [
            {"id": f"{c}-{i}", "category": c, "source_type": "rss", "title": f"{c} {i}", "url": f"https://example.org/{c}/{i}"}
            for c in ("business", "food", "ai_dev", "egg")
            for i in range(per_category[c])
        ]
        with tempfile.NamedTemporaryFile(suffix=".html") as index, \
                mock.patch.object(validate_newsroom, "load_articles", return_value=articles), \
                mock.patch.object(validate_newsroom, "INDEX_PATH", Path(index.name)), \
                mock.patch.dict("os.environ", {"NEWSROOM_MIN_ARTICLES": minimum}):
            return validate_newsroom.validate()

    def test_short_category_passes_only_in_minimum_mode(self):
        counts = {"business": 10, "food": 10, "ai_dev": 10, "egg": 7}
        self.assertNotEqual(self.run_validate(counts, ""), 0)
        self.assertEqual(self.run_validate(counts, "5"), 0)

    def test_below_the_minimum_still_fails(self):
        self.assertNotEqual(self.run_validate({"business": 10, "food": 10, "ai_dev": 10, "egg": 4}, "5"), 0)
