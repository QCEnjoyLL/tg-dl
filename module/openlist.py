"""OpenList native uploads. A successful PUT only queues the cloud transfer."""

import asyncio
import hashlib
import inspect
import math
import os
import time
from datetime import timedelta
from pathlib import Path
from urllib.parse import quote

import httpx
from loguru import logger

from module import download_stat
from module.cloud_drive import CloudDrive, UPLOAD_EXISTS, UPLOAD_NEW
from module.config_form import validate_openlist
from utils.format import format_byte

POLL_SECONDS = 2
IDLE_SECONDS = 30 * 60
# OpenListTeam/tache State: errored (5) can still retry, failed (7) cannot.
_STAGES = {
    0: "等待网盘",
    1: "上传至网盘",
    3: "取消中",
    5: "等待重试",
    6: "处理中",
    8: "等待重试",
    9: "准备重试",
}


class OpenListError(Exception):
    """Safe for logs and the manual retry response."""


def _fingerprint(path):
    stat = os.stat(path)
    return (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns)


def _sha1(path):
    digest = hashlib.sha1(usedforsecurity=False)
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class _Progress:
    def __init__(self, callback, args, size):
        self.callback, self.args, self.size = callback, args, size
        self.stage = ""
        self.last = self.when = self.speed = 0

    async def report(self, stage, done=0):
        if not self.callback:
            return
        now = time.monotonic()
        if stage != self.stage or done < self.last:
            self.stage, self.last, self.when, self.speed = stage, done, now, 0
        elif done > self.last and now > self.when:
            self.speed = (done - self.last) / (now - self.when)
            self.last, self.when = done, now
        elif now - self.when > 30:
            self.speed = 0
        left = self.size - done
        speed = self.speed if left > 0 else 0
        eta = str(timedelta(seconds=max(1, round(left / speed)))) if speed else ""
        percent = min(99.9, round(done * 100 / self.size, 1)) if self.size else 0
        result = self.callback(
            format_byte(done),
            format_byte(self.size),
            str(percent),
            format_byte(speed) + "/s" if speed else "",
            eta,
            *self.args,
            stage=stage,
        )
        if inspect.isawaitable(result):
            await result

    async def stream(self, path):
        await self.report("发送至 OpenList")
        sent = 0
        last_report = time.monotonic()
        with open(path, "rb") as source:
            while True:
                block = await asyncio.to_thread(source.read, 1024 * 1024)
                if not block:
                    break
                yield block
                sent += len(block)
                if time.monotonic() - last_report >= 0.5:
                    await self.report("发送至 OpenList", sent)
                    last_report = time.monotonic()
        await self.report("等待接收确认", sent)


def _data(response):
    if response.status_code != 200:
        raise OpenListError(f"OpenList HTTP {response.status_code}")
    try:
        body = response.json()
    except ValueError:
        raise OpenListError("OpenList 响应不是 JSON，请检查服务地址") from None
    if not isinstance(body, dict):
        raise OpenListError("OpenList 响应格式错误")
    return body


async def _submit(client, path, remote, progress):
    await progress.report("计算 SHA-1")
    digest = await asyncio.to_thread(_sha1, path)
    body = _data(
        await client.put(
            "api/fs/put",
            headers={
                "File-Path": quote(remote, safe="/"),
                "As-Task": "true",
                "Overwrite": "false",
                "Content-Type": "application/octet-stream",
                "Content-Length": str(progress.size),
                "X-File-Sha1": digest,
            },
            content=progress.stream(path),
        )
    )
    if body.get("code") == 403 and body.get("message") == "file exists":
        # A previous PUT may have succeeded even if its response was lost.
        existing = _data(await client.post("api/fs/get", json={"path": remote}))
        obj = existing.get("data") or {}
        hashes = obj.get("hash_info") or {}
        remote_sha = str(hashes.get("sha1") or hashes.get("SHA1") or "")
        if (
            existing.get("code") == 200
            and not obj.get("is_dir")
            and obj.get("size") == progress.size
            and remote_sha.lower() == digest
        ):
            return None
        raise OpenListError("云端已有同名文件，无法确认 SHA-1 一致，已保留本地文件")
    if body.get("code") != 200:
        raise OpenListError(
            f"OpenList 拒绝上传（{body.get('code')}），请检查地址、令牌和目录权限"
        )
    task = (body.get("data") or {}).get("task") or {}
    if not isinstance(task.get("id"), str) or not task["id"].strip():
        raise OpenListError("OpenList 未返回任务 ID，无法确认上传结果")
    return task


async def _wait(client, task_id, progress, key):
    failures = 0
    last_status = None
    changed = time.monotonic()
    while True:
        try:
            body = _data(
                await client.post("api/task/upload/info", params={"tid": task_id})
            )
        except (httpx.HTTPError, OpenListError):
            failures += 1
            if failures >= 3:
                raise OpenListError(
                    "查询 OpenList 任务失败，已保留任务 ID，可再次补传以恢复查询"
                ) from None
            await asyncio.sleep(POLL_SECONDS * failures)
            continue
        failures = 0
        if body.get("code") == 404:
            if key:
                download_stat.forget_openlist_task(key, task_id)
            raise OpenListError("OpenList 找不到任务，请核对云端文件后手动补传")
        if body.get("code") != 200:
            raise OpenListError(f"查询 OpenList 任务失败（{body.get('code')}）")
        task = body.get("data") or {}
        state = task.get("state")
        if (
            task.get("id") != task_id
            or type(state) is not int
            or task.get("total_bytes") != progress.size
        ):
            raise OpenListError("OpenList 任务标识、状态或大小不匹配")
        if state == 2 and not task.get("error"):
            return
        if state in (4, 7):
            if key:
                download_stat.forget_openlist_task(key, task_id)
            raise OpenListError(
                f"OpenList 任务 {task_id} 已取消或失败，请查看 OpenList 任务详情"
            )
        if state not in _STAGES:
            raise OpenListError("无法识别 OpenList 任务状态")
        pct = float(task.get("progress") or 0)
        if not math.isfinite(pct) or not 0 <= pct <= 100:
            raise OpenListError("OpenList 进度无效")
        if last_status != (state, pct):
            last_status = (state, pct)
            changed = time.monotonic()
        elif time.monotonic() - changed > IDLE_SECONDS:
            raise OpenListError(
                "OpenList 任务 30 分钟无更新，已暂停查询，手动补传可继续查询"
            )
        stage = "等待网盘确认" if state == 1 and pct == 100 else _STAGES[state]
        await progress.report(stage, round(progress.size * pct / 100))
        await asyncio.sleep(POLL_SECONDS)


async def upload(config, save_path, local_path, callback, args, key, resume_only):
    """Attach to the exact saved task or submit a new one, never both."""
    errors = validate_openlist(vars(config))
    if errors:
        raise OpenListError(next(iter(errors.values())))
    base = config.openlist_url.rstrip("/") + "/"
    source = Path(local_path)
    try:
        relative = source.resolve().relative_to(Path(save_path).resolve())
    except ValueError:
        raise OpenListError("上传文件不在下载目录内") from None
    if not source.is_file() or source.is_symlink() or "\\" in relative.as_posix():
        raise OpenListError("本地文件路径无效")
    remote = config.remote_dir.rstrip("/") + "/" + relative.as_posix()
    if config.before_upload_file_zip:
        remote += ".zip"
    original = _fingerprint(source)
    identity = hashlib.sha256(repr((base, remote, original)).encode()).hexdigest()
    pending = download_stat.openlist_tasks(key) if key else []
    if resume_only and not pending:
        return None
    if pending and pending[0]["identity"] != identity:
        download_stat.forget_openlist_task(key, pending[0]["task_id"])
        raise OpenListError("上传目标或本地文件已更改，旧任务未接管，请核对后手动补传")

    try:
        async with httpx.AsyncClient(
            base_url=base,
            headers={"Authorization": config.openlist_token},
            follow_redirects=False,
            trust_env=False,
            timeout=httpx.Timeout(120, connect=15),
        ) as client:
            state = UPLOAD_NEW
            if pending:
                task_id = pending[0]["task_id"]
                progress = _Progress(callback, args, pending[0]["size"])
            else:
                directory = None
                path = local_path
                try:
                    if config.before_upload_file_zip:
                        directory, path = await asyncio.to_thread(
                            CloudDrive.zip_file, local_path
                        )
                    progress = _Progress(callback, args, os.path.getsize(path))
                    task = await _submit(client, path, remote, progress)
                    task_id = task["id"] if task else None
                    if task_id and key:
                        download_stat.remember_openlist_task(
                            key, local_path, task_id, identity, progress.size
                        )
                finally:
                    CloudDrive._cleanup_zip(directory)
            if task_id:
                await _wait(client, task_id, progress, key)
            else:
                state = UPLOAD_EXISTS
    except httpx.HTTPError as error:
        raise OpenListError(
            f"OpenList 连接失败（{type(error).__name__}），请检查服务地址及网络"
        ) from None

    if _fingerprint(source) != original:
        raise OpenListError("上传期间本地文件发生变化，已保留文件")
    config.total_upload_success_file_count += 1
    CloudDrive._delete_uploaded_local(config, local_path)
    logger.info(f"OpenList 上传已确认：{remote}")
    return state
