from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Callable

from autosubmaker.config.app_paths import AppPaths
from autosubmaker.config.app_settings import AppSettings
from autosubmaker.models.job import Job
from autosubmaker.utils.logger import LogStore
from autosubmaker.utils.process_runner import run_command


class BurnInService:
    def __init__(
        self,
        paths: AppPaths,
        log_store: LogStore,
        command_runner: Callable[..., subprocess.CompletedProcess[str]] | None = None,
    ) -> None:
        self.paths = paths
        self.log_store = log_store
        self.command_runner = command_runner or run_command

    def burn_in(
        self,
        job: Job,
        ffmpeg_path: str | Path,
        settings: AppSettings,
        *,
        work_dir: Path | None = None,
    ) -> Path:
        if not job.ass_path:
            raise RuntimeError("焼きこみ用の ASS 字幕が見つかりません。")

        source_video_path = Path(job.input_path)
        source_ass_path = Path(job.ass_path)
        if not source_ass_path.exists():
            raise RuntimeError(f"焼きこみ用 ASS が見つかりません: {source_ass_path}")

        banner_path = self.resolve_banner_image(settings)
        output_path = self.resolve_output_path(job)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        filter_ass_path = self._prepare_filter_ass_path(source_ass_path, work_dir or self.paths.temp_dir / job.id)
        filter_arg = f"ass='{self._escape_filter_path(filter_ass_path)}'"

        command = [
            str(ffmpeg_path),
            "-n",
            "-i",
            str(source_video_path),
        ]
        if banner_path is None:
            command.extend(["-vf", filter_arg, "-map", "0:v:0"])
        else:
            command.extend([
                "-f", "image2", "-pattern_type", "none", "-i", str(banner_path),
                "-filter_complex",
                "[1:v:0][0:v:0]scale2ref=w=iw:h=-1[banner][base];"
                f"[base][banner]overlay=x=0:y=0:eof_action=repeat,{filter_arg}[video]",
                "-map", "[video]",
            ])
        command.extend([
            "-map",
            "0:a?",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "18",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "copy",
        ])
        if output_path.suffix.lower() in {".mp4", ".m4v", ".mov"}:
            command.extend(["-movflags", "+faststart"])
        with TemporaryDirectory(prefix=".autosubmaker-", dir=output_path.parent) as staging_dir:
            staged_video = Path(staging_dir) / output_path.name
            command.append(str(staged_video))
            try:
                self.command_runner(command)
            except subprocess.CalledProcessError as exc:
                detail = (exc.stderr or exc.stdout or str(exc)).strip()
                raise RuntimeError(f"字幕焼きこみに失敗しました: {detail}") from exc
            try:
                # Windows rename refuses an existing destination; POSIX rename does not.
                if os.name == "nt":
                    staged_video.rename(output_path)
                else:
                    output_path.hardlink_to(staged_video)
            except FileExistsError as exc:
                raise RuntimeError(f"同名の動画が既にあります。別の動画出力先を指定してください: {output_path}") from exc

        self.log_store.add(f"字幕焼きこみが完了しました: {output_path}")
        return output_path

    def resolve_banner_image(self, settings: AppSettings) -> Path | None:
        image = settings.style.stream_banner_image_path.strip()
        if not image:
            return None
        path = Path(image).expanduser().absolute()
        if path.suffix.lower() not in {".png", ".jpg", ".jpeg"}:
            raise RuntimeError("配信告知画像には PNG または JPEG を指定してください。")
        if not path.is_file():
            raise RuntimeError(f"配信告知画像が見つかりません: {path}")
        return path

    def resolve_output_path(self, job: Job) -> Path:
        source_path = Path(job.input_path)
        output_dir = Path(job.output_dir).expanduser()
        candidate = output_dir / (source_path.name if source_path.suffix else f"{source_path.name}.mp4")
        if candidate.resolve() == source_path.resolve():
            raise RuntimeError("元動画は上書きできません。別の動画出力先を指定してください。")
        if candidate.exists() or candidate.is_symlink():
            raise RuntimeError(f"同名の動画が既にあります。別の動画出力先を指定してください: {candidate}")
        return candidate

    def _prepare_filter_ass_path(self, source_ass_path: Path, job_temp_dir: Path) -> Path:
        job_temp_dir.mkdir(parents=True, exist_ok=True)
        filter_ass_path = job_temp_dir / "burnin_input.ass"
        shutil.copyfile(source_ass_path, filter_ass_path)
        return filter_ass_path

    def _escape_filter_path(self, path: Path) -> str:
        normalized = path.resolve().as_posix()
        return (
            normalized
            .replace("\\", "/")
            .replace(":", r"\:")
            .replace("'", r"\'")
        )
