# MetaForge

Inspect, edit and embed metadata, XMP packets, code and prompts in images,
PDFs, SVGs, Office documents and OpenDocument files.

## Stack

- FastAPI + ExifTool backend in `app/`
- React + Vite + TypeScript frontend in `web/`

## Local development

```bash
python -m pip install -r requirements-dev.txt
cd web && npm ci && npm run build && cd ..
uvicorn app.main:app --host 0.0.0.0 --port 12000
```

The app is served at `http://127.0.0.1:12000`.

## Saving edits

MetaForge works on a server-side copy of the uploaded file. It does not modify
the original file on your device.

After editing, use **Download edited** to get the changed file.
**Download original** always returns version 0. **Export XMP sidecar** creates a
separate `.xmp` file; it does not embed the packet into the document.

## Vercel deployment

The project includes `Dockerfile.vercel`, which installs ExifTool and builds the
frontend into the same image. Vercel's Container runtime is required because the
native Python runtime does not provide the ExifTool binary. The Container
runtime is available on Hobby as a beta feature.

Import the repository in Vercel and deploy. The container listens on `$PORT`
and serves both the API and the built SPA.

Hobby limits that apply to this app:

- 4.5 MB maximum request body; uploads default to 4 MB on Vercel.
- 1 GB of Blob storage, so mirrored sessions are kept only for the configured
  TTL.
- 300 seconds per function run and 2 GB / 1 vCPU per instance.
- Non-commercial personal use only.

On Hobby, keep uploads at 4 MB or below. Vercel's 20 MiB request-body beta
requires 4 GB performance memory, which is a Pro feature.

### Protect the deployment

MetaForge has no built-in authentication, and `/api/files` lists active
sessions. Before uploading private documents, enable **Vercel Authentication**
under **Settings → Deployment Protection**, or put the deployment behind your
own auth proxy.

### Durable uploads (recommended)

Vercel Functions have an ephemeral `/tmp` filesystem. Without object storage,
uploaded files may disappear when an instance is replaced or scaled to zero.

To keep sessions across requests:

1. Create a Vercel Blob store and connect it to the project.
2. Add a read/write token environment variable named `BLOB_READ_WRITE_TOKEN`
   (or use `BLOB_STORE_ID` with Vercel OIDC).
3. Set `BLOB_ACCESS` to `private` (default) or `public` to match the store.

When Blob credentials are present, MetaForge mirrors each session's current
file, versions and metadata to Blob and restores them on another instance.

### Environment variables

| Variable | Purpose |
| --- | --- |
| `METAFORGE_DATA_DIR` | Local scratch directory. Defaults to `/tmp/metaforge`. |
| `METAFORGE_MAX_UPLOAD_MB` | Upload limit in MB. Default `100`, or `4` on Vercel. |
| `METAFORGE_TTL_HOURS` | Local session lifetime. Default `12`. |
| `BLOB_READ_WRITE_TOKEN` | Vercel Blob read/write token. |
| `BLOB_ACCESS` | `private` (default) or `public`, matching the Blob store. |
