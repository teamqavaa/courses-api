"""
Exécution de code avec Piston, appelable depuis le serveur (correction des questions de code des quiz).

La vue /api/execute/ (lab/views/execution.py) garde son propre appel HTTP : ce module ne la remplace pas.
Il réutilise la même URL (PISTON_URL) et les runtimes installés par infrastructure/piston/install-runtimes.sh
(les mêmes que contents-lab/lib/lab/languages.ts).
"""
import os

import requests
from django.conf import settings

# Runtimes installés dans le conteneur Piston : version et nom de fichier par langage
RUNTIMES = {
    'python': {'version': '3.12.0', 'filename': 'main.py'},
    'php': {'version': '8.2.3', 'filename': 'main.php'},
    'typescript': {'version': '5.0.3', 'filename': 'main.ts'},
}

# Durée maximale d'une exécution côté Piston (ms) et de la requête HTTP (s)
RUN_TIMEOUT_MS = 3000
DEFAULT_HTTP_TIMEOUT = 15


# tsc de Piston cible ES5 : sans cette bibliothèque, Array.from, Map ou includes() ne compilent pas
TYPESCRIPT_LIB = {'name': 'lib.ts', 'content': '/// <reference lib="es2021" />\n'}


class PistonError(Exception):
    """Piston injoignable, en erreur, ou langage non pris en charge."""


def _piston_url():
    configured = getattr(settings, 'PISTON_URL', None) or os.getenv('PISTON_URL')
    return (configured or 'http://localhost:2000').rstrip('/')


def source_files(language, filename, code):
    """Fichiers envoyés à Piston ; le premier est le programme exécuté."""
    files = [{'name': filename, 'content': code}]
    if language == 'typescript':
        files.append(TYPESCRIPT_LIB)
    return files


def run_code(language, code, stdin='', timeout=None):
    """
    Exécute `code` avec l'entrée standard `stdin`.
    Retourne {'stdout', 'stderr', 'exit_code'} ; lève PistonError si l'exécution n'a pas pu avoir lieu.
    """
    runtime = RUNTIMES.get(language)
    if runtime is None:
        raise PistonError(f"Unsupported language: {language}")

    payload = {
        'language': language,
        'version': runtime['version'],
        'files': source_files(language, runtime['filename'], code),
        'stdin': stdin or '',
        'run_timeout': RUN_TIMEOUT_MS,
    }
    http_timeout = timeout or getattr(settings, 'PISTON_TIMEOUT_SECONDS', DEFAULT_HTTP_TIMEOUT)
    try:
        response = requests.post(f'{_piston_url()}/api/v2/execute', json=payload, timeout=http_timeout)
    except requests.RequestException as error:
        raise PistonError("Code execution service is unreachable.") from error

    if response.status_code >= 400:
        raise PistonError(f"Code execution service responded {response.status_code}.")
    try:
        data = response.json()
    except ValueError as error:
        raise PistonError("Unexpected response from the code execution service.") from error

    # Erreur de compilation (TypeScript) : pas d'exécution
    compile_step = data.get('compile') or {}
    if compile_step.get('code'):
        return {'stdout': '', 'stderr': compile_step.get('stderr') or compile_step.get('output', ''), 'exit_code': 1}

    run = data.get('run') or {}
    return {
        'stdout': run.get('stdout', ''),
        'stderr': run.get('stderr', ''),
        'exit_code': run.get('code'),
    }
