import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import providers


class OpenRouter(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.dest = Path(self.temp.name) / "take.incoming"
        env = patch.dict(os.environ, {"OPENROUTER_API_KEY": "fixture", "ORON_MODE": "live", "ORON_LIVE_AUTHORIZED": "yes"})
        env.start()
        self.addCleanup(env.stop)
        providers._cache.clear()
        self.addCleanup(providers._cache.clear)
        self.events = []
        self.poll = "https://eu.openrouter.ai/api/v1/videos/job-1"
        self.content = self.poll + "/content?index=3"
        self.scene = {"productionPrompt": "Approved take.", "_reference": "data:image/png;base64,Zml4dHVyZQ=="}
        self.model = "example/film"
        self.row = {"id": self.model, "supported_durations": [4, 6, 8],
                    "supported_resolutions": ["720p"], "supported_aspect_ratios": ["16:9"],
                    "generate_audio": True, "supported_frame_images": ["first_frame"]}
        self.fail_poll = self.lose_reply = self.terminal = False

    def transport(self, url, headers=None, body=None, binary=False):
        self.events.append((url, body, headers))
        self.assertEqual(headers, {"Authorization": "Bearer fixture"})
        if url.endswith("/videos/models"):
            return {"data": [self.row]}
        if url.endswith("/videos"):
            if self.lose_reply:
                raise providers.ProviderError("lost")
            return {"id": "job-1", "polling_url": self.poll, "status": "pending"}
        if url == self.poll:
            if self.fail_poll:
                raise providers.ProviderError("offline")
            if self.terminal:
                return {"status": "failed"}
            return {"status": "completed", "unsigned_urls": [self.content]}
        self.assertEqual(url, self.content)
        self.assertTrue(binary)
        return b"fixture video"

    def run_take(self):
        with patch.object(providers, "request", self.transport), patch("providers.time.sleep"):
            providers.raw(self.model, "upload", self.scene, 0, self.dest)

    def test_discovery_request_and_authenticated_indexed_download(self):
        self.run_take()
        self.assertEqual(self.dest.read_bytes(), b"fixture video")
        sent = self.events[1][1]
        self.assertEqual((sent["model"], sent["prompt"], sent["duration"]), (self.model, "Approved take.", 4))
        self.assertFalse(sent["generate_audio"])
        self.assertEqual(sent["frame_images"][0]["frame_type"], "first_frame")
        self.assertEqual(sent["frame_images"][0]["image_url"]["url"], self.scene["_reference"])
        self.assertEqual(self.events[-1][0], self.content)
        completed_calls = len(self.events)
        self.run_take()
        self.assertEqual(len(self.events), completed_calls)

    def test_reference_only_and_incompatible_models(self):
        self.row["supported_frame_images"] = []
        self.row["input_modalities"] = [{"type": "text"}, {"type": "image", "supported_inputs": {"role": {"values":["reference"]}}}]
        self.run_take()
        self.assertIn("input_references", self.events[1][1])
        self.assertNotIn("frame_images", self.events[1][1])
        with patch.object(providers, "catalog", return_value=dict(models=[{"id": self.model}])):
            with self.assertRaises(providers.ProviderError):
                providers.video_options(self.model, self.scene["_reference"])

    def test_restart_uses_receipt_with_no_second_submission(self):
        self.fail_poll = True
        with self.assertRaises(providers.PendingGeneration) as first:
            self.run_take()
        self.assertFalse(first.exception.uncertain)
        self.fail_poll = False
        self.run_take()
        self.assertEqual(sum(url.endswith("/videos") for url, _, _ in self.events), 1)

    def test_ambiguous_submission_retains_operator_receipt(self):
        self.lose_reply = True
        for _ in range(2):
            with self.assertRaises(providers.PendingGeneration) as result:
                self.run_take()
            self.assertTrue(result.exception.uncertain)
        self.assertEqual(sum(url.endswith("/videos") for url, _, _ in self.events), 1)
        receipt = self.dest.with_suffix(".job.json")
        providers.bind_job(receipt, "job-1")
        self.assertEqual(json.loads(receipt.read_text())["id"], "job-1")

    def test_terminal_failure_and_non_openrouter_url(self):
        self.terminal = True
        with self.assertRaises(providers.ProviderError) as error:
            self.run_take()
        self.assertNotIsInstance(error.exception, providers.PendingGeneration)
        with self.assertRaises(providers.ProviderError):
            providers.video_link("https://media.example/api/v1/videos/job-1", "job-1")

    def test_catalog_failure_with_and_without_cached_models(self):
        with patch.object(providers, "request", side_effect=providers.ProviderError("offline")):
            self.assertEqual(providers.catalog()["source"], "unavailable")
        with patch.object(providers, "request", self.transport):
            self.assertEqual(providers.catalog(refresh=True)["models"][0]["id"], self.model)
        with patch.object(providers, "request", side_effect=providers.ProviderError("offline")):
            result = providers.catalog(refresh=True)
            self.assertEqual((result["source"], result["models"][0]["id"]), ("cache", self.model))

    def test_voice_detail_and_hebrew_speech(self):
        row = {"id":"elevenlabs/eleven-v3","output_modalities":[{"type":"speech", "languages":["he"],
               "supported_parameters":{"voice":{"values":["sarah"]}, "response_format":{"values":["mp3"]}}}]}
        with patch.object(providers, "request", return_value={"data":row}) as req:
            item = providers.catalog("speech", model=row["id"])["models"][0]
            self.assertEqual(item["voices"], ["sarah"])
            self.assertTrue(req.call_args.args[0].endswith("/audio/speech/models/" + row["id"]))
        with patch.object(providers, "request", return_value=b"voice") as req:
            providers.narrate("שלום", self.dest)
            url, headers, body = req.call_args.args[:3]
            self.assertTrue(url.endswith("/audio/speech"))
            self.assertEqual((body["input"],body["model"],body["voice"],body["response_format"]),
                             ("שלום", row["id"], "sarah", "mp3"))
            self.assertEqual(self.dest.read_bytes(), b"voice")
