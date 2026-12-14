# Simulated NAO emotion benchmark

Run the local Qwen3 and Webots Studio on port 7860 using the [live NAO setup](../README.md#launch-live-nao-in-codespaces). From the repository root, with the frontend dependencies installed, run:

```sh
npm --prefix frontend ci
(cd frontend && npx playwright install chromium)
npm --prefix frontend run benchmark:emotion
```

Set `CHROMIUM_PATH` to an installed Chromium executable to use it instead. Pass `-- --url http://127.0.0.1:17860 --output /path/to/new-run` for another local port and a fresh output directory. The default destination is `frontend/pilot-results/emotion-<timestamp>`. A smoke run can use `-- --limit 2`. JSON records both the attempted and available case counts. The runner requires the pinned local Qwen3 profile and a connected Webots controller with all five approved clips. Run it on a private Studio instance reserved for the benchmark so other sessions cannot queue a motion while a case is running.

Use `EMORA_WEBOTS_MOTION_PROFILE=baseline-v1` when starting Webots to reproduce the motion library used for the reported run. New reports record the active profile so timing measurements from different libraries can be identified.

## Protocol

The [frozen profile](emotion_benchmark_v1.json) contains 40 original synthetic English prompts, eight for each intended robot expression. It includes direct and indirect expressions, mixed cues, negation, and two corrections with a prior turn. The labels were assigned before the benchmark run. Each case uses a fresh Condition C session. The model receives the conversation text. The runner uses the expected labels only for scoring.

Chromium submits each prompt through the normal conversation interface and starts combined speech and Webots playback. The speech start and end events are instrumented. The runner reads the actual Webots controller status and the linked browser and controller export records. CSV contains one row per test case. JSON adds model identity, browser version, a SHA-256 hash of the prompt profile, confusion matrices and summaries. The runner records trial errors, and reports are written even when individual cases fail. A run with trial errors exits with a nonzero status.

## Metrics

- **User emotion agreement** compares the logged provisional affect with the expected affect. **Robot expression agreement** separately compares the robot's chosen expression with the expected display. The confusion matrices have an unavailable column. Macro F1 averages the classes represented in the expected labels.
- **Motion completion** counts actual Webots controller completions. **Correct expression delivered** requires the expected expression and clip to be selected and that same clip to complete. Both rates use all attempted cases.
- **Browser speech-to-motion** measures instrumented speech start to browser observation of motion start. This includes polling delay. **Webots queue-to-start** is measured by the server, and **clip duration** is measured in simulator time. Median and 95th percentile use available measurements and report their sample counts.

These prompts measure software behavior against authored labels. The results describe this sample and runtime. Acoustic emotion recognition, audible speech timing, observer recognition and physical NAO remain separate evaluations. Keep future benchmark labels frozen and use a separate development set for tuning.

## Observed baseline

The 13 December 2026 run used the interaction code from `c9b75b6`, native Webots R2025a with the official NAO V5, local `qwen3-0.6b-q4_k_m`, and Chromium 156. All 40 Webots clips completed. Correct expression was selected and delivered in **24 of 40 cases (60%)**. Robot-expression macro F1 was **0.626** and user-emotion macro F1 was **0.645**. Clarification matched the expected policy in 38 of 40 cases and repair in 39 of 40. There were zero model fallbacks and zero paid calls. These scores describe the combined model and local affect policy.

| Target expression | Correctly delivered | Actual motion completions |
| --- | ---: | ---: |
| Neutral | 8/8 | 8/8 |
| Joy | 5/8 | 8/8 |
| Concern | 5/8 | 8/8 |
| Surprise | 3/8 | 8/8 |
| Excitement | 3/8 | 8/8 |

All 16 expression misses selected neutral. The five indirect surprise cases and five indirect excitement cases all went neutral. Two concern cases also went neutral while asking clarification. Both explicitly named a feeling and included a negation about a different part of the situation. These patterns give concrete targets for a separate development set.

| Measurement | Median (ms) | 95th percentile (ms) |
| --- | ---: | ---: |
| Backend response | 3698.6 | 4940.7 |
| Browser speech-start to observed motion-start | 223.5 | 437.0 |
| Server queue to Webots start | 144.5 | 275.0 |
| Webots clip duration in simulator time | 672.0 | 1600.0 |

Each timing has 40 observations from this software run. The [JSON report](results/nao-expression-benchmark-v1.json) contains the full confusion matrices. The [CSV report](results/nao-expression-benchmark-v1.csv) contains the per-case observations.
