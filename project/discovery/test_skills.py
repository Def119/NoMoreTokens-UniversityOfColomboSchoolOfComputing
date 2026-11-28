import unittest
from unittest.mock import patch
from project.discovery.skills import Search, match_skills


class DiscoveryTests(unittest.TestCase):
    @patch.dict("os.environ", {"MODEL_PROVIDER": "fixture"})
    def test_mixed_material_brief(self):
        request = Search(idea="A sculpture with steel, wooden parts and epoxy", makers=[
            {"id": "caster", "name": "Studio", "craft": "Art", "bio": "", "works": [
                {"id": "river", "title": "River inlay", "description": "Cast epoxy resin in a mould."}]},
            {"id": "welder", "name": "Forge", "craft": "Metalwork", "bio": "", "works": []},
        ])
        steps = {s["skill"]: s for s in match_skills(request)["steps"]}
        self.assertEqual(set(steps), {"Metal fabrication", "Woodworking", "Resin casting"})
        self.assertEqual(steps["Woodworking"]["matches"], [])
        casting = steps["Resin casting"]["matches"][0]
        self.assertEqual(casting["makerId"], "caster")
        self.assertEqual(casting["evidence"][0]["workId"], "river")
        self.assertIsNone(steps["Metal fabrication"]["matches"][0]["evidence"][0]["workId"])

    @patch.dict("os.environ", {"MODEL_PROVIDER": "fixture"})
    def test_unclear_request(self):
        result = match_skills(Search(idea="Something unique", makers=[]))
        self.assertTrue(result["question"])
        self.assertEqual(result["steps"], [])
