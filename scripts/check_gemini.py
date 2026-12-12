import argparse
import asyncio
from importlib.metadata import PackageNotFoundError, version

from fastapi import HTTPException
from pydantic import ValidationError

from app.ai.client import LIVE_API_VERSION, GeminiRuntime, provider_failure
from app.ai.demo import demo_sample
from app.ai.media import prepare_image, prepare_video
from app.ai.response_validator import validate_report
from app.core.config import Settings


async def check(args: argparse.Namespace) -> int:
    try:
        sdk_version = version("google-genai")
    except PackageNotFoundError:
        print("SDK: no instalado")
        return 1
    print(f"SDK: {sdk_version}")
    try:
        settings = Settings()
    except ValidationError:
        print("Configuración: inválida")
        return 1
    key_configured = bool(settings.gemini_api_key and settings.gemini_api_key.get_secret_value().strip())
    print(f"Credencial configurada: {key_configured}")
    print(f"Modelos configurados: images={settings.gemini_model_image}, video={settings.gemini_model_video}, live={settings.gemini_live_model}")
    if not args.remote:
        print("Credencial validada, disponibilidad de proyecto, imágenes, video y sesión Live: pendientes")
        return 0
    from google.genai import errors as sdk_errors, types

    runtime = GeminiRuntime(settings)
    available = False
    errors = 0
    try:
        runtime.initialize()
        client = runtime.require_client()
        checked = {}
        for mode, model in (
            ("images", settings.gemini_model_image), ("video", settings.gemini_model_video),
            ("live", settings.gemini_live_model),
        ):
            api_version = LIVE_API_VERSION if mode == "live" else "v1"
            lookup = (model, api_version)
            if lookup not in checked:
                try:
                    async with asyncio.timeout(settings.gemini_timeout_seconds):
                        metadata = await client.models.get(
                            model=model, config=types.GetModelConfig(http_options=types.HttpOptions(api_version=api_version))
                        )
                    available = True
                    actions = set(metadata.supported_actions or ())
                    checked[lookup] = (True, actions, "")
                except sdk_errors.APIError as exc:
                    checked[lookup] = (False, set(), provider_failure(exc)[1])
                except TimeoutError:
                    checked[lookup] = (False, set(), "gemini_timeout")
            listed, actions, code = checked[lookup]
            expected = "bidiGenerateContent" if mode == "live" else "generateContent"
            print(f"{mode} catálogo del proyecto: {listed}, acción anunciada: {expected in actions} {code}")
            if not listed and mode != "live":
                errors += 1
        print(f"Credencial validada para catálogo: {available}")

        async def no_store_guard() -> None:
            return None

        for mode, enabled in (("images", args.images), ("video", args.video)):
            if not enabled:
                print(f"{mode} generación sintética: pendiente")
                continue
            try:
                if mode == "images":
                    part, duration = prepare_image(demo_sample("photo").data), None
                else:
                    part, duration = prepare_video(
                        demo_sample("video").data, settings.gemini_max_video_seconds, settings.gemini_max_video_bytes
                    )
                raw = await runtime.generate(mode, [part], duration, no_store_guard)
                assert runtime.knowledge is not None
                validate_report(raw, runtime.knowledge, images=1, duration=duration)
                print(f"{mode} generación sintética con esquema: verificada")
            except HTTPException as exc:
                print(f"{mode} generación sintética: {exc.detail['code']}")
                errors += 1
        print("Sesión Live: verificar por separado con scripts.check_gemini_live")
        return int(bool(errors or not available))
    except HTTPException as exc:
        print(f"Gemini: {exc.detail['code']}")
        return 1
    except Exception:
        print("Gemini: diagnóstico interrumpido por error local o de red")
        return 1
    finally:
        try:
            await runtime.close()
        except Exception:
            print("Gemini: error al cerrar el cliente")


def main() -> int:
    parser = argparse.ArgumentParser(description="Diagnóstico Gemini. La red requiere autorización.")
    parser.add_argument("--remote", action="store_true", help="Consulta el catálogo del proyecto")
    parser.add_argument("--images", action="store_true", help="Genera una respuesta con imagen sintética")
    parser.add_argument("--video", action="store_true", help="Genera una respuesta con video sintético")
    args = parser.parse_args()
    if (args.images or args.video) and not args.remote:
        parser.error("--images y --video requieren --remote")
    return asyncio.run(check(args))


if __name__ == "__main__":
    raise SystemExit(main())
