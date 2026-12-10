import copy
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageChops

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import production
import render
import studio


class ProductionStyles(unittest.TestCase):
    def setUp(self):
        self.project = studio.project("report", "סדנת הדפס")
        studio.mutate(self.project, {"action": "source", "text": "הכנת הנייר\nמיקום הנייר\nבדיקת הצבע", "name": "דוגמה"})
        for scene in self.project["scenes"]:
            scene["approved"] = True
        studio.mutate(self.project, {"action": "approve"})
        self.params = dict(character="tal", models={s["id"]: "mini" for s in self.project["scenes"]})

    def test_each_template_has_usable_and_distinct_direction(self):
        catalogs = production.catalog()
        self.assertEqual({s["id"] for s in catalogs}, {r[0] for r in studio.TEMPLATES} - {"custom"})
        middle = self.project["scenes"][1]
        prompts = set()
        for spec in catalogs:
            p = {**self.project, "style": spec["id"], "character": "tal"}
            brief = production.take_brief(p, middle, 0)
            self.assertEqual(brief["shot"], spec["shots"][1])
            self.assertIn(middle["script"], brief["prompt"])
            self.assertIn("Continuity:", brief["prompt"])
            prompts.add(brief["prompt"])
        self.assertEqual(len(prompts), len(catalogs))

    def test_preview_and_generation_share_approved_take_instructions(self):
        sid = self.project["scenes"][0]["id"]
        self.params.update(style="demo", prompts={sid: "A hand aligns a sheet of paper."},
                           promptOverrides={sid: {"1": "Hold on the aligned paper from above."}})
        original = copy.deepcopy(self.project)
        preview = studio.mutate(self.project, {"action": "briefs", **self.params})["briefs"][0]["takes"]
        self.assertEqual(original, self.project)
        studio.mutate(self.project, {"action": "generate", **self.params})
        self.project["job"]["token"] = "testjob"
        scene = self.project["scenes"][0]
        with tempfile.TemporaryDirectory() as folder, patch.object(render.providers, "live", return_value=True), \
                patch.object(render.providers, "raw", side_effect=lambda *args: args[-1].touch()) as call, \
                patch.object(render, "run"), patch("media_editor.probe", return_value=(5, True, False)):
            take = render.raw(Path(folder), {}, self.project, scene, 1)
        self.assertEqual(call.call_args.args[2]["productionPrompt"], preview[1]["prompt"])
        self.assertEqual(take["brief"]["prompt"], preview[1]["prompt"])
        self.assertEqual(take["duration"], 5)
        self.assertNotIn(scene["script"], preview[0]["prompt"])

    def test_changing_one_scene_refreshes_only_its_chosen_visual(self):
        studio.mutate(self.project, {"action": "generate", **self.params})
        self.project["stage"] = "character"
        for s in self.project["scenes"]:
            s.update(takes=[{"id": "old"}], chosen="old")
            s.pop("newTake", None)
        changed = self.project["scenes"][1]["id"]
        studio.mutate(self.project, {"action": "generate", **self.params, "prompts": {changed: "Lift the sheet."}})
        self.assertEqual(self.project["job"]["ids"], [changed])
        self.assertEqual([s["chosen"] for s in self.project["scenes"]], ["old", None, "old"])
        self.assertTrue(all(s["takes"] for s in self.project["scenes"]))

    def test_demo_frames_and_subtitles_follow_style(self):
        p = {**self.project, "character": "tal"}
        s = p["scenes"][0]
        b = {"accent": "#aca2f2", "name": "Studio"}
        frames = [render.frame(b, {**p, "style": style}, s, 0) for style in ("process", "dialog")]
        self.assertIsNotNone(ImageChops.difference(*frames).getbbox())
        with tempfile.TemporaryDirectory() as root:
            paths = [Path(root) / f"{style}.png" for style in ("bar", "line")]
            for path in paths:
                render.overlay(dict(caption="אישור פעולה", element=""), b["accent"], path, {"caption": path.stem})
            with Image.open(paths[0]) as a, Image.open(paths[1]) as b_image:
                self.assertIsNotNone(ImageChops.difference(a, b_image).getbbox())
