import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import exports
import media_editor
import render
import studio


class ComprehensionAndStudioFlow(unittest.TestCase):
    def setUp(self):
        self.p = studio.project("exam", "הדרכת בטיחות בסדנה")
        studio.mutate(
            self.p,
            dict(
                action="source",
                name="guide.txt",
                text="מניחים גיליון ניסיון על השולחן.\nבוחרים צבע אחד ומתעדים אותו.\nמחזירים את הגלופה למדף המסומן.",
            ),
        )

    def test_script_helpers_and_batch_approve_safety(self):
        # Edit first scene so it diverges from source without override
        s0 = self.p["scenes"][0]
        studio.mutate(
            self.p,
            dict(
                action="scene",
                id=s0["id"],
                script="לא מניחים גיליון ניסיון.",
                selected=True,
                approved=False,
                override=False,
            ),
        )
        studio.mutate(self.p, dict(action="approveAll"))
        # Mismatched scene stays unapproved; matching scenes are approved
        self.assertFalse(self.p["scenes"][0]["approved"])
        self.assertTrue(self.p["scenes"][1]["approved"])
        self.assertTrue(self.p["scenes"][2]["approved"])

        # Add, move, delete scenes cleanly
        studio.mutate(self.p, dict(action="addScene", text="מנקים את משטח העבודה בסיום."))
        self.assertEqual(len(self.p["scenes"]), 4)
        added_id = self.p["scenes"][-1]["id"]
        studio.mutate(self.p, dict(action="moveScene", id=added_id, direction="up"))
        self.assertEqual(self.p["scenes"][2]["id"], added_id)
        studio.mutate(self.p, dict(action="deleteScene", id=added_id))
        self.assertEqual(len(self.p["scenes"]), 3)

    def test_choose_defaults_and_auto_questions_and_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            brand = {"name": "אור-און", "accent": "#7c6cff", "ink": "#ffffff", "logo": ""}
            for s in self.p["scenes"]:
                s["approved"] = True
            studio.mutate(self.p, dict(action="approve"))
            studio.mutate(
                self.p,
                dict(
                    action="generate",
                    style="exam",
                    character="maya",
                    models={s["id"]: "seedance" for s in self.p["scenes"]},
                ),
            )
            for s in self.p["scenes"]:
                s["takes"] = [
                    render.raw(folder, brand, self.p, s, 0),
                    render.raw(folder, brand, self.p, s, 1),
                ]
            self.p.pop("job")
            self.p["stage"] = "takes"

            studio.mutate(self.p, dict(action="chooseDefaults"))
            self.assertTrue(all(s["chosen"] == s["takes"][0]["id"] for s in self.p["scenes"]))

            studio.mutate(self.p, dict(action="assemble"))
            for film in self.p["films"]:
                film["output"] = render.output(folder, brand, self.p, film)
            self.p.pop("job")
            self.p["stage"] = "editor"

            # Auto-generate in-video checkpoints and practice questions
            studio.mutate(
                self.p,
                dict(action="autoQuestions", placement="both", filmId=self.p["films"][0]["id"]),
            )
            video_qs = [q for q in self.p["questions"] if q["placement"] == "video"]
            practice_qs = [q for q in self.p["questions"] if q["placement"] == "practice"]
            self.assertEqual(len(video_qs), 3)
            self.assertEqual(len(practice_qs), 3)
            self.assertTrue(all(q["time"] > 0 for q in video_qs))
            # Running autoQuestions again without replace should not duplicate
            studio.mutate(
                self.p,
                dict(action="autoQuestions", placement="both", filmId=self.p["films"][0]["id"]),
            )
            self.assertEqual(len(self.p["questions"]), 6)

            # Update lesson design settings & switch template inside studio
            studio.mutate(
                self.p,
                dict(
                    action="lessonSettings",
                    template="branch",
                    settings=dict(theme="editorial", passScore=80, instantFeedback=True, allowRewatch=True),
                ),
            )
            self.assertEqual(self.p["template"], "branch")
            self.assertEqual(self.p["activity"], "branch")
            self.assertEqual(self.p["lessonSettings"]["theme"], "editorial")
            self.assertEqual(self.p["lessonSettings"]["passScore"], 80)

            # Export preview HTML & SCORM and verify payload contains questions, settings, and clip offsets
            studio.mutate(self.p, dict(action="preflight"))
            html_bytes = exports.build(self.p, brand, folder, "preview")
            html_text = html_bytes.decode("utf-8")
            self.assertIn('"placement": "video"', html_text)
            self.assertIn('"placement": "practice"', html_text)
            self.assertIn('"theme": "editorial"', html_text)
            self.assertIn('"startOffset"', html_text)

            scorm_bytes = exports.build(self.p, brand, folder, "scorm")
            with zipfile.ZipFile(Path(tmp) / "out.zip", "w") as _:
                pass
            (Path(tmp) / "out.zip").write_bytes(scorm_bytes)
            with zipfile.ZipFile(Path(tmp) / "out.zip") as z:
                names = set(z.namelist())
                self.assertIn("imsmanifest.xml", names)
                self.assertIn("index.html", names)
                index_html = z.read("index.html").decode("utf-8")
                self.assertIn('"passScore": 80', index_html)

    def test_question_validation_guards(self):
        self.p["stage"] = "editor"
        self.p["films"] = [dict(id="film1", kind="main", name="ראשי", clips=[], comments=[], output=None)]
        # Valid MCQ, Boolean, and Open questions
        valid = [
            dict(
                id="q1",
                placement="video",
                kind="mcq",
                filmId="film1",
                time=2.5,
                prompt="מה עושים תחילה?",
                options=["מניחים גיליון", "יוצאים להפסקה"],
                correctIndex=0,
                explanation="מניחים גיליון ניסיון.",
            ),
            dict(
                id="q2",
                placement="practice",
                kind="boolean",
                prompt="האם בוחרים צבע אחד?",
                options=["נכון", "לא נכון"],
                correctIndex=0,
                explanation="כן, בוחרים צבע אחד.",
            ),
            dict(
                id="q3",
                placement="practice",
                kind="open",
                prompt="הסבירו כיצד מסיימים את הסדנה.",
                explanation="מחזירים את הגלופה למדף המסומן.",
            ),
        ]
        studio.mutate(self.p, dict(action="questions", questions=valid))
        self.assertEqual(len(self.p["questions"]), 3)

        # Invalid correctIndex rejected
        bad = [dict(valid[0], correctIndex=5)]
        with self.assertRaises(studio.Rule):
            studio.mutate(self.p, dict(action="questions", questions=bad))

        # Invalid theme rejected
        with self.assertRaises(studio.Rule):
            studio.mutate(self.p, dict(action="lessonSettings", settings={"theme": "neon"}))


if __name__ == "__main__":
    unittest.main()
