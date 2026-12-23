from __future__ import annotations

from pathlib import Path
import subprocess

import pytest

from autosubmaker.config.app_paths import AppPaths
from autosubmaker.config.app_settings import AppSettings
from autosubmaker.models.job import Job
from autosubmaker.services.burnin_service import BurnInService
from autosubmaker.utils.logger import LogStore


def build_paths(root: Path) -> AppPaths:
    return AppPaths(
        root=root,
        config_dir=root / "config",
        bin_dir=root / "bin",
        ffmpeg_dir=root / "bin" / "ffmpeg",
        ffmpeg_executable=root / "bin" / "ffmpeg" / "ffmpeg.exe",
        models_dir=root / "models",
        whisper_models_dir=root / "models" / "whisper",
        logs_dir=root / "logs",
        temp_dir=root / "temp",
        outputs_dir=root / "outputs",
        settings_file=root / "config" / "settings.json",
        log_file=root / "logs" / "autosubmaker.log",
    )


@pytest.mark.parametrize("use_banner", [False, True])
def test_burnin_service_builds_output_and_filter_input(tmp_path: Path, use_banner: bool) -> None:
    paths = build_paths(tmp_path)
    paths.ensure_directories()
    output_dir = tmp_path / "out"
    output_dir.mkdir(parents=True, exist_ok=True)
    input_path = tmp_path / "sample.mp4"
    input_path.write_text("video", encoding="utf-8")
    ass_path = output_dir / "sample.ass"
    ass_path.write_text("[Script Info]\n", encoding="utf-8")

    captured: list[list[str]] = []

    def fake_runner(command: list[str]):
        captured.append(command)
        Path(command[-1]).write_text("rendered", encoding="utf-8")
        return None

    service = BurnInService(
        paths=paths,
        log_store=LogStore(paths.log_file),
        command_runner=fake_runner,
    )
    settings = AppSettings()
    banner_path = tmp_path / "告知画像 100%.PNG"
    if use_banner:
        banner_path.touch()
        settings.style.stream_banner_image_path = str(banner_path)
    job = Job(
        input_path=str(input_path),
        output_dir=str(output_dir),
        burn_in_video=True,
        subtitle_only=True,
    )
    job.ass_path = str(ass_path)

    output_path = service.burn_in(job, ffmpeg_path="ffmpeg.exe", settings=settings)

    assert output_path == output_dir / input_path.name
    assert output_path.exists()
    assert captured
    command = captured[0]
    assert command[:4] == ["ffmpeg.exe", "-n", "-i", str(input_path)]
    if use_banner:
        assert command[4:10] == ["-f", "image2", "-pattern_type", "none", "-i", str(banner_path)]
        assert command[command.index("-map") + 1] == "[video]"
        filter_arg = command[command.index("-filter_complex") + 1]
        assert filter_arg.startswith(
            "[1:v:0][0:v:0]scale2ref=w=iw:h=-1[banner][base];"
            "[base][banner]overlay=x=0:y=0:eof_action=repeat,"
        )
    else:
        filter_arg = command[command.index("-vf") + 1]
    assert "ass='" in filter_arg
    assert "0:a?" in command
    copied_ass = paths.temp_dir / job.id / "burnin_input.ass"
    assert copied_ass.exists()


def test_existing_text_banner_settings_do_not_require_an_image(tmp_path: Path) -> None:
    settings = AppSettings.from_dict({"style": {"stream_banner_enabled": True, "stream_banner_scale": 2}})
    assert settings.style.stream_banner_image_path == ""
    settings.style.stream_banner_image_path = str(tmp_path / "missing.png")
    restored = AppSettings.from_dict(settings.to_dict())
    service = BurnInService(build_paths(tmp_path), LogStore(tmp_path / "test.log"))
    with pytest.raises(RuntimeError, match="配信告知画像が見つかりません"):
        service.resolve_banner_image(restored)


def test_burnin_service_does_not_overwrite_existing_video(tmp_path: Path) -> None:
    paths = build_paths(tmp_path)
    paths.ensure_directories()
    output_dir = tmp_path / "out"
    output_dir.mkdir(parents=True, exist_ok=True)
    input_path = tmp_path / "sample.mp4"
    input_path.write_text("video", encoding="utf-8")
    ass_path = output_dir / "sample.ass"
    ass_path.write_text("[Script Info]\n", encoding="utf-8")
    existing_output = output_dir / input_path.name
    existing_output.write_text("already", encoding="utf-8")

    def fake_runner(command: list[str]):
        pytest.fail("FFmpeg must not run when the output already exists")

    service = BurnInService(
        paths=paths,
        log_store=LogStore(paths.log_file),
        command_runner=fake_runner,
    )
    job = Job(
        input_path=str(input_path),
        output_dir=str(output_dir),
        burn_in_video=True,
        subtitle_only=True,
    )
    job.ass_path = str(ass_path)

    with pytest.raises(RuntimeError, match="同名の動画"):
        service.burn_in(job, ffmpeg_path="ffmpeg.exe", settings=AppSettings())
    assert existing_output.read_text(encoding="utf-8") == "already"

    job.output_dir = str(input_path.parent)
    with pytest.raises(RuntimeError, match="元動画"):
        service.burn_in(job, ffmpeg_path="ffmpeg.exe", settings=AppSettings())
    assert input_path.read_text(encoding="utf-8") == "video"


def test_burnin_failure_leaves_no_partial_video(tmp_path: Path) -> None:
    paths = build_paths(tmp_path)
    source = tmp_path / "source.mp4"
    ass_path = tmp_path / "source.ass"
    ass_path.touch()
    output_dir = tmp_path / "video"
    job = Job(str(source), str(output_dir), True, True, ass_path=str(ass_path))

    def failed_runner(command: list[str]):
        Path(command[-1]).write_bytes(b"partial")
        raise subprocess.CalledProcessError(1, command, stderr="encoding failed")

    service = BurnInService(paths, LogStore(paths.log_file), failed_runner)
    with pytest.raises(RuntimeError, match="encoding failed"):
        service.burn_in(job, "ffmpeg.exe", AppSettings())
    assert list(output_dir.iterdir()) == []


def test_burnin_service_raises_without_ass_path(tmp_path: Path) -> None:
    paths = build_paths(tmp_path)
    paths.ensure_directories()
    service = BurnInService(paths=paths, log_store=LogStore(paths.log_file))
    job = Job(
        input_path=str(tmp_path / "sample.mp4"),
        output_dir=str(tmp_path / "out"),
        burn_in_video=True,
        subtitle_only=True,
    )

    try:
        service.burn_in(job, ffmpeg_path="ffmpeg.exe", settings=AppSettings())
        assert False, "expected RuntimeError"
    except RuntimeError as exc:
        assert "ASS 字幕" in str(exc)
