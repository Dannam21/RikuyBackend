import asyncio
from io import BytesIO
from typing import NamedTuple

from fastapi import Request
from starlette.requests import ClientDisconnect
from typing import TYPE_CHECKING

from app.core.errors import api_error

if TYPE_CHECKING:
    from av.container import InputContainer
    from av.video.stream import VideoStream

MAX_IMAGE_PIXELS = 18_000_000
MAX_IMAGE_EDGE = 6144
MAX_VIDEO_PIXELS = 1920 * 1080
MAX_INLINE_BYTES = 12 * 1024**2
MULTIPART_OVERHEAD = 32768


class MediaPart(NamedTuple):
    data: bytes
    mime_type: str


async def receive_media(
    request: Request, field: bytes, *, max_files: int, max_file: int, max_total: int,
) -> list[bytes]:
    from python_multipart import MultipartParser
    from python_multipart.exceptions import MultipartParseError
    from python_multipart.multipart import parse_options_header

    media_type, options = parse_options_header(request.headers.get("content-type", ""))
    boundary = options.get(b"boundary", b"")
    if media_type != b"multipart/form-data" or not 1 <= len(boundary) <= 70:
        raise api_error(415, "multipart_required")
    body_limit = max_total + MULTIPART_OVERHEAD
    content_length = request.headers.get("content-length")
    if content_length and (not content_length.isascii() or not content_length.isdecimal()):
        raise api_error(400, "invalid_multipart")
    if content_length and (len(content_length) > 10 or int(content_length) > body_limit):
        raise api_error(413, "media_too_large")

    files: list[bytearray] = []
    header_name, header_value = bytearray(), bytearray()
    headers: dict[bytes, bytes] = {}
    total = header_bytes = body_bytes = 0
    completed = False

    def part_begin() -> None:
        nonlocal header_bytes
        if len(files) >= max_files:
            raise api_error(413, "too_many_files")
        files.append(bytearray())
        headers.clear()
        header_bytes = 0

    def append_header(buffer: bytearray, data: bytes, start: int, end: int) -> None:
        nonlocal header_bytes
        header_bytes += end - start
        if header_bytes > 4096:
            raise api_error(413, "media_too_large")
        buffer.extend(memoryview(data)[start:end])

    def header_end() -> None:
        name = bytes(header_name).lower()
        if name in headers:
            raise api_error(400, "invalid_multipart")
        headers[name] = bytes(header_value)
        header_name.clear()
        header_value.clear()

    def headers_finished() -> None:
        disposition, parameters = parse_options_header(headers.get(b"content-disposition", b""))
        if disposition != b"form-data" or parameters.get(b"name") != field or b"filename" not in parameters:
            raise api_error(422, "unexpected_media_field")

    def part_data(data: bytes, start: int, end: int) -> None:
        nonlocal total
        count = end - start
        total += count
        if total > max_total or len(files[-1]) + count > max_file:
            raise api_error(413, "media_too_large")
        files[-1].extend(memoryview(data)[start:end])

    def part_end() -> None:
        if not files[-1]:
            raise api_error(422, "empty_media")

    def end() -> None:
        nonlocal completed
        completed = True

    parser = MultipartParser(boundary, {
        "on_part_begin": part_begin,
        "on_header_field": lambda data, start, end: append_header(header_name, data, start, end),
        "on_header_value": lambda data, start, end: append_header(header_value, data, start, end),
        "on_header_end": header_end, "on_headers_finished": headers_finished,
        "on_part_data": part_data, "on_part_end": part_end, "on_end": end,
    })
    try:
        async with asyncio.timeout(20):
            async for chunk in request.stream():
                body_bytes += len(chunk)
                if body_bytes > body_limit:
                    raise api_error(413, "media_too_large")
                if chunk:
                    parser.write(chunk)
        parser.finalize()
        if not completed or not files:
            raise api_error(400, "invalid_multipart")
        return [bytes(buffer) for buffer in files]
    except (MultipartParseError, ClientDisconnect):
        raise api_error(400, "invalid_multipart") from None
    except TimeoutError:
        raise api_error(408, "upload_timeout") from None
    finally:
        parser.close()
        for buffer in files:
            buffer.clear()


def prepare_image(data: bytes) -> MediaPart:
    from PIL import Image, ImageOps, UnidentifiedImageError

    try:
        with BytesIO(data) as source, Image.open(source) as original:
            if original.format not in {"JPEG", "PNG", "WEBP"}:
                raise api_error(415, "unsupported_image")
            width, height = original.size
            if max(width, height) > MAX_IMAGE_EDGE or width * height > MAX_IMAGE_PIXELS:
                raise api_error(413, "image_dimensions_exceeded")
            if getattr(original, "n_frames", 1) != 1:
                raise api_error(415, "unsupported_image")
            original.load()
            with ImageOps.exif_transpose(original) as oriented, oriented.convert("RGB") as image:
                image.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
                with BytesIO() as output:
                    image.save(output, "JPEG", quality=90)
                    return MediaPart(output.getvalue(), "image/jpeg")
    except Image.DecompressionBombError:
        raise api_error(413, "image_dimensions_exceeded") from None
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError):
        raise api_error(422, "invalid_image") from None


def prepare_video(data: bytes, max_seconds: int, max_bytes: int) -> tuple[MediaPart, float]:
    import av

    if (
        len(data) < 16 or data[4:8] != b"ftyp"
        or data[8:12] not in {b"isom", b"iso2", b"mp41", b"mp42", b"avc1", b"iso5", b"iso6"}
    ):
        raise api_error(415, "unsupported_video")
    try:
        with BytesIO(data) as source, av.open(
            source, format="mov", options={"enable_drefs": "0", "use_absolute_path": "0"}
        ) as container:
            if len(container.streams.video) != 1:
                raise api_error(422, "invalid_video")
            stream = container.streams.video[0]
            if stream.codec_context.name not in {"h264", "hevc", "mpeg4"}:
                raise api_error(415, "unsupported_video")
            if not stream.time_base or stream.duration is None or stream.duration <= 0:
                raise api_error(422, "invalid_video")
            duration = float(stream.duration * stream.time_base)
            if duration > max_seconds:
                raise api_error(413, "video_duration_exceeded")
            width, height = stream.codec_context.width, stream.codec_context.height
            if min(width, height) < 2 or max(width, height) > 1920 or width * height > MAX_VIDEO_PIXELS:
                raise api_error(413, "video_dimensions_exceeded")
            return _silent_video(container, stream, duration, max_bytes, width, height)
    except (av.FFmpegError, ValueError, OverflowError, OSError):
        raise api_error(422, "invalid_video") from None


def _silent_video(
    container: "InputContainer", stream: "VideoStream", duration: float, max_bytes: int,
    width: int, height: int,
) -> tuple[MediaPart, float]:
    from fractions import Fraction

    import av

    rate = 6
    scale = min(1.0, 960 / max(width, height))
    output_width, output_height = max(2, int(width * scale) // 2 * 2), max(2, int(height * scale) // 2 * 2)
    with BytesIO() as output:
        with av.open(output, "w", format="mp4") as target:
            track = target.add_stream("libx264", rate=rate, options={"preset": "ultrafast", "crf": "23"})
            encoder = track.codec_context
            encoder.width, encoder.height, encoder.pix_fmt = output_width, output_height, "yuv420p"
            encoder.thread_count = 1
            stream.codec_context.thread_count = 1
            origin = last = None
            cursor = 0
            for index, frame in enumerate(container.decode(stream)):
                if index >= 3600 or frame.is_corrupt or frame.time is None or (
                    frame.width != width or frame.height != height
                ):
                    raise api_error(422, "invalid_video")
                if origin is None:
                    origin = frame.time
                relative = frame.time - origin
                if (last is not None and relative < last) or relative > duration + 0.1:
                    raise api_error(422, "invalid_video")
                last = relative
                if relative * rate + 0.001 < cursor:
                    continue
                if relative > cursor / rate + 0.5:
                    raise api_error(422, "invalid_video")
                rendered = frame.reformat(width=output_width, height=output_height, format="yuv420p")
                rendered.pts, rendered.time_base = cursor, Fraction(1, rate)
                target.mux(track.encode(rendered))
                cursor += 1
                if output.tell() > max_bytes:
                    raise api_error(413, "media_too_large")
            if not cursor or last is None or duration - last > 0.5:
                raise api_error(422, "invalid_video")
            target.mux(track.encode())
        result = output.getvalue()
        if len(result) > max_bytes:
            raise api_error(413, "media_too_large")
        return MediaPart(result, "video/mp4"), min(duration, cursor / rate)
