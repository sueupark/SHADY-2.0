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
