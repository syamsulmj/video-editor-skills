"""Build the FFmpeg filter for a vertical output canvas."""


def reframe_filter(src_w: int, src_h: int, out_w: int = 1080, out_h: int = 1920,
                   mode: str = "auto", face_cx: float | None = None) -> str:
    scale = f"scale={out_w}:{out_h}:flags=lanczos"
    source_ratio = src_w / src_h
    target_ratio = out_w / out_h
    if mode == "auto" and abs(source_ratio / target_ratio - 1) < 0.02:
        return scale
    if mode == "fit":
        return (
            f"split[a][b];[a]scale={out_w}:{out_h},setsar=1,boxblur=30:5[bg];"
            f"[b]scale={out_w}:{out_h}:force_original_aspect_ratio=decrease:"
            "force_divisible_by=2,setsar=1[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2"
        )
    if mode not in ("auto", "fill"):
        raise ValueError(f"Unknown reframe mode {mode!r}.")
    width = max(2, 2 * round(min(src_w, src_h * target_ratio) / 2))
    height = max(2, 2 * round(min(src_h, src_w / target_ratio) / 2))
    width, height = min(width, src_w // 2 * 2), min(height, src_h // 2 * 2)
    center = src_w * (0.5 if face_cx is None else face_cx)
    x = round(min(src_w - width, max(0, center - width / 2)))
    y = (src_h - height) // 2
    return f"crop={width}:{height}:{x}:{y},{scale}"
