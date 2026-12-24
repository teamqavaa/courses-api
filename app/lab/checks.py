"""
Vérifications d'une étape de lab (LabObjective.checks), exécutées côté serveur avec Piston.

Une vérification : {name, expected, code?, stdin?, hint?}.
- sans `code` : toute la sortie du programme de l'apprenant est comparée à `expected` ;
- avec `code` : ce code est ajouté après celui de l'apprenant (ex. `print(ma_fonction(3))`) et seule SA
  sortie est comparée. Un marqueur aléatoire sépare les deux sorties.
Espaces de fin de ligne et lignes vides finales ignorés. Les valeurs attendues ne sont renvoyées à
l'apprenant qu'après l'exécution (LabObjectiveSerializer n'expose que `checks_count`).
"""
import secrets
from concurrent.futures import ThreadPoolExecutor

from lab.piston import run_code

MAX_CHECKS = 10
MAX_OUTPUT = 2000
PARALLEL_RUNS = 3
TIMED_OUT = 'The program was stopped: check for infinite loops.'


def _normalize(text):
    return '\n'.join(line.rstrip() for line in text.replace('\r\n', '\n').split('\n')).strip('\n')


def _with_check_code(language, code, marker, check_code):
    if language == 'python':
        return f'{code}\nprint("\\n{marker}")\n{check_code}\n'
    if language == 'php':
        # Code de l'apprenant terminé par ?> : on rouvre PHP
        reopen = '<?php' if code.rfind('?>') > code.rfind('<?') or '<?' not in code else ''
        return f'{code}\n{reopen}\necho "\\n{marker}\\n";\n{check_code}\n'
    return f'{code}\n;console.log("\\n{marker}");\n{check_code}\n'


def _run_check(language, code, check):
    check_code = check.get('code') or ''
    marker = f'check-{secrets.token_hex(12)}'
    source = _with_check_code(language, code, marker, check_code) if check_code else code
    output = run_code(language, source, check.get('stdin') or '')

    actual = output['stdout']
    reached = True
    if check_code:
        _, found, actual = actual.rpartition(marker)
        reached = bool(found)
        if not reached:
            actual = ''
    actual, expected = _normalize(actual), _normalize(str(check.get('expected', '')))
    # Processus interrompu (signal) : Piston ne renvoie pas de code de sortie
    error = output['stderr'] or (TIMED_OUT if output['exit_code'] is None else '')
    passed = reached and output['exit_code'] == 0 and actual == expected
    return {
        'name': str(check.get('name', '')),
        'passed': passed,
        'expected': expected,
        'actual': actual[:MAX_OUTPUT],
        'error': '' if passed else error[-MAX_OUTPUT:],
        'hint': '' if passed else (check.get('hint') or ''),
    }


def run_checks(language, code, checks):
    """Exécute les vérifications ; lève PistonError si le service d'exécution est indisponible."""
    with ThreadPoolExecutor(max_workers=PARALLEL_RUNS) as pool:
        results = list(pool.map(lambda check: _run_check(language, code, check), checks[:MAX_CHECKS]))
    return {'passed': sum(result['passed'] for result in results), 'total': len(results), 'results': results}
