"""Unittest module for media downloader."""

import asyncio
import os
import platform
import queue
import sys
import tempfile
import time
import unittest
from datetime import datetime
from typing import List

import mock
import pyrogram

from media_downloader import (
    _can_download,
    _check_config,
    _cleanup_stale_temp_files,
    _get_media_meta,
    _is_exist,
    app,
    download_all_chat,
    download_media,
    main,
    save_msg_to_file,
)
from module.app import Application, ChatDownloadConfig, DownloadStatus, TaskNode
from module.cloud_drive import CloudDriveConfig
from module.pyrogram_extension import reset_download_cache
from module.pyrogram_guard import DownloadIncomplete

from .test_common import (
    Chat,
    MockAudio,
    MockDocument,
    MockMessage,
    MockPhoto,
    MockVideo,
    MockVideoNote,
    MockVoice,
    get_extension,
    platform_generic_path,
)

MOCK_DIR: str = "/root/project"
if platform.system() == "Windows":
    MOCK_DIR = "\\root\\project"
MOCK_CONF = {
    "api_id": 123,
    "api_hash": "hasw5Tgawsuj67",
    "chat": [{"chat_id": 8654123, "last_read_message_id": 0, "ids_to_retry": [1, 2]}],
    "media_types": ["audio", "voice", "document", "photo", "video", "video_note"],
    "file_formats": {"audio": ["all"], "voice": ["all"], "video": ["all"]},
    "save_path": MOCK_DIR,
    "file_name_prefix": ["message_id", "caption", "file_name"],
}

event_str = "asyncio.AbstractEventLoop.run_forever"
if sys.version_info > (3, 8):
    event_str = "asyncio.ProactorEventLoop.run_forever"


def os_remove(_: str):
    pass


def is_exist(file: str):
    if os.path.basename(file).find("313 - sucess_exist_down.mp4") != -1:
        return True
    elif os.path.basename(file).find("422 - exception.mov") != -1:
        raise Exception
    return False


def os_get_file_size(file: str) -> int:
    if os.path.basename(file).find("311 - failed_down.mp4") != -1:
        return 0
    elif os.path.basename(file).find("312 - sucess_down.mp4") != -1:
        return 1024
    elif os.path.basename(file).find("313 - sucess_exist_down.mp4") != -1:
        return 1024
    return 0


def rest_app(conf: dict):
    config_test = os.path.join(os.path.abspath("."), "config_test.yaml")
    data_test = os.path.join(os.path.abspath("."), "data_test.yaml")
    if os.path.exists(config_test):
        os.remove(config_test)
    if os.path.exists(data_test):
        os.remove(data_test)
    app.total_download_task = 0
    app.is_running = True
    app.chat_download_config: dict = {}
    # app.already_download_ids_set = set()
    app.save_path = os.path.abspath(".")
    app.api_id: str = ""
    app.api_hash: str = ""
    app.media_types: List[str] = []
    app.file_formats: dict = {}
    app.proxy: dict = {}
    app.restart_program = False
    app.config: dict = {}
    app.app_data: dict = {}
    app.file_path_prefix: List[str] = ["chat_title", "media_datetime"]
    app.file_name_prefix: List[str] = ["message_id", "file_name"]
    app.file_name_prefix_split: str = " - "
    app.log_file_path = os.path.join(os.path.abspath("."), "log")
    app.cloud_drive_config = CloudDriveConfig()
    app.hide_file_name = False
    app.caption_name_dict: dict = {}
    app.max_concurrent_transmissions: int = 1
    app.web_host: str = "localhost"
    app.web_port: int = 5000
    app.config_file = "config_test.yaml"
    app.app_data_file = "data_test.yaml"
    app.config = conf
    app.assign_config(conf)
    app.assign_app_data(conf)


def raise_keyboard_interrupt():
    raise KeyboardInterrupt


async def new_upload_telegram_chat(
    client: pyrogram.Client,
    upload_user: pyrogram.Client,
    app: Application,
    node: TaskNode,
    message: pyrogram.types.Message,
    download_status: DownloadStatus,
    file_name: str = None,
):
    pass


def raise_exception():
    raise Exception


def load_config():
    raise ValueError("error load config")


class MyQueue:
    def __init__(self, queue_list_obj):
        self._queue = queue.Queue()
        for item in queue_list_obj:
            self._queue.put(item)

    async def get(self):
        if self._queue.empty():
            raise Exception
        return self._queue.get()


class MockEventLoop:
    def __init__(self):
        pass

    def run_until_complete(self, *args, **kwargs):
        return {"api_id": 1, "api_hash": "asdf", "ids_to_retry": [1, 2, 3]}


class MockAsync:
    def __init__(self):
        pass

    def get_event_loop(self):
        return MockEventLoop()


async def async_get_media_meta(chat_id, message, message_media, _type):
    result = await _get_media_meta(chat_id, message, message_media, _type)
    return result


async def async_download_media(
    client, message, media_types, file_formats, chat_id=-123
):
    node = TaskNode(chat_id=chat_id)
    return await download_media(client, message, media_types, file_formats, node)


def mock_move_to_download_path(temp_download_path: str, download_path: str):
    pass


def mock_check_download_finish(media_size: int, download_path: str, ui_file_name: str):
    pass


async def new_fetch_message(client: pyrogram.Client, message: pyrogram.types.Message):
    return message


async def get_chat_history(client, *args, **kwargs):
    items = [
        MockMessage(
            id=1213,
            media=True,
            voice=MockVoice(
                mime_type="audio/ogg",
                date=datetime(2019, 7, 25, 14, 53, 50),
            ),
        ),
        MockMessage(
            id=1214,
            media=False,
            text="test message 1",
        ),
        MockMessage(
            id=1215,
            media=False,
            text="test message 2",
        ),
        MockMessage(
            id=1216,
            media=False,
            text="test message 3",
        ),
    ]
    for item in items:
        yield item


class MockClient:
    def __init__(self, *args, **kwargs):
        pass

    def __aiter__(self):
        return self

    async def start(self):
        pass

    async def stop(self):
        pass

    async def get_messages(self, *args, **kwargs):
        if kwargs["message_ids"] == 7:
            return MockMessage(
                id=7,
                media=True,
                chat_id=123456,
                chat_title="123456",
                date=datetime.now(),
                video=MockVideo(
                    file_name="sample_video.mov",
                    mime_type="video/mov",
                ),
            )
        elif kwargs["message_ids"] == 8:
            return MockMessage(
                id=8,
                media=True,
                chat_id=234567,
                chat_title="234567",
                date=datetime.now(),
                video=MockVideo(
                    file_name="sample_video.mov",
                    mime_type="video/mov",
                ),
            )
        elif kwargs["message_ids"] == [1, 2]:
            return [
                MockMessage(
                    id=1,
                    media=True,
                    chat_id=234568,
                    chat_title="234568",
                    date=datetime.now(),
                    video=MockVideo(
                        file_name="sample_video.mov",
                        mime_type="video/mov",
                    ),
                ),
                MockMessage(
                    id=2,
                    media=True,
                    chat_id=234568,
                    chat_title="234568",
                    date=datetime.now(),
                    video=MockVideo(
                        file_name="sample_video2.mov",
                        mime_type="video/mov",
                    ),
                ),
            ]
        elif kwargs["message_ids"] == 313:
            return MockMessage(
                id=313,
                media=True,
                video=MockVideo(
                    file_name="sucess_exist_down.mp4",
                    mime_type="video/mp4",
                    file_size=1024,
                ),
            )
        elif kwargs["message_ids"] == 312:
            return MockMessage(
                id=312,
                media=True,
                video=MockVideo(
                    file_name="sucess_down.mp4",
                    mime_type="video/mp4",
                    file_size=1024,
                ),
            )
        elif kwargs["message_ids"] == 311:
            return MockMessage(
                id=311,
                media=True,
                video=MockVideo(
                    file_name="failed_down.mp4",
                    mime_type="video/mp4",
                    file_size=1024,
                ),
            )
        return []

    async def download_media(self, *args, **kwargs):
        mock_message = args[0]
        if mock_message.id in [7, 8]:
            raise pyrogram.errors.exceptions.bad_request_400.BadRequest
        elif mock_message.id == 9:
            raise pyrogram.errors.exceptions.unauthorized_401.Unauthorized
        elif mock_message.id == 11:
            raise TypeError
        elif mock_message.id == 420:
            raise pyrogram.errors.exceptions.flood_420.FloodWait(value=420)
        elif mock_message.id == 421:
            raise Exception
        elif mock_message.id == 423:
            # A stream that the fork silently ended after a [-500 TIMEOUT].
            raise DownloadIncomplete(
                0,
                1024,
                cause=pyrogram.errors.exceptions.internal_server_error_500.Timeout(),
            )
        return kwargs["file_name"]

    async def edit_message_text(self, *args, **kwargs):
        return True


@mock.patch("media_downloader.get_extension", new=get_extension)
@mock.patch("module.pyrogram_extension.get_extension", new=get_extension)
@mock.patch("media_downloader.fetch_message", new=new_fetch_message)
@mock.patch("media_downloader.get_chat_history_v2", new=get_chat_history)
@mock.patch("media_downloader.RETRY_TIME_OUT", new=0)
class MediaDownloaderTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Python 3.12+ raises when get_event_loop() finds no current loop.
        try:
            cls.loop = asyncio.get_event_loop()
        except RuntimeError:
            cls.loop = asyncio.new_event_loop()
            asyncio.set_event_loop(cls.loop)
        rest_app(MOCK_CONF)

    # @mock.patch("media_downloader.app.save_path", new=MOCK_DIR)
    def test_get_media_meta(self):
        rest_app(MOCK_CONF)
        app.save_path = MOCK_DIR
        # Test Voice notes
        message = MockMessage(
            id=1,
            media=True,
            chat_title="test1",
            date=datetime(2019, 7, 25, 14, 53, 50),
            voice=MockVoice(
                mime_type="audio/ogg",
                date=datetime(2019, 7, 25, 14, 53, 50),
            ),
        )
        result = self.loop.run_until_complete(
            async_get_media_meta(-123, message, message.voice, "voice")
        )

        self.assertEqual(
            (
                platform_generic_path(
                    "/root/project/test1/2019_07/1 - voice_2019-07-25T14_53_50.ogg"
                ),
                platform_generic_path(
                    os.path.join(
                        app.temp_save_path, "test1/1 - voice_2019-07-25T14_53_50.ogg"
                    )
                ),
                "ogg",
            ),
            result,
        )

        # Test photos
        message = MockMessage(
            id=2,
            media=True,
            date=datetime(2019, 8, 5, 14, 35, 12),
            chat_title="test2",
            photo=MockPhoto(
                date=datetime(2019, 8, 5, 14, 35, 12), file_unique_id="ADAVKJYIFV"
            ),
        )
        result = self.loop.run_until_complete(
            async_get_media_meta(-123, message, message.photo, "photo")
        )
        self.assertEqual(
            (
                platform_generic_path("/root/project/test2/2019_08/2 - ADAVKJYIFV.jpg"),
                platform_generic_path(
                    os.path.join(app.temp_save_path, "test2/2 - ADAVKJYIFV.jpg")
                ),
                None,
            ),
            result,
        )

        message = MockMessage(
            id=2,
            media=True,
            date=datetime(2019, 8, 5, 14, 35, 12),
            chat_title="test2",
            media_group_id="AAA213213",
            caption="#home #book",
            photo=MockPhoto(
                date=datetime(2019, 8, 5, 14, 35, 12), file_unique_id="ADAVKJYIFV"
            ),
        )
        result = self.loop.run_until_complete(
            async_get_media_meta(-123, message, message.photo, "photo")
        )
        self.assertEqual(
            (
                platform_generic_path(
                    "/root/project/test2/2019_08/2 - #home #book - ADAVKJYIFV.jpg"
                ),
                platform_generic_path(
                    os.path.join(
                        app.temp_save_path, "test2/2 - #home #book - ADAVKJYIFV.jpg"
                    )
                ),
                None,
            ),
            result,
        )

        # Test Documents
        message = MockMessage(
            id=3,
            media=True,
            chat_title="test2",
            document=MockDocument(
                file_name="sample_document.pdf",
                mime_type="application/pdf",
            ),
        )
        result = self.loop.run_until_complete(
            async_get_media_meta(-123, message, message.document, "document")
        )
        self.assertEqual(
            (
                platform_generic_path("/root/project/test2/0/3 - sample_document.pdf"),
                platform_generic_path(
                    os.path.join(app.temp_save_path, "test2/3 - sample_document.pdf")
                ),
                "pdf",
            ),
            result,
        )

        before_file_name_prefix_split = app.file_name_prefix_split
        app.file_name_prefix_split = "-"

        message = MockMessage(
            id=3,
            media=True,
            chat_title="test2",
            media_group_id="BBB213213",
            caption="#work",
            document=MockDocument(
                file_name="sample_document.pdf",
                mime_type="application/pdf",
            ),
        )
        result = self.loop.run_until_complete(
            async_get_media_meta(-123, message, message.document, "document")
        )
        self.assertEqual(
            (
                platform_generic_path(
                    "/root/project/test2/0/3-#work-sample_document.pdf"
                ),
                platform_generic_path(
                    os.path.join(
                        app.temp_save_path, "test2/3-#work-sample_document.pdf"
                    )
                ),
                "pdf",
            ),
            result,
        )

        app.file_name_prefix_split = before_file_name_prefix_split
        # Test audio
        message = MockMessage(
            id=4,
            media=True,
            date=datetime(2021, 8, 5, 14, 35, 12),
            chat_title="test2",
            audio=MockAudio(
                file_name="sample_audio.mp3",
                mime_type="audio/mp3",
            ),
        )
        result = self.loop.run_until_complete(
            async_get_media_meta(-123, message, message.audio, "audio")
        )
        self.assertEqual(
            (
                platform_generic_path(
                    "/root/project/test2/2021_08/4 - sample_audio.mp3"
                ),
                platform_generic_path(
                    os.path.join(app.temp_save_path, "test2/4 - sample_audio.mp3")
                ),
                "mp3",
            ),
            result,
        )

        # Test Video 1
        message = MockMessage(
            id=5,
            media=True,
            date=datetime(2022, 8, 5, 14, 35, 12),
            chat_title="test2",
            video=MockVideo(
                mime_type="video/mp4",
            ),
        )
        result = self.loop.run_until_complete(
            async_get_media_meta(-123, message, message.video, "video")
        )
        self.assertEqual(
            (
                platform_generic_path("/root/project/test2/2022_08/5.mp4"),
                platform_generic_path(os.path.join(app.temp_save_path, "test2/5.mp4")),
                "mp4",
            ),
            result,
        )

        # Test Video 2
        message = MockMessage(
            id=5,
            media=True,
            date=datetime(2022, 8, 5, 14, 35, 12),
            chat_title="test2",
            video=MockVideo(
                file_name="test.mp4",
                mime_type="video/mp4",
            ),
        )
        result = self.loop.run_until_complete(
            async_get_media_meta(-123, message, message.video, "video")
        )
        self.assertEqual(
            (
                platform_generic_path("/root/project/test2/2022_08/5 - test.mp4"),
                platform_generic_path(
                    os.path.join(app.temp_save_path, "test2/5 - test.mp4")
                ),
                "mp4",
            ),
            result,
        )

        # Test Video 3: not exist chat_title
        message = MockMessage(
            id=5,
            media=True,
            dis_chat=True,
            date=datetime(2022, 8, 5, 14, 35, 12),
            video=MockVideo(
                file_name="test.mp4",
                mime_type="video/mp4",
            ),
        )
        result = self.loop.run_until_complete(
            async_get_media_meta(-123, message, message.video, "video")
        )

        self.assertEqual(
            (
                platform_generic_path("/root/project/-123/2022_08/5 - test.mp4"),
                platform_generic_path(
                    os.path.join(app.temp_save_path, "-123/5 - test.mp4")
                ),
                "mp4",
            ),
            result,
        )

        # Test VideoNote
        message = MockMessage(
            id=6,
            media=True,
            date=datetime(2019, 7, 25, 14, 53, 50),
            chat_title="test2",
            video_note=MockVideoNote(
                mime_type="video/mp4",
                date=datetime(2019, 7, 25, 14, 53, 50),
            ),
        )
        result = self.loop.run_until_complete(
            async_get_media_meta(-123, message, message.video_note, "video_note")
        )
        self.assertEqual(
            (
                platform_generic_path(
                    "/root/project/test2/2019_07/6 - video_note_2019-07-25T14_53_50.mp4"
                ),
                platform_generic_path(
                    os.path.join(
                        app.temp_save_path,
                        "test2/6 - video_note_2019-07-25T14_53_50.mp4",
                    )
                ),
                "mp4",
            ),
            result,
        )

    @mock.patch("media_downloader.app.save_path", new=MOCK_DIR)
    @mock.patch("media_downloader.asyncio.sleep", return_value=None)
    @mock.patch("media_downloader.logger")
    @mock.patch("media_downloader._is_exist", new=is_exist)
    @mock.patch(
        "media_downloader._move_to_download_path", new=mock_move_to_download_path
    )
    @mock.patch(
        "media_downloader._check_download_finish", new=mock_check_download_finish
    )
    def test_download_media(self, mock_logger, patch_sleep):
        reset_download_cache()
        rest_app(MOCK_CONF)
        client = MockClient()
        app.hide_file_name = True
        message = MockMessage(
            id=5,
            media=True,
            video=MockVideo(
                file_name="sample_video.mp4",
                mime_type="video/mp4",
            ),
        )
        result = self.loop.run_until_complete(
            async_download_media(
                client, message, ["video", "photo"], {"video": ["mp4"]}, -123
            )
        )
        self.assertEqual(
            (
                DownloadStatus.SuccessDownload,
                platform_generic_path("/root/project/-123/0/5 - sample_video.mp4"),
            ),
            result,
        )

        message = MockMessage(
            id=6,
            media=True,
            video=MockVideo(
                file_name="sample_video.mov",
                mime_type="video/mov",
            ),
        )
        result = self.loop.run_until_complete(
            async_download_media(
                client, message, ["video", "photo"], {"video": ["all"]}
            )
        )
        self.assertEqual(
            (
                DownloadStatus.SuccessDownload,
                platform_generic_path("/root/project/-123/0/6 - sample_video.mov"),
            ),
            result,
        )

        # Test re-fetch message success
        message = MockMessage(
            id=7,
            media=True,
            video=MockVideo(
                file_name="sample_video.mov",
                mime_type="video/mov",
            ),
        )
        result = self.loop.run_until_complete(
            async_download_media(
                client, message, ["video", "photo"], {"video": ["all"]}
            )
        )
        self.assertEqual((DownloadStatus.FailedDownload, None), result)
        mock_logger.warning.assert_called_with(
            "Message[7]: file reference expired, refetching..."
        )

        # Test re-fetch message failure
        message = MockMessage(
            id=8,
            media=True,
            video=MockVideo(
                file_name="sample_video.mov",
                mime_type="video/mov",
            ),
        )
        result = self.loop.run_until_complete(
            async_download_media(
                client, message, ["video", "photo"], {"video": ["all"]}
            )
        )
        self.assertEqual((DownloadStatus.FailedDownload, None), result)
        mock_logger.error.assert_called_with(
            "Message[8]: file reference expired for 3 retries, download skipped."
        )

        # Test other exception
        message = MockMessage(
            id=9,
            media=True,
            video=MockVideo(
                file_name="sample_video.mov",
                mime_type="video/mov",
            ),
        )
        result = self.loop.run_until_complete(
            async_download_media(
                client, message, ["video", "photo"], {"video": ["all"]}
            )
        )
        self.assertEqual((DownloadStatus.FailedDownload, None), result)

        # Check no media
        message = MockMessage(
            id=10,
            media=None,
        )
        result = self.loop.run_until_complete(
            async_download_media(
                client, message, ["video", "photo"], {"video": ["all"]}
            )
        )
        self.assertEqual((DownloadStatus.SkipDownload, None), result)

        # Test timeout
        message = MockMessage(
            id=11,
            media=True,
            video=MockVideo(
                file_name="sample_video.mov",
                mime_type="video/mov",
            ),
        )
        result = self.loop.run_until_complete(
            async_download_media(
                client, message, ["video", "photo"], {"video": ["all"]}
            )
        )
        self.assertEqual((DownloadStatus.FailedDownload, None), result)
        mock_logger.error.assert_called_with(
            "Message[11]: Timing out after 3 reties, download skipped."
        )

        # Test file name with out suffix
        message = MockMessage(
            id=12,
            media=True,
            video=MockVideo(
                file_name="sample_video",
                mime_type="video/mp4",
            ),
        )
        result = self.loop.run_until_complete(
            async_download_media(
                client, message, ["video", "photo"], {"video": ["all"]}
            )
        )
        self.assertEqual(
            (
                DownloadStatus.SuccessDownload,
                platform_generic_path("/root/project/-123/0/12 - sample_video.mp4"),
            ),
            result,
        )

        # Test FloodWait 420
        message = MockMessage(
            id=420,
            media=True,
            video=MockVideo(
                file_name="sample_video.mov",
                mime_type="video/mov",
            ),
        )
        result = self.loop.run_until_complete(
            async_download_media(
                client, message, ["video", "photo"], {"video": ["all"]}
            )
        )
        self.assertEqual((DownloadStatus.FailedDownload, None), result)
        mock_logger.warning.assert_called_with(
            "Message[420]: Telegram 限速 (FloodWait)，等待 420 秒后继续"
        )

        # Test other Exception
        message = MockMessage(
            id=421,
            media=True,
            video=MockVideo(
                file_name="sample_video.mov",
                mime_type="video/mov",
            ),
        )
        result = self.loop.run_until_complete(
            async_download_media(
                client, message, ["video", "photo"], {"video": ["all"]}
            )
        )
        self.assertEqual((DownloadStatus.FailedDownload, None), result)

        # Test other Exception
        message = MockMessage(
            id=422,
            media=True,
            video=MockVideo(
                file_name="422 - exception.mov",
                mime_type="video/mov",
            ),
        )
        result = self.loop.run_until_complete(
            async_download_media(
                client, message, ["video", "photo"], {"video": ["all"]}
            )
        )
        self.assertEqual((DownloadStatus.FailedDownload, None), result)

    @mock.patch("media_downloader.app.save_path", new=MOCK_DIR)
    @mock.patch("media_downloader.asyncio.sleep", return_value=None)
    @mock.patch("media_downloader.logger")
    @mock.patch("media_downloader._is_exist", new=is_exist)
    def test_download_media_network_timeout_reason(self, mock_logger, patch_sleep):
        """A swallowed [-500 TIMEOUT] must surface the real cause and a hint."""
        reset_download_cache()
        rest_app(MOCK_CONF)
        client = MockClient()
        message = MockMessage(
            id=423,
            media=True,
            video=MockVideo(
                file_name="timeout.mp4",
                mime_type="video/mp4",
                file_size=1024,
            ),
        )
        result = self.loop.run_until_complete(
            async_download_media(
                client, message, ["video", "photo"], {"video": ["all"]}
            )
        )
        self.assertEqual((DownloadStatus.FailedDownload, None), result)

        cause = pyrogram.errors.exceptions.internal_server_error_500.Timeout()
        reason = (
            f"only received 0 of 1024 bytes (Timeout: {cause}); "
            "download failed due to network timeout"
        )
        mock_logger.error.assert_called_with(
            f"Message[423]: {reason}; "
            "download incomplete after 3 retries, download skipped."
        )

    @mock.patch("media_downloader.HookClient", new=MockClient)
    @mock.patch("media_downloader.asyncio.Queue.put")
    def test_download_task(self, moc_put):
        rest_app(MOCK_CONF)
        client = MockClient()
        app.chat_download_config[8654123].download_filter = "id != 1213"
        self.loop.run_until_complete(download_all_chat(client))
        moc_put.assert_called()

    def test_can_download(self):
        file_formats = {
            "audio": ["mp3"],
            "video": ["mp4"],
            "document": ["all"],
        }
        result = _can_download("audio", file_formats, "mp3")
        self.assertEqual(result, True)

        result1 = _can_download("audio", file_formats, "ogg")
        self.assertEqual(result1, False)

        result2 = _can_download("document", file_formats, "pdf")
        self.assertEqual(result2, True)

        result3 = _can_download("document", file_formats, "epub")
        self.assertEqual(result3, True)

        # A string (the old config form wrote "['all']") must not filter
        # everything out, and a missing key must fall back to allow-all.
        self.assertEqual(_can_download("video", {"video": "['all']"}, "mp4"), True)
        self.assertEqual(_can_download("video", {}, "mp4"), True)
        self.assertEqual(_can_download("video", {"video": []}, "mp4"), True)
        self.assertEqual(_can_download("video", {"video": ["mp4"]}, "mkv"), False)

        # The configured value is an extension ("mov", "docx") while the mime
        # type only exposes the subtype ("quicktime", the long vendor string).
        # Both spellings must match, otherwise every such file is skipped.
        self.assertEqual(
            _can_download("audio", {"audio": ["mp3"]}, ["mp3", "mpeg"]), True
        )
        self.assertEqual(
            _can_download("audio", {"audio": ["mp3"]}, ["flac", "x-flac"]), False
        )
        self.assertEqual(
            _can_download(
                "document",
                {"document": ["docx"]},
                ["docx", "vnd.openxmlformats-officedocument.wordprocessingml.document"],
            ),
            True,
        )

    def test_is_exist(self):
        this_dir = os.path.dirname(os.path.abspath(__file__))
        result = _is_exist(os.path.join(this_dir, "__init__.py"))
        self.assertEqual(result, True)

        result1 = _is_exist(os.path.join(this_dir, "init.py"))
        self.assertEqual(result1, False)

        result2 = _is_exist(this_dir)
        self.assertEqual(result2, False)

    @mock.patch("media_downloader.os.makedirs")
    @mock.patch("builtins.open", new_callable=mock.mock_open)
    def test_save_msg_to_file(self, mock_open, mock_makedirs):
        rest_app(MOCK_CONF)
        app.enable_download_txt = True
        app.temp_save_path = "/tmp"
        app.date_format = "%Y_%m"

        message = MockMessage(
            id=123,
            dis_chat=True,
            chat=Chat(chat_id=456, chat_title="Test Chat"),
            date=datetime(2023, 5, 15, 10, 30, 0),
            text="This is a test message",
        )

        expected_file_path = platform_generic_path(
            "/root/project/Test Chat/2023_05/123.txt"
        )

        result = self.loop.run_until_complete(save_msg_to_file(app, 456, message))

        self.assertEqual(result, (DownloadStatus.SuccessDownload, expected_file_path))
        mock_makedirs.assert_called_once_with(
            os.path.dirname(expected_file_path), exist_ok=True
        )
        mock_open.assert_called_once_with(expected_file_path, "w", encoding="utf-8")
        mock_open().write.assert_called_once_with("This is a test message")

    @mock.patch("media_downloader.RETRY_TIME_OUT", new=0)
    @mock.patch("media_downloader.os.path.getsize", new=os_get_file_size)
    @mock.patch("media_downloader.os.remove", new=os_remove)
    @mock.patch("media_downloader._is_exist", new=is_exist)
    @mock.patch(
        "media_downloader._move_to_download_path", new=mock_move_to_download_path
    )
    def test_issues_311(self):
        # see https://github.com/Dineshkarthik/telegram_media_downloader/issues/311
        rest_app(MOCK_CONF)

        client = MockClient()
        # 1. test `TimeOutError`
        message = MockMessage(
            id=311,
            media=True,
            video=MockVideo(
                file_name="failed_down.mp4",
                mime_type="video/mp4",
                file_size=1024,
            ),
        )

        media_size = getattr(message.video, "file_size")
        self.assertEqual(media_size, 1024)

        res = self.loop.run_until_complete(
            async_download_media(
                client, message, ["video", "photo"], {"video": ["mp4"]}
            )
        )
        self.assertEqual(res, (DownloadStatus.FailedDownload, None))

        # 2. test sucess download
        rest_app(MOCK_CONF)
        message = MockMessage(
            id=312,
            media=True,
            video=MockVideo(
                file_name="sucess_down.mp4",
                mime_type="video/mp4",
                file_size=1024,
            ),
        )

        res = self.loop.run_until_complete(
            async_download_media(
                client, message, ["video", "photo"], {"video": ["mp4"]}
            )
        )

        self.assertEqual(
            res,
            (
                DownloadStatus.SuccessDownload,
                platform_generic_path("/root/project/-123/0/312 - sucess_down.mp4"),
            ),
        )

        rest_app(MOCK_CONF)
        # 3. test already download
        message = MockMessage(
            id=313,
            media=True,
            video=MockVideo(
                file_name="sucess_exist_down.mp4",
                mime_type="video/mp4",
                file_size=1024,
            ),
        )

        res = self.loop.run_until_complete(
            async_download_media(
                client, message, ["video", "photo"], {"video": ["mp4"]}
            )
        )

        self.assertEqual(res, (DownloadStatus.SkipDownload, None))

    @mock.patch("media_downloader.RETRY_TIME_OUT", new=0)
    @mock.patch("media_downloader.os.path.getsize", new=lambda _: 512)
    @mock.patch("media_downloader.fetch_message", new=new_fetch_message)
    @mock.patch(
        "media_downloader._check_download_finish", new=mock_check_download_finish
    )
    @mock.patch("media_downloader._is_exist", new=lambda _: True)
    @mock.patch(
        "media_downloader._move_to_download_path", new=mock_move_to_download_path
    )
    def test_truncated_leftover_is_downloaded_again(self):
        """A leftover file of the wrong size is a partial download, not a skip.

        v2.9.0 accepted truncated `get_file` streams, so a file on disk can be
        shorter than Telegram's metadata.  Treating any non-empty file as
        "already downloaded" kept it forever and reported a skip.
        """
        rest_app(MOCK_CONF)
        client = MockClient()

        message = MockMessage(
            id=314,
            media=True,
            video=MockVideo(
                file_name="truncated_down.mp4",
                mime_type="video/mp4",
                file_size=1024,
            ),
        )

        res = self.loop.run_until_complete(
            async_download_media(
                client, message, ["video", "photo"], {"video": ["mp4"]}
            )
        )

        self.assertEqual(res[0], DownloadStatus.SuccessDownload)

    @mock.patch("media_downloader.RETRY_TIME_OUT", new=0)
    @mock.patch("media_downloader.os.path.getsize", new=lambda _: 0)
    @mock.patch("media_downloader.fetch_message", new=new_fetch_message)
    @mock.patch(
        "media_downloader._check_download_finish", new=mock_check_download_finish
    )
    @mock.patch("media_downloader._is_exist", new=lambda _: False)
    @mock.patch(
        "media_downloader._move_to_download_path", new=mock_move_to_download_path
    )
    def test_file_formats_match_extension_not_only_mime_subtype(self):
        """`file_formats: video: [mov]` must accept a ``video/quicktime`` file."""
        rest_app(MOCK_CONF)
        client = MockClient()

        message = MockMessage(
            id=315,
            media=True,
            video=MockVideo(
                file_name="clip.mov",
                mime_type="video/quicktime",
                file_size=1024,
            ),
        )

        res = self.loop.run_until_complete(
            async_download_media(client, message, ["video"], {"video": ["mov"]})
        )

        self.assertEqual(res[0], DownloadStatus.SuccessDownload)

    @mock.patch("media_downloader.HookClient", new=MockClient)
    @mock.patch("media_downloader.RETRY_TIME_OUT", new=1)
    @mock.patch("media_downloader.logger")
    def test_main_with_bot(self, mock_logger):
        rest_app(MOCK_CONF)

        main()

        mock_logger.success.assert_called_with(
            "Updated last read message_id to config file,total download 0, total upload file 0"
        )

    @mock.patch("media_downloader.app.pre_run", new=raise_keyboard_interrupt)
    @mock.patch("media_downloader.HookClient", new=MockClient)
    @mock.patch("media_downloader.RETRY_TIME_OUT", new=1)
    @mock.patch("media_downloader.logger")
    def test_keyboard_interrupt(self, mock_logger):
        rest_app(MOCK_CONF)

        main()

        mock_logger.info.assert_any_call("KeyboardInterrupt")
        mock_logger.success.assert_called_with(
            "Updated last read message_id to config file,total download 0, total upload file 0"
        )

    @mock.patch("media_downloader.app.pre_run", new=raise_exception)
    @mock.patch("media_downloader.HookClient", new=MockClient)
    @mock.patch("media_downloader.RETRY_TIME_OUT", new=1)
    @mock.patch("media_downloader.logger")
    def test_other_exception(self, mock_logger):
        rest_app(MOCK_CONF)

        main()

        mock_logger.success.assert_called_with(
            "Updated last read message_id to config file,total download 0, total upload file 0"
        )

    @mock.patch("media_downloader._load_config", new=load_config)
    @mock.patch("media_downloader.logger")
    def test_check_config(self, mock_logger):
        _check_config()
        mock_logger.exception.assert_called_with("load config error: error load config")

    def test_check_config_suc(self):
        app.update_config()
        self.assertEqual(_check_config(), True)

    # @mock.patch(
    #     "media_downloader.queue",
    #     new=MyQueue(
    #         [
    #             (
    #                 MockMessage(
    #                     id=312,
    #                     media=True,
    #                     chat_id=8654123,
    #                     chat_title="8654123",
    #                     video=MockVideo(
    #                         file_name="sucess_down.mp4",
    #                         mime_type="video/mp4",
    #                         file_size=1024,
    #                     ),
    #                 ),
    #                 TaskNode(chat_id=8654123, upload_telegram_chat_id=123456),
    #             ),
    #             (
    #                 MockMessage(
    #                     id=333,
    #                     media=True,
    #                     chat_id=8654123,
    #                     chat_title="8654123",
    #                     text="123",
    #                 ),
    #                 TaskNode(chat_id=8654123, upload_telegram_chat_id=123456),
    #             ),
    #         ]
    #     ),
    # )
    # @mock.patch("media_downloader.app.set_download_id", new=new_set_download_id)
    # @mock.patch("media_downloader.upload_telegram_chat", new=new_upload_telegram_chat)
    # @mock.patch("media_downloader.os.remove")
    # @mock.patch(
    #     "media_downloader._move_to_download_path", new=mock_move_to_download_path
    # )
    # @mock.patch("media_downloader.os.path.getsize", new=os_get_file_size)
    # def test_upload_telegram_chat(self, mock_remove):
    #     rest_app(MOCK_CONF)
    #     client = MockClient()
    #     app.chat_download_config[8654123].last_read_message_id = 0
    #     self.loop.run_until_complete(worker(client))
    #     mock_remove.assert_called_with(
    #         platform_generic_path("/root/project/8654123/0/312 - sucess_down.mp4")
    #     )

    @classmethod
    def tearDownClass(cls):
        cls.loop.close()


class RetryFailedMessagesTestCase(unittest.IsolatedAsyncioTestCase):
    """The Web UI retry must work for text chat ids and unconfigured chats."""

    def _client(self, message):
        client = mock.Mock()
        client.get_messages = mock.AsyncMock(return_value=[message])
        return client

    async def test_retry_after_scan_counts_towards_one_shot_completion(self):
        import media_downloader as md

        chat = ChatDownloadConfig()
        chat.node = TaskNode(-100)
        chat.need_check = True
        chat.total_task = chat.node.total_task = chat.finish_task = 1
        message = MockMessage(id=5, chat_id=-100)
        with (
            mock.patch.object(md, "_retry_client", self._client(message)),
            mock.patch.object(md, "get_failed_downloads", return_value={-100: {5: {}}}),
            mock.patch.object(md, "mark_download_retried"),
            mock.patch.object(md, "queue", asyncio.Queue()),
            mock.patch.object(md.app, "chat_download_config", {-100: chat}),
            mock.patch.object(md.app, "bot_token", ""),
            mock.patch.object(md.app, "restart_program", False),
        ):
            self.assertEqual(await md.retry_failed_messages(-100, 5), (1, []))
            self.assertEqual(chat.total_task, 2)
            queued, node = md.queue.get_nowait()
            md.app.set_download_id(node, queued.id, DownloadStatus.FailedDownload)
            self.assertEqual(chat.finish_task, chat.total_task)
            await asyncio.wait_for(md.run_until_all_task_finish(), timeout=1)

    async def test_retry_with_text_chat_id_and_temporary_node(self):
        import media_downloader as md

        message = mock.Mock()
        message.empty = False
        message.id = 5
        failed = {-100: {5: {"file_name": "", "time": 1, "reason": ""}}}

        with (
            mock.patch.object(md, "_retry_client", self._client(message)),
            mock.patch.object(md, "get_failed_downloads", return_value=failed),
            mock.patch.object(md.app, "chat_download_config", {}),
            mock.patch.object(
                md, "add_download_task", new=mock.AsyncMock(return_value=True)
            ),
            mock.patch.object(md, "mark_download_retried") as marked,
        ):
            retried, reasons = await md.retry_failed_messages("-100", 5)

        self.assertEqual(retried, 1)
        self.assertEqual(reasons, [])
        marked.assert_called_once_with(-100, 5)

    async def test_retry_reports_an_inaccessible_message(self):
        import media_downloader as md

        message = mock.Mock()
        message.empty = True
        failed = {-100: {9: {"file_name": "", "time": 1, "reason": ""}}}

        with (
            mock.patch.object(md, "_retry_client", self._client(message)),
            mock.patch.object(md, "get_failed_downloads", return_value=failed),
            mock.patch.object(md.app, "chat_download_config", {}),
            mock.patch.object(
                md, "add_download_task", new=mock.AsyncMock(return_value=True)
            ),
        ):
            retried, reasons = await md.retry_failed_messages(-100, 9)

        self.assertEqual(retried, 0)
        self.assertTrue(reasons)
        self.assertIn("不可访问", reasons[0])

    async def test_retry_reports_missing_failed_record(self):
        import media_downloader as md

        with (
            mock.patch.object(md, "_retry_client", mock.Mock()),
            mock.patch.object(md, "get_failed_downloads", return_value={}),
        ):
            retried, reasons = await md.retry_failed_messages(-100, 9)

        self.assertEqual(retried, 0)
        self.assertTrue(reasons)

    async def test_retry_fetches_messages_in_batches_of_200(self):
        # Telegram caps GetMessages at 200 ids per RPC call.
        import media_downloader as md

        batches = []

        async def get_messages(chat_id, message_ids):
            batches.append(len(message_ids))
            return [mock.Mock(empty=False, id=one_id) for one_id in message_ids]

        client = mock.Mock()
        client.get_messages = mock.AsyncMock(side_effect=get_messages)
        failed = {
            -100: {
                one_id: {"file_name": "", "time": 1, "reason": ""}
                for one_id in range(450)
            }
        }

        with (
            mock.patch.object(md, "_retry_client", client),
            mock.patch.object(md, "get_failed_downloads", return_value=failed),
            mock.patch.object(md.app, "chat_download_config", {}),
            mock.patch.object(
                md, "add_download_task", new=mock.AsyncMock(return_value=True)
            ),
            mock.patch.object(md, "mark_download_retried"),
        ):
            retried, reasons = await md.retry_failed_messages(-100)

        self.assertEqual(batches, [200, 200, 50])
        self.assertEqual(retried, 450)
        self.assertEqual(reasons, [])


class BulkLocalUploadTestCase(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        import media_downloader as md
        from module import download_stat as db, upload_dispatch, upload_stat

        self.md, self.db, self.stats = md, db, upload_stat
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = directory.name
        db.init_history_db(None)
        self.addCleanup(db.close_history_db)
        upload_stat.clear()
        self.addCleanup(upload_stat.clear)
        self.addCleanup(upload_dispatch.set_limit, upload_dispatch.get_limit())
        upload_dispatch.set_limit(2)
        self.dispatcher = upload_dispatch.UploadDispatcher()
        self.upload = mock.AsyncMock(return_value="uploaded")
        for patch in (
            mock.patch.object(md, "upload_dispatcher", self.dispatcher),
            mock.patch.object(
                md.app, "cloud_drive_config", CloudDriveConfig(enable_upload_file=True)
            ),
            mock.patch.object(md.app, "upload_file", self.upload),
        ):
            patch.start()
            self.addCleanup(patch.stop)

    def record(self, mid, name, state=None):
        path = os.path.join(self.root, name)
        with open(path, "wb") as stream:
            stream.write(b"content")
        self.db.mark_download_completed(-123, mid, path, 7, state)
        return path

    async def test_filtered_upload_across_pages_uses_limiter_and_skips_active(self):
        for mid in range(31):
            self.record(mid, f"片段%_{mid}.mp4")
        self.record(100, "片段%_uploaded.mp4", "uploaded")
        self.record(101, "片段%_exists.mp4", "exists")
        self.record(102, "片段-other.mp4")
        os.remove(self.record(103, "片段%_missing.mp4"))
        self.stats.try_start("-123", 0)
        release = asyncio.Event()
        started = asyncio.Event()

        async def hold(*args, **kwargs):
            if self.upload.await_count == 2:
                started.set()
            await release.wait()
            return "uploaded"

        self.upload.side_effect = hold
        result = await self.md.queue_local_uploads("片段%_")
        self.assertEqual(
            result, {"code": "1", "queued": 30, "active": 1, "missing": 1, "skipped": 0}
        )
        await asyncio.wait_for(started.wait(), timeout=3)
        again = await self.md.queue_local_uploads("片段%_")
        self.assertEqual(again["queued"], 0)
        self.assertEqual(again["active"], 31)
        self.assertEqual(self.upload.await_count, 2)
        self.assertFalse((await self.md.reupload_file(-123, 1))[0])
        release.set()
        await self.dispatcher.drain()
        self.assertEqual(self.upload.await_count, 30)
        self.assertEqual(self.stats.count(), 1)
        self.assertTrue(self.stats.is_uploading(-123, 0))
        local = self.db.query_completed_downloads(upload_state="local")
        self.assertEqual({row["id"] for row in local["rows"]}, {0, 102, 103})

    async def test_missing_or_changed_file_and_duplicate_paths(self):
        self.record(1, "same.mp4")
        self.record(2, "same.mp4")
        changed = self.record(3, "changed.mp4")
        with open(changed, "ab") as stream:
            stream.write(b"more")
        result = await self.md.queue_local_uploads()
        self.assertEqual(
            (result["queued"], result["skipped"], result["missing"]), (1, 1, 1)
        )
        await self.dispatcher.drain()
        self.upload.assert_awaited_once()

    async def test_queued_file_replaced_or_history_cleared(self):
        for clear in (False, True):
            path = self.record(1, "original.mp4")
            result = await self.md.queue_local_uploads()
            self.assertEqual(result["queued"], 1)
            if clear:
                self.db.clear_completed_downloads()
            else:
                with open(path, "wb") as stream:
                    stream.write(b"replacement")
            await self.dispatcher.drain()
            self.upload.assert_not_awaited()
            self.assertEqual(self.stats.count(), 0)

    async def test_cancel_before_start_releases_all_bulk_upload_slots(self):
        for mid in range(4):
            self.record(mid, f"{mid}.mp4")
        self.assertEqual((await self.md.queue_local_uploads())["queued"], 4)
        self.dispatcher.cancel_all()
        await self.dispatcher.drain()
        self.assertEqual(self.stats.count(), 0)
        self.upload.assert_not_awaited()

    async def test_disabled_rejected_and_failed_uploads_stay_retryable(self):
        path = self.record(1, "kept.mp4")
        with mock.patch.object(
            self.md.app.cloud_drive_config, "enable_upload_file", False
        ):
            self.assertEqual((await self.md.queue_local_uploads())["code"], "0")
        with mock.patch.object(self.dispatcher, "submit", return_value=False):
            self.assertEqual((await self.md.queue_local_uploads())["queued"], 0)
        self.assertEqual(self.stats.count(), 0)
        self.upload.return_value = None
        await self.md.queue_local_uploads()
        await self.dispatcher.drain()
        self.assertTrue(os.path.isfile(path))
        self.assertFalse(self.db.get_completed_download(-123, 1)["upload_success"])
        self.assertEqual(self.stats.count(), 0)


class ReuploadFileTestCase(unittest.IsolatedAsyncioTestCase):
    """Web UI "仅本地" rows can be uploaded again without touching Telegram."""

    async def test_reupload_requires_the_upload_target(self):
        import media_downloader as md

        with mock.patch.object(md.app.cloud_drive_config, "enable_upload_file", False):
            ok, reason = await md.reupload_file(-100, 9)

        self.assertFalse(ok)
        self.assertIn("未启用云盘上传", reason)

    async def test_reupload_reports_a_missing_record(self):
        import media_downloader as md

        with (
            mock.patch.object(md.app.cloud_drive_config, "enable_upload_file", True),
            mock.patch.object(md, "get_completed_download", return_value=None),
        ):
            ok, reason = await md.reupload_file(-100, 9)

        self.assertFalse(ok)
        self.assertIn("找不到这条完成记录", reason)

    async def test_reupload_reports_a_missing_local_file(self):
        import media_downloader as md

        record = {"file_name": "/nonexistent/definitely-missing.mp4"}
        with (
            mock.patch.object(md.app.cloud_drive_config, "enable_upload_file", True),
            mock.patch.object(md, "get_completed_download", return_value=record),
        ):
            ok, reason = await md.reupload_file(-100, 9)

        self.assertFalse(ok)
        self.assertIn("本地文件不存在", reason)

    async def test_reupload_updates_the_history_on_success(self):
        import media_downloader as md

        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as handle:
            file_path = handle.name
        try:
            with (
                mock.patch.object(
                    md.app.cloud_drive_config, "enable_upload_file", True
                ),
                mock.patch.object(
                    md,
                    "get_completed_download",
                    return_value={"file_name": file_path, "upload_state": None},
                ),
                mock.patch.object(
                    md.app, "upload_file", new=mock.AsyncMock(return_value="uploaded")
                ),
                mock.patch.object(md, "update_completed_upload_state") as updated,
            ):
                ok, state = await md.reupload_file(-100, 9)

            self.assertTrue(ok)
            self.assertEqual(state, "uploaded")
            updated.assert_called_once_with(-100, 9, "uploaded")
        finally:
            os.remove(file_path)

    async def test_reupload_rejects_when_already_uploading(self):
        import media_downloader as md
        from module import upload_stat

        upload_stat.clear()
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as handle:
            file_path = handle.name
        try:
            upload_stat.try_start(-100, 9, file_name=file_path)
            with (
                mock.patch.object(
                    md.app.cloud_drive_config, "enable_upload_file", True
                ),
                mock.patch.object(
                    md,
                    "get_completed_download",
                    return_value={"file_name": file_path, "upload_state": None},
                ),
                mock.patch.object(
                    md.app, "upload_file", new=mock.AsyncMock()
                ) as upload_mock,
            ):
                ok, reason = await md.reupload_file(-100, 9)

            self.assertFalse(ok)
            self.assertIn("正在上传中", reason)
            upload_mock.assert_not_awaited()
            self.assertTrue(upload_stat.is_uploading(-100, 9))
        finally:
            upload_stat.clear()
            os.remove(file_path)

    async def test_reupload_succeeds_with_hide_file_name_enabled(self):
        import media_downloader as md
        from module import download_stat, upload_stat

        upload_stat.clear()
        download_stat.close_history_db()
        download_stat.init_history_db(None)
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as handle:
            file_path = handle.name
        try:
            with download_stat._PROGRESS_LOCK:  # pylint: disable = W0212
                download_stat._download_result[-100] = {
                    15: {"down_byte": 10, "total_size": 10, "file_name": "****.mp4"}
                }
            download_stat.mark_download_completed(-100, 15, file_path, 10, None)

            with (
                mock.patch.object(md.app, "hide_file_name", True),
                mock.patch.object(
                    md.app.cloud_drive_config, "enable_upload_file", True
                ),
                mock.patch.object(
                    md.app, "upload_file", new=mock.AsyncMock(return_value="uploaded")
                ) as upload_mock,
            ):
                ok, state = await md.reupload_file(-100, 15)

            self.assertTrue(ok)
            self.assertEqual(state, "uploaded")
            upload_mock.assert_awaited_once()
            self.assertEqual(upload_mock.await_args.args[0], file_path)
        finally:
            upload_stat.clear()
            download_stat.close_history_db()
            os.remove(file_path)


class FloodErrorDescriptionTestCase(unittest.TestCase):
    """FLOOD_PREMIUM_WAIT must explain itself in the failed-task list."""

    def test_premium_flood_is_described_with_a_hint(self):
        import media_downloader as md

        error = pyrogram.errors.exceptions.flood_420.FloodPremiumWait(value=13)
        reason = md._describe_download_error(
            DownloadIncomplete(0, 1024, cause=error), error
        )

        self.assertIn("only received 0 of 1024 bytes", reason)
        self.assertIn("Telegram 限流", reason)

    def test_flood_wait_seconds(self):
        import media_downloader as md

        error = pyrogram.errors.exceptions.flood_420.FloodWait(value=7)
        self.assertEqual(md._flood_wait_seconds(error), 7.0)
        self.assertEqual(md._flood_wait_seconds(RuntimeError("boom")), 0.0)

    def test_cleanup_stale_temp_files(self):
        import media_downloader as md

        with tempfile.TemporaryDirectory() as tmp_dir:
            fresh = os.path.join(tmp_dir, "fresh.temp")
            stale = os.path.join(tmp_dir, "stale.temp")
            keep = os.path.join(tmp_dir, "keep.mp4")
            for path in (fresh, stale, keep):
                open(path, "wb").close()

            old_time = time.time() - md.STALE_TEMP_MAX_AGE - 10
            for path in (stale, keep):
                os.utime(path, (old_time, old_time))

            removed = _cleanup_stale_temp_files(tmp_dir)

            self.assertEqual(removed, 1)
            self.assertFalse(os.path.exists(stale))
            self.assertTrue(os.path.exists(fresh))
            self.assertTrue(os.path.exists(keep))

    def test_cleanup_stale_temp_files_handles_sidecars_and_orphans(self):
        import media_downloader as md

        with tempfile.TemporaryDirectory() as tmp_dir:
            fresh = os.path.join(tmp_dir, "fresh.temp")
            fresh_json = fresh + ".json"
            stale = os.path.join(tmp_dir, "stale.temp")
            stale_json = stale + ".json"
            orphan_json = os.path.join(tmp_dir, "orphan.temp.json")
            for path in (fresh, fresh_json, stale, stale_json, orphan_json):
                open(path, "wb").close()

            old_time = time.time() - md.STALE_TEMP_MAX_AGE - 10
            for path in (stale, stale_json):
                os.utime(path, (old_time, old_time))

            removed = _cleanup_stale_temp_files(tmp_dir)

            self.assertEqual(removed, 3)
            self.assertFalse(os.path.exists(stale))
            self.assertFalse(os.path.exists(stale_json))
            self.assertFalse(os.path.exists(orphan_json))
            self.assertTrue(os.path.exists(fresh))
            self.assertTrue(os.path.exists(fresh_json))

    def test_cleanup_removes_only_old_atomic_write_temp_files(self):
        import media_downloader as md

        with tempfile.TemporaryDirectory() as tmp_dir:
            fresh = os.path.join(tmp_dir, ".tgdl-tmp-fresh.tmp")
            stale = os.path.join(tmp_dir, ".tgdl-tmp-stale.tmp")
            # A similarly named file that is not ours must be left alone.
            other = os.path.join(tmp_dir, "keep.tmp")
            for path in (fresh, stale, other):
                open(path, "wb").close()

            old_time = time.time() - md.STALE_ATOMIC_TEMP_AGE - 10
            os.utime(stale, (old_time, old_time))

            removed = _cleanup_stale_temp_files(tmp_dir)

            self.assertEqual(removed, 1)
            self.assertFalse(os.path.exists(stale))
            self.assertTrue(os.path.exists(fresh))
            self.assertTrue(os.path.exists(other))


class RelativeSaveMsgAndRetryErrorTestCase(unittest.IsolatedAsyncioTestCase):
    async def test_save_msg_to_file_uses_relative_save_path_not_temp(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cwd = os.getcwd()
            os.chdir(tmpdir)
            try:
                rest_app(MOCK_CONF)
                app.save_path = "rel_downloads"
                app.temp_save_path = os.path.join(tmpdir, "temp_dir")
                app.date_format = "%Y_%m"
                message = MockMessage(
                    id=55,
                    dis_chat=True,
                    chat=Chat(chat_id=456, chat_title="RelChat"),
                    date=datetime(2024, 1, 2, 3, 4, 5),
                    text="hello relative",
                )
                status, saved_path = await save_msg_to_file(app, 456, message)
                self.assertEqual(status, DownloadStatus.SuccessDownload)
                self.assertNotIn("temp_dir", saved_path)
                self.assertTrue(os.path.isfile(saved_path))
                with open(saved_path, encoding="utf-8") as handle:
                    self.assertEqual(handle.read(), "hello relative")
            finally:
                os.chdir(cwd)

    async def test_download_media_records_last_error_on_flood_and_type_error(self):
        rest_app(MOCK_CONF)
        message = MockMessage(
            id=801,
            media=True,
            video=MockVideo(
                file_name="clip.mp4",
                mime_type="video/mp4",
                file_size=1024,
            ),
        )

        class FloodClient:
            async def download_media(self, *_args, **_kwargs):
                raise pyrogram.errors.exceptions.flood_420.FloodWait(value=5)

        class TypeErrClient:
            async def download_media(self, *_args, **_kwargs):
                raise TypeError("timeout")

        with (
            mock.patch("media_downloader.RETRY_TIME_OUT", 0),
            mock.patch("media_downloader.asyncio.sleep", new=mock.AsyncMock()),
            mock.patch("media_downloader._is_exist", return_value=False),
            mock.patch("media_downloader.fetch_message", new=new_fetch_message),
        ):
            node_flood = TaskNode(chat_id=-123)
            status_f, _ = await download_media(
                FloodClient(), message, ["video"], {"video": ["all"]}, node_flood
            )
            self.assertEqual(status_f, DownloadStatus.FailedDownload)
            self.assertIn(801, node_flood.last_error)
            self.assertIn("FloodWait", node_flood.last_error[801])

            node_type = TaskNode(chat_id=-123)
            status_t, _ = await download_media(
                TypeErrClient(), message, ["video"], {"video": ["all"]}, node_type
            )
            self.assertEqual(status_t, DownloadStatus.FailedDownload)
            self.assertIn(801, node_type.last_error)
            self.assertTrue(node_type.last_error[801])


class UnknownFileSizeTestCase(unittest.IsolatedAsyncioTestCase):
    """Media whose metadata carries no size must not be deleted as truncated.

    Some objects (photos without ``file_size``, older voice notes) report no
    size; comparing the finished file against ``0`` deleted it and recorded a
    failure, so those messages could never complete.
    """

    def _write(self, directory, name, payload=b"x" * 10):
        path = os.path.join(directory, name)
        with open(path, "wb") as handle:
            handle.write(payload)
        return path

    async def test_unknown_size_is_accepted(self):
        import media_downloader as md

        with tempfile.TemporaryDirectory() as tmp_dir:
            path = self._write(tmp_dir, "photo.bin")

            md._check_download_finish(0, path, "photo.bin")  # pylint: disable = W0212

            self.assertTrue(os.path.exists(path))

    async def test_declared_size_mismatch_is_still_removed(self):
        import media_downloader as md

        with tempfile.TemporaryDirectory() as tmp_dir:
            path = self._write(tmp_dir, "clip.bin")

            with self.assertRaises(DownloadIncomplete):
                md._check_download_finish(  # pylint: disable = W0212
                    11, path, "clip.bin"
                )

            self.assertFalse(os.path.exists(path))

    async def test_existing_file_with_unknown_size_is_skipped(self):
        rest_app(MOCK_CONF)
        client = MockClient()

        class NoSizeVideo:
            """A video object whose metadata carries no size (file_size is 0)."""

            file_name = "no size known.mp4"
            mime_type = "video/mp4"
            file_id = "VIDEO"
            file_size = 0
            width = 1920
            height = 1080
            duration = 1

        message = MockMessage(id=317, media=True, video=NoSizeVideo())

        with (
            mock.patch("media_downloader.os.path.getsize", new=lambda _: 512),
            mock.patch("media_downloader.fetch_message", new=new_fetch_message),
            mock.patch("media_downloader._is_exist", new=lambda _: True),
        ):
            res = await async_download_media(
                client, message, ["video"], {"video": ["all"]}
            )

        # Without a declared size the non-empty leftover counts as finished
        # instead of being downloaded again on every single run.
        self.assertEqual(res, (DownloadStatus.SkipDownload, None))


class ChatTitleCollisionTestCase(unittest.TestCase):
    """Two chats can share a title, and the media folder is named after it."""

    def setUp(self):
        import media_downloader as md

        self.md = md
        self._prefix = app.file_path_prefix
        md._seen_chat_titles.clear()  # pylint: disable = W0212
        md._warned_title_conflicts.clear()  # pylint: disable = W0212

    def tearDown(self):
        app.file_path_prefix = self._prefix

    def test_same_title_warns_once(self):
        with mock.patch.object(self.md, "logger") as log:
            self.md._note_chat_title(-1001, "同名频道")
            self.md._note_chat_title(-1002, "同名频道")
            self.md._note_chat_title(-1003, "同名频道")

        self.assertEqual(log.warning.call_count, 1)
        self.assertIn("同名频道", log.warning.call_args[0][0])

    def test_different_titles_do_not_warn(self):
        with mock.patch.object(self.md, "logger") as log:
            self.md._note_chat_title(-1001, "频道甲")
            self.md._note_chat_title(-1002, "频道乙")

        log.warning.assert_not_called()

    def test_no_warning_when_chat_id_is_part_of_the_path(self):
        app.file_path_prefix = ["chat_title", "chat_id"]
        with mock.patch.object(self.md, "logger") as log:
            self.md._note_chat_title(-1001, "同名频道")
            self.md._note_chat_title(-1002, "同名频道")

        log.warning.assert_not_called()
