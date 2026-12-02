#!/bin/sh
# Crée (ou complète) le bucket GCS des fichiers uploadés de courses-api.
# Idempotent : peut être relancé sans risque. Prérequis : gcloud authentifié avec un compte
# propriétaire / admin du projet (gcloud auth login).
#
#   sh infrastructure/gcs/setup-media-bucket.sh
#   BUCKET=autre-nom sh infrastructure/gcs/setup-media-bucket.sh
set -eu

PROJECT="${PROJECT:-contents-lab-api}"
REGION="${REGION:-europe-west1}"
SERVICE="${SERVICE:-contents-lab-api}"
BUCKET="${BUCKET:-contents-lab-api-media}"

echo "Projet $PROJECT, bucket gs://$BUCKET ($REGION)"

# 1. Bucket : accès uniforme (pas d'ACL par objet), lecture publique autorisée
if gcloud storage buckets describe "gs://$BUCKET" --project "$PROJECT" >/dev/null 2>&1; then
  echo "Bucket déjà présent"
else
  gcloud storage buckets create "gs://$BUCKET" \
    --project "$PROJECT" \
    --location "$REGION" \
    --uniform-bucket-level-access \
    --no-public-access-prevention
fi

# 2. Lecture publique des fichiers : les miniatures, vidéos et ressources sont affichées sur le site.
#    (Échoue si une règle d'organisation interdit allUsers : voir infrastructure/gcs/README.md.)
gcloud storage buckets add-iam-policy-binding "gs://$BUCKET" \
  --member=allUsers --role=roles/storage.objectViewer >/dev/null
echo "Lecture publique : OK"

# 3. Écriture par le compte de service du service Cloud Run (identifiants par défaut, aucune clé)
SA="$(gcloud run services describe "$SERVICE" --project "$PROJECT" --region "$REGION" \
  --format='value(spec.template.spec.serviceAccountName)')"
if [ -z "$SA" ]; then
  NUMBER="$(gcloud projects describe "$PROJECT" --format='value(projectNumber)')"
  SA="${NUMBER}-compute@developer.gserviceaccount.com"
fi
gcloud storage buckets add-iam-policy-binding "gs://$BUCKET" \
  --member="serviceAccount:$SA" --role=roles/storage.objectAdmin >/dev/null
echo "Écriture pour $SA : OK"

echo "Terminé. Le déploiement (deploy.yml) passe GS_BUCKET_NAME=$BUCKET au service."
