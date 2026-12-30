import os
import sys
import types
import unittest
from unittest.mock import MagicMock, patch

from app.rental_assistant import answer, select_listings


class RentalAssistantTests(unittest.TestCase):
    def setUp(self):
        self.homes = [
            dict(area="Bole", property_type="apartment", bedrooms=2, price_amount=45000,
                 currency="ETB", source_url="https://example.com/1"),
            dict(area="Bole", property_type="apartment", bedrooms=3, price_amount=80000,
                 currency="ETB", source_url="https://example.com/2"),
            dict(area="Ayat", property_type="house", bedrooms=2, price_amount=30000,
                 currency="ETB", source_url="https://example.com/3"),
        ]

    def test_filters_area_type_bedrooms_and_budget(self):
        result = select_listings("2 bedroom apartment in Bole under 50k", self.homes)
        self.assertEqual([h["source_url"] for h in result], ["https://example.com/1"])

    def test_amharic_area(self):
        self.assertEqual(len(select_listings("ቦሌ 2 መኝታ", self.homes)), 1)

    def test_missing_configuration(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
            result = answer("Find an apartment", self.homes)
        self.assertEqual(result["ai_status"], "unavailable")
        self.assertEqual(len(result["listings"]), 2)

    def test_misspelled_property_request(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
            result = answer("i want apartama on bole", self.homes)
        self.assertEqual(len(result["listings"]), 2)
        self.assertEqual(result["listings"][0]["adverts"][0]["source_url"], "https://example.com/1")

    def test_gemini_response_includes_matching_sources(self):
        google = types.ModuleType("google")
        genai = types.ModuleType("google.genai")
        genai.types = MagicMock()
        client = MagicMock()
        client.models.generate_content.return_value.text = "A Bole apartment is listed [1]."
        genai.Client = MagicMock(return_value=client)
        google.genai = genai
        with patch.dict(sys.modules, {"google": google, "google.genai": genai}), \
             patch.dict(os.environ, {"GEMINI_API_KEY": "test"}):
            result = answer("2 bedroom apartment in Bole under 50k", self.homes)
        self.assertEqual(result["ai_status"], "ok")
        self.assertEqual(result["listings"][0]["adverts"][0]["source_url"], "https://example.com/1")
        client.models.generate_content.assert_called_once()
        client.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
