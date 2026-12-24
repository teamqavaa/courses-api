"""
Labs pratiques des cours de démonstration (commande seed_courses).

Chaque lab est rattaché à un cours par une leçon LAB (`course_title`, `module_order`, `lesson`) et
contient des étapes ordonnées (LabObjective) : consigne, indice et code de départ exécutable avec
Piston (Python 3.12, TypeScript 5.0). La commande tourne à chaque déploiement : `ensure_seed_lab`
ne crée un lab et ses étapes que s'ils n'existent pas, pour ne jamais écraser une modification
faite depuis l'administration ou « Manage labs ».
"""
from lab.models import Lab, LabObjective

SEED_AUTHOR_NAME = 'Qavaa Ignite Experts'

COURSE_LABS = [
    {
        'course_title': 'Become a Full-Stack Developer with React & Django',
        'module_order': 2,
        'lesson': {'title': 'Lab: Validate API payloads', 'duration_in_minutes': 30, 'order': 3},
        'lab': {
            'slug': 'validate-api-payloads-in-python',
            'title': 'Validate API payloads in Python',
            'description': (
                'Write the validation logic a DRF serializer runs before saving data: '
                'required fields, types and error messages returned to the client.'
            ),
            'language': Lab.Language.PYTHON,
            'difficulty': Lab.Difficulty.GUIDED,
        },
        'steps': [
            {
                'title': 'Check required fields',
                'content': (
                    'An API receives a JSON payload as a Python dict. Complete missing_fields() so it '
                    'returns the required fields that are absent or empty, in the order of REQUIRED.\n\n'
                    'Expected output:\n[\'email\']\n[]'
                ),
                'hint': 'Loop over REQUIRED and keep a field when payload.get(field) is falsy.',
                'starter_code': (
                    'REQUIRED = ["title", "email", "price"]\n\n\n'
                    'def missing_fields(payload):\n'
                    '    # TODO: return the required fields that are missing or empty\n'
                    '    return []\n\n\n'
                    'print(missing_fields({"title": "React", "email": "", "price": 10}))\n'
                    'print(missing_fields({"title": "React", "email": "a@b.co", "price": 10}))\n'
                ),
                'checks': [
                    {
                        'name': 'Finds an empty field',
                        'code': 'print(missing_fields({"title": "A", "email": "", "price": 1}))',
                        'expected': "['email']",
                        'hint': 'An empty string is falsy: not payload.get(field) is True.',
                    },
                    {
                        'name': 'Finds absent fields in the order of REQUIRED',
                        'code': 'print(missing_fields({"email": "a@b.co"}))',
                        'expected': "['title', 'price']",
                        'hint': 'Loop over REQUIRED, not over the payload.',
                    },
                    {
                        'name': 'Accepts a complete payload',
                        'code': 'print(missing_fields({"title": "A", "email": "a@b.co", "price": 1}))',
                        'expected': '[]',
                    },
                ],
            },
            {
                'title': 'Validate field types',
                'content': (
                    'A price must be a positive number and an email must contain "@". Complete '
                    'validate() so it returns a dict {field: message} with one message per invalid field.\n\n'
                    'Expected output:\n{\'price\': \'Must be a positive number.\', '
                    '\'email\': \'Enter a valid email address.\'}\n{}'
                ),
                'hint': 'Use isinstance(value, (int, float)) and value > 0 for the price, "@" in value for the email.',
                'starter_code': (
                    'def validate(payload):\n'
                    '    errors = {}\n'
                    '    # TODO: check "price" then "email"\n'
                    '    return errors\n\n\n'
                    'print(validate({"title": "React", "email": "nope", "price": -5}))\n'
                    'print(validate({"title": "React", "email": "a@b.co", "price": 49.9}))\n'
                ),
                'checks': [
                    {
                        'name': 'Rejects a negative price',
                        'code': 'print(validate({"email": "a@b.co", "price": -5}))',
                        'expected': "{'price': 'Must be a positive number.'}",
                        'hint': 'The price must be greater than 0.',
                    },
                    {
                        'name': 'Rejects an email without @',
                        'code': 'print(validate({"email": "nope", "price": 5}))',
                        'expected': "{'email': 'Enter a valid email address.'}",
                        'hint': 'Use "@" in value.',
                    },
                    {
                        'name': 'Rejects a price that is not a number',
                        'code': 'print(validate({"email": "a@b.co", "price": "ten"}))',
                        'expected': "{'price': 'Must be a positive number.'}",
                        'hint': 'Check the type with isinstance before comparing.',
                    },
                    {
                        'name': 'Accepts valid fields',
                        'code': 'print(validate({"email": "a@b.co", "price": 49.9}))',
                        'expected': '{}',
                    },
                ],
            },
            {
                'title': 'Return an API response',
                'content': (
                    'Combine both checks like serializer.is_valid(): return (400, errors) when something '
                    'is wrong, (201, cleaned_payload) otherwise. The cleaned payload trims the title.\n\n'
                    'Expected output:\n(400, {\'email\': \'This field is required.\'})\n'
                    '(201, {\'title\': \'React\', \'email\': \'a@b.co\', \'price\': 10})'
                ),
                'hint': 'Start with the missing fields ("This field is required."), then merge the type errors.',
                'starter_code': (
                    'REQUIRED = ["title", "email", "price"]\n\n\n'
                    'def create_course(payload):\n'
                    '    errors = {}\n'
                    '    # TODO: required fields, then types, then the cleaned payload\n'
                    '    return 201, payload\n\n\n'
                    'print(create_course({"title": "React", "price": 10}))\n'
                    'print(create_course({"title": "  React ", "email": "a@b.co", "price": 10}))\n'
                ),
                'checks': [
                    {
                        'name': 'Returns 400 with the missing fields',
                        'code': 'print(create_course({"title": "React", "price": 10}))',
                        'expected': "(400, {'email': 'This field is required.'})",
                        'hint': 'Return early when a required field is missing.',
                    },
                    {
                        'name': 'Returns 201 and trims the title',
                        'code': 'print(create_course({"title": "  Vue ", "email": "a@b.co", "price": 10}))',
                        'expected': "(201, {'title': 'Vue', 'email': 'a@b.co', 'price': 10})",
                        'hint': 'Build the cleaned payload with title.strip().',
                    },
                    {
                        'name': 'Returns 400 for an invalid price',
                        'code': 'print(create_course({"title": "React", "email": "a@b.co", "price": -1})[0])',
                        'expected': '400',
                        'hint': 'Reuse the type checks of step 2.',
                    },
                ],
            },
        ],
    },
    {
        'course_title': 'Advanced DevOps & Docker Pipeline Mastery',
        'module_order': 1,
        'lesson': {'title': 'Lab: Lint a Dockerfile', 'duration_in_minutes': 30, 'order': 3},
        'lab': {
            'slug': 'lint-a-dockerfile-in-python',
            'title': 'Lint a Dockerfile in Python',
            'description': (
                'Build a small Dockerfile linter that applies the best practices from the course: '
                'pinned base images, no root user and a clean multi-stage build.'
            ),
            'language': Lab.Language.PYTHON,
            'difficulty': Lab.Difficulty.INTERMEDIATE,
        },
        'steps': [
            {
                'title': 'Parse the instructions',
                'content': (
                    'Turn a Dockerfile into a list of (INSTRUCTION, arguments) tuples. Skip empty lines '
                    'and comments, and upper-case the instruction.\n\n'
                    'Expected output:\n[(\'FROM\', \'python:latest\'), (\'COPY\', \'. /app\'), '
                    '(\'RUN\', \'pip install -r requirements.txt\')]'
                ),
                'hint': 'line.strip(), skip lines starting with "#", then line.split(maxsplit=1).',
                'starter_code': (
                    'DOCKERFILE = """\n'
                    '# Build image\n'
                    'FROM python:latest\n\n'
                    'copy . /app\n'
                    'RUN pip install -r requirements.txt\n'
                    '"""\n\n\n'
                    'def parse(text):\n'
                    '    # TODO: return [(instruction, arguments), ...]\n'
                    '    return []\n\n\n'
                    'print(parse(DOCKERFILE))\n'
                ),
                'checks': [
                    {
                        'name': 'Parses the sample Dockerfile',
                        'code': 'print(len(parse(DOCKERFILE)))',
                        'expected': '3',
                        'hint': 'Empty lines and comments are not instructions.',
                    },
                    {
                        'name': 'Upper-cases the instruction',
                        'code': 'print(parse("copy . /app"))',
                        'expected': "[('COPY', '. /app')]",
                        'hint': 'Call .upper() on the first part only.',
                    },
                    {
                        'name': 'Skips comments and empty lines',
                        'code': 'print(parse("# note\\n\\nFROM nginx\\n"))',
                        'expected': "[('FROM', 'nginx')]",
                        'hint': 'Strip each line, then skip it when empty or starting with "#".',
                    },
                ],
            },
            {
                'title': 'Flag unpinned base images',
                'content': (
                    'A FROM without a tag, or with the "latest" tag, makes builds non reproducible. '
                    'Complete unpinned_images() so it returns every such image.\n\n'
                    'Expected output:\n[\'python:latest\', \'nginx\']'
                ),
                'hint': 'An image is pinned when it contains ":" and the part after the last ":" is not "latest".',
                'starter_code': (
                    'INSTRUCTIONS = [\n'
                    '    ("FROM", "python:latest"),\n'
                    '    ("FROM", "node:20-alpine"),\n'
                    '    ("FROM", "nginx"),\n'
                    ']\n\n\n'
                    'def unpinned_images(instructions):\n'
                    '    # TODO: return the FROM images without a fixed tag\n'
                    '    return []\n\n\n'
                    'print(unpinned_images(INSTRUCTIONS))\n'
                ),
                'checks': [
                    {
                        'name': 'Flags the latest tag',
                        'code': 'print(unpinned_images([("FROM", "python:latest")]))',
                        'expected': "['python:latest']",
                        'hint': '"latest" is not a fixed version.',
                    },
                    {
                        'name': 'Flags an image without a tag',
                        'code': 'print(unpinned_images([("FROM", "nginx")]))',
                        'expected': "['nginx']",
                        'hint': 'No ":" means no tag.',
                    },
                    {
                        'name': 'Accepts a pinned image',
                        'code': 'print(unpinned_images([("FROM", "node:20-alpine")]))',
                        'expected': '[]',
                    },
                    {
                        'name': 'Ignores other instructions',
                        'code': 'print(unpinned_images([("RUN", "echo hello")]))',
                        'expected': '[]',
                        'hint': 'Only look at the FROM instructions.',
                    },
                ],
            },
            {
                'title': 'Report every issue',
                'content': (
                    'Write lint() returning a sorted list of messages: "Pin the base image <image>" for '
                    'each unpinned image, and "Add a non-root USER" when no USER instruction exists.\n\n'
                    'Expected output:\n[\'Add a non-root USER\', \'Pin the base image python:latest\']'
                ),
                'hint': 'Reuse the logic of step 2 and check any(name == "USER" for name, _ in instructions).',
                'starter_code': (
                    'INSTRUCTIONS = [\n'
                    '    ("FROM", "python:latest"),\n'
                    '    ("COPY", ". /app"),\n'
                    '    ("CMD", "python app.py"),\n'
                    ']\n\n\n'
                    'def lint(instructions):\n'
                    '    issues = []\n'
                    '    # TODO: unpinned images, then the USER instruction\n'
                    '    return sorted(issues)\n\n\n'
                    'print(lint(INSTRUCTIONS))\n'
                ),
                'checks': [
                    {
                        'name': 'Reports both issues, sorted',
                        'code': 'print(lint([("FROM", "python:latest"), ("CMD", "x")]))',
                        'expected': "['Add a non-root USER', 'Pin the base image python:latest']",
                        'hint': 'Add one message per problem, then sort.',
                    },
                    {
                        'name': 'Accepts a clean Dockerfile',
                        'code': 'print(lint([("FROM", "python:3.12"), ("USER", "app")]))',
                        'expected': '[]',
                        'hint': 'Only report USER when no USER instruction exists.',
                    },
                ],
            },
        ],
    },
    {
        'course_title': 'UI/UX Design Masterclass with Figma',
        'module_order': 1,
        'lesson': {'title': 'Lab: Build an auto layout spacing scale', 'duration_in_minutes': 25, 'order': 3},
        'lab': {
            'slug': 'auto-layout-spacing-scale-in-typescript',
            'title': 'Auto layout spacing scale in TypeScript',
            'description': (
                'Recreate the maths behind Figma auto layout: a consistent spacing scale, the size of '
                'a frame that hugs its content, and design tokens ready for developers.'
            ),
            'language': Lab.Language.TYPESCRIPT,
            'difficulty': Lab.Difficulty.GUIDED,
        },
        'steps': [
            {
                'title': 'Generate a spacing scale',
                'content': (
                    'Design systems use spacing values that are multiples of a base unit. Complete '
                    'spacingScale() so it returns the first `steps` multiples of `base`.\n\n'
                    'Expected output:\n[ 4, 8, 12, 16, 20, 24 ]'
                ),
                'hint': 'Array.from({ length: steps }, (_, i) => base * (i + 1)).',
                'starter_code': (
                    'function spacingScale(base: number, steps: number): number[] {\n'
                    '  // TODO: return [base, base * 2, ...]\n'
                    '  return [];\n'
                    '}\n\n'
                    'console.log(spacingScale(4, 6));\n'
                ),
                'checks': [
                    {
                        'name': 'Builds a scale of 4',
                        'code': 'console.log(JSON.stringify(spacingScale(4, 6)));',
                        'expected': '[4,8,12,16,20,24]',
                        'hint': 'Each value is base * (index + 1).',
                    },
                    {
                        'name': 'Works with another base',
                        'code': 'console.log(JSON.stringify(spacingScale(8, 3)));',
                        'expected': '[8,16,24]',
                        'hint': 'Use the base and steps parameters, not fixed values.',
                    },
                ],
            },
            {
                'title': 'Compute a hug-contents frame',
                'content': (
                    'A horizontal auto layout frame set to "hug contents" is as wide as its children, '
                    'plus the gaps between them, plus the left and right padding. Complete hugWidth().\n\n'
                    'Expected output:\n184'
                ),
                'hint': 'Sum of widths + gap * (children - 1) + padding * 2.',
                'starter_code': (
                    'function hugWidth(childWidths: number[], gap: number, padding: number): number {\n'
                    '  // TODO: children + gaps + padding on both sides\n'
                    '  return 0;\n'
                    '}\n\n'
                    'console.log(hugWidth([40, 64, 40], 8, 12));\n'
                ),
                'checks': [
                    {
                        'name': 'Adds children, gaps and padding',
                        'code': 'console.log(hugWidth([40, 64, 40], 8, 12));',
                        'expected': '184',
                        'hint': 'There is one gap less than children.',
                    },
                    {
                        'name': 'Has no gap with a single child',
                        'code': 'console.log(hugWidth([50], 8, 10));',
                        'expected': '70',
                        'hint': 'Use gap * (children - 1).',
                    },
                ],
            },
            {
                'title': 'Export design tokens',
                'content': (
                    'Developers consume spacing as named tokens. Complete toTokens() so it maps each '
                    'value of the scale to "space-<index>" (starting at 1) with a px value.\n\n'
                    'Expected output:\n{ \'space-1\': \'4px\', \'space-2\': \'8px\', \'space-3\': \'12px\' }'
                ),
                'hint': 'Build an object with scale.forEach((value, i) => tokens[`space-${i + 1}`] = `${value}px`).',
                'starter_code': (
                    'function toTokens(scale: number[]): Record<string, string> {\n'
                    '  const tokens: Record<string, string> = {};\n'
                    '  // TODO: fill the tokens\n'
                    '  return tokens;\n'
                    '}\n\n'
                    'console.log(toTokens([4, 8, 12]));\n'
                ),
                'checks': [
                    {
                        'name': 'Names and values the tokens',
                        'code': 'console.log(JSON.stringify(toTokens([4, 8])));',
                        'expected': '{"space-1":"4px","space-2":"8px"}',
                        'hint': 'The index starts at 1 and the value ends with px.',
                    },
                    {
                        'name': 'Handles an empty scale',
                        'code': 'console.log(JSON.stringify(toTokens([])));',
                        'expected': '{}',
                    },
                ],
            },
        ],
    },
    {
        'course_title': 'Growth Hacking & SaaS Marketing Blueprint',
        'module_order': 1,
        'lesson': {'title': 'Lab: Compute CAC, LTV and payback', 'duration_in_minutes': 25, 'order': 3},
        'lab': {
            'slug': 'saas-unit-economics-in-python',
            'title': 'SaaS unit economics in Python',
            'description': (
                'Compute the growth metrics from the course with real numbers: customer acquisition '
                'cost, lifetime value and the LTV/CAC ratio that tells whether a channel is worth it.'
            ),
            'language': Lab.Language.PYTHON,
            'difficulty': Lab.Difficulty.GUIDED,
        },
        'steps': [
            {
                'title': 'Calculate the CAC',
                'content': (
                    'The customer acquisition cost is the marketing spend divided by the number of new '
                    'customers. Complete cac() and round the result to 2 decimals.\n\n'
                    'Expected output:\n125.0'
                ),
                'hint': 'round(spend / new_customers, 2).',
                'starter_code': (
                    'def cac(spend, new_customers):\n'
                    '    # TODO: cost to acquire one customer\n'
                    '    return 0\n\n\n'
                    'print(cac(5000, 40))\n'
                ),
                'checks': [
                    {
                        'name': 'Divides spend by customers',
                        'code': 'print(float(cac(5000, 40)))',
                        'expected': '125.0',
                        'hint': 'spend / new_customers.',
                    },
                    {
                        'name': 'Rounds to 2 decimals',
                        'code': 'print(cac(1000, 3))',
                        'expected': '333.33',
                        'hint': 'round(value, 2).',
                    },
                ],
            },
            {
                'title': 'Calculate the LTV',
                'content': (
                    'Lifetime value = monthly revenue per customer × gross margin / monthly churn rate. '
                    'Complete ltv() and round to 2 decimals.\n\n'
                    'Expected output:\n1600.0'
                ),
                'hint': 'With arpu=40, margin=0.8 and churn=0.02: 40 * 0.8 / 0.02.',
                'starter_code': (
                    'def ltv(arpu, gross_margin, monthly_churn):\n'
                    '    # TODO: lifetime value of one customer\n'
                    '    return 0\n\n\n'
                    'print(ltv(40, 0.8, 0.02))\n'
                ),
                'checks': [
                    {
                        'name': 'Computes the lifetime value',
                        'code': 'print(float(ltv(40, 0.8, 0.02)))',
                        'expected': '1600.0',
                        'hint': 'arpu * gross_margin / monthly_churn.',
                    },
                    {
                        'name': 'Rounds to 2 decimals',
                        'code': 'print(ltv(50, 0.7, 0.03))',
                        'expected': '1166.67',
                        'hint': 'round(value, 2).',
                    },
                ],
            },
            {
                'title': 'Rank the acquisition channels',
                'content': (
                    'A channel is healthy when LTV / CAC is at least 3. Print each channel with its ratio '
                    '(1 decimal) and "keep" or "cut", best ratio first.\n\n'
                    'Expected output:\nSEO 12.8 keep\nAds 3.2 keep\nEvents 1.1 cut'
                ),
                'hint': 'Compute the ratios in a list of tuples, sort with key=lambda row: row[1], reverse=True.',
                'starter_code': (
                    'LTV = 1600\n'
                    'CHANNELS = {"Ads": (25000, 50), "SEO": (5000, 40), "Events": (30000, 20)}\n\n'
                    '# TODO: for each channel (spend, customers) compute CAC, then LTV / CAC\n'
                    'for name, (spend, customers) in CHANNELS.items():\n'
                    '    print(name)\n'
                ),
                'checks': [
                    {
                        'name': 'Prints every channel, best ratio first',
                        'expected': 'SEO 12.8 keep\nAds 3.2 keep\nEvents 1.1 cut',
                        'hint': 'Compute every ratio first, sort, then print.',
                    },
                ],
            },
        ],
    },
]


def ensure_seed_lab(lab_data, steps):
    """Crée le lab publié et ses étapes s'ils n'existent pas ; un lab existant est renvoyé tel quel."""
    lab, created = Lab.objects.get_or_create(
        slug=lab_data['slug'],
        defaults={
            'title': lab_data['title'],
            'description': lab_data['description'],
            'language': lab_data['language'],
            'difficulty': lab_data['difficulty'],
            'status': Lab.Status.PUBLISHED,
            'starter_code': steps[0]['starter_code'],
            'author_name': SEED_AUTHOR_NAME,
        },
    )
    if created:
        LabObjective.objects.bulk_create(
            LabObjective(lab=lab, order=order, **step) for order, step in enumerate(steps, start=1)
        )
    else:
        # Labs créés avant « Run tests » : vérifications ajoutées si l'auteur n'en a jamais défini
        # et que le code de départ de l'étape est resté celui de la démonstration
        for step in steps:
            lab.objectives.filter(
                title=step['title'], starter_code=step['starter_code'], checks__isnull=True,
            ).update(checks=step['checks'])
    return lab


def lab_lessons_by_module(course_title):
    """{module_order: [(données de leçon, lab)]} des leçons LAB d'un cours de démonstration."""
    lessons = {}
    for item in COURSE_LABS:
        if item['course_title'] == course_title:
            lab = ensure_seed_lab(item['lab'], item['steps'])
            lessons.setdefault(item['module_order'], []).append((item['lesson'], lab))
    return lessons
