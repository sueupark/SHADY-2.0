# SHADY 2.0 on Render

The Docker service runs the same dashboard as the local app. Perception includes the crosswalk demo, uploads, webcam capture, tracking overlays, annotated MP4 and CSV downloads, and detection evaluation. The simulation remains separate. Public mode isolates visitor feedback and keeps the physical actuator disconnected.

## Deploy

For the full GitHub repository, use the root `render.yaml` Blueprint. It sets the service root to `Smart Canopy`. For an existing Docker web service, use that same root directory, Dockerfile `./Dockerfile`, build context `.`, and health check `/healthz`. Deploy the latest commit. Ensure Git includes `models/yolo11n.pt`, the initial forest, `dashboard/crosswalk/demo.mp4` and `dashboard/crosswalk/ground_truth.csv`.

For a standalone deployment, run `make render-package` from Smart Canopy. Extract `SHADY-Render.zip` into a repository root and use its own Blueprint with no root directory override. The package includes the demo and model weights. Confirm you have permission to publish them before sharing the service.

## Verify

Open `/healthz` and check the vision field. Open `/#perception`, run detection on the selected demo, then evaluate using the supplied labels. The five annotated frames are a sample. Test an upload and allow browser camera access over HTTPS for webcam capture.

To check an extracted package locally, install the Dockerfile dependencies and httpx, run `npm ci --include=dev --prefix dashboard` and `npm run crosswalk:render --prefix dashboard`, then run these checks from the extracted root using the original repository's scripts.

```sh
SHADY_PUBLIC=1 PYTHONPATH=src python /path/to/scripts/check_render.py
SHADY_PUBLIC=1 PYTHONPATH=src python /path/to/scripts/check_render_vision.py
```

## Detection performance

The Docker build runs YOLO11n and ByteTrack on every demo frame. The hosted demo reuses those detections only when the video, model, confidence and IoU match. The interface labels this mode “Cached demo”. Other settings, uploads and webcams use fresh detections. No uploaded footage is cached. The local app continues to analyse the demo live.

To exercise the cache comparison in the extracted package, run `SHADY_PUBLIC=1 PYTHONPATH=src python -c "from shady.api.vision import build_demo_cache; build_demo_cache()"` before the vision check.

## Runtime limits

The Blueprint retains the free plan. Its 512 MB memory and 0.1 CPU can be insufficient for PyTorch, tracking and encoding. Use a larger CPU instance if the process is killed or processing is too slow. Apple MPS remains available on compatible local Macs.

One worker accepts one active detection run at a time. Server processing uses temporary files and a 90-second input timeout. Upload MP4, MOV, WebM, MKV or AVI up to 100 MB. Download results before leaving the tab. Hosted camera frames and uploads go to the server. Only use footage you can share with the service. The public endpoint has no authentication. Restrict access before accepting sensitive footage.

[Render compute plans](https://render.com/docs/compute-plans) · [Free service limits](https://render.com/docs/free)
