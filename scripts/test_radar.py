import unittest
from package_pages import merge_jobs, portal_job, public_url, PORTALS
from update_jobs import eligible, fit_score, locations, link_key


class RadarTests(unittest.TestCase):
    row = dict(portal="Indeed", company="Example", title="AI Engineer",
               location="Bangalore", first_seen="2026-12-16", last_seen="2026-12-16",
               apply_url="https://in.indeed.com/viewjob?jk=0123456789abcdef")

    def test_jobicy_reclassification(self):
        old = dict(self.row, key="ats:jobicy:remote-engineering:123",
                   apply_url="https://jobicy.com/jobs/123-ai",
                   origin="Official ATS feed", job_id="123")
        feed = {"jobs": [old]}
        for legacy, collector in [(feed, {}), ({}, feed), (feed, feed)]:
            job, = merge_jobs(legacy, collector, {})
            self.assertEqual(job["origin"], "Jobicy feed")
            self.assertEqual(job["portals"], ["Jobicy"])
            self.assertTrue(job["alert"])
            self.assertEqual(job["key"], old["key"])
            self.assertEqual(job["first_seen"], old["first_seen"])
            self.assertEqual(job["job_id"], "Not published")
        other = dict(old, apply_url="https://jobicy.com.example.org/jobs/123")
        self.assertFalse(merge_jobs({}, {"jobs": [other]}, {})[0].get("alert"))

    def test_scope(self):
        self.assertTrue({"LinkedIn","Naukri","Indeed","Instahyre","Cutshort"}.issubset(PORTALS))
        for place in ("Bengaluru", "Chennai", "Hyderabad", "Coimbatore", "Remote (India)"):
            for title in ("Python Developer", "AI/ML Engineer", "LLM", "Senior GenAI Engineer"):
                self.assertTrue(eligible(title, place, ""))
        for place in ("Remote", "Pune", "India", "Remote - Indiana", "Mumbai, India (Hybrid)"):
            self.assertFalse(eligible("AI Developer", place, ""))
        for title in ("Maintenance Engineer", "Storage Engineer", "Backend Developer", "Python - UKRAINE ONLY"):
            self.assertFalse(eligible(title, "Remote - India", ""))
        self.assertTrue(eligible("Backend Developer", "Bengaluru", "Develop services using Python"))
        self.assertEqual(locations("Chennai or Bangalore"), ["Bengaluru","Chennai"])
        self.assertLess(fit_score("Senior Python Engineer", "FastAPI, Azure, RAG"), 70)

    def test_verified_facts_and_closed_history(self):
        row = dict(company="Example", title="Data Scientist", location="Bengaluru",
                   job_id="R1", experience="1–3 years",
                   apply_url="https://jobs.lever.co/example/abc",
                   first_seen="2026-12-16", verified_on="2026-12-17",
                   posted_on="2026-12-15", summary="Python and machine learning")
        closure = dict(company="Example", job_id="R1", closed_on="2026-12-17")
        job, = merge_jobs({}, {}, {"jobs": [row], "closed_jobs": [closure]})
        self.assertEqual(job["summary"], "Python and machine learning")
        self.assertEqual(job["ats"], "Lever")
        self.assertEqual(job["posted_on"], "2026-12-15")
        self.assertTrue(job["in_scope"])
        self.assertTrue(job["closed"])
        row["verified_on"] = "2026-12-18"
        job, = merge_jobs({}, {}, {"jobs": [row], "closed_jobs": [closure]})
        self.assertFalse(job.get("closed"))

    def test_private_links(self):
        direct = self.row["apply_url"]
        self.assertEqual(public_url(direct+"&utm_campaign=x"), direct)
        self.assertNotEqual(link_key(direct), link_key(direct.replace("abc","bbb")))
        for url in (direct+"&email=private", direct.replace("indeed.com","indeed.com.test"),
                    direct.replace("https","http"),"https://in.indeed.com/viewjob?jk=undefined"):
            with self.assertRaises(ValueError):
                portal_job(dict(self.row,apply_url=url))
        self.assertNotIn("private", str(portal_job(dict(self.row,summary="private",source_url="private"))))

    def test_merge(self):
        data = dict(portal_jobs=[self.row,self.row])
        self.assertEqual(len(merge_jobs({},{},data)),1)
        data["jobs"]=[dict(self.row, location="Bengaluru", apply_url="https://example.org/jobs/1")]
        jobs = merge_jobs({}, {}, data)
        self.assertEqual(len(jobs),1)
        self.assertEqual(jobs[0]["origin"],"Verified employer listing")
        self.assertEqual(jobs[0]["portal_links"]["Indeed"], self.row["apply_url"])


if __name__ == "__main__":
    unittest.main()
