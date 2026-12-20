"""
Fingerprint Matcher Flask Web Application
One-to-One Fingerprint Verification using NBIS MINDTCT and BOZORTH3.
"""

import os
import logging
from flask import Flask, render_template, request, jsonify
from dotenv import load_dotenv
from werkzeug.exceptions import RequestEntityTooLarge

from services.fingerprint_service import FingerprintService, FingerprintServiceError

# Load environment configuration from .env if present
load_dotenv()

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("fingerprint_app")

app = Flask(__name__)

# Security: Enforce 16 MB maximum upload payload size
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024

# Instantiate fingerprint service
fingerprint_service = FingerprintService()


@app.route("/", methods=["GET"])
def index():
    """
    Renders the main Fingerprint Matcher page.
    """
    tools_status = fingerprint_service.check_tools_availability()
    return render_template(
        "index.html",
        threshold=fingerprint_service.threshold,
        tools_status=tools_status
    )


@app.route("/compare", methods=["POST"])
def compare():
    """
    POST /compare
    Accepts two uploaded fingerprint files: 'reference' and 'probe'.
    Extracts minutiae using MINDTCT, compares them using BOZORTH3,
    and returns JSON match result.
    """
    logger.info("Received fingerprint comparison request.")

    if "reference" not in request.files:
        return jsonify({"success": False, "error": "Reference fingerprint file is missing."}), 400

    if "probe" not in request.files:
        return jsonify({"success": False, "error": "Probe fingerprint file ('Fingerprint to Verify') is missing."}), 400

    reference_file = request.files["reference"]
    probe_file = request.files["probe"]

    try:
        result = fingerprint_service.compare_fingerprints(reference_file, probe_file)
        return jsonify(result), 200

    except FingerprintServiceError as fse:
        logger.warning(f"Comparison validation or service error: {fse}")
        return jsonify({"success": False, "error": str(fse)}), 400

    except Exception as exc:
        logger.exception(f"Unexpected server error during comparison: {exc}")
        return jsonify({
            "success": False,
            "error": "An unexpected error occurred while processing the fingerprints. Please try again."
        }), 500


@app.route("/health", methods=["GET"])
def health():
    """
    GET /health
    Health and configuration status endpoint.
    Reports the operational availability of NBIS MINDTCT and BOZORTH3.
    """
    status = fingerprint_service.check_tools_availability()
    http_code = 200 if status["ready"] else 503
    return jsonify(status), http_code


@app.errorhandler(RequestEntityTooLarge)
def handle_file_too_large(error):
    """Graceful JSON handler for uploads exceeding MAX_CONTENT_LENGTH."""
    return jsonify({
        "success": False,
        "error": "File size exceeds the 16MB limit. Please upload a smaller fingerprint image."
    }), 413


if __name__ == "__main__":
    host = os.getenv("FLASK_HOST", "127.0.0.1")
    port = int(os.getenv("FLASK_PORT", 5000))
    debug = os.getenv("FLASK_DEBUG", "True").lower() in ("true", "1", "yes")

    print("\n" + "=" * 60)
    print("  FINGERPRINT MATCHER (NBIS MINDTCT • BOZORTH3)")
    print("=" * 60)
    print(f" * Server running on: http://{host}:{port}")
    print(f" * Configured Threshold: {fingerprint_service.threshold}")
    print(f" * MINDTCT Command: {fingerprint_service.mindtct_cmd}")
    print(f" * BOZORTH3 Command: {fingerprint_service.bozorth3_cmd}")

    startup_check = fingerprint_service.check_tools_availability()
    if startup_check["ready"]:
        mode_str = " (via WSL)" if startup_check.get("is_wsl") else ""
        print(f" * NBIS Status: READY (MINDTCT & BOZORTH3 operational{mode_str})")
    else:
        print(" * NBIS Status: WARNING (MINDTCT or BOZORTH3 not found on PATH)")
        print("   -> Set NBIS_MINDTCT and NBIS_BOZORTH3 in .env or run in Linux/WSL")
    print("=" * 60 + "\n")

    app.run(host=host, port=port, debug=debug)
