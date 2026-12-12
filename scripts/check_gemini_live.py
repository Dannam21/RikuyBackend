import argparse
import asyncio
from time import monotonic

from fastapi import HTTPException
from pydantic import ValidationError

from app.ai.client import LIVE_API_VERSION, GeminiRuntime, provider_failure
from app.ai.demo import demo_sample
from app.ai.media import prepare_image
from app.core.config import Settings


async def check(frame: bool) -> int:
    from google.genai import errors, types
    from websockets.exceptions import InvalidStatus

    try:
        settings = Settings()
    except ValidationError:
        print("Configuración: inválida")
        return 1
    runtime = GeminiRuntime(settings)
    try:
        runtime.initialize()
        client = runtime.require_client()
        started = monotonic()
        async with asyncio.timeout(settings.gemini_timeout_seconds):
            async with client.live.connect(
                model=settings.gemini_live_model,
                config=types.LiveConnectConfig(
                    response_modalities=["AUDIO"], http_options=types.HttpOptions(api_version=LIVE_API_VERSION)
                ),
            ) as session:
                print("Live: sesión abierta")
                if frame:
                    part = prepare_image(demo_sample("photo").data)
                    await session.send_realtime_input(video=types.Blob(data=part.data, mime_type=part.mime_type))
                message = "Describe en una frase los colores de la figura sintética." if frame else "Di hola en una frase breve."
                await session.send_realtime_input(text=message)
                audio_received = False
                async for response in session.receive():
                    content = response.server_content
                    turn = content.model_turn if content else None
                    for part in (turn.parts or []) if turn else ():
                        audio = part.inline_data
                        if audio and (audio.mime_type or "").startswith("audio/") and audio.data:
                            audio_received = True
                    if audio_received and content and content.turn_complete:
                        break
            print("Live: sesión cerrada")
        if not audio_received:
            print("Live: sin respuesta de audio verificada")
            return 1
        print(f"Live: turno sintético con audio verificado en {monotonic() - started:.2f} s (fotograma enviado: {frame})")
        return 0
    except TimeoutError:
        print("Live: gemini_timeout")
    except errors.APIError as exc:
        print(f"Live: {provider_failure(exc)[1]}")
    except InvalidStatus as exc:
        code = {401: "gemini_invalid_credentials", 403: "gemini_invalid_credentials",
                404: "gemini_model_unavailable", 429: "gemini_quota_exhausted"}.get(
                    exc.response.status_code, "gemini_network_error"
                )
        print(f"Live: {code}")
    except HTTPException as exc:
        print(f"Live: {exc.detail['code']}")
    except Exception:
        print("Live: fallo de conexión, del protocolo o del SDK")
    finally:
        try:
            await runtime.close()
        except Exception:
            print("Live: error al cerrar el cliente")
    return 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Prueba sintética de Live con autorización previa.")
    parser.add_argument("--remote", action="store_true", help="Autoriza una sesión real, sujeta a la aprobación del equipo")
    parser.add_argument("--frame", action="store_true", help="Añade una imagen sintética al turno")
    args = parser.parse_args()
    if not args.remote:
        print("Live: pendiente. Usa --remote únicamente después de obtener autorización.")
        return 0
    try:
        return asyncio.run(check(args.frame))
    except ImportError:
        print("Live: SDK no instalado")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
