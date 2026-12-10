import array
import copy
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import media_editor as editor
import render
import providers
import studio

BRAND = {"accent": "#e69c54"}


class MediaEdits(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.project = editor.media_project("סדנת וידאו")
        self.film = self.project["films"][0]

    def make_movie(self, name, pitch=400, duration=2, size="180x320"):
        path = self.folder / name
        editor.ff("-f", "lavfi", "-i", f"testsrc2=s={size}:r=24",
                  "-f", "lavfi", "-i", f"sine=f={pitch}:r=48000", "-t", duration,
                  "-threads", 2, "-c:v", "libx264", "-c:a", "aac", path)
        return path

    def audio_stats(self, path, start, duration):
        data = editor.ff("-i", path, "-ss", start, "-t", duration, "-vn",
                         "-ac", 1, "-ar", 12000, "-f", "s16le", "pipe:1")
        samples = array.array("h")
        samples.frombytes(data)
        if sys.byteorder != "little":
            samples.byteswap()
        crosses = sum(a <= 0 < b for a, b in zip(samples, samples[1:]))
        return max(map(abs, samples)), crosses * 12000 / len(samples)

    def test_import_real_audio_video_and_export_independent_sound(self):
        original = self.make_movie("portrait.mp4")
        video = editor.import_asset(self.folder, "צילום אנכי.mp4", original)
        self.assertEqual(original.read_bytes(), (self.folder / video["originalFile"]).read_bytes())
        self.assertEqual((video["width"], video["height"]), (180, 320))
        recording = self.folder / "recording.wav"
        editor.ff("-f", "lavfi", "-i", "sine=f=880:r=48000", "-t", 1, recording)
        audio = editor.import_asset(self.folder, "קריינות.wav", recording)
        self.assertEqual(audio["kind"], "audio")
        self.assertEqual(len(audio["waveform"]), 120)
        self.assertGreater(max(audio["waveform"]), 0)
        editor.add_asset(self.project, self.film["id"], video)
        editor.add_asset(self.project, self.film["id"], audio)
        first = self.film["draftClips"][0].copy()
        first.update(start=0.5, end=1.0, audioSourceId=audio["id"], audioStart=0.2,
                     audioEnd=0.7, linked=False, gain=0.5)
        second = {**first, "id": studio.uid(), "start": 1.0, "end": 1.5, "muted": True}
        clips = [first, second]
        editor.save_draft(self.project, self.film["id"], clips)
        self.assertFalse(self.film["clips"])
        preview = render.preview(self.folder, BRAND, self.project, self.film["id"], clips)
        self.assertEqual(preview["durations"], [0.5, 0.5])
        studio.mutate(self.project, dict(action="film", id=self.film["id"], clips=clips))
        output = render.output(self.folder, BRAND, self.project, self.film)
        self.assertNotIn("draftClips", self.film)
        self.assertEqual(preview["mp4"], output["mp4"])
        self.assertEqual(editor.probe(self.folder / output["mp4"], dimensions=True), (180, 320))
        for ext in ("mp3", "mov", "mp4"):
            path = self.folder / output[ext]
            self.assertAlmostEqual(editor.probe(path)[0], 1, delta=0.07)
            peak, frequency = self.audio_stats(path, 0.1, 0.28)
            self.assertTrue(400 < peak < 3000)
            self.assertAlmostEqual(frequency, 880, delta=10)
            silent_peak, _ = self.audio_stats(path, 0.64, 0.22)
            self.assertLess(silent_peak, 10)

    def test_empty_draft_can_be_saved_but_not_exported(self):
        editor.save_draft(self.project, self.film["id"], [])
        with self.assertRaises(studio.Rule):
            studio.mutate(self.project, dict(action="film", id=self.film["id"], clips=[]))
        with self.assertRaises(studio.Rule):
            render.preview(self.folder, BRAND, self.project, self.film["id"], [])
        with self.assertRaises(studio.Rule):
            editor.import_asset(self.folder, "שגיאה.mp4", b"invalid file")

    def make_lesson(self):
        p = studio.project("report", "הדרכה")
        sc = studio.scene("קריינות")
        take = dict(id=studio.uid(), file=self.make_movie("take.mp4").name, duration=2)
        sc.update(approved=True, chosen=take["id"], takes=[take])
        p.update(scenes=[sc], stage="takes")
        studio.mutate(p, dict(action="assemble"))
        return p, sc

    def test_live_voice_cached_across_films_reorders_and_splits(self):
        p, sc = self.make_lesson()
        def narrate(_text, dest, **_settings):
            editor.ff("-f", "lavfi", "-i", "sine=f=640:r=48000", "-t", 3, dest)
        with patch("providers.live", return_value=True), patch("providers.narrate", side_effect=narrate) as tts:
            for film in p["films"]:
                film["output"] = render.output(self.folder, BRAND, p, film)
            self.assertEqual(tts.call_count, 1)
            self.assertAlmostEqual(sc["editorSource"]["duration"], 3, delta=0.1)
            f = p["films"][0]
            self.assertAlmostEqual(f["clips"][0]["end"], sc["editorSource"]["duration"])
            a = {**f["clips"][0], "end": 1.25, "audioEnd": 1.25}
            b = {**f["clips"][0], "id": studio.uid(), "start": 1.25, "audioStart": 1.25}
            p["stage"] = "editor"
            studio.mutate(p, dict(action="film", id=f["id"], clips=[b, a]))
            render.preview(self.folder, BRAND, p, f["id"], [b, a])
            f["output"] = render.output(self.folder, BRAND, p, f)
            self.assertEqual(tts.call_count, 1)
            p["stage"] = "takes"
            studio.synchronize_films(p)
            self.assertEqual([x["id"] for x in f["clips"]], [b["id"], a["id"]])

    def test_replacing_a_take_keeps_manual_cut_and_updates_full_scene(self):
        p, scene = self.make_lesson()
        main, summary = p["films"]
        for film in p["films"]:
            film["output"] = render.output(self.folder, BRAND, p, film)
        # Manual timeline reference extends beyond the new one-second take.
        main["clips"][0].update(start=1.5, end=2, audioStart=1.5, audioEnd=2)
        take_id = studio.uid()
        scene["takes"].append(dict(id=take_id, file=self.make_movie("short.mp4", duration=1).name,
                                   duration=1))
        scene["chosen"] = take_id
        p["stage"] = "takes"
        studio.mutate(p, dict(action="assemble"))
        for film in p["films"]:
            film["output"] = render.output(self.folder, BRAND, p, film)
        self.assertEqual(main["output"]["durations"], [0.5])
        self.assertEqual(summary["output"]["durations"], [1.0])
        self.assertEqual(main["clips"][0]["start"], 1.5)

    def test_explicit_new_voice_retains_draft_overrides_and_ordinary_exports(self):
        p, scene = self.make_lesson()
        old = {"model": "test/model", "voice": "first"}
        new = {"model": "test/model", "voice": "second"}
        p["speech"] = old
        def narrate(_text, dest, model, voice):
            pitch, length = (450, 2) if voice == "first" else (920, 3)
            editor.ff("-f", "lavfi", "-i", f"sine=f={pitch}:r=48000", "-t", length, dest)
        with patch("providers.live", return_value=True), patch("providers.narrate", side_effect=narrate) as tts:
            for f in p["films"]:
                f["output"] = render.output(self.folder, BRAND, p, f)
            original = p["films"][0]["output"]["mp4"]
            archive = copy.deepcopy(p["films"])
            p["approvedEdition"] = {"films": archive}
            p["speech"] = new
            p.update(stage="takes")
            studio.mutate(p, {"action": "assemble"})
            main, summary = p["films"]
            for f in p["films"]:
                f["output"] = render.output(self.folder, BRAND, p, f)
            self.assertEqual(tts.call_count, 1)
            self.assertEqual(original, main["output"]["mp4"])
            custom = editor.import_asset(self.folder, "custom.mp4", self.make_movie("custom.mp4", pitch=670))
            p["assets"] = [custom]
            summary["clips"][0].update(audioSourceId=custom["id"], audioStart=.2, audioEnd=1.5,
                                       linked=False, gain=.8)
            summary["output"] = render.output(self.folder, BRAND, p, summary)
            custom_film = copy.deepcopy(summary)
            p.update(stage="editor")
            trimmed = {**main["clips"][0], "start": .3, "end": 1.5, "audioStart": .4,
                       "audioEnd": 1.45, "linked": False, "muted": True}
            editor.save_draft(p, main["id"], [trimmed])
            studio.mutate(p, {"action":"renarrate", "id":scene["id"], "consent": True})
            render.renarrate(self.folder, BRAND, p, scene["id"], new, "explicit-request")
            main, summary = p["films"]
            self.assertEqual(tts.call_count, 2)
            self.assertEqual(main["draftClips"], [trimmed])
            self.assertEqual(summary, custom_film)
            self.assertGreater(main["output"]["durations"][0], 2.8)
            _, fresh = self.audio_stats(self.folder/main["output"]["mp4"], .1, .4)
            _, prior = self.audio_stats(self.folder/original, .1, .4)
            self.assertAlmostEqual(fresh, 920, delta=6)
            self.assertAlmostEqual(prior, 450, delta=6)
            self.assertEqual(archive[0]["output"]["mp4"], original)
            render.renarrate(self.folder, BRAND, p, scene["id"], new, "explicit-request")
            self.assertEqual(tts.call_count, 2)

    def test_explicit_replacement_of_sliced_legacy_sound_and_uncertain_response(self):
        p, scene = self.make_lesson()
        p.update(stage="editor")
        p.pop("job")
        lead = studio.scene("intro")
        lead.update(approved=True, chosen=scene["chosen"], takes=scene["takes"])
        p["scenes"].insert(0, lead)
        for f in p["films"]:
            f["clips"] = [dict(id=s["id"], start=0, end=1, caption="", element="") for s in p["scenes"]]
            f["output"] = dict(mp4=self.make_movie(f["id"] + ".mp4", pitch=490).name,
                               durations=[1, 1], voice="ElevenLabs")
        editor.normalize_project(p)
        clip = p["films"][0]["clips"][1]
        clip.update(start=.2, end=.8, audioStart=1.3, audioEnd=1.75)
        original = copy.deepcopy(p)
        prefs = {"model": "test/model", "voice": "second"}
        def narrate(_text, dest, **settings):
            self.assertEqual(settings, prefs)
            editor.ff("-f", "lavfi", "-i", "sine=f=850:r=48000", "-t", 2, dest)
        with patch("providers.live", return_value=True), patch("providers.narrate",
                side_effect=providers.ProviderError("timeout")) as tts:
            for _ in range(2):
                with self.assertRaises(providers.PendingGeneration) as error:
                    render.renarrate(self.folder, BRAND, p, scene["id"], prefs, "lost-response")
                self.assertTrue(error.exception.uncertain)
            self.assertEqual(tts.call_count, 1)
            self.assertEqual(original, p)
        with patch("providers.live", return_value=True), patch("providers.narrate", side_effect=narrate) as tts:
            render.renarrate(self.folder, BRAND, p, scene["id"], prefs, "confirmed-new-request")
            self.assertEqual(tts.call_count, 1)
            updated = p["films"][0]["clips"][1]
            self.assertEqual((updated["start"], updated["end"]), (.2,.8))
            self.assertEqual((updated["audioStart"], updated["audioEnd"]), (.3,.75))
            self.assertFalse(updated["linked"])
            self.assertNotIn("audioSourceId", updated)
            self.assertEqual(p["films"][0]["clips"][0], original["films"][0]["clips"][0])
            _, pitch = self.audio_stats(self.folder/p["films"][0]["output"]["mp4"], 1.1, .3)
            self.assertAlmostEqual(pitch, 850, delta=9)

    def test_each_legacy_film_keeps_its_recorded_performance(self):
        p, scene = self.make_lesson()
        p.update(stage="editor")
        p.pop("job")
        for i, f in enumerate(p["films"]):
            f["clips"] = [dict(id=scene["id"], start=.25, end=1.25, caption="", element="")]
            f["output"] = dict(mp4=self.make_movie("old"+str(i)+".mp4", pitch=440+300*i).name,
                               durations=[2], voice="ElevenLabs")
        with patch("providers.live", return_value=True), patch("providers.narrate") as tts:
            render.restore_sources(self.folder, p)
            again = copy.deepcopy(p)
            editor.normalize_project(again)
            self.assertEqual(again, p)
            for i, f in enumerate(p["films"]):
                self.assertEqual(f["clips"][0]["holdAt"], 1.25)
                out = render.preview(self.folder, BRAND, p, f["id"], f["clips"])
                _, pitch = self.audio_stats(self.folder / out["mp4"], 0.3, 0.5)
                self.assertAlmostEqual(pitch, 440 + 300*i, delta=5)
            tts.assert_not_called()


if __name__ == "__main__":
    unittest.main()
