# PDF-012 - independent continuous-view microprobe

Synthetic 300-page book, shared 800x1200 QPixmap, 18 rapid real Qt event-loop jumps spaced 12 ms; idle settle 350 ms.
Seven processes per version, alternating A/B B/A. Qt offscreen Windows; no actual PDF raster work measured, no UI FPS or real RSS claims.
Assertions: page anchor on every jump, every visible page loaded after 12 ms, final neighboring pages fetched, no errors, budget respected, detachment with no delayed render.
Pre-change baseline measured separately; table below uses paired baseline.

Environment: Windows-11-10.0.26200-SP0, 3.12.10 (tags/v3.12.10:0cc8128, Apr  8 2025, 12:21:36) [MSC v.1943 64 bit (AMD64)]; viewport 864x718.
| Metric | pdf011 | pdf012 |
|---|---:|---:|
| rapid_speculative median | 36 | 0 |
| rapid_speculative p95 | 36 | 0 |
| rapid_visible median | 36 | 36 |
| rapid_visible p95 | 36 | 36 |
| settle_speculative median | 0 | 2 |
| settle_speculative p95 | 0 | 2 |
| cache_estimate_bytes median | 15360000 | 15360000 |
| cache_estimate_bytes p95 | 15360000 | 15360000 |
pdf011: visible completion median=1.982 ms, p95=4.118 ms; widgets SHA256=d67bfe2e70c8651a89721306e3d20e6afb17889274c59d0470c0c27397942e6e.
pdf012: visible completion median=2.395 ms, p95=4.090 ms; widgets SHA256=878fe2b4ab565968a751c639f4eae1d55f7ea3113a34ed13497c2358b2368415.

Per-run counts and visible dispatch times (ms): report.json. Timing describes fake-raster event dispatch only.

Result: all seven paired runs identical in render counts and final cache. During rapid navigation speculative renders dropped 36 to 0 (-100%); including idle settling, 36 to 2 (-94.4%). Total raster calls 72 to 38 (-47.2%) with all 36 visible calls preserved. Fake-raster visible completion median increased 1.982 to 2.395 ms (+0.413 ms; +20.8%), while p95 stayed practically unchanged (4.118 to 4.090 ms). This microtiming does not establish real PDF page latency; evaluate with the real render path before claiming overall latency or responsiveness improvement.
