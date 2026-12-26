import unittest
from india_collect import normalize,experience_state,safe_url
class IndiaTests(unittest.TestCase):
    def setUp(self):
        self.job={"title":"Generative AI Engineer","company":"Example","location":"Bengaluru","url":"https://example.com/jobs/12?utm_source=other","experience":"3–5 years","id":"12"}
    def test_eligibility(self):
        self.assertIsNotNone(normalize("Test",self.job))
        for loc in ["India Remote","Remote Bengaluru","USA","London"]:
            self.assertIsNone(normalize("Test",dict(self.job,location=loc)))
        self.assertIsNotNone(normalize("Test",dict(self.job,location="Pune hybrid")))
        self.assertIsNone(normalize("Test",dict(self.job,work_mode="remote")))
        self.assertIsNone(normalize("Test",dict(self.job,experience="4 years")))
        self.assertIsNone(normalize("Test",dict(self.job,title="Senior AI Engineer")))
    def test_freshness_and_remote(self):
        self.assertIsNone(normalize("Cutshort",dict(self.job,title="AI Engineer (Remote)")))
        self.assertIsNone(normalize("Cutshort",dict(self.job,date="2017-02-01")))
        self.assertIsNone(normalize("Cutshort",dict(self.job,validThrough="2017-02-01")))
        self.assertIsNone(normalize("Test",dict(self.job,isRemote=True)))
        self.assertIsNotNone(normalize("Test",dict(self.job,date="2017-02-01"),portal=False))
    def test_title_and_seniority(self):
        self.assertIsNone(normalize("Freehire",dict(self.job,title="AI Engineer - 6 yrs",experience="")))
        self.assertIsNone(normalize("Freehire",dict(self.job,title="AI Social Media Analyst")))
        self.assertIsNone(normalize("Freehire",dict(self.job,seniority="senior")))
        self.assertEqual(normalize("Freehire",dict(self.job,title="Python SE (1-3 years)",experience=""))["experience"],"1-3 years")
    def test_freehire_link(self):
        j=normalize("Freehire",dict(self.job,url="",id="example-ai-engineer"))
        self.assertEqual(j["apply_url"],"https://freehire.dev/jobs/example-ai-engineer")
        self.assertIsNone(normalize("Test",dict(self.job,url="",id="example-ai-engineer")))
        self.assertIsNone(normalize("Freehire",dict(self.job,url="",id="../bad")))
    def test_privacy(self):
        self.assertEqual(safe_url(self.job["url"]),"https://example.com/jobs/12")
        self.assertEqual(safe_url("javascript:alert(1)"),"")
        self.assertIsNone(normalize("Test",dict(self.job,company="test@example.com")))
    def test_experience(self):
        for value,expected in [("0–3 years","match"),("3–5 years","stretch"),("36 months","stretch"),("48 months","excluded"),("Not specified","review")]:
            self.assertEqual(experience_state(value),expected)
if __name__=="__main__":unittest.main()
