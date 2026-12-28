# Crosswalk dashboard

After [setup](../requirements/README.md), run `make serve` from the project root and open the [dashboard](http://127.0.0.1:8767/). Rebuild with `make dashboard` after editing the frontend.

## Explore the simulation

| Tab | What to look for |
| --- | --- |
| **Overview** | Blue dots mark people waiting. Gray dots mark moving or unconfirmed pedestrians. The shaded area shows who is under the canopy. |
| **Perception** | Turn on track IDs, paths or the occupancy heatmap to see how the system identifies a queue. |
| **Intelligence & analytics** | Compare the model’s prediction with the controller’s target and review movement history, feedback and energy estimates. |
| **System controls** | Adjust weather, pedestrian flow and signal timing. Switch to **MANUAL** to choose an extension. |

## Try a scenario

Start with **Rain** at **1×** and select **Reset**. Watch the canopy extend as the queue grows. Select **Empty** to stop new arrivals. People already on screen finish their trips, and the controller waits for a gap before retracting.

Changing scenarios preserves the canopy position and recent demand. **Reset** clears both. Use **Pause** to inspect a decision.

## Feedback and results

**Save correction** records your preferred extension even if a safety check limits movement. Only explicit corrections count as training feedback. The strategy comparison shows saved experiment results, so changing sliders does not update it.

To replay [recorded tracks](../data/README.md), start the server with `SHADY_RUN=logs/crossing make serve` and select replay. Weather, signals and canopy movement remain simulated.

## Track pedestrians in video

Open **Perception → Pedestrian Detection & Tracking** on localhost or Render. Play the preselected Shutterstock demo or choose **Video file** to upload your own clip. Adjust confidence and IoU, then select **Run detection**. For live video, select **Webcam** and **Start webcam**. Render processes footage on its CPU. Locally, Auto selects Apple MPS when PyTorch reports it available and otherwise uses CPU. Put the Ultralytics YOLO11n checkpoint at `models/yolo11n.pt` on a fresh checkout. The checkpoint is excluded from Git.

Use a fixed camera. ByteTrack assigns IDs, and the app estimates waiting when a person's foot position stays within 12% of their box height (at least five pixels) for two seconds. Camera motion, occlusion and ID changes can affect these estimates. They do not establish intent.

Choose a video up to 100 MB. Processing can run slower than playback. Finish saves the processed portion. Download the silent MP4 and track CSV before leaving the tab. The webcam export uses 10 fps. Runs stop at 18,000 frames or approximately 150 MB of encoded video. Temporary files are removed when the session ends.

After detection, open **Evaluate detection accuracy** below the downloads. Use the built-in demo labels or supply independent labels for the processed frames. The tracks CSV already contains the predictions. Use zero-based CSV columns `frame_index,x1,y1,x2,y2` with one row per person. For a labeled empty frame leave all four coordinates blank. Scores use labeled frames only and a fixed 0.50 IoU match threshold. The IoU slider controls detection suppression separately.
