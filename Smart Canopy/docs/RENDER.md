# SHADY 2.0 · Render simulation

A single Docker web service builds the React/TypeScript crosswalk dashboard and serves it alongside FastAPI. The browser uses relative /api URLs. The included initial Random Forest uses synthetic data. Pedestrians and actuator movement are simulated. The hardware driver, firmware, private databases, raw recordings and local settings are excluded.

## Upload to GitHub

1. In the original development workspace, run `make render-package` after changes. This produces the upload folder and ZIP. If you already have this packaged README at the repository root, skip generation.
2. Create an empty private repository at [GitHub](https://github.com/new). Leave the README, license and .gitignore options unselected.
3. Use **uploading an existing file** or **Add file → Upload files**. Drag the contents of the extracted ZIP into the upload area. Commit to main. Do not upload the ZIP itself, the outer folder or the full development workspace. Use Command + Shift + . in Finder to reveal .dockerignore. The public package contains only the listed runtime files even if the browser omits this hidden file.
4. At the repository root check Dockerfile, render.yaml, dashboard, config, src, requirements, models, data and reports. Confirm models/crosswalk/forest_initial.joblib and data/synthetic/crosswalk/scenarios.csv are present. Use only your own trusted model artifact.

## Deploy on Render

1. Sign in to [Render](https://dashboard.render.com/), connect GitHub and grant access to this repository.
2. Choose **New → Blueprint**, select the repository and main branch. Use the root render.yaml. Name the Blueprint, review the proposed single Free web service, then apply it. No secrets, database or separate frontend service are required.
3. Alternatively create **one** Web Service from the same repository. Select Docker, leave Root Directory blank, use ./Dockerfile, choose Free and set the health check to /healthz. Leave the Docker command unset. The image defaults to public mode and uses Render's PORT.
4. When live, open the generated onrender.com URL. Check /healthz for status ok and mode simulation. Open /api/status and verify public_demo is true, hardware.connected is false and hardware.position is null. The Overview starts empty. Wait for a queue or choose 4×. Verify predictions, AUTO, MANUAL, saved corrections and chart updates. Never enter physical hardware credentials.
5. Push changes to the connected branch for subsequent deployments. Render's build log lists errors. Missing COPY inputs usually mean the uploaded files are nested or missing. A cold start can take about a minute.

## Public demo limits

- One worker serves at most eight simultaneous simulation sessions. A new page load starts a fresh random session. Sessions expire after ten minutes without simulation updates. Hidden tabs suspend polling. Close spare tabs when done.
- Each session has temporary SQLite history and corrections. Every five minutes the worker checks for new corrections and fits a session-specific candidate against the original synthetic training data. It evaluates both models on the same held-out split. Reset clears the scene and retains this tab's feedback. There is no account authentication. Treat all entries as non-sensitive demo data.
- Render Free sleeps after 15 minutes without inbound traffic. Restart, redeploy and sleep lose all temporary changes. The bundled forest and original reports remain available. Export or persist research feedback separately before using a hosted demo for studies.
- The service is a demonstration with illustrative clearance checks. No real hardware or live camera routes are provided. Keep one worker because simulation state lives in memory.
- For local container testing, run `docker build -t shady-render .` and `docker run --rm -p 127.0.0.1:10000:10000 shady-render`. Open http://127.0.0.1:10000/.

[GitHub upload instructions](https://docs.github.com/en/repositories/working-with-files/managing-files-in-a-repository/adding-a-file-to-a-repository) · [Render Blueprints](https://render.com/docs/infrastructure-as-code) · [Free hosting limits](https://render.com/docs/free)
