# Deploy ShadowByte on a budget

Checked 17 December 2026. Prices and eligibility can change. Confirm them for your region and account before provisioning.

**My first choice for a small demo is one Linux VM, Docker Compose, Groq, Supabase Auth and local keyword search.** The same VM runs nginx, Flask/Gunicorn, Celery and Redis. SQLite, uploads and indexes must be on the same persistent local volume for the API and worker. One deployment serves both the website and streaming API. You can also run it on a computer you already own.

## Hosting choices

| Option | What the free offer covers | Fit for this app |
|---|---|---|
| Existing PC, home server or campus machine | No additional cloud VM fee if you already have permission to run services there. Power, connectivity and a domain can cost money. | Best no-cloud option. Run the base stack for private use. For public access, use HTTPS or a [named Cloudflare Tunnel](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/) to the host's `http://127.0.0.1:8080`. [Quick Tunnels do not support SSE](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/), which chat uses. |
| [Oracle Cloud Always Free](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm) | The documented A1 allowance is 1,500 OCPU hours and 9,000 GB hours per month, equivalent to 2 OCPUs and 12 GB RAM. Verify the Always Free label in your home region. | Promising ongoing VM allowance. Capacity can be unavailable and idle instances can be reclaimed. A1 is ARM64. The base lock resolved in an ARM64 dependency dry run. The runtime was tested on x86-64, so check a native ARM build before relying on it. Keep an off-host backup. |
| [AWS EC2 Free plan](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-free-tier-usage.html) | Eligible new accounts receive $100 initially and can earn up to $100 more. The Free plan ends after six months or when credits run out, whichever comes first. [AWS terms](https://aws.amazon.com/free/free-tier-faqs/) | Best fit for testing this release on AWS. Use a single x86 VM. A running VM can consume the credits well before six months. |
| [AWS Lightsail](https://aws.amazon.com/lightsail/pricing/) | Paid fallback. Example Linux public IPv4 bundles list 2 GB for $12/month or 4 GB for $24/month before extras. Check current promotions separately. | Straightforward single server with predictable base pricing. Prefer 4 GB for headroom. |
| [Google Cloud](https://cloud.google.com/products/compute) or [Azure](https://azure.microsoft.com/en-us/pricing/purchase-options/azure-account) | New-customer trial credits can fund a larger temporary VM. Google's ongoing e2-micro quota is small. | Use a VM with sufficient RAM during the trial. A micro VM is a tight fit for builds and simultaneous web and worker processes. Check disk, IP and network costs. |
| [Cloudflare Pages](https://developers.cloudflare.com/pages/platform/limits/) or [Vercel Hobby](https://vercel.com/docs/plans/hobby) | Static React frontend within free limits. Hobby is for personal, noncommercial projects. | Host the API and worker elsewhere. This adds CORS and a second hostname. Same-host nginx is simpler. |
| [Render Free](https://render.com/docs/free) or [Railway](https://docs.railway.com/pricing/plans) | Render free web services sleep after inactivity and lack persistent disks. Railway has plan and [volume constraints](https://docs.railway.com/volumes/reference). | Avoid splitting this stack into independent free containers. An ephemeral filesystem loses sessions. Separate services need shared durable storage. |
| Serverless functions or independently scaled containers | Compute allowances vary. | Requires redesign. Move state to Postgres with pgvector, put uploads in object storage and run durable background jobs separately. A static site or function alone cannot run this stack. |

## AWS launch checklist

1. Check **Billing → Free Tier and Credits** and the plan expiration date. Existing accounts may have no credits. If using a paid account, configure budget alerts before launching. Alerts do not cap charges. Include compute hours, EBS, snapshots, transfer, domain and mail costs. One [public IPv4 address](https://aws.amazon.com/vpc/pricing/) at $0.005/hour uses about $3.65 of allowance per 730 hours before credits.
2. Choose an available region near users, for example Mumbai for India. Launch an Ubuntu LTS x86-64 EC2 instance marked eligible in your console. Try `t3.small` for a small keyword demo, monitor memory and build images separately if needed. For local neural embeddings prefer more RAM, for example an eligible `m7i-flex.large` if affordable. Check the hourly rate first. These are starting estimates, not measured capacity.
3. Start with a persistent disk around 25–30 GB. Restrict SSH to your IP. Allow public TCP 80 and 443 only for the HTTPS setup. Keep 8080, 8000 and 6379 private. Point a hostname at the public IP and update DNS if the IP changes. No load balancer or managed Redis is required.
4. Follow the common steps below. An EC2 VM can use Groq without Bedrock. For optional Bedrock use an instance role scoped to the chosen models, region and required actions `bedrock:InvokeModel` and `bedrock:InvokeModelWithResponseStream`. Verify access from the containers. Do not bake long-lived credentials into the image. [Bedrock has separate pricing](https://aws.amazon.com/bedrock/pricing/).
5. Export data **before** credits expire. Stop the VM when idle. Storage, retained addresses and snapshots can still consume credits. When finished, verify backups and remove only the resources you no longer need. Check Billing again.

## Prepare the host

Install [Docker Engine and the Compose plugin](https://docs.docker.com/engine/install/ubuntu/). Use a stable project directory across updates to reuse named volumes. Extract the release ZIP on the server, or transfer a clean working tree including new files. A clone of an older commit will lack the changes. On Windows, extract outside a synced Desktop if BuildKit reports `invalid file request`.

From the source tree, `python scripts/smoke_compose.py --package` produces `release/shadowbyte.zip` from the same file list as the Docker test. Transfer that ZIP to the host and extract it in the project directory. Create the production `.env` separately on the host. The archive omits your configured secrets, local data and Git history.

Run these commands in the directory containing `docker-compose.yml`. Keep an existing server configuration when updating.

```bash
docker compose version
test -f .env || cp .env.sample .env
chmod 600 .env
```

For a small instance, edit the root `.env` to include the following. Replace the example hostname and project values. The example assumes a Supabase project with asymmetric signing keys.

```dotenv
APP_ENV=production
SITE_DOMAIN=study.example.com
CORS_ORIGINS=https://study.example.com
SUPABASE_URL=https://PROJECT_REF.supabase.co
SUPABASE_JWT_SECRET=
VITE_SUPABASE_URL=https://PROJECT_REF.supabase.co
VITE_SUPABASE_ANON_KEY=REPLACE_WITH_PUBLIC_PUBLISHABLE_OR_ANON_KEY
VITE_ENABLE_GOOGLE_AUTH=false
LLM_PROVIDER=groq
GROQ_API_KEY=REPLACE_WITH_PRIVATE_KEY
EMBED_PROVIDER=keyword
WEB_CONCURRENCY=1
CELERY_CONCURRENCY=1
MAX_UPLOAD_MB=10
GRAPH_MAX_LLM_CALLS=2
RATE_LIMIT_UPLOAD=5/hour
RATE_LIMIT_GENERATE=10/hour
RATE_LIMIT_CHAT=10/minute
LANGCHAIN_TRACING_V2=false
```

For local testing use `CORS_ORIGINS=http://127.0.0.1:8080` and skip the HTTPS override. Do not publish a plain HTTP login. Compose supplies Redis, shared storage paths and production settings. The browser receives every `VITE_*` variable at build time. Never place a service-role key, JWT signing secret or private model key there. Rebuild the web image when public settings change.

- **Supabase** — Set the Site URL to the web origin. In [Redirect URLs](https://supabase.com/docs/guides/auth/redirect-urls) allow the exact `/dashboard` and `/reset-password` URLs there. Configure [custom SMTP](https://supabase.com/docs/guides/auth/auth-smtp) for external email signups and resets. The built-in mailer restricts recipients and volume. Free projects [can pause after low activity](https://supabase.com/docs/guides/platform/free-project-pausing). For legacy HS256 use the project's actual JWT secret on the backend only. Enable Google in Supabase before enabling its button.
- **Groq** — Confirm that the model is available to your account. The default is `openai/gpt-oss-120b`. Set `LLM_MODEL` to override it. [Free limits](https://console.groq.com/docs/rate-limits) are shared across users. Generation can make multiple requests, and app rate limits are per user. Start with a small invited group. Avoid paid fallbacks when targeting zero spend.
- **Retrieval** — `keyword` uses local SQLite FTS5 and BM25 ranking. It needs neither a model download nor paid embeddings, but paraphrases may retrieve fewer passages. Leave `EMBED_MODEL` unset. For semantic retrieval use `huggingface` with more RAM or `bedrock` with `AWS_REGION` and model access. Changing retrieval modes or models requires rebuilding images and reindexing existing data.
- **Other costs** — SMTP, a domain, external monitoring and any transcript proxy can have separate quotas or fees. YouTube transcripts may fail on cloud IPs. Text or document uploads are the fallback.

## Build and start

Run the two builds sequentially to reduce peak memory. Always build `api` first because the worker and migration job reuse it.

```bash
docker compose config --quiet
docker compose build api
docker compose build web
docker compose up -d --no-build --wait --wait-timeout 240
docker compose ps -a
curl -fsS http://127.0.0.1:8080/api/ready
```

Expect an exited migration job with code 0, healthy Redis, API and worker, and a ready response with database and broker checks. If startup fails, inspect `docker compose logs --tail=100 migrate api worker web` locally. Avoid posting unredacted logs or expanded Compose configuration.

For a public domain with DNS pointing to this host, enable the included [Caddy HTTPS](https://caddyserver.com/docs/automatic-https) service. Keep the base stack bound to loopback. Use both files on subsequent public deployments.

```bash
docker compose -f docker-compose.yml -f compose.https.yml config --quiet
docker compose -f docker-compose.yml -f compose.https.yml up -d --wait --wait-timeout 240
curl -fsS https://study.example.com/api/ready
```

Replace the hostname in the last command. Caddy manages certificates in a named volume. If using an existing TLS proxy or a named tunnel, omit this override and forward traffic to the loopback port with streaming enabled.

Before opening registration, test signup, confirmation, password recovery, document upload, one streamed reply, notes, quiz, flashcards, reload and deletion. Check that another account cannot open that session. Complete the operator details, contact, retention and account-removal process in `PRIVACY.md`. Review the landing page's example pricing and testimonials against what you actually offer.

## Updating and backing up

- Use the same project name and directory on every update. Do not use `docker compose down -v` on a real deployment. It removes stored data.
- Before changing versions, stop new traffic and let jobs drain. Run `docker compose stop web api worker` and create the following archive. It includes extracted documents and private study history. Keep it encrypted, off-host and outside Git. The commands assume the root `.env` is in place.

```bash
umask 077
docker compose run --rm --no-deps -T migrate tar -C /data -czf - . > "../shadowbyte-$(date +%Y%m%d-%H%M%S).tgz"
docker compose start api worker web
```

- Verify the archive with `tar -tzf` and test restoration on a separate, empty project. After building the matching image, restore into that project's empty volume with `docker compose run --rm --no-deps -T migrate tar -C /data -xzf - < ../backup.tgz` before starting services. Keep the same Supabase project so owner IDs match. Supabase accounts and Redis jobs are separate from this archive.
- An initial Compose deployment starts with an empty volume. A developer's SQLite database, uploads and tokens are deliberately excluded from release files. Do not upload private legacy data without checking ownership. Ownerless sessions remain inaccessible. See `scripts/migrate_legacy_data.py --help` before assigning any records.
- **Older indexes require a one-time rebuild.** Pickles and native FAISS files are ignored. After backup, with web, API and worker stopped, run `docker compose run --rm --no-deps migrate python scripts/migrate_legacy_data.py --rebuild-all` against the intended volume. This recreates search from saved text and may lose original page numbers. Bedrock reindexing can incur charges. Then run the startup commands. For a local non-Docker database use `python scripts/migrate_legacy_data.py --rebuild-all` in the correct environment.
- Check free disk space, memory, provider usage and worker health periodically. An external check of `/api/ready` covers SQLite and Redis. It cannot prove that a worker can process a document or that the LLM is available. Download backups regularly and test them.

## Split frontend hosting

For a static host use Node 24, project root `frontend`, build `npm ci && npm run build`, publish `dist`. Supply the two public Supabase variables and `VITE_API_BASE_URL=https://api.example.com/api`. Configure a fallback to `/index.html` for browser routes. Allow the frontend origin in backend `CORS_ORIGINS` and Supabase redirects. The frontend CSP must allow the API and your Supabase origin. The included nginx configuration assumes same-origin API access and a standard `*.supabase.co` project.

## Verify without accounts

Run `python scripts/smoke_compose.py` with Docker Desktop or Docker Engine running. The script uses temporary source copies, a unique project, temporary test credentials and a random loopback port. It builds Linux images, checks migrations, health, SPA routes and auth, submits a synthetic upload through nginx, polls the real Celery task, searches the resulting index and checks deletion. It removes its disposable deployment. No email, cloud account, public certificate or paid model call is involved.

## GitHub Actions deployment

The workflow automatically delivers a source ZIP after successful checks on `main`. To use the optional SSH deployment, set up one Linux host with Bash, Docker Compose, unzip, sha256sum and a dedicated deployment user with Docker access. The deployment uses the HTTPS override, so set up DNS and ports 80 and 443 first.

1. On the server create `~/shadowbyte/.env` for the deployment user with mode 600. Set `SITE_DOMAIN`, the matching HTTPS origin, provider credentials and Supabase settings as above. Keep app secrets on the host. The script uses the fixed Compose project name `shadowbyte`. For an existing installation check `docker compose ls` and migrate or back up its volumes before adopting a new project name.
2. In GitHub **Settings → Environments**, create `production`, restrict it to `main` and configure a required reviewer if available. Store the four values below as environment secrets. Keep SSH restricted to trusted runner network routes. If the runner cannot access the host, use the downloadable artifact and manual steps.
3. In **Actions → CI and delivery → Run workflow**, choose `main`, select the deployment checkbox and run. The default is checks and packaging only. Review any pending approval and the run log. Verify the public HTTPS URL and real sign-in separately.

| Environment secret | Value |
|---|---|
| `DEPLOY_HOST` | Server hostname or IPv4 address, without a scheme or port. SSH uses port 22. |
| `DEPLOY_USER` | Dedicated Linux username with the corresponding public key authorized |
| `DEPLOY_SSH_KEY` | Dedicated non-interactive private key, including header and footer |
| `DEPLOY_KNOWN_HOSTS` | Verified OpenSSH host-key entry for exactly that hostname or address. Confirm the fingerprint through the host console. |

The server verifies the ZIP checksum and builds each version in `~/shadowbyte/releases/`. The `~/shadowbyte/current` symlink changes after a successful readiness check. A failed rollout can still leave changed containers or database migrations. Keep a pre-deployment backup. To return to a compatible previous release, enter its directory and repeat the build and HTTPS startup commands using `docker compose -p shadowbyte -f docker-compose.yml -f compose.https.yml`. Restore the matching backup first when schema changes are incompatible. Monitor disk space as old release directories remain available.
