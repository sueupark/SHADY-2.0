# Canopy extension models

The dashboard starts with a Random Forest trained on synthetic scenarios. When a retrained model is available, the service uses it to predict the preferred canopy extension.

| File | Purpose |
| --- | --- |
| `crosswalk/forest_initial.joblib` | Baseline model for the dashboard and energy experiments |
| `crosswalk/forest_retrained.joblib` | Updated model trained with saved corrections |
| `crosswalk/feedback_demo.joblib` | Separate feedback experiment used only for evaluation |
| `extension.joblib` | Original five-feature model for the bench service and earlier dashboard |

Run `make crosswalk-results` from the project root to regenerate the baseline and feedback demo. Keep saved models with their training data and feedback history. Only load joblib files from trusted sources.
