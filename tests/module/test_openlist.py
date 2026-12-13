"""Exercise OpenList wire requests, task states and SQLite recovery."""

import asyncio
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from urllib.parse import unquote

import httpx

import media_downloader as md
from module import download_stat as db
from module import openlist, upload_dispatch, upload_stat, web
from module.cloud_drive import CloudDriveConfig


class OpenListTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "频道 1" / "1040 +%.mp4"
        self.path.parent.mkdir()
        self.payload = b"test" * 1024
        self.path.write_bytes(self.payload)
        self.key = (-111, 1040)
        self.db = str(self.root / "history.db")
        db.init_history_db(self.db)
        self.addCleanup(db.close_history_db)
        self.addCleanup(upload_stat.clear)
        db.mark_download_completed(*self.key, str(self.path), len(self.payload))
        self.config = CloudDriveConfig(
            enable_upload_file=True,
            upload_adapter="openlist",
            openlist_url="https://example.invalid/list/",
            openlist_token="test-token",
            remote_dir="/115网盘/临时目录/TG下载",
        )
        self.puts = 0
        self.states = [{"state": 2}]
        self.received = []
        client = httpx.AsyncClient

        def factory(**kwargs):
            return client(transport=httpx.MockTransport(self.handle), **kwargs)

        for patch in (
            mock.patch.object(md.app, "save_path", str(self.root)),
            mock.patch.object(md.app, "cloud_drive_config", self.config),
            mock.patch.object(
                md, "upload_dispatcher", upload_dispatch.UploadDispatcher()
            ),
            mock.patch.object(openlist.httpx, "AsyncClient", side_effect=factory),
            mock.patch.object(openlist, "POLL_SECONDS", 0),
        ):
            patch.start()
            self.addCleanup(patch.stop)

    def handle(self, request):
        self.assertEqual(request.headers["Authorization"], "test-token")
        if request.method == "PUT":
            self.puts += 1
            self.assertEqual(request.url.path, "/list/api/fs/put")
            self.assertEqual(request.headers["As-Task"], "true")
            self.assertEqual(request.headers["Overwrite"], "false")
            self.assertEqual(
                unquote(request.headers["File-Path"]),
                "/115网盘/临时目录/TG下载/频道 1/1040 +%.mp4",
            )
            self.assertEqual(int(request.headers["Content-Length"]), len(self.payload))
            self.assertEqual(
                request.headers["X-File-Sha1"], hashlib.sha1(self.payload).hexdigest()
            )
            self.assertEqual(request.content, self.payload)
            return httpx.Response(
                200, json={"code": 200, "data": {"task": {"id": "task-1"}}}
            )
        self.assertEqual(request.method, "POST")
        self.assertEqual(request.url.path, "/list/api/task/upload/info")
        self.assertEqual(request.url.params["tid"], "task-1")
        self.assertTrue(self.path.exists())
        self.received.extend(web._uploading_rows())
        state = self.states.pop(0)
        if isinstance(state, BaseException):
            raise state
        return httpx.Response(
            200,
            json={
                "code": 200,
                "data": {"id": "task-1", "total_bytes": len(self.payload), **state},
            },
        )

    async def test_manual_upload_tracks_both_stages_and_waits_for_confirmation(self):
        # Windows monotonic clocks can return identical values for back-to-back mocks.
        clock = mock.patch.object(openlist, "time")
        clock.start().monotonic.side_effect = range(0, 100, 2)
        self.addCleanup(clock.stop)
        self.states = [
            {"state": 0},
            {"state": 1, "progress": 10},
            {"state": 1, "progress": 55},
            {"state": 1, "progress": 100},
            {"state": 2},
        ]
        self.assertEqual(await md.reupload_file(*self.key), (True, "uploaded"))
        self.assertEqual(
            [row["stage"] for row in self.received],
            ["等待接收确认", "等待网盘", "上传至网盘", "上传至网盘", "等待网盘确认"],
        )
        self.assertEqual(self.received[3]["upload_progress"], 55)
        self.assertTrue(self.received[3]["upload_speed"])
        self.assertTrue(self.received[3]["eta"])
        self.assertLess(self.received[-1]["upload_progress"], 100)
        self.assertFalse(self.path.exists())
        self.assertTrue(db.get_completed_download(*self.key)["upload_success"])
        self.assertEqual(upload_stat.count(), 0)
        self.assertEqual(db.openlist_tasks(), [])

    async def test_failed_or_canceled_upload_keeps_local_and_can_resubmit(self):
        for state in (4, 7):
            self.states = [{"state": state, "progress": 100}]
            ok, _ = await md.reupload_file(*self.key)
            self.assertFalse(ok)
            self.assertEqual(db.openlist_tasks(), [])
            self.assertEqual(self.path.read_bytes(), self.payload)
            self.assertFalse(db.get_completed_download(*self.key)["upload_success"])
        self.assertEqual(self.puts, 2)

    async def test_background_retry_is_not_failure_and_delete_can_be_disabled(self):
        self.config.after_upload_file_delete = False
        self.states = [
            {"state": 5},
            {"state": 8},
            {"state": 9},
            {"state": 1, "progress": 10},
            {"state": 2},
        ]
        node = md.TaskNode(self.key[0])
        await md._run_cloud_upload(node, self.key[1], str(self.path), self.path.name)
        self.assertEqual(node.upload_success_count, 1)
        self.assertTrue(self.path.exists())
        self.assertTrue(db.get_completed_download(*self.key)["upload_success"])
        self.assertIn("等待重试", [r["stage"] for r in self.received])

    async def test_mismatch_and_changed_source_never_delete(self):
        for state in (
            {"state": 2, "total_bytes": 3},
            {"state": 2, "id": "another"},
            {"state": 99},
            {"state": 2, "error": "ambiguous"},
        ):
            self.states = [state]
            ok, _ = await md.reupload_file(*self.key)
            self.assertFalse(ok)
            self.assertTrue(self.path.exists())
        self.assertEqual(self.puts, 1)
        self.path.write_bytes(b"new local content")
        ok, _ = await md.reupload_file(*self.key)
        self.assertFalse(ok)
        self.assertEqual(self.puts, 1)
        self.assertEqual(self.path.read_bytes(), b"new local content")

    async def test_restart_reconnects_to_accepted_task_without_another_put(self):
        self.states = [httpx.ReadTimeout("test") for _ in range(3)]
        self.assertFalse((await md.reupload_file(*self.key))[0])
        self.assertTrue(self.path.exists())
        self.assertEqual(db.openlist_tasks()[0]["task_id"], "task-1")
        db.close_history_db()
        db.init_history_db(self.db)
        self.states = [{"state": 2}]
        md.resume_openlist_uploads()
        self.assertTrue(upload_stat.is_uploading(*self.key))
        await md.upload_dispatcher.drain()
        self.assertEqual(self.puts, 1)
        self.assertTrue(db.get_completed_download(*self.key)["upload_success"])
        self.assertEqual(db.openlist_tasks(), [])
        self.assertFalse(self.path.exists())

    async def test_cancel_poll_with_history_clear(self):
        self.states = [asyncio.CancelledError()]
        with self.assertRaises(asyncio.CancelledError):
            await md.reupload_file(*self.key)
        self.assertEqual(len(db.openlist_tasks()), 1)
        self.assertFalse(upload_stat.is_uploading(*self.key))
        db.clear_completed_downloads()
        self.assertEqual(db.openlist_tasks(), [])
        self.assertTrue(self.path.exists())

    async def test_idle_task_resumes_on_manual_retry(self):
        self.states = [{"state": 1, "progress": 100}] * 2
        with mock.patch.object(openlist, "IDLE_SECONDS", -1):
            ok, reason = await md.reupload_file(*self.key)
        self.assertFalse(ok)
        self.assertIn("暂停查询", reason)
        self.assertTrue(self.path.exists())
        self.assertEqual(len(db.openlist_tasks()), 1)
        self.states = [{"state": 2}]
        self.assertTrue((await md.reupload_file(*self.key))[0])
        self.assertEqual(self.puts, 1)
        self.assertFalse(self.path.exists())

    async def test_file_replaced_during_transfer_is_kept(self):
        original_handler = self.handle

        def replace_file(request):
            response = original_handler(request)
            if request.method == "POST":
                self.path.write_bytes(b"changed")
            return response

        self.handle = replace_file
        ok, reason = await md.reupload_file(*self.key)
        self.assertFalse(ok)
        self.assertIn("发生变化", reason)
        self.assertEqual(self.path.read_bytes(), b"changed")
        self.assertFalse(db.get_completed_download(*self.key)["upload_success"])

    async def test_existing_object_requires_matching_hash(self):
        def existing(request):
            if request.method == "PUT":
                return httpx.Response(200, json={"code": 403, "message": "file exists"})
            self.assertEqual(request.url.path, "/list/api/fs/get")
            return httpx.Response(
                200,
                json={
                    "code": 200,
                    "data": {"size": len(self.payload), "hash_info": {"sha1": digest}},
                },
            )

        self.handle = existing
        digest = "wrong"
        self.assertFalse((await md.reupload_file(*self.key))[0])
        self.assertTrue(self.path.exists())
        digest = hashlib.sha1(self.payload).hexdigest().upper()
        self.assertEqual(await md.reupload_file(*self.key), (True, "exists"))
        self.assertFalse(self.path.exists())

    async def test_redirect_and_accepted_without_id_keep_local_file(self):
        for response in (
            httpx.Response(307, headers={"Location": "https://other.invalid"}),
            httpx.Response(200, json={"code": 200, "data": None}),
            httpx.Response(
                200, json={"code": 401, "message": self.config.openlist_token}
            ),
        ):
            self.handle = mock.Mock(return_value=response)
            ok, reason = await md.reupload_file(*self.key)
            self.assertFalse(ok)
            self.assertNotIn(self.config.openlist_token, reason)
            self.handle.assert_called_once()
            self.assertTrue(self.path.exists())

    async def test_manual_upload_obeys_background_limit(self):
        old = upload_dispatch.get_limit()
        self.addCleanup(upload_dispatch.set_limit, old)
        upload_dispatch.set_limit(1)
        release = asyncio.Event()
        md.upload_dispatcher.submit(release.wait)
        job = asyncio.create_task(md.reupload_file(*self.key))
        await asyncio.sleep(0)
        self.assertTrue(upload_stat.is_uploading(*self.key))
        self.assertEqual(self.puts, 0)
        self.assertFalse((await md.reupload_file(*self.key))[0])
        release.set()
        self.assertTrue((await job)[0])
        self.assertEqual(self.puts, 1)
