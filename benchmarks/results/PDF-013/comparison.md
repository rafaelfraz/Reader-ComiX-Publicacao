# PDF-013 - independent font repagination

Real synthetic 100-page PDF. Seven fresh processes per version, alternating A/B and B/A; Windows Qt offscreen, structural cache disabled, layout cache warmed by earlier steps. Timed actual reflow() calls only; location and glyph geometry checks after each call are untimed.
Exact parity per step across all runs: counts, offsets, total/pages, five restored positions, selected anchors and source rectangles. Progress callback also asserted for all 100 chapters.
Environment: Windows-11-10.0.26200-SP0, 3.12.10 (tags/v3.12.10:0cc8128, Apr  8 2025, 12:21:36) [MSC v.1943 64 bit (AMD64)].
Fixture SHA256: 577acaa12fb7cdfbd9baec36412aece56e24e9a568fc805b7f7bc98536204100.
Fonts: {'Arial': 'Arial', 'Times New Roman': 'Times New Roman'}.
Dependencies: Qt 6.12.0, PyMuPDF 1.26.6.
| Step | Baseline median ms | Candidate median ms | Delta | Baseline p95 ms | Candidate p95 ms |
|---|---:|---:|---:|---:|---:|
| A new | 150.636 | 106.849 | -29.1% | 157.475 | 119.904 |
| B new | 157.811 | 118.442 | -24.9% | 163.167 | 128.157 |
| A repeat | 0.211 | 0.233 | +10.2% | 0.220 | 0.282 |
| C new | 171.288 | 124.465 | -27.3% | 179.392 | 147.106 |
| B repeat | 0.223 | 0.273 | +22.4% | 0.238 | 0.877 |
pdf012: {'reader_comix/formats/epub.py': '58a6e95ea5cc53b4c0e730921d86b63b4a6af0d482969aa74b96ca5a587bd0a5', 'reader_comix/formats/pdf.py': 'ca26335d663459b8e79244bacf3b00d655f9598184950f9a544011ab1c6645a4'}
pdf013: {'reader_comix/formats/epub.py': '6340ce962d5b5ea0742173c288bc6c2ed6949fa707b839f85e0174f0f6d5234b', 'reader_comix/formats/pdf.py': 'ca26335d663459b8e79244bacf3b00d655f9598184950f9a544011ab1c6645a4'}

p95 of 7 equals maximum, descriptive only. Paired timings and state digests in report.json. No manual UI QA.

Paired results: total elapsed per run across all three new layouts (median) 478.908 -> 354.416 ms (-26.0%). Repeated-count-cache hits remain below 1 ms in all paired runs; median differences are only +0.022 and +0.050 ms but relative increases must be recorded. Latest new-layout results therefore support the optimization; broad latency claims and functional acceptance still require regression/QA outside this targeted exercise.
