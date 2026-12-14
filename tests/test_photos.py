import unittest
from avito_scraper import extract_image_url
from auto_market_ai.photos import resolve_photo


class Photos(unittest.TestCase):
    def test_photo_fields(self):
        image = "https://content.avito.ma/classifieds/images/10148046904?t=images"
        for record in ({"defaultImage": image}, {"images": [image]},
                       {"images": [{"paths": {"standard": image}}]}):
            self.assertEqual(extract_image_url(record), image)

    def test_ignore_unrelated_links(self):
        self.assertEqual(extract_image_url({"url": "https://www.avito.ma/1.htm"}), "")
        self.assertEqual(resolve_photo(42, "https://example.org/42.htm"), "")
        self.assertEqual(resolve_photo(42, "https://www.avito.ma/fr/a/voitures_d_occasion/x_9.htm"), "")
