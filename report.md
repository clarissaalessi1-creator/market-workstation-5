# Assignment 4.3 — NOVA TERMINAL
## AI-assisted automated trading and interaction

Repository: https://github.com/clarissaalessi1-creator/market-workstation-5

Implementation commit: `23f93612ee93b318f53dce7798e61574582b4ab0`

Demonstration: https://drive.google.com/file/d/1f3moOsm7RkQG7W49ujxcHVdiMqIjp-iY/view?usp=sharing

Automated checks: https://github.com/clarissaalessi1-creator/market-workstation-5/actions/runs/47193118044

## Architecture and decision API

The existing Vue and FastAPI workstation uses stored AAPL one-minute observations and completed-candle SMA indicators. The new POST /api/ai/decision endpoint sends recent completed bars, SMA windows, the latest indicator and simulated account context to the configured OpenAI text model (default gpt-4o-mini). The model is asked for JSON containing BUY, SELL or HOLD and an explanation. JSON mode is requested, and the application independently checks the decision enum and nonempty explanation. Invalid responses or provider failures produce a safe HOLD and skipped action. A directional decision must agree with the SMA crossover before becoming eligible.

## Automated paper trading

The browser's automatic bot requests decisions every 20 seconds while enabled. Duplicate completed candles are skipped. Eligible decisions are queued for a subsequent completed bar's opening price. The separate in-memory paper account begins with $10,000, uses one share per entry and a $1 simulated fee. Funds, existing holdings and finite positive execution prices are checked. The interface displays the decision, explanation, action, activity history, cash, shares, cost basis, realized and unrealized P/L and equity. No real brokerage is connected. Restarting the backend resets this account. Historical bar revisions, polling delays and assumed execution prices limit realism.

## AI interaction

- Chat: POST /api/ai/chat supplies stored market observations, default SMA context, account state and recent activity alongside the user's question. It is intended to explain the workstation, not execute orders.
- Vision: POST /api/ai/vision sends a PNG screenshot captured from the chart to the vision-capable model. The application checks the image format prefix and size. A visible response discussed short and long SMA values, volume and crossover markers. Model interpretations may be inaccurate and should be compared with the chart.
- Live speech: POST /api/ai/audio exchanges a browser WebRTC offer for an OpenAI Realtime API answer. The session receives a snapshot of market and account context and recent activity. Microphone input and spoken output travel over the peer connection. The session is explanatory only and cannot place orders. The interface provides connection status, transcript and disconnect controls; errors and connection timeout trigger cleanup.

## Verification and evidence log

GitHub Actions run 26 completed successfully for the implementation commit. The existing Python and browser checks are retained; five additional Python tests cover invalid JSON/decision fields, mocked provider outage, crossover disagreement, checked simulated fill and missing audio credentials. The fill fixture checks a $100 purchase plus $1 fee against $10,000 initial cash: $9,899 cash, one share and $9,999 equity. These are mocked or deterministic tests, not evidence of live model execution. The audio test checks missing credentials rather than a live network interruption.

Observed development evidence, December 3, 2026:
- 2:57 PM: API authentication returned HTTP 200.
- 3:01 PM: all four AI interface sections appeared; Yahoo quote receipt and 3,600 stored candles were visible.
- 3:05 PM: a direct model request returned insufficient_quota / credit_balance_exhausted. Credits were added and the student reported successful AI responses.
- 3:10–3:11 PM: automatic bot controls were active; invalid-response fallback and duplicate-candle skipping were visible. Cash and equity remained $10,000 with zero shares. JSON response mode was added to address a possible formatting issue.
- 5:02 PM: a decision request remained pending in the screenshot; backend restart and credential reload were recommended.
- 5:19 PM: a chart interpretation was visible and npm ci reported zero vulnerabilities; Vite production build succeeded in 535 ms. Installation-script warnings did not block compilation.

The student reported running the tests and working AI features. A fresh-clone verification procedure was provided (clone repository, create virtual environment, install backend requirements, run unittest discovery, npm ci and npm run build). The supplied screenshot confirms the frontend build, but does not independently establish the clone path or Python test output. Successful live voice exchange and a successful live checked model decision/fill were not independently verified from the supplied screenshots. The linked recording is supplied as demonstration evidence; its contents and public access were not independently checked.

## Written development process and AI-use disclosure

ChatGPT assisted substantially with generating and committing backend and frontend code, designing the validation and paper-account rules, writing tests, troubleshooting and preparing documentation. I operated the local workstation, configured credentials, tested features and recorded the demonstration. The API key was loaded through a local environment variable rather than included in the repository.

Development proceeded from the existing SMA backtest to a separate AI decision engine, FastAPI endpoints, dashboard controls and WebRTC audio. Authentication initially succeeded while model generation failed because the account lacked credits. A direct terminal request isolated the billing error. Later, invalid-response fallback prompted a JSON-mode change; the exact cause of every failed decision was not established. The screenshots demonstrate that invalid responses and repeated candles did not change the simulated account. Automated tests and CI provide reproducible checks, while live-provider behavior must be evaluated separately.

This written process explanation is supplied instead of a separate process screencast. The assignment requests a screencast, so this substitution may not satisfy that requirement.

## Supporting code and limitations

- backend/ai_engine.py: provider request, response validation and paper execution.
- backend/main.py: decision, chat, vision and audio endpoints.
- backend/test_ai_engine.py: mocked and deterministic safeguards.
- frontend/src/App.vue: AI dashboard and WebRTC controls.
- frontend/tests/dashboard.spec.cjs: existing browser smoke checks.
- .github/workflows/checks.yml: push-time automated checks.

The bot is educational, not a prediction of profitability. Automatic checks depend on the browser remaining open. Audio context is a session-start snapshot. Provider access, latency and billing can affect availability. All trading remains simulated.
