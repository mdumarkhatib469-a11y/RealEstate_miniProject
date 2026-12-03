# Illustrative property photos

29 locally bundled stock photos, grouped into `land`, `farmland`, `houses`, and
`offices`. The collection was downloaded from free Unsplash search results on
2026-12-03; paid Unsplash+ results were excluded. `sources.json` records each
download URL and the Unsplash license: https://unsplash.com/license.

These are generic demo photos. They do not depict the advertised properties,
their locations, surveyed boundaries, or amenities. Every displayed demo photo
is labelled accordingly. The app chooses a stable three-photo gallery per
listing ID and property type, so its card and detail page agree.

Upload genuine property photos through **My listings → Photos** or
**Admin → Manage photos**. The first upload replaces the demo gallery; demo
assets are not inserted into the database or counted toward the upload limit.
Deleting all uploads restores the illustrative gallery. Real uploads always
take priority, so replacing the demos requires no source-code changes.

JPEG copies are stripped of metadata and compressed for local delivery. No
runtime request to Unsplash is needed. Update `sources.json` when adding or
removing bundled photos; the frontend uses this manifest as its catalogue.
