# Patterns identity

The approved three-track P replaces the first letter of the wordmark. `geometry.json`
contains outlines traced from the approved artwork, including its final symbol-to-letter
spacing; `BrandLogo` uses these same paths on web and native without depending on a font.
The SVG files are portable exports of those outlines.

Light surfaces use the app's track orange and charcoal; dark surfaces use its brighter
orange and warm white. Over photography, the wordmark is white with the brighter orange
mark and a dark backing for contrast. All wordmarks have transparent backgrounds.

App, adaptive Android, favicon and home-screen PNGs use the symbol alone with platform
safe padding. Adaptive Android artwork is sized to 46% of its canvas width, keeping
the entire mark inside the documented 66 dp circular safe zone on a 108 dp layer
([Android adaptive icons](https://developer.android.com/develop/ui/compose/system/icon_design_adaptive)).
The monochrome mask is a transparent single-color silhouette. Feature icons (for example daily pulse and heart metrics) are not brand marks.
