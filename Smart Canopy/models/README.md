# Models

extension.joblib contains the trained synthetic Random Forest, latest incorporated feedback ID and last comparison. Keep it with the corresponding database and training CSV. The perception CLI separately resolves published YOLO weights and logs their SHA-256 in run_meta.json.

The revised service loads crosswalk/forest_initial.joblib or the latest live crosswalk/forest_retrained.joblib. The separate crosswalk/feedback_demo.joblib never drives the live service. The ESP32 bench retains its original model.
