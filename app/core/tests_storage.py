"""
Stockage des fichiers uploadés (miniatures, vidéos promo, ressources, logos) :
Google Cloud Storage dès que GS_BUCKET_NAME est défini, disque local sinon.
"""
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, override_settings

from core.storage import build_storages
from courses.serializers import CourseSerializer

GCS_BACKEND = 'storages.backends.gcloud.GoogleCloudStorage'
PUBLIC_BASE = 'https://storage.googleapis.com/test-bucket/'


class BuildStoragesTests(SimpleTestCase):
    def test_sans_bucket_disque_local(self):
        storages = build_storages(None)
        self.assertEqual(storages['default']['BACKEND'], 'django.core.files.storage.FileSystemStorage')

    def test_avec_bucket_gcs_public_sans_signature(self):
        storages = build_storages('test-bucket')
        default = storages['default']
        self.assertEqual(default['BACKEND'], GCS_BACKEND)
        self.assertEqual(default['OPTIONS']['bucket_name'], 'test-bucket')
        # URL publique stable (https://storage.googleapis.com/<bucket>/<chemin>) : enregistrée en base
        self.assertFalse(default['OPTIONS']['querystring_auth'])
        # Un nouvel upload ne remplace jamais un fichier existant du même nom
        self.assertFalse(default['OPTIONS']['file_overwrite'])

    def test_fichiers_statiques_inchanges(self):
        self.assertEqual(
            build_storages('test-bucket')['staticfiles']['BACKEND'],
            'django.contrib.staticfiles.storage.StaticFilesStorage',
        )


@override_settings(STORAGES={
    'default': {
        'BACKEND': 'django.core.files.storage.InMemoryStorage',
        'OPTIONS': {'base_url': PUBLIC_BASE},
    },
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
})
class CourseUploadTests(SimpleTestCase):
    def test_miniature_uploadee_enregistree_avec_l_url_absolue_du_stockage(self):
        data = {'thumbnail': SimpleUploadedFile('cover day 1.png', b'png', content_type='image/png')}
        CourseSerializer()._handle_file_upload(data, 'thumbnail', 'thumbnails')
        self.assertTrue(data['thumbnail'].startswith(PUBLIC_BASE + 'courses/thumbnails/cover'))

    def test_une_url_saisie_reste_telle_quelle(self):
        data = {'thumbnail': 'https://images.unsplash.com/photo-1'}
        CourseSerializer()._handle_file_upload(data, 'thumbnail', 'thumbnails')
        self.assertEqual(data['thumbnail'], 'https://images.unsplash.com/photo-1')
