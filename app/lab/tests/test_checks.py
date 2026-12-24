"""« Run tests » : vérifications d'une étape (lab/checks.py, POST /api/sessions/<uuid>/check/)."""
import re
from unittest.mock import Mock, patch

from django.test import TestCase
from rest_framework.test import APITestCase

from core.sso import SSOUser
from courses.seed_labs import COURSE_LABS, ensure_seed_lab
from lab.checks import TIMED_OUT, run_checks
from lab.models import Lab, LabObjective
from lab.piston import PistonError

CHECKS = [
    {'name': 'Adds', 'code': 'print(add(1, 2))', 'expected': '3', 'hint': 'Use +'},
    {'name': 'Prints', 'expected': 'hello'},
]


def fake_run(own_output, check_output, exit_code=0, stderr=''):
    """Simule Piston : sortie du programme, puis marqueur et sortie de la vérification s'il y en a une."""
    def run(language, code, stdin=''):
        marker = re.search(r'check-[0-9a-f]{24}', code)
        stdout = f'{own_output}\n{marker.group(0)}\n{check_output}\n' if marker else f'{own_output}\n'
        return {'stdout': stdout, 'stderr': stderr, 'exit_code': exit_code}
    return run


class RunChecksTests(TestCase):
    def run_with(self, run, language='python'):
        with patch('lab.checks.run_code', side_effect=run):
            return run_checks(language, 'code', CHECKS)

    def test_all_passed(self):
        result = self.run_with(fake_run('hello', '3'))
        self.assertEqual((result['passed'], result['total']), (2, 2))
        self.assertEqual([r['hint'] for r in result['results']], ['', ''])

    def test_partial_result_gives_hint_and_outputs(self):
        result = self.run_with(fake_run('hello', '-1'))
        self.assertEqual((result['passed'], result['total']), (1, 2))
        failed = result['results'][0]
        self.assertEqual((failed['passed'], failed['actual'], failed['expected'], failed['hint']),
                         (False, '-1', '3', 'Use +'))

    def test_program_output_is_not_taken_for_the_check_output(self):
        # L'apprenant imprime la réponse attendue, mais sa fonction est fausse
        result = self.run_with(fake_run('3', '0'))
        self.assertFalse(result['results'][0]['passed'])

    def test_crash_and_timeout_fail(self):
        def crash(language, code, stdin=''):
            return {'stdout': '', 'stderr': 'NameError', 'exit_code': 1}

        def killed(language, code, stdin=''):
            return {'stdout': 'hello', 'stderr': '', 'exit_code': None}

        self.assertEqual(self.run_with(crash)['results'][0]['error'], 'NameError')
        result = self.run_with(killed)
        self.assertEqual(result['passed'], 0)
        self.assertEqual(result['results'][1]['error'], TIMED_OUT)


class CheckEndpointTests(APITestCase):
    def setUp(self):
        self.lab = Lab.objects.create(title='Add', status=Lab.Status.PUBLISHED, user_id='author')
        self.step = LabObjective.objects.create(lab=self.lab, title='One', content='c', checks=CHECKS)
        self.url = f'/api/sessions/{self.lab.id}/check/'
        self.client.force_authenticate(user=SSOUser({'sub': 'learner', 'roles': ['student']}))

    def post(self, **extra):
        return self.client.post(self.url, {'objective_id': str(self.step.id), 'code': 'x', **extra}, format='json')

    @patch('lab.checks.run_code', side_effect=fake_run('hello', '0'))
    def test_returns_passed_and_total(self, _):
        response = self.post()
        self.assertEqual(response.status_code, 200)
        self.assertEqual((response.data['passed'], response.data['total']), (1, 2))

    @patch('lab.checks.run_code', side_effect=PistonError('down'))
    def test_service_down_is_502_not_failed_checks(self, _):
        self.assertEqual(self.post().status_code, 502)

    def test_step_without_checks_or_from_another_lab(self):
        other = LabObjective.objects.create(
            lab=Lab.objects.create(title='Other'), title='X', content='c', checks=CHECKS)
        self.assertEqual(self.post(objective_id=str(other.id)).status_code, 400)
        LabObjective.objects.update(checks=[])
        self.assertEqual(self.post().status_code, 400)

    @patch('lab.checks.run_code', side_effect=fake_run('hello', '3'))
    def test_rate_limited(self, _):
        for _unused in range(10):
            self.assertEqual(self.post().status_code, 200)
        self.assertEqual(self.post().status_code, 429)

    def test_requires_authentication(self):
        self.client.force_authenticate(user=None)
        self.assertIn(self.post().status_code, (401, 403))

    def test_expected_answers_are_hidden_from_learners(self):
        step = self.client.get(f'/api/labs/{self.lab.slug}/').data['objectives'][0]
        self.assertEqual(step['checks_count'], 2)
        self.assertNotIn('checks', step)

    def test_author_edits_checks_and_omitting_them_keeps_them(self):
        self.client.force_authenticate(user=SSOUser({'sub': 'author', 'roles': ['instructor']}))
        url = f'/api/labs/{self.lab.slug}/'
        step = {'id': str(self.step.id), 'title': 'One', 'content': 'c'}
        response = self.client.patch(url, {'objectives': [step]}, format='json')
        self.assertEqual(response.data['objectives'][0]['checks'], CHECKS)
        response = self.client.patch(url, {'objectives': [{**step, 'checks': [{'name': 'No expected'}]}]},
                                     format='json')
        self.assertEqual(response.status_code, 400)
        response = self.client.patch(url, {'objectives': [{**step, 'checks': []}]}, format='json')
        self.assertEqual(response.data['objectives'][0]['checks_count'], 0)

    @patch('lab.views.execution.requests.post')
    def test_execute_shows_compilation_error(self, post):
        post.return_value = Mock(status_code=200, json=lambda: {'compile': {'code': 2, 'stderr': 'TS2322'}})
        response = self.client.post('/api/execute/', {
            'language': 'typescript', 'version': '5.0.3', 'filename': 'main.ts', 'code': 'x'}, format='json')
        self.assertEqual(response.data['run'], {'stdout': '', 'stderr': 'TS2322', 'code': 2})


class SeedLabChecksTests(TestCase):
    def test_every_step_has_checks_and_existing_labs_are_completed_once(self):
        item = COURSE_LABS[0]
        lab = ensure_seed_lab(item['lab'], item['steps'])
        self.assertTrue(all(step.checks for step in lab.objectives.all()))

        first, second, third = lab.objectives.all()
        LabObjective.objects.filter(pk=first.pk).update(checks=None)
        LabObjective.objects.filter(pk=second.pk).update(checks=[])
        LabObjective.objects.filter(pk=third.pk).update(checks=None, starter_code='changed by the author')
        ensure_seed_lab(item['lab'], item['steps'])
        counts = [len(step.checks or []) for step in lab.objectives.all()]
        self.assertEqual(counts, [len(item['steps'][0]['checks']), 0, 0])
