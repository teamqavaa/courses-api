"""
Espace de travail d'un lab (LabSession.workspace) : enregistré par POST /api/sessions/<uuid>/ et renvoyé
par GET, pour restaurer le travail après un rechargement, une reconnexion ou sur un autre appareil.
"""
from unittest.mock import patch

from rest_framework.test import APITestCase

from core.tests import FakeSigningKey, make_token
from lab.models import Lab

WORKSPACE = {
    'code_by_step': {'s1': 'print(1)', 's2': 'print(2)'},
    'step_status': {'s1': 'done', 's2': 'in_progress'},
    'hints_revealed': {'s1': True},
    'open_step_ids': ['s2'],
}


@patch('core.sso._jwks_client.get_signing_key_from_jwt', return_value=FakeSigningKey())
class LabWorkspaceTests(APITestCase):

    def setUp(self):
        self.lab = Lab.objects.create(title='Listes', status=Lab.Status.PUBLISHED)
        self.url = f'/api/sessions/{self.lab.id}/'
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {make_token()}')

    def test_new_session_has_empty_workspace(self, _):
        data = self.client.get(self.url).json()
        self.assertEqual(data['workspace'], {})
        self.assertEqual(data['completed_steps'], 0)

    def test_workspace_is_saved_and_restored(self, _):
        response = self.client.post(
            self.url, {'current_code': 'print(2)', 'completed_steps': 1, 'workspace': WORKSPACE}, format='json'
        )
        self.assertEqual(response.status_code, 200)
        data = self.client.get(self.url).json()
        self.assertEqual(data['workspace'], WORKSPACE)
        self.assertEqual(data['completed_steps'], 1)
        self.assertEqual(data['current_code'], 'print(2)')

    def test_save_without_workspace_keeps_previous_one(self, _):
        self.client.post(self.url, {'current_code': 'a', 'workspace': WORKSPACE}, format='json')
        self.client.post(self.url, {'current_code': 'b'}, format='json')
        self.assertEqual(self.client.get(self.url).json()['workspace'], WORKSPACE)

    def test_invalid_or_too_large_workspace_is_refused(self, _):
        self.assertEqual(self.client.post(self.url, {'workspace': ['x']}, format='json').status_code, 400)
        huge = {'code_by_step': {'s1': 'x' * 600_000}}
        self.assertEqual(self.client.post(self.url, {'workspace': huge}, format='json').status_code, 400)

    def test_reset_clears_workspace(self, _):
        self.client.post(self.url, {'workspace': WORKSPACE}, format='json')
        self.client.post(f'{self.url}reset/')
        self.assertEqual(self.client.get(self.url).json()['workspace'], {})
