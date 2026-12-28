# Deploying Shelf

How to put Shelf online at one https address. The website and the API run together in one container on **Google Cloud Run**, and the database lives on **Neon**:

```
browser ──https──► Cloud Run: one container ──► Neon: PostgreSQL with pgvector
                   (the API, which also serves
                    the built website)
```

Steps 1–3 need no card and cost nothing. Steps 4–8 need a Google Cloud account with a card on file. Staying inside the free allowances below costs nothing, and step 4 sets up an email alert in case something starts costing money.

| Service | What it's for | Free each month |
|---|---|---|
| Neon | The database | 1 GB of storage per project, 100 compute-hours. No card |
| Cloud Run | Runs the container, only while someone is using it | 180,000 vCPU-seconds, 360,000 GiB-seconds, 2 million requests |
| Cloud Build | Builds the image from this repo | 2,500 build-minutes |
| Artifact Registry | Keeps the built images | 0.5 GB. One image is about 350 MB, so step 7 deletes old ones |
| Secret Manager | Keeps the database URL and the other secrets | 6 secret versions, 10,000 reads |

Run every command from the repo's top folder unless a step says `backend/`.

## 1. Try the container on your Mac

You need Docker: [OrbStack](https://orbstack.dev) (or Docker Desktop), started.

```sh
docker build -t shelf .
```

The first build takes a few minutes. It builds the website with Node, installs the API with uv, and downloads the meaning model into the image. Then run it against the database on your Mac. Put your Mac username in place of `YOUR_MAC_USERNAME`:

```sh
docker run --rm -p 8080:8080 -e DB_URL=postgresql://YOUR_MAC_USERNAME@host.docker.internal:5432/shelf -e JWT_SECRET=$(python3 -c "import secrets; print(secrets.token_hex(32))") shelf
```

- `host.docker.internal` is how a container reaches your Mac. Inside a container, `localhost` is the container itself.
- The login secret here is a throwaway one, so logins from the container don't work on `npm run dev` and the other way round. That's fine for a test.
- On start, the container brings the tables up to date (`alembic upgrade head`), then starts the server.

Open http://localhost:8080. It's the whole site, from the container. To see how much memory it uses, run this in another terminal:

```sh
docker stats
```

It uses about 150 MB at rest, and about 350 MB once the reading companion has answered. Stop the container with Ctrl+C.

## 2. The database on Neon (free, no card)

1. Sign up at [neon.com](https://neon.com).
2. Create a project:
   - **Name:** `shelf`
   - **Postgres version:** 18, the version GitHub's checks test against
   - **Region:** the one closest to you. Neon has no region in India, so from India pick **AWS Asia Pacific (Singapore)**. A project can never change its region, and step 4 puts Cloud Run in the same city, because every page makes several database calls.
   - If it offers **Neon Auth**, leave it off: Shelf has its own login. Skip the "Onboard your agent" prompt too.
3. Click **Connect**. Turn **Connection pooling** off, and copy the connection string. It starts with `postgresql://`, which Shelf accepts as it is.
4. In `backend/`, create a file called `.env.cloud` with this one line, no quote marks:

   ```
   DB_URL=paste-the-connection-string-here
   ```

   Git ignores `.env.cloud`, like `.env`. It's a secret: anyone with that URL can read and change the database.
5. From `backend/`, build the tables (this turns pgvector on too) and load the books:

   ```sh
   uv run --env-file .env.cloud alembic upgrade head
   ```

   ```sh
   uv run --env-file .env.cloud python -m backend.seed
   ```

`--env-file .env.cloud` makes any command talk to Neon instead of your Mac's database: its `DB_URL` wins over the one in `.env`. Every admin command works this way, because Cloud Run has no terminal to type them into.

Neon puts the database to sleep after 5 quiet minutes. The first request after that takes a moment longer while it wakes. The API checks each connection before using it (`pool_pre_ping` in `db.py`), so a connection Neon closed while asleep is replaced, not used.

## 3. Checks on GitHub (free, no card)

`.github/workflows/checks.yml` runs on every push and every pull request. You'll find it in the repo's **Actions** tab, and as ✓ or ✗ next to each commit. It has three jobs:

- **API:** ruff and pytest, against PostgreSQL 18 with pgvector 0.8.7, the same versions as Neon.
- **Website:** oxlint and the build.
- **Docker image:** the same build Cloud Run does.

A public repo gets these minutes free. A private one gets 2,000 free minutes a month.

## 4. A Google Cloud project (needs a card)

1. Open [console.cloud.google.com](https://console.cloud.google.com), and create a project called `shelf`. Note its **project ID** (like `shelf-123456`).
2. **Billing:** link the project to a billing account with your card.
3. **A budget alert:** open [Budgets & alerts](https://console.cloud.google.com/billing/budgets) and click **Create budget**. Scope it to the project, choose an amount (like 100 rupees or 1 dollar), and keep the alerts at 50%, 90% and 100%. Google emails you when spending reaches each one. It's an alarm, not a limit: nothing stops on its own.
4. Install the [Google Cloud CLI](https://cloud.google.com/sdk/docs/install) (on a Mac: `brew install --cask gcloud-cli`, then open a new terminal), then log in and pick the project:

   ```sh
   gcloud init
   ```

   If it ends with an error about the Compute Engine API, ignore it: Shelf doesn't use Compute Engine, and `gcloud init` only wanted it for a default zone.

5. Choose the Cloud Run region in the same city as your Neon database: `asia-southeast1` for Singapore, `europe-west3` for Frankfurt, `us-east4` for N. Virginia. The free allowances apply in every region, a little smaller in some. Make it the default, with your project ID and region in place of the capitals:

   ```sh
   gcloud config set project PROJECT_ID
   ```

   ```sh
   gcloud config set run/region REGION
   ```

6. Check billing really is linked to the project. The Billing page can list your account without the project being linked:

   ```sh
   gcloud billing projects describe PROJECT_ID
   ```

   If it says `billingEnabled: false`, link your open billing account:

   ```sh
   gcloud billing projects link PROJECT_ID --billing-account=$(gcloud billing accounts list --filter=open=true --format="value(name.basename())")
   ```

7. Switch on the services Shelf uses. Right after linking billing, this can still fail with "Billing account … is not found": wait a minute and run it again.

   ```sh
   gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com secretmanager.googleapis.com
   ```

   This also creates the project's default service account, `PROJECT_NUMBER-compute@developer.gserviceaccount.com`. Cloud Build builds the image as that account, and Cloud Run runs the site as it.

8. Let that account build the image. In a project that belongs to a Google Cloud organization, it starts with no permissions at all, and the deploy would fail halfway. Find the project number, then grant the Cloud Run Builder role, with your project ID in place of `PROJECT_ID` in both commands. Run them in the same terminal window, because the second uses what the first saves:

   ```sh
   PROJECT_NUMBER=$(gcloud projects describe PROJECT_ID --format="value(projectNumber)")
   ```

   ```sh
   gcloud projects add-iam-policy-binding PROJECT_ID --member="serviceAccount:${PROJECT_NUMBER}-compute@developer.gserviceaccount.com" --role="roles/run.builder"
   ```

   It takes a couple of minutes to apply.

## 5. Secrets

Secrets go into Google's Secret Manager, never into the image or git. Cloud Run hands them to the container as settings, the way `.env` does on your Mac. Each command below reads the value from a file or makes a new one, so you never type or paste a secret.

The database URL, from `backend/.env.cloud`:

```sh
grep '^DB_URL=' backend/.env.cloud | cut -d= -f2- | tr -d '\n' | gcloud secrets create db-url --data-file=-
```

A new login secret, used only online:

```sh
python3 -c "import secrets; print(secrets.token_hex(32), end='')" | gcloud secrets create jwt-secret --data-file=-
```

Optional, for the reading companion: your Anthropic key, from `backend/.env`:

```sh
grep '^ANTHROPIC_API_KEY=' backend/.env | cut -d= -f2- | tr -d '\n' | gcloud secrets create anthropic-api-key --data-file=-
```

Cloud Run runs as the project's default service account, which has to be allowed to read each secret. First save the project's number in your terminal, with your project ID in its place. The next commands use it, so run them in the same terminal window:

```sh
PROJECT_NUMBER=$(gcloud projects describe PROJECT_ID --format="value(projectNumber)")
```

```sh
gcloud secrets add-iam-policy-binding db-url --member="serviceAccount:${PROJECT_NUMBER}-compute@developer.gserviceaccount.com" --role="roles/secretmanager.secretAccessor"
```

```sh
gcloud secrets add-iam-policy-binding jwt-secret --member="serviceAccount:${PROJECT_NUMBER}-compute@developer.gserviceaccount.com" --role="roles/secretmanager.secretAccessor"
```

And if you made the Anthropic secret:

```sh
gcloud secrets add-iam-policy-binding anthropic-api-key --member="serviceAccount:${PROJECT_NUMBER}-compute@developer.gserviceaccount.com" --role="roles/secretmanager.secretAccessor"
```

## 6. Deploy

From the repo's top folder:

```sh
gcloud run deploy shelf --source . --allow-unauthenticated --memory 1Gi --max-instances 1 --set-env-vars COOKIE_SECURE=true,TRUSTED_PROXIES=1 --set-secrets DB_URL=db-url:latest,JWT_SECRET=jwt-secret:latest
```

With the reading companion, end the command with `--set-secrets DB_URL=db-url:latest,JWT_SECRET=jwt-secret:latest,ANTHROPIC_API_KEY=anthropic-api-key:latest` instead.

What happens:
- `gcloud` uploads this folder, leaving out what `.gcloudignore` lists: `.env` files, `node_modules`, the old uploads. **Cloud Build** builds the `Dockerfile` into an image, and **Cloud Run** starts it. The first time, it asks to create an Artifact Registry repository for the images: answer `Y`.
- `--allow-unauthenticated`: anyone may visit. It's a website.
- `--memory 1Gi`: room for the meaning model.
- `--max-instances 1`: never more than one container. That caps the cost, and keeps the login limit exact, since the limit counts in the container's memory.
- `COOKIE_SECURE=true`: the login cookie only travels over https.
- `TRUSTED_PROXIES=1`: Cloud Run's proxy adds the visitor's address to `X-Forwarded-For`, and the login limit reads it from there.

It takes a few minutes, then prints the **Service URL**, like `https://shelf-abc123-el.a.run.app`. Check it:

1. `https://YOUR-URL/api/health` answers `{"status":"ok","database":"ok"}`.
2. The site opens, and so does a deep link like `https://YOUR-URL/books/moby-dick`.
3. Join. Then, from `backend/`, make yourself an admin on Neon:

   ```sh
   uv run --env-file .env.cloud python -m backend.admin make-admin you@example.com
   ```

4. Publish a book to Neon from your Mac. The cover and the EPUB go into the database, so the site shows them at once:

   ```sh
   uv run --env-file .env.cloud python -m backend.admin publish-epub data/epubs/alices-adventures-in-wonderland.epub you@example.com --book alices-adventures-in-wonderland
   ```

   With Anthropic credit, prepare it for the companion the same way:

   ```sh
   uv run --env-file .env.cloud python -m backend.ai prepare alices-adventures-in-wonderland
   ```

5. **Covers survive a restart:** upload a cover, run the deploy command again (each deploy starts a fresh container), and check the cover is still there.
6. **Is the login limit using your real address?** Log in with a wrong password once. In the Cloud Run console, open the `shelf` service and its **Logs** tab, and find `A wrong password from …`. That should be your own IP address (search the web for "what is my IP"). If it's a Google address instead, the proxy adds one more hop. Tell the service:

   ```sh
   gcloud run services update shelf --update-env-vars TRUSTED_PROXIES=2
   ```

## 7. Keep only the newest images

Every deploy stores a new image of about 350 MB, and only 0.5 GB is free, so old ones would soon cost a few cents a month. `cloud/cleanup-policy.json` keeps the 3 newest and deletes the rest after a day. Try it first: `--dry-run` only reports what it would delete.

```sh
gcloud artifacts repositories set-cleanup-policies cloud-run-source-deploy --location=REGION --policy=cloud/cleanup-policy.json --dry-run
```

Then switch it on:

```sh
gcloud artifacts repositories set-cleanup-policies cloud-run-source-deploy --location=REGION --policy=cloud/cleanup-policy.json --no-dry-run
```

## 8. Deploy on every push

1. In the Cloud Run console, open the `shelf` service and choose **Connect repository** (continuous deployment).
2. Choose **Cloud Build**, sign in to GitHub, and pick this repository.
3. **Branch:** `^main$`. **Build type:** Dockerfile. **Source location:** `/Dockerfile`.
4. Save.

From then on, every push to `main` builds and deploys a new version. The service's memory, secrets and settings carry over. The deploy doesn't wait for GitHub's checks, so make sure they show ✓ before you merge into `main`.

If a new version is broken, go back: open the service's **Revisions** tab and send all traffic to the one before.

## Changing a secret

Add a new version, then deploy again so the container reads it. For example, for a new database URL:

```sh
grep '^DB_URL=' backend/.env.cloud | cut -d= -f2- | tr -d '\n' | gcloud secrets versions add db-url --data-file=-
```

## When something goes wrong

- **The site says it couldn't reach the books:** open the service's **Logs** tab. A database error usually means the `db-url` secret is wrong. Check the URL in `.env.cloud` works with `uv run --env-file .env.cloud alembic current` from `backend/`.
- **The deploy fails reading a secret:** step 5's `add-iam-policy-binding` is missing for that secret.
- **The build fails with a permission error:** step 4.8 is missing: the build runs as the default service account, which needs the Cloud Run Builder role. Grant it, wait two minutes, then deploy again:

  ```sh
  gcloud projects add-iam-policy-binding PROJECT_ID --member="serviceAccount:${PROJECT_NUMBER}-compute@developer.gserviceaccount.com" --role="roles/run.builder"
  ```

- **Costs:** Billing → Reports shows what each service has cost this month.
