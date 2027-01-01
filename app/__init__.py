"""ConsumeSafe web application."""

from __future__ import annotations

from dataclasses import asdict

from flask import Flask, Response, jsonify, render_template, request

from .catalog import MAX_QUERY_LENGTH, Catalog

POPULAR = ["Coca-Cola", "Carrefour", "McDonald's", "HP", "Boga", "Aziza"]

SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'none'; style-src 'self'; img-src 'self'; "
        "form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), geolocation=(), microphone=()",
    "Cross-Origin-Opener-Policy": "same-origin",
}


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024
    app.json.ensure_ascii = False
    catalog = Catalog.load()

    @app.context_processor
    def shared_values() -> dict:
        return {"source": catalog.source, "max_length": MAX_QUERY_LENGTH}

    @app.after_request
    def add_security_headers(response: Response) -> Response:
        for name, value in SECURITY_HEADERS.items():
            response.headers[name] = value
        return response

    @app.get("/")
    def home() -> str:
        result = catalog.check(request.args.get("q", ""))
        return render_template("home.html", result=result, popular=POPULAR, names=catalog.names)

    @app.get("/list")
    def full_list() -> str:
        return render_template(
            "list.html",
            boycott=sorted(catalog.boycott.values(), key=lambda b: (b.category, b.name)),
            tunisian=sorted(catalog.tunisian.values(), key=lambda t: (t.category, t.name)),
        )

    @app.get("/about")
    def about() -> str:
        return render_template("about.html")

    @app.get("/api/check")
    def api_check():
        result = catalog.check(request.args.get("q", ""))
        if result.status == "empty":
            return jsonify(error="Add a product name, for example /api/check?q=coca"), 400
        return jsonify(asdict(result))

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("404.html"), 404

    return app
