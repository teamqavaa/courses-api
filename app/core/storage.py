"""
Configuration du stockage des fichiers uploadés (setting STORAGES).

Cloud Run a un disque éphémère : un fichier écrit dans MEDIA_ROOT disparaît au redémarrage
de l'instance et n'est pas partagé entre instances. En production, les uploads (miniatures et
vidéos promo des cours, fichiers des ressources, logos des prestataires) vont donc dans un bucket
Google Cloud Storage public en lecture, désigné par la variable GS_BUCKET_NAME.
"""


def build_storages(bucket_name):
    """Renvoie le dict STORAGES : GCS si `bucket_name` est fourni, disque local sinon."""
    if bucket_name:
        default = {
            'BACKEND': 'storages.backends.gcloud.GoogleCloudStorage',
            'OPTIONS': {
                'bucket_name': bucket_name,
                # Bucket public en lecture (accès uniforme) : URL stable, sans signature ni expiration,
                # https://storage.googleapis.com/<bucket>/<chemin>, enregistrée telle quelle en base.
                'querystring_auth': False,
                # Avec l'accès uniforme au niveau du bucket, aucune ACL par objet ne doit être envoyée.
                'default_acl': None,
                # Deux uploads du même nom ne s'écrasent pas (suffixe aléatoire ajouté par Django).
                'file_overwrite': False,
            },
        }
    else:
        default = {'BACKEND': 'django.core.files.storage.FileSystemStorage'}

    return {
        'default': default,
        # Comportement actuel conservé : le setting STATICFILES_STORAGE (whitenoise) est ignoré
        # depuis Django 5.1, et l'image Docker ne lance pas collectstatic.
        'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
    }
