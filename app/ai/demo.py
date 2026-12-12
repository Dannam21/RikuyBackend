from functools import lru_cache
from io import BytesIO
from typing import Literal

from app.ai.media import MediaPart
from app.core.errors import api_error

DemoSample = Literal["photo", "alternate", "video"]


def _draw(alternate: bool = False):
    from PIL import Image, ImageDraw

    image = Image.new("RGB", (320, 240), "#e7d8bd")
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 145, 319, 239), fill="#c2a383")
    if alternate:
        draw.rectangle((100, 100, 218, 193), fill="#365c75")
        draw.ellipse((94, 81, 224, 120), fill="#d7e2ea", outline="#294b66", width=5)
    else:
        draw.polygon(((100, 104), (218, 104), (197, 198), (120, 198)), fill="#365c75")
        draw.ellipse((99, 79, 220, 126), fill="#164877", outline="#294b66", width=5)
        draw.ellipse((112, 93, 207, 119), fill="#75d1ef")
    return image


@lru_cache(maxsize=3)
def demo_sample(sample: DemoSample) -> MediaPart:
    if sample != "video":
        with _draw(sample == "alternate") as image, BytesIO() as output:
            image.save(output, "PNG")
            return MediaPart(output.getvalue(), "image/png")

    import av

    with BytesIO() as output:
        with av.open(output, "w", format="mp4") as container:
            track = container.add_stream("libx264", rate=6, options={"preset": "ultrafast"})
            encoder = track.codec_context
            encoder.width, encoder.height, encoder.pix_fmt = 320, 240, "yuv420p"
            encoder.thread_count = 1
            for index in range(12):
                with _draw(index >= 6) as image:
                    frame = av.VideoFrame.from_image(image)
                    frame.pts = index
                    container.mux(track.encode(frame))
            container.mux(track.encode())
        return MediaPart(output.getvalue(), "video/mp4")


def require_demo_media(files: list[bytes], *, video: bool) -> None:
    allowed = (
        (demo_sample("video").data,) if video
        else (demo_sample("photo").data, demo_sample("alternate").data)
    )
    if any(file not in allowed for file in files):
        raise api_error(403, "private_media_blocked")
