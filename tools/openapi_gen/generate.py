import json
from pathlib import Path

from sophie_bot.services.rest import create_app
from src.shared.config import CONFIG
from src.shared.utils.logger import log
from src.telegram.modules import assemble_api_modules, discover_modules


def generate_openapi() -> None:
    """Generate the API schema from import-only module metadata."""
    log.info("Starting OpenAPI generation task...")
    registry = discover_modules(["*"])
    app = create_app(CONFIG)
    assemble_api_modules(app, registry)
    openapi_data = app.openapi()

    output_path = Path(__file__).resolve().parents[2] / "dashboard" / "openapi.json"
    with output_path.open("w", encoding="utf-8") as output_file:
        json.dump(openapi_data, output_file, indent=2, sort_keys=True)
        output_file.write("\n")

    log.info(f"OpenAPI documentation generated to {output_path}")


if __name__ == "__main__":
    generate_openapi()
