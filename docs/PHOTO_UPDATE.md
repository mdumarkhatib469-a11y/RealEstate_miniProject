# Property photo update

## Result

- 29 compressed local JPEGs in `frontend/public/demo-properties`, with a source
  and license manifest. The collection occupies about 1.8 MB in total.
- Every listing without uploads gets a stable three-photo gallery appropriate
  to its category. Cards and detail pages agree on the cover. A visible label
  identifies demo photos as illustrative. Uploaded photos take precedence.
- Owners and admins can add/remove photos after listing creation. Admins can
  manage imported properties too. Photo links jump to the management section.
- The UI validates a selected batch before uploading it, reports partial
  success, prevents duplicate concurrent actions, and disables edits on
  archived listings. Upload limits are supplied by the API metadata endpoint.
- The API decodes and normalizes actual image content, bounds bytes and pixels,
  corrects orientation, strips metadata, and stores new image bytes in the
  database. Per-property writes serialize the count check. Archived listings
  reject photo mutations on the server as well.
- Existing registered disk photos remain readable; arbitrary storage files
  cannot be requested through the new media route.

## Rollout

1. Install backend requirements, including Pillow; run `alembic upgrade head`
   against the application's database. Migration `0003` adds a nullable binary
   column, preserving existing photo records. Never downgrade it after new
   uploads unless those uploads have been exported/backed up.
2. Confirm the production API uses a persistent PostgreSQL database. Saving
   bytes in a SQLite file on an ephemeral web-service disk does not make them
   durable. Database backups now include new uploaded photos.
3. Preserve any old disk-backed photos separately before replacing/restarting
   their original host. Migration `0003` does not copy legacy file bytes into
   the database. Missing old files must be restored or uploaded again.
4. Build and deploy the API and frontend together. The existing Render startup
   command already runs migrations. No seed reset is required. No new image
   hosting account, API key, or paid image service is needed.
5. Smoke-test a seller's new and existing listings, an imported listing managed
   by an admin, guest browsing, photo removal, and the gallery after a restart.

The deployment notes name a different original repository from the GitHub
repository supplied for this update. Confirm which repository/branch the live
Render services follow before expecting a push to update production.

## Validation

The upload tests now use real decodable images and cover admin/owner access,
cross-user denial, corrupted/empty uploads, byte/count/pixel limits, orientation
and metadata removal, archived listings, database bytes, legacy serving/deletion,
and unregistered media. The migration test checks the new column. Frontend tests
check the manifest files, stable galleries, variety, and demo/upload distinction.

Local targeted checks passed for TypeScript/TSX syntax transpilation, demo asset
existence, deterministic gallery selection and URL routing. Image/storage checks
passed against the actual normalization service and direct media handler using
a temporary SQLite database, including a reconnect without a disk photo. All
79 backend Python files also passed syntax parsing. These are separate from the
complete project test suite; they do not establish that a full build passes.

The full pytest suite, Alembic command, Next.js build/typecheck, Vitest and browser
tests have not been verified in this workspace: dependencies are missing and
package-registry access from the terminal fails. The available Python packages
also differ from the pinned project versions, and sandbox socket restrictions
prevent the local ASGI test client from starting. Run the following in an environment
with the pinned dependencies before deploying:

```powershell
cd backend
pip install -r requirements-dev.txt
pytest
alembic upgrade head
cd ../frontend
npm ci
npm run typecheck
npm run lint
npm test
npm run build
```

With a migrated/seeded backend and the frontend running, also run `npm run e2e`.
The existing seller/admin/guest browser workflow now also checks photo upload,
admin photo management, deletion, and guest image display.
Publishing this source to Umar's repository is separate from deploying it. The
existing Render site follows another repository and is outside this update.
