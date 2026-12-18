# VisionPulse backend

The local API handles CCTV uploads, motion detection, analytics, reports and notifications for the [Streamlit dashboard](https://github.com/kazimsalmani2-sudo/cctv-frontend). It initializes a new local data/ directory on first run.

## Code layout

**backend/** contains the service entry points and configuration. Use **ai/** for inference, **processing/** for video jobs, **storage/** for records and media, and **reports/** for analytics.

## Run from this repository in PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m backend.setup_models
python -m backend.api
```

Start the frontend in a second terminal. The API listens on 127.0.0.1:8765. Set VISIONPULSE_PORT in both terminals to change the port. This is a single-user setup. The API has no authentication and should stay on loopback.

## Local database

The default is file storage. To use MongoDB, start the local MongoDB service before the API and set the following options in `.env`.

```dotenv
VISIONPULSE_STORAGE=mongodb
MONGODB_URI=mongodb://127.0.0.1:27017
MONGODB_DATABASE=visionpulse
VISIONPULSE_DATA_DIR=data
```

On the first launch the backend imports the managed CSV tables, settings, application state and notifications into a dedicated empty database. The metadata marker associates that database with one media folder. Startup refuses an unrelated database. Check **Settings → Storage** to see the active backend.

MongoDB is authoritative for videos, frame_metrics, processing_history, motion_events, activity_logs, notifications and state. CSV/JSON copies are maintained locally. The existing Pandas interface publishes ordered table snapshots through temporary collections, so the database user needs collection creation and rename privileges. This is intended for a single local application instance. Videos, evidence, detailed session results and report exports stay on disk.

Use a dedicated data directory. The cleanup action removes its uploads, processed and exports contents and resets managed records. Keep backups of both the database and media folder. The backend does not silently switch storage on connection failure. For a deliberate file-only setup use `VISIONPULSE_STORAGE=files` and restart. Changes in file-only mode are not merged back into an existing MongoDB database.

Run the optional integration test using a disposable local database in PowerShell.

```powershell
$env:VISIONPULSE_TEST_MONGO = "1"
python -m pytest -q tests/test_mongodb.py
```

## Computer vision

The setup command downloads and checks YOLO11 nano, YOLO11 small, YOLOv8 nano and YOLO11 nano pose weights in models/. Inference runs locally on sampled frames using PyTorch, with CPU fallback. Each job starts a fresh ByteTrack session. Completed runs are saved individually under data/processed/sessions/. The motion-only mode skips both networks.

Occupancy counts visible people per sample. A track ID can change across occlusions. Activity estimates use joint geometry and bounding-box movement, not a trained action classifier. Camera movement may produce false movement. Paths are in processed video pixels.

## Tests

Install pytest and run `python -m pytest -q tests/test_backend.py`. For the complete integration suite, clone cctv-frontend alongside this repository, install its requirements into the test environment and run `python -m pytest -q`. Tests use temporary storage and synthetic footage.
