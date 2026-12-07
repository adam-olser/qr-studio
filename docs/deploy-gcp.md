# Deploying the backend to Cloud Run

The backend runs as one container on **Cloud Run** (GCP). It scales to zero, so it costs nothing while idle and stays inside the free tier at this traffic. The frontend stays on GitHub Pages.

```
push to main -> ci -> deploy-backend job: docker build -> Artifact Registry -> Cloud Run -> smoke test
                       (GitHub OIDC -> Workload Identity Federation: no stored Google keys)
browser -> GitHub Pages (static)  ->  https://qr-studio-backend-xxxx.run.app  (VITE_API_URL)
```

## Why Cloud Run, not the free e2-micro VM

The e2-micro already runs Webhook Lab. It has shared-core CPU (about a quarter of a core sustained) and 1 GB shared with Postgres, Redis and two Node processes, so renders would be **slower** than on a full vCPU, a deploy or OOM would take both apps down together, and Webhook Lab (which reports on this service) would share its fate. Cloud Run gives each request a full vCPU, restarts a failed instance on its own, and needs no OS to look after.

## What changes compared with Render

| | Render free | Cloud Run |
|---|---|---|
| Idle | sleeps, up to ~60 s to wake | scales to zero, a new instance is ready in about 1 to 3 s (the app itself starts in 0.4 s) |
| CPU | shared, throttled | 1 vCPU per instance, `--cpu-boost` while starting |
| Cache | Redis | none (`REDIS_URL=` is empty, the app runs without it) |
| Rate limits | per process | per instance; `--max-instances=3` bounds the total |

Not free: `--min-instances=1` (no cold start at all) bills idle time. Do not point an uptime check at it either, because a probe every minute keeps an instance alive all month. The frontend already calls `/health/` when the page opens, which wakes the instance while the user is still typing.

## One-off setup

You need a GCP project with billing enabled. Replace the values in the first block.

```bash
export PROJECT_ID=your-project-id
export REGION=europe-west1          # a Tier 1 region near your users; check the Cloud Run free tier covers it
export REPO=adam-olser/qr-studio
export PROJECT_NUMBER=$(gcloud projects describe $PROJECT_ID --format='value(projectNumber)')
gcloud config set project $PROJECT_ID
```

1. **Budget alert first** (Billing, Budgets and alerts) at about $1, so a mistake is an email and not a bill.

2. **APIs and the image repository**

   ```bash
   gcloud services enable run.googleapis.com artifactregistry.googleapis.com \
     secretmanager.googleapis.com iamcredentials.googleapis.com
   gcloud artifacts repositories create qr-studio --repository-format=docker --location=$REGION
   ```

3. **Secrets** (the app needs three)

   ```bash
   openssl rand -base64 32 | tr -d '\n' | gcloud secrets create qr-studio-admin-token --data-file=-
   openssl rand -base64 32 | tr -d '\n' | gcloud secrets create qr-studio-secret-key --data-file=-
   # Your Webhook Lab ingest URL (it contains the ingest key); paste it, then press Ctrl-D
   gcloud secrets create qr-studio-webhook-lab-url --data-file=-
   ```

4. **Service accounts**: one the service runs as (can only read the secrets), one GitHub deploys with.

   ```bash
   gcloud iam service-accounts create qr-studio-run
   gcloud iam service-accounts create qr-studio-deploy
   RUN_SA=qr-studio-run@$PROJECT_ID.iam.gserviceaccount.com
   DEPLOY_SA=qr-studio-deploy@$PROJECT_ID.iam.gserviceaccount.com

   for s in qr-studio-admin-token qr-studio-secret-key qr-studio-webhook-lab-url; do
     gcloud secrets add-iam-policy-binding $s --member=serviceAccount:$RUN_SA --role=roles/secretmanager.secretAccessor
   done
   gcloud projects add-iam-policy-binding $PROJECT_ID --member=serviceAccount:$DEPLOY_SA --role=roles/run.admin
   gcloud artifacts repositories add-iam-policy-binding qr-studio --location=$REGION \
     --member=serviceAccount:$DEPLOY_SA --role=roles/artifactregistry.writer
   gcloud iam service-accounts add-iam-policy-binding $RUN_SA \
     --member=serviceAccount:$DEPLOY_SA --role=roles/iam.serviceAccountUser
   ```

5. **GitHub to Google without keys** (Workload Identity Federation, limited to this repository)

   ```bash
   gcloud iam workload-identity-pools create github --location=global
   gcloud iam workload-identity-pools providers create-oidc github --location=global \
     --workload-identity-pool=github \
     --issuer-uri=https://token.actions.githubusercontent.com \
     --attribute-mapping="google.subject=assertion.sub,attribute.repository=assertion.repository" \
     --attribute-condition="assertion.repository=='$REPO'"
   gcloud iam service-accounts add-iam-policy-binding $DEPLOY_SA \
     --role=roles/iam.workloadIdentityUser \
     --member="principalSet://iam.googleapis.com/projects/$PROJECT_NUMBER/locations/global/workloadIdentityPools/github/attribute.repository/$REPO"
   ```

6. **Repository variables** (Settings, Secrets and variables, Actions, Variables tab)

   | Variable | Value |
   |---|---|
   | `GCP_PROJECT_ID` | your project id |
   | `GCP_REGION` | the region from above |
   | `GCP_SERVICE_ACCOUNT` | `qr-studio-deploy@<project>.iam.gserviceaccount.com` |
   | `GCP_WORKLOAD_IDENTITY_PROVIDER` | `projects/<project number>/locations/global/workloadIdentityPools/github/providers/github` |

   The `deploy-backend` job is skipped until `GCP_PROJECT_ID` exists.

## First deploy and cutover

1. Re-run the latest `CI/CD Pipeline` run on `main` (or push). The `deploy-backend` job builds, deploys and smoke-tests `/health/`.
2. Read the service URL: `gcloud run services describe qr-studio-backend --region $REGION --format 'value(status.url)'`.
3. Try it: `curl <url>/health/`, and generate a code with `curl -X POST <url>/api/v1/qr/generate-form -F url=https://example.com -o /tmp/qr.png`.
4. Switch the frontend: set the repository **secret** `VITE_API_URL` to that URL and re-run the pipeline so GitHub Pages rebuilds. (`CORS_ORIGINS` already allows the Pages origin.)
5. Watch Webhook Lab for `service.started` events and check the first requests after an idle period.
6. When it is stable, delete the Render service (and `render.yaml`, in a separate pull request).

**Rollback** while Render still exists: set `VITE_API_URL` back to the Render URL and re-run the pipeline.

## Operating it

- Logs: Cloud Run, Logs tab (or `gcloud run services logs read qr-studio-backend --region $REGION`).
- Change a limit or setting: edit `env_vars` or `flags` in the `deploy-backend` job; the next push applies it.
- Rotate a secret: add a new version (`gcloud secrets versions add ...`) and redeploy; the service reads `latest` at start.
- Cost guard: the budget alert, plus `--max-instances=3`, which caps both spend and abuse.
