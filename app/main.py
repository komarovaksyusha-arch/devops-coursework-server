"""Flask application factory and REST API routes for PaletteVault (Variant 32)."""

from __future__ import annotations

import json
import os
from collections import Counter
from pathlib import Path
from typing import Any

from flask import Flask, Response, jsonify, request, send_from_directory
from sqlalchemy import select

from .colors import contrast_ratio, export_palette_css
from .db import Palette, init_database, utc_now
from .validation import ValidationError, validate_palette_payload

BASE_DIR = Path(__file__).resolve().parent.parent
DOCS_DIR = BASE_DIR / "docs"
API_VERSION = "1.0.0"


def _error_response(message: str, status_code: int, field: str | None = None) -> tuple[Response, int]:
    body: dict[str, Any] = {"error": message}
    if field:
        body["field"] = field
    return jsonify(body), status_code


def _seed_sample_data(session_factory: Any) -> None:
    """Populate initial demo color palettes when database is empty."""
    with session_factory() as session:
        if session.execute(select(Palette.id).limit(1)).first() is not None:
            return

        samples = [
            Palette(
                name="Северное сияние",
                description="Контрастная тёмная палитра с бирюзовым и фиолетовым акцентами.",
                colors_json=json.dumps(["#0B132B", "#1C2541", "#3A506B", "#5BC0BE", "#E0FBFC"]),
                category="dark",
                tags_json=json.dumps(["ui", "night", "aurora"]),
                is_favorite=True,
                likes=14,
            ),
            Palette(
                name="Утренний персик",
                description="Тёплые пастельные оттенки для лендингов, портфолио и карточек.",
                colors_json=json.dumps(["#FFF1E6", "#FDE2E4", "#FAD2E1", "#E2ECE9", "#BEE1E6"]),
                category="pastel",
                tags_json=json.dumps(["soft", "minimal", "warm"]),
                is_favorite=False,
                likes=9,
            ),
            Palette(
                name="Скандинавский лес",
                description="Природная гамма хвои, мха и тёплого дерева.",
                colors_json=json.dumps(["#1B4332", "#2D6A4F", "#52B788", "#B7E4C7", "#F4F1DE"]),
                category="nature",
                tags_json=json.dumps(["eco", "green", "organic"]),
                is_favorite=True,
                likes=11,
            ),
            Palette(
                name="Неоновый закат",
                description="Яркая ретро-палитра для промо-страниц и музыкальных проектов.",
                colors_json=json.dumps(["#240046", "#5A189A", "#9D4EDD", "#FF6D00", "#FFEA00"]),
                category="retro",
                tags_json=json.dumps(["synthwave", "bold", "gradient"]),
                is_favorite=False,
                likes=18,
            ),
            Palette(
                name="Финтех-стандарт",
                description="Спокойная корпоративная палитра с акцентом доверия и чистым фоном.",
                colors_json=json.dumps(["#0F172A", "#1E40AF", "#3B82F6", "#E2E8F0", "#F8FAFC"]),
                category="brand",
                tags_json=json.dumps(["corporate", "blue", "saas"]),
                is_favorite=False,
                likes=7,
            ),
        ]
        session.add_all(samples)
        session.commit()


def create_app(database_url: str | None = None, seed_demo: bool | None = None) -> Flask:
    """Create and configure the Flask application instance."""
    app = Flask(__name__)
    app.json.ensure_ascii = False

    resolved_db_url = database_url or os.getenv("DATABASE_URL", "sqlite:///data/palettes.db")
    should_seed = (
        seed_demo
        if seed_demo is not None
        else os.getenv("SEED_DEMO_DATA", "true").lower() in ("1", "true", "yes")
    )

    session_factory = init_database(resolved_db_url)
    app.config["SESSION_FACTORY"] = session_factory
    app.config["DB_ENGINE"] = getattr(session_factory, "engine", None)
    app.config["DATABASE_URL"] = resolved_db_url

    if should_seed:
        _seed_sample_data(session_factory)

    @app.after_request
    def add_cors_headers(response: Response) -> Response:
        response.headers["Access-Control-Allow-Origin"] = os.getenv("CORS_ALLOW_ORIGIN", "*")
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
        response.headers["Access-Control-Max-Age"] = "86400"
        return response

    @app.errorhandler(ValidationError)
    def handle_validation_error(err: ValidationError) -> tuple[Response, int]:
        return _error_response(err.message, 400, err.field)

    @app.errorhandler(404)
    def handle_not_found(_err: Any) -> tuple[Response, int]:
        return _error_response("Resource not found", 404)

    @app.errorhandler(405)
    def handle_method_not_allowed(_err: Any) -> tuple[Response, int]:
        return _error_response("Method not allowed", 405)

    @app.get("/")
    def root() -> tuple[Response, int]:
        return (
            jsonify(
                {
                    "service": "PaletteVault API",
                    "variant": "32. Коллекция цветовых палитр",
                    "version": API_VERSION,
                    "docs": "/docs",
                    "openapi": "/openapi.yaml",
                    "health": "/health",
                }
            ),
            200,
        )

    @app.get("/health")
    def health() -> tuple[Response, int]:
        with session_factory() as session:
            session.execute(select(Palette.id).limit(1)).first()
        return jsonify({"status": "ok", "service": "palettevault-api", "version": API_VERSION}), 200

    @app.get("/docs")
    def swagger_docs() -> Response:
        return send_from_directory(DOCS_DIR, "index.html")

    @app.get("/openapi.yaml")
    def openapi_spec() -> Response:
        return send_from_directory(DOCS_DIR, "openapi.yaml", mimetype="application/yaml")

    @app.get("/api/palettes")
    def list_palettes() -> tuple[Response, int]:
        category_filter = request.args.get("category", "").strip().lower()
        favorite_param = request.args.get("favorite", "").strip().lower()
        tag_filter = request.args.get("tag", "").strip().lower()
        search_query = request.args.get("q", "").strip().lower()
        sort_by = request.args.get("sort", "newest").strip().lower()

        favorite_only: bool | None = None
        if favorite_param in ("true", "1", "yes"):
            favorite_only = True
        elif favorite_param in ("false", "0", "no"):
            favorite_only = False
        elif favorite_param:
            return _error_response("favorite must be true or false", 400, "favorite")

        stmt = select(Palette)
        if category_filter:
            stmt = stmt.where(Palette.category == category_filter)
        if favorite_only is not None:
            stmt = stmt.where(Palette.is_favorite.is_(favorite_only))

        with session_factory() as session:
            palettes = list(session.execute(stmt).scalars().all())

        if tag_filter:
            palettes = [p for p in palettes if tag_filter in p.tags]

        if search_query:
            filtered: list[Palette] = []
            for p in palettes:
                haystack = " ".join(
                    [p.name, p.description, p.category, " ".join(p.tags), " ".join(p.colors)]
                ).lower()
                if search_query in haystack:
                    filtered.append(p)
            palettes = filtered

        if sort_by == "likes":
            palettes.sort(key=lambda p: (-p.likes, -p.id))
        elif sort_by == "name":
            palettes.sort(key=lambda p: p.name.lower())
        elif sort_by == "oldest":
            palettes.sort(key=lambda p: p.id)
        else:
            palettes.sort(key=lambda p: p.id, reverse=True)

        return jsonify({"items": [p.to_dict() for p in palettes], "total": len(palettes)}), 200

    @app.get("/api/palettes/<int:palette_id>")
    def get_palette(palette_id: int) -> tuple[Response, int]:
        with session_factory() as session:
            palette = session.get(Palette, palette_id)
            if palette is None:
                return _error_response(f"Palette {palette_id} not found", 404)
            return jsonify(palette.to_dict()), 200

    @app.post("/api/palettes")
    def create_palette() -> tuple[Response, int]:
        payload = request.get_json(silent=True)
        if payload is None:
            return _error_response("Invalid or missing JSON body", 400)

        data = validate_palette_payload(payload, partial=False)
        now = utc_now()
        palette = Palette(
            name=data["name"],
            description=data["description"],
            colors_json=json.dumps(data["colors"], ensure_ascii=False),
            category=data["category"],
            tags_json=json.dumps(data["tags"], ensure_ascii=False),
            is_favorite=data["is_favorite"],
            likes=0,
            created_at=now,
            updated_at=now,
        )

        with session_factory() as session:
            session.add(palette)
            session.commit()
            session.refresh(palette)
            return jsonify(palette.to_dict()), 201

    @app.route("/api/palettes/<int:palette_id>", methods=["PUT", "PATCH"])
    def update_palette(palette_id: int) -> tuple[Response, int]:
        payload = request.get_json(silent=True)
        if payload is None:
            return _error_response("Invalid or missing JSON body", 400)

        data = validate_palette_payload(payload, partial=(request.method == "PATCH"))

        with session_factory() as session:
            palette = session.get(Palette, palette_id)
            if palette is None:
                return _error_response(f"Palette {palette_id} not found", 404)
            if "name" in data:
                palette.name = data["name"]
            if "description" in data:
                palette.description = data["description"]
            if "colors" in data:
                palette.colors = data["colors"]
            if "category" in data:
                palette.category = data["category"]
            if "tags" in data:
                palette.tags = data["tags"]
            if "is_favorite" in data:
                palette.is_favorite = data["is_favorite"]
            palette.updated_at = utc_now()
            session.commit()
            session.refresh(palette)
            return jsonify(palette.to_dict()), 200

    @app.post("/api/palettes/<int:palette_id>/like")
    def like_palette(palette_id: int) -> tuple[Response, int]:
        with session_factory() as session:
            palette = session.get(Palette, palette_id)
            if palette is None:
                return _error_response(f"Palette {palette_id} not found", 404)
            palette.likes += 1
            palette.updated_at = utc_now()
            session.commit()
            session.refresh(palette)
            return jsonify(palette.to_dict()), 200

    @app.post("/api/palettes/<int:palette_id>/favorite")
    def toggle_favorite(palette_id: int) -> tuple[Response, int]:
        with session_factory() as session:
            palette = session.get(Palette, palette_id)
            if palette is None:
                return _error_response(f"Palette {palette_id} not found", 404)
            palette.is_favorite = not bool(palette.is_favorite)
            palette.updated_at = utc_now()
            session.commit()
            session.refresh(palette)
            return jsonify(palette.to_dict()), 200

    @app.delete("/api/palettes/<int:palette_id>")
    def delete_palette(palette_id: int) -> tuple[Response, int]:
        with session_factory() as session:
            palette = session.get(Palette, palette_id)
            if palette is None:
                return _error_response(f"Palette {palette_id} not found", 404)
            session.delete(palette)
            session.commit()
            return jsonify({"deleted": True, "id": palette_id}), 200

    @app.get("/api/palettes/<int:palette_id>/export")
    def export_palette(palette_id: int) -> Response | tuple[Response, int]:
        export_format = request.args.get("format", "css").strip().lower()
        with session_factory() as session:
            palette = session.get(Palette, palette_id)
            if palette is None:
                return _error_response(f"Palette {palette_id} not found", 404)
            if export_format == "json":
                return jsonify(palette.to_dict()), 200
            if export_format == "css":
                css_content = export_palette_css(palette.name, palette.colors)
                return Response(css_content, status=200, mimetype="text/css")
            return _error_response("format must be css or json", 400, "format")

    @app.get("/api/contrast")
    def check_contrast() -> tuple[Response, int]:
        fg = request.args.get("fg", "")
        bg = request.args.get("bg", "")
        if not fg or not bg:
            return _error_response("Query parameters fg and bg are required", 400)
        try:
            result = contrast_ratio(fg, bg)
        except ValueError as exc:
            return _error_response(str(exc), 400)
        return jsonify(result), 200

    @app.get("/api/categories")
    def get_categories() -> tuple[Response, int]:
        with session_factory() as session:
            rows = (
                session.execute(select(Palette.category).distinct().order_by(Palette.category))
                .scalars()
                .all()
            )
        return jsonify({"categories": list(rows)}), 200

    @app.get("/api/stats")
    def get_stats() -> tuple[Response, int]:
        with session_factory() as session:
            palettes = list(session.execute(select(Palette)).scalars().all())

        total = len(palettes)
        favorites = sum(1 for p in palettes if p.is_favorite)
        total_likes = sum(p.likes for p in palettes)
        total_colors = sum(len(p.colors) for p in palettes)
        avg_colors = round(total_colors / total, 2) if total > 0 else 0.0

        by_category: dict[str, int] = {}
        tag_counter: Counter[str] = Counter()
        for p in palettes:
            by_category[p.category] = by_category.get(p.category, 0) + 1
            tag_counter.update(p.tags)

        top_tags = [{"tag": tag, "count": count} for tag, count in tag_counter.most_common(10)]

        return (
            jsonify(
                {
                    "total": total,
                    "favorites": favorites,
                    "total_likes": total_likes,
                    "total_colors": total_colors,
                    "average_colors": avg_colors,
                    "by_category": by_category,
                    "top_tags": top_tags,
                }
            ),
            200,
        )

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.getenv("PORT", "8000"))
    app.run(host="0.0.0.0", port=port, debug=False)
