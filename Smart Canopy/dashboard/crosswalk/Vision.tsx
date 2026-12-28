import { useEffect, useRef, useState } from "react";

export function Vision({
  onBusy,
  hosted,
}: {
  hosted: boolean;
  onBusy: (value: boolean) => void;
}) {
  const preview = useRef<HTMLVideoElement>(null);
  const [live, setLive] = useState(false),
    [replayReady, setReplayReady] = useState(false);
  const [source, setSource] = useState("");
  const [confidence, confidenceSet] = useState(0.25),
    [iou, setIou] = useState(0.5),
    [device, setDevice] = useState("auto");
  const [busy, setBusy] = useState(false),
    [cached, setCached] = useState(false),
    [message, say] = useState(""),
    [movie, setMovie] = useState(""),
    [csv, setCsv] = useState("");
  const [mode, setMode] = useState("Demo"),
    webcam = mode === "Webcam",
    demo = mode === "Demo",
    [file, setFile] = useState<File>(),
    [origin, setOrigin] = useState("real");
  useEffect(() => {
    if (!file) return;
    const url = URL.createObjectURL(file);
    setSource(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);
  useEffect(() => {
    onBusy(busy);
  }, [busy, onBusy]);
  useEffect(() => () => onBusy(false), [onBusy]);
  function clearResults() {
    setLive(false);
    setReplayReady(false);
    cleanup.current();
    setMovie("");
    setCsv("");

    say("");
  }
  const canvas = useRef<HTMLCanvasElement>(null),
    picker = useRef<HTMLInputElement>(null),
    frames = useRef(0);
  const cleanup = useRef(() => {}),
    finish = useRef(() => {});
  useEffect(() => () => cleanup.current(), []);
  async function run(file?: File) {
    preview.current?.pause();
    setReplayReady(false);
    setLive(false);
    cleanup.current();
    setMovie("");
    setCsv("");

    setCached(false);
    setBusy(true);
    say("Preparing detection…");
    let disposed = false,
      stopping = false,
      done = false,
      stream: MediaStream | undefined,
      ws: WebSocket | undefined;
    const urls: string[] = [];
    function release() {
      stream?.getTracks().forEach((t) => t.stop());
      ws?.close();
    }
    cleanup.current = () => {
      disposed = true;
      release();
      urls.forEach((url) => URL.revokeObjectURL(url));
    };
    finish.current = () => {
      stopping = true;
      say("Finishing video…");
      stream?.getTracks().forEach((t) => t.stop());
    };
    function fail(reason: string) {
      if (!disposed) {
        done = true;
        setBusy(false);
        say(reason);
        release();
      }
    }
    try {
      if (file && file.size > 100 * 1024 ** 2)
        throw Error("Select a video under 100 MB.");
      if (demo && !hosted) {
        const response = await fetch("/demo.mp4");
        if (!response.ok)
          throw Error("Demo unavailable. Choose a video instead.");
        file = new File([await response.blob()], "crosswalk.mp4", {
          type: "video/mp4",
        });
        if (disposed) return;
      }
      const camera = document.createElement("video"),
        capture = document.createElement("canvas");
      if (webcam) {
        stream = await navigator.mediaDevices.getUserMedia({
          video: { width: { ideal: 960 } },
          audio: false,
        });
        if (disposed) {
          release();
          return;
        }
        camera.srcObject = stream;
        camera.muted = true;
        camera.playsInline = true;
        await camera.play();
        capture.width = camera.videoWidth;
        capture.height = camera.videoHeight;
      }
      if (disposed) return;
      const socket = new WebSocket(
        (location.protocol === "https:" ? "wss://" : "ws://") +
          location.host +
          "/api/vision",
      );
      ws = socket;
      let parts: Blob[] = [],
        output = "",
        engine = "",
        started = 0,
        seconds = 0;
      const sendCamera = () => {
        if (socket.readyState !== 1) return;
        if (stopping) {
          socket.send(new Blob());
          return;
        }
        capture.getContext("2d")!.drawImage(camera, 0, 0);
        capture.toBlob(
          (b) => {
            if (socket.readyState === 1 && b) socket.send(b);
          },
          "image/jpeg",
          0.88,
        );
      };
      socket.onopen = () =>
        socket.send(
          JSON.stringify({
            camera: webcam,
            demo: demo && hosted,
            confidence,
            iou,
            device,
          }),
        );
      socket.onclose = () => {
        if (!done) fail("Connection closed. Try starting detection again.");
      };
      socket.onmessage = async (event) => {
        if (disposed) return;
        try {
          if (event.data instanceof Blob) {
            if (output) {
              parts.push(event.data);
              return;
            }
            const bitmap = await createImageBitmap(event.data);
            if (disposed) {
              bitmap.close();
              return;
            }
            const screen = canvas.current!;
            if (
              screen.width !== bitmap.width ||
              screen.height !== bitmap.height
            ) {
              screen.width = bitmap.width;
              screen.height = bitmap.height;
            }
            screen.getContext("2d")!.drawImage(bitmap, 0, 0);
            bitmap.close();
            if (!started) {
              started = performance.now();
              setLive(true);
            }
            if (!webcam)
              setTimeout(
                () => {
                  if (socket.readyState === 1)
                    socket.send(stopping ? "stop" : "next");
                },
                Math.max(0, started + seconds * 1000 - performance.now()),
              );
            else
              setTimeout(
                sendCamera,
                Math.max(
                  0,
                  100 - (performance.now() - started - seconds * 1000),
                ),
              );
            return;
          }
          const d = JSON.parse(event.data);
          if (d.error) return fail(d.error);
          if (d.ready) {
            engine = d.ready.toUpperCase();
            setCached(Boolean(d.cached));
            if (d.cached) engine = "Cached demo";
            say(d.cached ? "Preparing demo…" : "Processing on " + engine + "…");
            if (file) {
              for (let i = 0; i < file.size && !stopping; i += 524288) {
                while (
                  socket.bufferedAmount > 2097152 &&
                  socket.readyState === 1
                )
                  await new Promise((r) => setTimeout(r, 20));
                if (socket.readyState !== 1) return;
                socket.send(file.slice(i, i + 524288));
              }
              socket.send(new Blob());
            } else if (webcam) sendCamera();
          }
          if (d.counts) {
            frames.current = d.frame + 1;
            seconds = d.seconds;
            say(
              engine +
                " · " +
                seconds.toFixed(1) +
                " s · " +
                d.counts.Waiting +
                " waiting · " +
                d.counts.Moving +
                " moving · " +
                (d.counts.Tracking + d.counts.Detecting) +
                " new",
            );
          }
          if (d.file) {
            output = d.file;
            parts = [];
          }
          if (d.complete) {
            const url = URL.createObjectURL(
              new Blob(parts, {
                type: output === "tracks.csv" ? "text/csv" : "video/mp4",
              }),
            );
            urls.push(url);
            parts = [];
            if (output === "tracks.csv") {
              const source = file ? origin : "real";
              const rows = (await (await fetch(url)).text())
                .trimEnd()
                .split(/\r?\n/);
              if (disposed) return;
              const tagged = URL.createObjectURL(
                new Blob(
                  [
                    rows
                      .map((row, i) => row + "," + (i ? source : "origin"))
                      .join("\n") + "\n",
                  ],
                  { type: "text/csv" },
                ),
              );
              urls.push(tagged);
              setCsv(tagged);
            } else {
              done = true;
              setBusy(false);
              setMovie(url);
              say("Detection complete");
              release();
            }
          }
        } catch {
          fail("Could not display the tracked video. Try another clip.");
        }
      };
    } catch (e) {
      fail(String(e));
    }
  }
  return (
    <section className="vision perceptionCategory">
      <div className="categoryHeading">
        <h2>Pedestrian Detection &amp; Tracking</h2>
        <small>{hosted ? "Server" : "Local"} · YOLO11n · ByteTrack</small>
      </div>
      <p>Analyse a video or record a webcam clip.</p>
      <div className="modes" role="group" aria-label="Video source">
        {["Demo", "Video file", "Webcam"].map((source) => (
          <button
            key={source}
            aria-pressed={mode === source}
            disabled={busy}
            onClick={() => {
              if (source === mode) return;
              clearResults();
              setMode(source);
              setFile(undefined);
              setOrigin("real");
            }}
          >
            {source}
          </button>
        ))}
      </div>
      {mode === "Video file" && (
        <div className="filePick">
          <input
            hidden
            ref={picker}
            type="file"
            accept="video/*"
            onChange={(e) => {
              const f = e.target.files?.[0];
              e.target.value = "";
              if (!f) return;
              clearResults();
              setFile(f);
            }}
          />
          <button disabled={busy} onClick={() => picker.current?.click()}>
            {file ? "Replace video" : "Choose video"}
          </button>
          <span>{file ? file.name : "Up to 100 MB"}</span>
        </div>
      )}
      <div className="visionGrid">
        <label>
          Data origin
          <select
            disabled={busy || webcam || demo}
            value={webcam ? "real" : origin}
            onChange={(e) => setOrigin(e.target.value)}
          >
            <option>real</option>
            <option>simulated</option>
            <option>synthetic</option>
          </select>
        </label>
        <label>
          Device
          <select
            disabled={busy}
            value={device}
            onChange={(e) => setDevice(e.target.value)}
          >
            <option value="auto">
              {hosted ? "Auto · CPU" : "Auto · MPS / CPU"}
            </option>
            {!hosted && <option value="mps">Apple MPS</option>}
            <option value="cpu">CPU</option>
          </select>
        </label>
        <label>
          Confidence · {confidence.toFixed(2)}
          <input
            type="range"
            disabled={busy}
            min=".01"
            max="1"
            step=".01"
            value={confidence}
            onChange={(e) => confidenceSet(+e.target.value)}
          />
        </label>
        <label>
          Detection IoU · {iou.toFixed(2)}
          <input
            type="range"
            disabled={busy}
            min=".01"
            max="1"
            step=".01"
            value={iou}
            onChange={(e) => setIou(+e.target.value)}
          />
        </label>
      </div>
      <div className="visionActions">
        <span role="status" className={movie ? "complete" : ""}>
          {movie ? "✓ Detection complete" : message}
          {hosted && busy && !cached && message.startsWith("CPU ·") && (
            <small className="speedNote">
              Render’s free CPU may slow detection.
            </small>
          )}
        </span>
        {busy ? (
          <button onClick={() => finish.current()}>Finish</button>
        ) : (
          <button
            className="primary"
            disabled={!demo && !webcam && !file}
            onClick={() => void run(file)}
          >
            {webcam ? "Start webcam" : "Run detection"}
          </button>
        )}
      </div>
      {(demo || file || busy || movie) && (
        <div className="visionOutput">
          <div className="visionPlayer">
            {!movie && !webcam && (
              <video
                ref={preview}
                src={demo ? "/demo.mp4" : source || undefined}
                controls={!busy}
                muted
                playsInline
                preload="auto"
                aria-label="Original footage"
              />
            )}
            <canvas
              className={live && (busy || movie) ? "visible" : ""}
              ref={canvas}
            />
            {movie && (
              <video
                className={replayReady ? "replay visible" : "replay"}
                src={movie}
                controls
                playsInline
                preload="auto"
                onLoadedData={() => setReplayReady(true)}
                aria-label="Annotated replay"
              />
            )}
          </div>
        </div>
      )}
      {demo && !busy && !movie && (
        <div className="demoCredit">
          Demo footage ·{" "}
          <a
            target="_blank"
            rel="noreferrer"
            href="https://www.shutterstock.com/video/clip-3936424311-parnu-estonia---september-09-2025diverse-group"
          >
            Shutterstock ↗
          </a>
        </div>
      )}
      {movie && (
        <>
          <div className="visionKey">
            <span>
              <b>Waiting</b> · Limited movement for at least 2 seconds
            </span>
            <span>
              <b>Moving</b> · Movement detected
            </span>
          </div>

          <div className="visionTools">
            <a download="tracked.mp4" href={movie}>
              Download annotated MP4
            </a>
            {csv && (
              <a download="tracks.csv" href={csv}>
                Download tracks CSV
              </a>
            )}
          </div>
        </>
      )}
      {movie && csv && (
        <Evaluation demo={demo} predictions={csv} frames={frames.current} />
      )}
    </section>
  );
}

function Evaluation({
  demo,
  predictions,
  frames,
}: {
  demo: boolean;
  predictions: string;
  frames: number;
}) {
  const [useDemo, setUseDemo] = useState(demo);
  const picker = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File>(),
    [message, setMessage] = useState(""),
    [busy, setBusy] = useState(false);
  async function score() {
    if (!useDemo && !file) return;
    setBusy(true);
    setMessage("");
    try {
      let labels: string;
      if (useDemo) {
        const result = await fetch("/ground_truth.csv");
        if (!result.ok) throw Error("Demo labels could not be loaded.");
        // A run finished early may only contain a subset of the labeled frames.
        labels = (await result.text())
          .trim()
          .split(/\r?\n/)
          .filter((row, i) => i === 0 || Number(row.split(",")[0]) < frames)
          .join("\n");
      } else {
        if (!file) return;
        if (file.size > 4000000) throw Error("Labels must be under 4 MB.");
        labels = await file.text();
      }
      if (labels.split(/\r?\n/, 1)[0].includes("track_id")) {
        setMessage(
          "This file contains the detector’s predictions. Choose a CSV of boxes you marked by hand, or skip evaluation.",
        );
        return;
      }
      const response = await fetch("/api/vision/evaluate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          predictions: await (await fetch(predictions)).text(),
          labels,
          frames,
        }),
      });
      const m = await response.json();
      if (!response.ok)
        throw Error(
          typeof m.detail === "string" ? m.detail : "Check the label CSV.",
        );
      const pct = (n: number) => (n * 100).toFixed(1) + "%";
      setMessage(
        [
          m.frames + (m.frames === 1 ? " labeled frame" : " labeled frames"),
          "Precision " + pct(m.precision),
          "Recall " + pct(m.recall),
          "F1 " + pct(m.f1),
          "Mean matched IoU " + pct(m.mean_matched_iou),
        ].join(" · "),
      );
    } catch (e) {
      setMessage(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <details className="evaluate">
      <summary>Evaluate detection accuracy</summary>
      <p>
        To create <code>ground_truth.csv</code>, choose{" "}
        {frames < 5 ? "up to " + frames : "5-10"} representative frames (0-
        {frames - 1}) from the original video. Draw a box around each visible
        person. Save one row per box with the frame number and the pixel
        coordinates of its top-left and bottom-right corners.
      </p>
      <div className="csvHeader">
        CSV header <code>frame_index,x1,y1,x2,y2</code>
      </div>
      <div className="filePick evaluationActions">
        <input
          hidden
          ref={picker}
          type="file"
          accept=".csv"
          onChange={(e) => {
            const selected = e.target.files?.[0];
            if (!selected) return;
            e.target.value = "";
            setFile(selected);
            setUseDemo(false);
            setMessage("");
          }}
        />
        <button disabled={busy} onClick={() => picker.current?.click()}>
          Attach file
        </button>
        {!useDemo && file && <span>{file.name}</span>}
        {demo && (
          <label className="demoLabels">
            <input
              type="checkbox"
              checked={useDemo}
              disabled={busy}
              onChange={(e) => {
                setUseDemo(e.target.checked);
                setMessage("");
              }}
            />
            Use demo ground_truth.csv
          </label>
        )}
        <button
          className="primary"
          disabled={(!useDemo && !file) || busy}
          onClick={score}
        >
          Evaluate
        </button>
      </div>
      <p role="status">{message}</p>
    </details>
  );
}
