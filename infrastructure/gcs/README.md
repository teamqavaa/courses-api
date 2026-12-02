# Stockage des fichiers uploadés (Google Cloud Storage)

Cloud Run a un disque éphémère : sans bucket, une miniature ou une vidéo uploadée disparaît au
redémarrage de l'instance (404 sur le site). En production, `GS_BUCKET_NAME` envoie tous les uploads
(`default_storage` : miniatures et vidéos promo des cours, fichiers des ressources, logos des
prestataires) dans un bucket public en lecture. Configuration : `app/core/storage.py`.

| Où | Stockage | URL enregistrée / renvoyée |
|---|---|---|
| Production (`GS_BUCKET_NAME` défini) | `gs://contents-lab-api-media` | `https://storage.googleapis.com/contents-lab-api-media/courses/thumbnails/…` |
| Local (variable absente) | `app/media/` | `/media/…` (servi seulement si `DEBUG=True`) |

## Mise en place (une seule fois, avant le déploiement qui ajoute `GS_BUCKET_NAME`)

```bash
gcloud auth login
sh infrastructure/gcs/setup-media-bucket.sh
```

Le script crée le bucket (accès uniforme, `europe-west1`), donne la lecture publique (`allUsers` →
`storage.objectViewer`) et l'écriture au compte de service du service Cloud Run
(`storage.objectAdmin`). Aucune clé JSON : la bibliothèque utilise les identifiants par défaut de Cloud Run.

Si `allUsers` est refusé (règle d'organisation *Domain restricted sharing* ou *Public access
prevention*), il faut lever la règle sur ce projet ou servir le bucket derrière un load balancer / CDN.

## Fichiers déjà uploadés

Les fichiers écrits sur l'ancien disque éphémère sont perdus : ré-uploader la miniature (ou saisir une
URL `https://`) des cours dont `thumbnail` commence par `/courses/`.
