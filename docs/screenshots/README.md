# Screenshots

Product page and README images, also listed in `ops/lb-app-manifest.yaml`
`spec.product.media`. The pictures are real Webcam Mods output, made without a
camera from the public-domain astronaut photo in `tests/fixtures/` and the
built-in `macos/Backgrounds/warm-study.jpg`.

- `background-effects.webp`, `face-tracking.webp`: `uv run python
  scripts/product_screenshots.py --app-frame /tmp/app-frame.png`
- `app-window.webp`: `just menu-snapshot /tmp/snapshots /tmp/app-frame.png`, then
  `desktop-image-background.png` resized to 1600 px wide as WebP quality 85

The product page copies each image when the manifest is applied and never
fetches the same URL again, so publish new artwork under a new file name or add
`?v=2` to its manifest URL.
