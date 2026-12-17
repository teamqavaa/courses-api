"""
Favoris de l'utilisateur connecté : ils sont enregistrés côté serveur et survivent donc
à un rechargement de la page (GET /api/favorites/, POST /api/favorites/, DELETE /api/favorites/<id>/).
"""
import uuid
from unittest.mock import patch

from django.test import TestCase
from rest_framework.test import APIClient

from categories.models import Category
from core.tests import USER_ID, FakeSigningKey, make_token
from courses.models import Course
from courses.tests import add_published_lesson
from .models import Favorite

OTHER_USER_ID = '00000000-0000-0000-0000-000000000002'
URL = '/api/favorites/'


def create_course(title, category, status='published'):
    course = Course.objects.create(
        category=category, title=title, description='desc', price='10.00',
        user_id='instructor', user_email='instructor@qavaa.com', status=status,
    )
    add_published_lesson(course)
    return course


@patch('core.sso._jwks_client.get_signing_key_from_jwt', return_value=FakeSigningKey())
class FavoriteApiTests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {make_token()}')
        category = Category.objects.create(name='Front End', slug='front-end')
        self.course = create_course('React avancé', category)
        self.other_course = create_course('Design UI', category)
        self.draft = create_course('Brouillon', category, status='draft')

    def add(self, course_id):
        return self.client.post(URL, {'course_id': str(course_id)}, format='json')

    def test_authentification_requise(self, _):
        self.assertIn(APIClient().get(URL).status_code, (401, 403))
        self.assertIn(APIClient().post(URL, {'course_id': str(self.course.id)}).status_code, (401, 403))

    def test_favori_ajoute_puis_relu(self, _):
        res = self.add(self.course.id)
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.data['course_slug'], self.course.slug)
        # « Rechargement » : une nouvelle requête relit le favori enregistré
        res = self.client.get(URL)
        self.assertEqual(res.status_code, 200)
        self.assertEqual([f['course_id'] for f in res.data], [str(self.course.id)])

    def test_ajout_idempotent(self, _):
        self.assertEqual(self.add(self.course.id).status_code, 201)
        self.assertEqual(self.add(self.course.id).status_code, 200)
        self.assertEqual(Favorite.objects.count(), 1)

    def test_retrait(self, _):
        self.add(self.course.id)
        self.add(self.other_course.id)
        res = self.client.delete(f'{URL}{self.course.id}/')
        self.assertEqual(res.status_code, 204)
        self.assertEqual([f['course_id'] for f in self.client.get(URL).data], [str(self.other_course.id)])
        # Retirer un cours absent des favoris : 204 aussi
        self.assertEqual(self.client.delete(f'{URL}{self.course.id}/').status_code, 204)

    def test_seuls_mes_favoris(self, _):
        Favorite.objects.create(user_id=OTHER_USER_ID, course=self.other_course)
        self.add(self.course.id)
        self.assertEqual([f['course_id'] for f in self.client.get(URL).data], [str(self.course.id)])
        # Je ne peux pas retirer le favori d'un autre utilisateur
        self.client.delete(f'{URL}{self.other_course.id}/')
        self.assertTrue(Favorite.objects.filter(user_id=OTHER_USER_ID).exists())

    def test_cours_non_publie_ou_inconnu_404(self, _):
        self.assertEqual(self.add(self.draft.id).status_code, 404)
        self.assertEqual(self.add(uuid.uuid4()).status_code, 404)
        self.assertEqual(self.client.post(URL, {'course_id': 'abc'}, format='json').status_code, 400)

    def test_cours_depublie_masque_de_la_liste(self, _):
        self.add(self.course.id)
        Course.objects.filter(id=self.course.id).update(status='draft')
        self.assertEqual(self.client.get(URL).data, [])

    def test_favori_de_l_utilisateur_du_token(self, _):
        self.add(self.course.id)
        self.assertEqual(Favorite.objects.get().user_id, USER_ID)

    def test_messages_en_anglais(self, _):
        # Interface en anglais : messages de l'API et messages par défaut de DRF aussi
        self.assertEqual(self.add(uuid.uuid4()).data['detail'], 'Course not found.')
        res = self.client.post(URL, {}, format='json')
        self.assertEqual(res.data['course_id'], ['This field is required.'])
