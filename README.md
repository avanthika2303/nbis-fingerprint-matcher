# NBIS Fingerprint Matcher

A small Flask web app for **one-to-one fingerprint verification**. It extracts minutiae with **NBIS MINDTCT** and compares them with **NBIS BOZORTH3**, then reports a match score and a `MATCH` / `NO MATCH` decision.

![Python](https://img.shields.io/badge/python-3.10%2B-blue) ![Flask](https://img.shields.io/badge/flask-3.x-black) ![NBIS](https://img.shields.io/badge/NBIS-MINDTCT%20%7C%20BOZORTH3-green)

![Fingerprint Matcher UI](docs/screenshot.jpg)

## Features

- Upload a **reference** fingerprint and a **probe** fingerprint and compare them 1:1.
- Minutiae extraction via `mindtct` and matching via `bozorth3` (NIST NBIS).
- Configurable match threshold (`MATCH_THRESHOLD`, default `40`).
- Supports `PNG`, `JPG/JPEG`, `BMP`, and `WSQ` images (max 16 MB).
- Sample fingerprint images included in [`samples/`](samples/).
- Health endpoint for checking tool availability.
- Uploaded files are processed in a temporary workspace and cleaned up automatically (no permanent storage).

## Project structure

```text
.
├── app.py                     # Flask app (routes: /, /compare, /health)
├── services/
│   └── fingerprint_service.py # NBIS integration (MINDTCT + BOZORTH3)
├── templates/
│   └── index.html             # Web UI
├── static/
│   ├── script.js
│   └── style.css
├── samples/                   # Sample fingerprint images for testing
├── generate_samples.py        # Utility to (re)generate sample images
├── requirements.txt
├── .env.example
└── .gitignore
```

## Prerequisites

1. **Python 3.10+**
2. **NBIS tools installed** (`mindtct` and `bozorth3`) available either:
   - natively on your system PATH, or
   - inside **WSL** (the app auto-detects WSL on Windows and runs the tools there).

> On Windows, this project works out of the box if NBIS is installed in WSL (e.g. `/usr/local/bin/mindtct` and `/usr/local/bin/bozorth3`).

### Installing NBIS (Linux / WSL)

Build and install NBIS from source (example):

```bash
# dependencies (Ubuntu/Debian)
sudo apt update
sudo apt install -y build-essential cmake libx11-dev libxmu-dev

# build NBIS (from the NBIS source directory)
mkdir -p build && cd build
cmake .. -DCMAKE_INSTALL_PREFIX=/usr/local
make -j$(nproc)
sudo make install

# verify
which mindtct bozorth3
```

> NBIS source: https://www.nist.gov/services-resources/software/nist-biometric-image-software-nbis

## Setup

```powershell
# 1. Clone the repo
git clone https://github.com/avanthika2303/nbis-fingerprint-matcher.git
cd nbis-fingerprint-matcher

# 2. (Optional) create a virtual environment
python -m venv .venv
.venv\Scripts\activate

# 3. Install Python dependencies
pip install -r requirements.txt

# 4. Configure environment
copy .env.example .env
# Edit .env if your NBIS paths/threshold differ
```

### Configuration (`.env`)

| Variable | Default | Description |
|---|---|---|
| `NBIS_MINDTCT` | `mindtct` | Path/command for the MINDTCT executable (or a WSL path like `/usr/local/bin/mindtct`). |
| `NBIS_BOZORTH3` | `bozorth3` | Path/command for the BOZORTH3 executable. |
| `MATCH_THRESHOLD` | `40` | Score threshold. `score >= threshold` → `MATCH`, else `NO MATCH`. |
| `FLASK_HOST` | `127.0.0.1` | Server host. |
| `FLASK_PORT` | `5000` | Server port. |
| `FLASK_DEBUG` | `True` | Flask debug mode. |

## Run

```powershell
python app.py
```

Then open http://127.0.0.1:5000 in your browser.

## Usage

1. Open the web UI.
2. Upload a **Reference Fingerprint**.
3. Upload a **Fingerprint to Verify (Probe)**.
4. Click compare to see the BOZORTH3 score and the match decision.

You can use the bundled sample images in [`samples/`](samples/):
- `sample_ref.png` vs `sample_same.png` → expected **MATCH**
- `sample_ref.png` vs `sample_diff.png` → expected **NO MATCH**

## API

### `GET /health`
Returns tool availability and configuration.

```json
{
  "ready": true,
  "threshold": 40,
  "is_wsl": true,
  "mindtct": { "configured": "mindtct", "resolved": "wsl /usr/local/bin/mindtct", "available": true },
  "bozorth3": { "configured": "bozorth3", "resolved": "wsl /usr/local/bin/bozorth3", "available": true }
}
```

### `POST /compare`
Multipart form fields:
- `reference` — reference fingerprint image
- `probe` — probe fingerprint image

Example response:

```json
{
  "success": true,
  "score": 53,
  "threshold": 40,
  "decision": "MATCH",
  "details": {
    "reference_minutiae": 35,
    "probe_minutiae": 37,
    "reference_filename": "sample_ref.png",
    "probe_filename": "sample_same.png"
  }
}
```

## Notes

- BOZORTH3 scores are not percentages; they are raw matcher scores. A common practical threshold is around `40` (genuine pairs often score higher, impostor pairs lower), but the right threshold depends on your data.
- The service validates/normalizes non-WSQ images to 8-bit grayscale JPEG (500 DPI) before minutiae extraction.
- Temporary files are deleted after each comparison.

## Troubleshooting

- **`NBIS executable 'MINDTCT' was not found...` / `/health` shows `ready: false`**
  - Make sure `mindtct` and `bozorth3` are installed and on PATH (or inside WSL).
  - Set explicit paths in `.env` (e.g. `NBIS_MINDTCT=/usr/local/bin/mindtct`).
  - On Windows, confirm WSL is installed and the tools are available: `wsl which mindtct bozorth3`.
- **`MINDTCT ... did not generate the required minutiae file (.xyt)`**
  - The image may be low quality or not a real fingerprint. Try a clearer image or one of the files in [`samples/`](samples/).
- **Comparison returns a low score for the same finger**
  - Fingerprint alignment/quality matters. Try higher-quality captures and adjust `MATCH_THRESHOLD` for your dataset.
- **Port already in use**
  - Change `FLASK_PORT` in `.env` (e.g. `5001`) and restart.

## License

This project is licensed under the MIT License — see [LICENSE](LICENSE).
