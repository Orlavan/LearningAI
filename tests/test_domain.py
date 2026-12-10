import copy
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import exports, providers, server, studio


class Domain(unittest.TestCase):
    def setUp(self):
        self.p = studio.project("report", "סדנה בדיונית")
        studio.mutate(
            self.p,
            dict(
                action="source",
                name="v1.txt",
                text="עמדה א מוכנה.\nמכינים צבע אחד.\nמחזירים את הכלים.",
            ),
        )

    def apply(self, action, **kw):
        return studio.mutate(self.p, dict(action=action, **kw))

    def fixture(self):
        for s in self.p["scenes"]:
            s["approved"] = True
            s["takes"] = [{"id": s["id"], "file": s["id"] + ".mp4"}]
            s["chosen"] = s["id"]
        self.p["stage"] = "takes"
        self.apply("assemble")
        self.p.pop("job")
        for f in self.p["films"]:
            f["output"] = {"mp4": "a.mp4", "mp3": "a.mp3", "mov": "a.mov"}
        self.p["stage"] = "ready"

    def test_all_templates_have_supported_route(self):
        self.assertEqual(len(studio.TEMPLATES), 11)
        for tid, _, activity, _ in studio.TEMPLATES:
            p = studio.project(tid, "בדיקה", activity if tid != "custom" else "report")
            self.assertIn("done", exports.graph(p["activity"]))

    def test_zero_scenes_and_unapproved_block(self):
        for s in self.p["scenes"]:
            s["selected"] = False
        with self.assertRaises(studio.Rule):
            self.apply("approve")
        self.p["scenes"][0]["selected"] = True
        with self.assertRaises(studio.Rule):
            self.apply("approve")

    def test_no_early_assembly(self):
        with self.assertRaises(studio.Rule):
            self.apply("assemble")
        self.p["stage"] = "takes"
        with self.assertRaises(studio.Rule):
            self.apply("assemble")

    def test_approval_override_specific_to_scene(self):
        s = self.p["scenes"][0]
        other = copy.deepcopy(self.p["scenes"][1])
        with self.assertRaises(studio.Rule):
            self.apply(
                "scene",
                id=s["id"],
                script="אין להכין עמדה",
                approved=True,
                selected=True,
            )
        self.apply(
            "scene",
            id=s["id"],
            script="אין להכין עמדה",
            approved=True,
            selected=True,
            override=True,
        )
        self.assertEqual(other, self.p["scenes"][1])

    def test_insert_delete_and_all(self):
        self.fixture()
        ids = [s["id"] for s in self.p["scenes"]]
        source = self.p["source"]
        new = "פותחים את המחברת.\n" + source
        changes = studio.changes(self.p, new)
        self.apply(
            "version",
            source=new,
            picks={d["key"]: ["script"] for d in changes},
            name="v2",
        )
        self.assertEqual([s["source"] for s in self.p["scenes"]], new.splitlines())
        self.assertEqual([s["id"] for s in self.p["scenes"][1:]], ids)
        self.assertEqual(self.p["history"][0]["source"], source)

    def test_removing_middle_preserves_identity(self):
        self.fixture()
        old = copy.deepcopy(self.p)
        kept = [old["scenes"][i]["id"] for i in (0, 2)]
        new = "\n".join(old["scenes"][i]["source"] for i in (0, 2))
        changes = studio.changes(self.p, new)
        self.apply(
            "version",
            source=new,
            picks={d["key"]: ["script"] for d in changes},
            name="v2",
        )
        self.assertEqual([s["id"] for s in self.p["scenes"]], kept)

    def test_select_none_and_partial(self):
        self.fixture()
        old = copy.deepcopy(self.p)
        new = self.p["source"].replace("צבע אחד", "שלושה צבעים")
        self.apply("version", source=new, picks={})
        self.assertEqual(self.p, old)
        diff = studio.changes(self.p, new)
        self.apply(
            "version", source=new, picks={diff[0]["key"]: ["knowledge"]}, name="v2"
        )
        self.assertEqual(self.p["history"][0]["films"], old["films"])
        self.assertEqual(self.p["scenes"][1]["script"], old["scenes"][1]["script"])
        self.assertEqual(self.p["scenes"][1]["chosen"], old["scenes"][1]["chosen"])
        self.assertNotEqual(
            self.p["scenes"][1]["knowledge"], old["scenes"][1]["knowledge"]
        )

    def test_distinct_editors_and_trim_validation(self):
        self.fixture()
        main, summary = self.p["films"]
        self.assertNotEqual(main["id"], summary["id"])
        clips = copy.deepcopy(main["clips"])
        clips[0]["start"] = 5
        with self.assertRaises(studio.Rule):
            self.apply("film", id=main["id"], clips=clips)
        with self.assertRaises(studio.Rule):
            self.apply("comment", id=summary["id"], time=10, text="outside")

    def test_instance_rejects_nonempty_unowned_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / "existing.txt").write_text("untouched")
            with self.assertRaises(SystemExit):
                server.initialize(p)
            self.assertEqual(list(p.iterdir()), [p / "existing.txt"])

    def test_interrupted_editor_restores_last_matching_timeline(self):
        self.fixture()
        f = self.p["films"][0]
        old = copy.deepcopy(f["clips"])
        revised = copy.deepcopy(old)
        revised[0]["start"] = 0.75
        self.apply("film", id=f["id"], clips=revised)
        server.recover(self.p)
        self.assertEqual(old, f["clips"])
        self.assertEqual(self.p["stage"], "editor")

    def test_existing_workspace_is_reused_between_modes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / ".oron-instance").write_text("OrOn Studio v1 / demo\n")
            with patch.dict(os.environ, {"ORON_MODE": "demo"}):
                server.initialize(path)
                with server.database(True) as db:
                    db.execute("INSERT INTO orgs VALUES('existing','{}')")
            with patch.dict(os.environ, {"ORON_MODE": "live"}):
                server.initialize(path)
                with server.database() as db:
                    self.assertEqual(db.execute("SELECT id FROM orgs").fetchone()[0], "existing")

    def test_demo_transport_rejects_egress(self):
        with patch.dict(os.environ, {"ORON_MODE": "demo", "ORON_LIVE_AUTHORIZED": "yes"}):
            with self.assertRaises(providers.ProviderError):
                providers.request("https://unused.invalid")


if __name__ == "__main__":
    unittest.main()
