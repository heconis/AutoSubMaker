from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(slots=True)
class SubtitleStyle:
    font_name: str = "Yu Gothic UI"
    font_size: int = 54
    text_color: str = "#FFFFFF"
    outline_color: str = "#000000"
    outline_width: int = 3
    bottom_margin: int = 72
    alignment: str = "center"
    top_text_enabled: bool = False
    top_text_content: str = ""
    top_text_font_name: str = "Yu Gothic UI"
    top_text_font_size: int = 84
    top_text_color: str = "#FFFFFF"
    top_text_outline_color: str = "#000000"
    top_text_outline_width: int = 6
    top_text_top_margin: int = 36
    stream_banner_enabled: bool = False
    stream_banner_scale: float = 1.0
    stream_banner_offset_x: int = 0
    stream_banner_offset_y: int = 0
    stream_banner_daily_color: str = "#DF5B44"
    stream_banner_time_color: str = "#444444"
    stream_banner_twitch_color: str = "#8E30FF"
    stream_banner_live_color: str = "#444444"
    stream_banner_outline_color: str = "#FFFFFF"
    stream_banner_outline_width: int = 12

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict | None) -> "SubtitleStyle":
        if not data:
            return cls()
        return cls(
            font_name=data.get("font_name", "Yu Gothic UI"),
            font_size=data.get("font_size", 54),
            text_color=data.get("text_color", "#FFFFFF"),
            outline_color=data.get("outline_color", "#000000"),
            outline_width=data.get("outline_width", 3),
            bottom_margin=data.get("bottom_margin", 72),
            alignment=data.get("alignment", "center"),
            top_text_enabled=data.get("top_text_enabled", False),
            top_text_content=data.get("top_text_content", ""),
            top_text_font_name=data.get("top_text_font_name", "Yu Gothic UI"),
            top_text_font_size=data.get("top_text_font_size", 84),
            top_text_color=data.get("top_text_color", "#FFFFFF"),
            top_text_outline_color=data.get("top_text_outline_color", "#000000"),
            top_text_outline_width=data.get("top_text_outline_width", 6),
            top_text_top_margin=data.get("top_text_top_margin", 36),
            stream_banner_enabled=data.get("stream_banner_enabled", False),
            stream_banner_scale=float(data.get("stream_banner_scale", 1.0) or 1.0),
            stream_banner_offset_x=int(data.get("stream_banner_offset_x", 0) or 0),
            stream_banner_offset_y=int(data.get("stream_banner_offset_y", 0) or 0),
            stream_banner_daily_color=data.get("stream_banner_daily_color", "#DF5B44"),
            stream_banner_time_color=data.get("stream_banner_time_color", "#444444"),
            stream_banner_twitch_color=data.get("stream_banner_twitch_color", "#8E30FF"),
            stream_banner_live_color=data.get("stream_banner_live_color", "#444444"),
            stream_banner_outline_color=data.get("stream_banner_outline_color", "#FFFFFF"),
            stream_banner_outline_width=int(data.get("stream_banner_outline_width", 12) or 12),
        )
