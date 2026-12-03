# Assignment 4 — Part 4.1 Corrected Report

## Repository and implementation commit
- Repository: https://github.com/clarissaalessi1-creator/market-workstation-5
- Implementation commit: https://github.com/clarissaalessi1-creator/market-workstation-5/commit/e2feceafe867e99448b591409083b3a964fc822b

## Demonstration
https://drive.google.com/file/d/1moCC-I9ZNWPGs969NtIqG2yxKFcYSYfk/view?usp=sharing

## Implementation and corrections
NOVA TERMINAL displays AAPL one-minute candlesticks and volume using a Vue frontend, FastAPI backend and SQLite storage. Historical OHLCV observations are retrieved through Yahoo Finance polling. A separate Yahoo Finance upstream WebSocket forwards quote messages to the browser, displaying the last price and receipt timestamp. The backend cancels its upstream listener when the browser disconnects.

Recorded playback reveals stored completed candles sequentially in chronological order, with start, pause, resume, step and exit controls. This replays stored candles rather than original tick timing.

## Verification and evidence
- Duplicate, revision and late-arrival regression checks are in `backend/test_ingestion.py`. Local test execution was reported successful.
- Recorded playback was manually reported working after restarting the backend.
- On December 3, 2026, the dashboard displayed a received Yahoo quote of $344.64 at 9:58:05 AM Eastern, and 3,308 stored candles with a newest bar at 10:08 AM. This confirms quote receipt and separate historical polling, but does not alone establish uninterrupted streaming.
- GitHub Actions reported a successful completed push workflow for the implementation commit above: https://github.com/clarissaalessi1-creator/market-workstation-5/actions

## Limitations
Historical candle polling is not a tick stream. Yahoo data can be delayed or revised. Continuous quote delivery and the contents of the linked recording have not been independently verified. Playback reconstructs candle order, not original event arrival timing.

## Supporting files
- `backend/main.py` — ingestion and WebSocket endpoints
- `backend/test_ingestion.py` — ingestion regression checks
- `frontend/src/App.vue` — chart and playback controls
- `.github/workflows/checks.yml` — automated checks
