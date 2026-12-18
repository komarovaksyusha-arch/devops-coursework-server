"""Automated unit and integration tests for PaletteVault API (Variant 32)."""

from __future__ import annotations

import unittest

from app import create_app
from app.colors import contrast_ratio, export_palette_css, normalize_hex


class ColorUtilitiesTests(unittest.TestCase):
    def test_normalize_hex_short_and_long(self) -> None:
        self.assertEqual(normalize_hex("#abc"), "#AABBCC")
        self.assertEqual(normalize_hex("0f172a"), "#0F172A")
        self.assertEqual(normalize_hex("  #5bc0be "), "#5BC0BE")

    def test_normalize_hex_rejects_invalid(self) -> None:
        for bad in ("", "#12", "#GGGGGG", "blue", "12345"):
            with self.assertRaises(ValueError):
                normalize_hex(bad)

    def test_contrast_ratio_black_white(self) -> None:
        result = contrast_ratio("#000000", "#FFFFFF")
        self.assertEqual(result["ratio"], 21.0)
        self.assertTrue(result["wcag_aa_normal"])
        self.assertTrue(result["wcag_aaa_normal"])

    def test_contrast_ratio_low_contrast(self) -> None:
        result = contrast_ratio("#CCCCCC", "#FFFFFF")
        self.assertLess(result["ratio"], 3.0)
        self.assertFalse(result["wcag_aa_normal"])
        self.assertFalse(result["wcag_aa_large"])

    def test_export_palette_css(self) -> None:
        css = export_palette_css("Ocean Breeze!", ["#03045E", "#00B4D8"])
        self.assertIn("/* Palette: Ocean Breeze! */", css)
        self.assertIn("--ocean-breeze-1: #03045E;", css)
        self.assertIn("--ocean-breeze-2: #00B4D8;", css)


class PaletteApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = create_app(database_url="sqlite:///:memory:", seed_demo=True)
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        engine = self.app.config.get("DB_ENGINE")
        if engine is not None:
            engine.dispose()

    def test_root_and_health(self) -> None:
        root_resp = self.client.get("/")
        self.assertEqual(root_resp.status_code, 200)
        self.assertEqual(root_resp.get_json()["service"], "PaletteVault API")

        health_resp = self.client.get("/health")
        self.assertEqual(health_resp.status_code, 200)
        self.assertEqual(health_resp.get_json()["status"], "ok")

    def test_cors_headers_present(self) -> None:
        resp = self.client.options("/api/palettes")
        self.assertEqual(resp.headers.get("Access-Control-Allow-Origin"), "*")
        self.assertIn("DELETE", resp.headers.get("Access-Control-Allow-Methods", ""))

    def test_list_seeded_palettes(self) -> None:
        resp = self.client.get("/api/palettes")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["total"], 5)
        self.assertEqual(len(data["items"]), 5)

    def test_create_get_update_delete_lifecycle(self) -> None:
        create_resp = self.client.post(
            "/api/palettes",
            json={
                "name": "Океанский бриз",
                "description": "Прохладная палитра для интерфейса.",
                "colors": ["#03f", "0077b6", "#caf0f8"],
                "category": "UI",
                "tags": ["Blue", "blue", "  Water "],
                "is_favorite": True,
            },
        )
        self.assertEqual(create_resp.status_code, 201)
        created = create_resp.get_json()
        palette_id = created["id"]
        self.assertEqual(created["colors"], ["#0033FF", "#0077B6", "#CAF0F8"])
        self.assertEqual(created["category"], "ui")
        self.assertEqual(created["tags"], ["blue", "water"])
        self.assertTrue(created["is_favorite"])
        self.assertEqual(created["likes"], 0)

        get_resp = self.client.get(f"/api/palettes/{palette_id}")
        self.assertEqual(get_resp.status_code, 200)
        self.assertEqual(get_resp.get_json()["name"], "Океанский бриз")

        patch_resp = self.client.patch(
            f"/api/palettes/{palette_id}",
            json={"name": "Глубокий океан", "is_favorite": False},
        )
        self.assertEqual(patch_resp.status_code, 200)
        self.assertEqual(patch_resp.get_json()["name"], "Глубокий океан")
        self.assertFalse(patch_resp.get_json()["is_favorite"])

        put_resp = self.client.put(
            f"/api/palettes/{palette_id}",
            json={
                "name": "Арктика",
                "colors": ["#112233", "#DDEEFF"],
                "category": "dark",
            },
        )
        self.assertEqual(put_resp.status_code, 200)
        self.assertEqual(put_resp.get_json()["colors"], ["#112233", "#DDEEFF"])
        self.assertEqual(put_resp.get_json()["tags"], [])

        del_resp = self.client.delete(f"/api/palettes/{palette_id}")
        self.assertEqual(del_resp.status_code, 200)
        self.assertTrue(del_resp.get_json()["deleted"])

        missing_resp = self.client.get(f"/api/palettes/{palette_id}")
        self.assertEqual(missing_resp.status_code, 404)

    def test_like_and_toggle_favorite(self) -> None:
        like_resp = self.client.post("/api/palettes/1/like")
        self.assertEqual(like_resp.status_code, 200)
        self.assertEqual(like_resp.get_json()["likes"], 15)

        fav_resp = self.client.post("/api/palettes/1/favorite")
        self.assertEqual(fav_resp.status_code, 200)
        self.assertFalse(fav_resp.get_json()["is_favorite"])

        fav_resp_2 = self.client.post("/api/palettes/1/favorite")
        self.assertEqual(fav_resp_2.status_code, 200)
        self.assertTrue(fav_resp_2.get_json()["is_favorite"])

    def test_filtering_search_and_sorting(self) -> None:
        cat_resp = self.client.get("/api/palettes?category=dark")
        self.assertEqual(cat_resp.get_json()["total"], 1)

        fav_resp = self.client.get("/api/palettes?favorite=true")
        self.assertEqual(fav_resp.get_json()["total"], 2)

        tag_resp = self.client.get("/api/palettes?tag=synthwave")
        self.assertEqual(tag_resp.get_json()["total"], 1)
        self.assertEqual(tag_resp.get_json()["items"][0]["name"], "Неоновый закат")

        hex_resp = self.client.get("/api/palettes?q=%235BC0BE")
        self.assertEqual(hex_resp.get_json()["total"], 1)
        self.assertEqual(hex_resp.get_json()["items"][0]["name"], "Северное сияние")

        sorted_resp = self.client.get("/api/palettes?sort=likes")
        likes = [item["likes"] for item in sorted_resp.get_json()["items"]]
        self.assertEqual(likes, sorted(likes, reverse=True))

    def test_validation_errors(self) -> None:
        bad_favorite = self.client.get("/api/palettes?favorite=maybe")
        self.assertEqual(bad_favorite.status_code, 400)

        missing_name = self.client.post("/api/palettes", json={"colors": ["#111111", "#222222"]})
        self.assertEqual(missing_name.status_code, 400)

        too_few_colors = self.client.post(
            "/api/palettes", json={"name": "One", "colors": ["#111111"]}
        )
        self.assertEqual(too_few_colors.status_code, 400)

        invalid_hex = self.client.post(
            "/api/palettes", json={"name": "Bad Hex", "colors": ["#111111", "not-a-color"]}
        )
        self.assertEqual(invalid_hex.status_code, 400)

        empty_patch = self.client.patch("/api/palettes/1", json={})
        self.assertEqual(empty_patch.status_code, 400)

        missing_id = self.client.delete("/api/palettes/999")
        self.assertEqual(missing_id.status_code, 404)

    def test_export_and_contrast_endpoints(self) -> None:
        css_resp = self.client.get("/api/palettes/1/export?format=css")
        self.assertEqual(css_resp.status_code, 200)
        self.assertIn("text/css", css_resp.content_type)
        self.assertIn("#5BC0BE", css_resp.get_data(as_text=True))

        json_resp = self.client.get("/api/palettes/1/export?format=json")
        self.assertEqual(json_resp.status_code, 200)
        self.assertEqual(json_resp.get_json()["id"], 1)

        bad_fmt = self.client.get("/api/palettes/1/export?format=xml")
        self.assertEqual(bad_fmt.status_code, 400)

        contrast_resp = self.client.get("/api/contrast?fg=%23FFFFFF&bg=%230F172A")
        self.assertEqual(contrast_resp.status_code, 200)
        self.assertGreater(contrast_resp.get_json()["ratio"], 15)

        contrast_missing = self.client.get("/api/contrast?fg=%23FFFFFF")
        self.assertEqual(contrast_missing.status_code, 400)

    def test_categories_and_stats(self) -> None:
        cats_resp = self.client.get("/api/categories")
        self.assertEqual(cats_resp.status_code, 200)
        self.assertIn("dark", cats_resp.get_json()["categories"])

        stats_resp = self.client.get("/api/stats")
        self.assertEqual(stats_resp.status_code, 200)
        stats = stats_resp.get_json()
        self.assertEqual(stats["total"], 5)
        self.assertEqual(stats["favorites"], 2)
        self.assertEqual(stats["total_colors"], 25)
        self.assertEqual(stats["average_colors"], 5.0)
        self.assertEqual(stats["total_likes"], 59)


if __name__ == "__main__":
    unittest.main()
