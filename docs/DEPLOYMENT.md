# Deployment

The backend serves the Vite build and API from one origin. Use one container and one worker because SQLite, request quotas, and concurrency limits are configured for a single instance.

## Docker

```sh
docker build -t safeship .
docker run --rm -p 127.0.0.1:8000:8000 safeship
```

Open [the app](http://127.0.0.1:8000/) and try **Explore sample report**. For persistent reports, mount a volume at `/app/data` writable by UID 10001. The service uses `PORT` when provided. Pass optional secrets through the host’s environment rather than the image.

## Railway

1. In a hosting account you control, create a service from AnuragDube/SafeShip and select the branch containing the MVP. The checked-in Dockerfile builds both components. [Railway quick start](https://docs.railway.com/quick-start)
2. Keep one replica. For report persistence across deploys, mount a volume at `/app/data`. Without a volume, the SQLite database is ephemeral.
3. Optionally set `GITHUB_TOKEN` and `GROQ_API_KEY` in the host’s secret variables. A read-only GitHub token raises request quota. The sample and the fallback run without credentials.
4. Generate the service’s public domain. Verify the home page, `/api/health`, both sample reports, and a live audit from a separate connection.
5. If the ingress has known stable proxy IPs and the service is reachable only through that ingress, configure `SAFESHIP_PROXY_IPS` so the limiter can distinguish visitors. With the default, all requests sharing an ingress IP share its per-client quota.

Remove credentials and review quota, storage, and usage before changing hosting plans. Keep service replicas at one until persistent storage and rate limiting are shared across instances.
