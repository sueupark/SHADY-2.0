import { useEffect, useRef, useState } from "react";

export function Vision() {
  const [confidence, confidenceSet] = useState(0.25),
    [iou, setIou] = useState(0.5),
    [device, setDevice] = useState("auto");
  const [busy, setBusy] = useState(false),
    [message, say] = useState(""),
    [movie, setMovie] = useState(""),
    [csv, setCsv] = useState(""),
    [metrics, setMetrics] = useState("");
  const [webcam, setWebcam] = useState(false),
    [file, setFile] = useState<File>(),
    [origin, setOrigin] = useState("real");
  function clearResults() {
    cleanup.current();
    setMovie("");
    setCsv("");
    setMetrics("");
    say("");
  }
  const canvas = useRef<HTMLCanvasElement>(null),
    labels = useRef<HTMLInputElement>(null);
  const cleanup = useRef(() => {}),
    finish = useRef(() => {});
  useEffect(() => () => cleanup.current(), []);
  async function run(file?: File) {
    cleanup.current();
    setMovie("");
    setCsv("");
    setMetrics("");
    setBusy(true);
    say("Loading YOLO11n…");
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
      const labelFile = labels.current?.files?.[0];
      if (file && labelFile && labelFile.size > 4000000)
        throw Error("Labels must be under 4 MB.");
      const text = file && labelFile ? await labelFile.text() : "";
      const camera = document.createElement("video"),
        capture = document.createElement("canvas");
      if (!file) {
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
      const socket = new WebSocket("ws://" + location.host + "/api/vision");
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
            camera: !file,
            confidence,
            iou,
            device,
            labels: text,
          }),
        );
      socket.onclose = () => {
        if (!done) fail("Connection closed. Check the local vision server.");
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
            if (!started) started = performance.now();
            if (file)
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
            say("Processing on " + engine + "…");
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
            } else sendCamera();
          }
          if (d.counts) {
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
          if (d.warning) setMetrics(d.warning);
          if (d.metrics) {
            const m = d.metrics,
              p = (v: number) => (v * 100).toFixed(1) + "%";
            setMetrics(
              "Detection at IoU ≥ 0.50 · " +
                m.frames +
                " labeled frames · Precision " +
                p(m.precision) +
                " · Recall " +
                p(m.recall) +
                " · F1 " +
                p(m.f1) +
                " · Mean matched IoU " +
                p(m.mean_matched_iou),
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
              say("Replay · " + engine + " · Silent MP4");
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
    <section className="vision">
      <div className="row">
        <h2>Computer vision</h2>
        <small>Local · YOLO11n · ByteTrack</small>
      </div>
      <p>Analyse a video or record a webcam clip.</p>
      <div className="modes" role="group" aria-label="Video source">
        {[false, true].map((camera) => (
          <button
            key={String(camera)}
            aria-pressed={webcam === camera}
            disabled={busy}
            onClick={() => {
              if (webcam !== camera) {
                clearResults();
                setFile(undefined);
                setWebcam(camera);
              }
            }}
          >
            {camera ? "Webcam" : "Video file"}
          </button>
        ))}
      </div>
      {!webcam && (
        <label>
          Video · up to 100 MB{" "}
          <input
            type="file"
            accept="video/*"
            disabled={busy}
            onChange={(e) => {
              clearResults();
              setFile(e.target.files?.[0]);
              if (labels.current) labels.current.value = "";
            }}
          />
        </label>
      )}
      <div className="visionGrid">
        <label>
          Data origin
          <select
            disabled={busy || webcam}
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
            <option value="auto">Auto · MPS / CPU</option>
            <option value="mps">Apple MPS</option>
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
      {file && (
        <details key={file.name}>
          <summary>Evaluate with ground truth</summary>
          <p>
            Attach a CSV with zero-based frame_index,x1,y1,x2,y2 in pixels. Only
            labeled frames are scored.
          </p>
          <input
            type="file"
            accept=".csv"
            aria-label="Ground truth CSV"
            disabled={busy}
            ref={labels}
          />
        </details>
      )}
      {busy ? (
        <button onClick={() => finish.current()}>Finish</button>
      ) : (
        <button
          className="primary"
          disabled={!webcam && !file}
          onClick={() => void run(file)}
        >
          {webcam ? "Start webcam" : "Run detection"}
        </button>
      )}
      {message && <p>{message}</p>}
      <canvas hidden={!busy} ref={canvas} />
      {movie && (
        <>
          <video src={movie} controls playsInline />
          <div className="visionKey">
            <span>
              <b>Waiting</b> · Limited movement for at least 2 seconds
            </span>
            <span>
              <b>Moving</b> · Movement detected
            </span>
          </div>
          <p>Video estimates are independent of the simulation below.</p>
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
      {metrics && <p>{metrics}</p>}
    </section>
  );
}
