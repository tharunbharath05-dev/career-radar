import json
import unittest
import accenture as a


class AccentureTest(unittest.TestCase):
    def test_only_official_ids(self):
        xml = '<urlset>' + ''.join('<url><loc>'+link+'</loc></url>' for link in (
            a.DETAIL+"R123_en",a.DETAIL+"R123_en",a.DETAIL+"ATCI-12-S123_en",
            a.DETAIL+"../wrong_en","https://other.example/job?id=R123_en")) + '</urlset>'
        self.assertEqual(a.ids(xml), ["R123", "ATCI-12-S123"])

    def test_structured_posting(self):
        data = {"@type":"JobPosting","identifier":{"value":"R123"},"title":"AI Engineer",
                "validThrough":"2027-01-01","experienceRequirements":{"monthsOfExperience":"24-60"},
                "jobLocation":{"address":{"addressLocality":"Bengaluru"}}}
        page = '<script type="application/ld+json">'+json.dumps(data)+'</script>'
        row = a.parse(page,"R123","2026-12-16")
        self.assertEqual(row["experience"],"2–5 years")
        self.assertEqual(row["location"],"Bengaluru")
        self.assertIsNone(a.parse(page,"R123","2027-01-02"))
        with self.assertRaises(ValueError):
            a.parse(page,"R999","2026-12-16")

if __name__=="__main__":
    unittest.main()
