from rest_framework import serializers
from lessons.models import Lesson
from resources.serializers import ResourceDetailSerializer
from videos.serializers import VideoReadPublicSerializer
from lab.models import Lab

LESSON_TITLE_MAX = 120
LESSON_DESCRIPTION_MAX = 1000
LESSON_CONTENT_MAX = 50000


class LessonLabSerializer(serializers.ModelSerializer):
    """Résumé du lab d'une leçon LAB (lien vers /labs/<slug> côté front)."""

    class Meta:
        model = Lab
        fields = ['id', 'slug', 'title', 'language']
        read_only_fields = fields


class LessonDetailSerializer(serializers.ModelSerializer):
    """
    Serializer pour la LECTURE (GET).
    Renvoie les métadonnées de la leçon ainsi que l'objet vidéo rattaché.
    """
    video = VideoReadPublicSerializer(read_only=True)
    lab_details = LessonLabSerializer(source='lab', read_only=True, allow_null=True)
    # Pièces jointes de la leçon (documents stockés en base ou liens externes)
    resources = ResourceDetailSerializer(many=True, read_only=True)

    class Meta:
        model = Lesson
        fields = [
            'id',
            'module',
            'title',
            'slug',
            'description',
            'lesson_type',
            'duration_in_minutes',
            'order',
            'is_preview',
            'is_published',
            'video',
            'created_at',
            'updated_at',
            'content',
            'lab',
            'lab_details',
            'quiz',
            'resources',
        ]
        read_only_fields = fields


class LessonCreateUpdateSerializer(serializers.ModelSerializer):
    """
    Serializer pour la CRÉATION (POST) et la MODIFICATION (PUT/PATCH).
    Dédié aux rôles instructor / admin.
    """
    title = serializers.CharField(max_length=LESSON_TITLE_MAX)
    description = serializers.CharField(max_length=LESSON_DESCRIPTION_MAX, required=False, allow_blank=True)
    content = serializers.CharField(max_length=LESSON_CONTENT_MAX, required=False, allow_blank=True)

    class Meta:
        model = Lesson
        fields = [
            'id',
            'module',
            'title',
            'slug',
            'description',
            'lesson_type',
            'duration_in_minutes',
            'order',
            'is_preview',
            'is_published',
            'content',
            'lab',
            'quiz',
        ]
        read_only_fields = ['id']

    def validate(self, attrs):
        """
        Empêche les conflits d'ordre au sein d'un même module.
        """
        module = attrs.get('module')
        order = attrs.get('order')

        # Lors de la création (pas d'instance) ou si l'ordre change en modification
        if module and order:
            queryset = Lesson.objects.filter(module=module, order=order)
            if self.instance:
                queryset = queryset.exclude(pk=self.instance.pk)

            if queryset.exists():
                raise serializers.ValidationError({
                    "order": f"A lesson with order {order} already exists in this module."
                })

        # Leçon LAB : lab obligatoire et publié (sinon 404 pour les apprenants) ; autre type : lab retiré
        lesson_type = attrs.get('lesson_type', getattr(self.instance, 'lesson_type', Lesson.LessonType.VIDEO))
        lab = attrs['lab'] if 'lab' in attrs else getattr(self.instance, 'lab', None)
        if lesson_type == Lesson.LessonType.LAB:
            if lab is None:
                raise serializers.ValidationError({"lab": "A LAB lesson must be linked to a lab."})
            if 'lab' in attrs and lab.status != Lab.Status.PUBLISHED:
                raise serializers.ValidationError({"lab": "Only a published lab can be linked to a lesson."})
        elif lab is not None:
            attrs['lab'] = None

        # Leçon ARTICLE / DOCUMENT : le texte est obligatoire (sinon la leçon s'afficherait vide)
        if lesson_type in (Lesson.LessonType.ARTICLE, Lesson.LessonType.DOCUMENT):
            touched = self.instance is None or 'content' in attrs or 'lesson_type' in attrs
            content = attrs['content'] if 'content' in attrs else getattr(self.instance, 'content', '')
            if touched and not (content or '').strip():
                raise serializers.ValidationError({"content": "The lesson content is required for an article or document lesson."})

        # Leçon QUIZ : quiz facultatif (les leçons QUIZ existantes n'en ont pas), à soi, et libre ;
        # autre type : quiz retiré
        quiz = attrs['quiz'] if 'quiz' in attrs else getattr(self.instance, 'quiz', None)
        if lesson_type != Lesson.LessonType.QUIZ:
            if quiz is not None:
                attrs['quiz'] = None
        elif 'quiz' in attrs and quiz is not None:
            from quizzes.permissions import can_edit_quiz
            request = self.context.get('request')
            if request is not None and not can_edit_quiz(request.user, quiz):
                raise serializers.ValidationError({"quiz": "You can only link your own quizzes."})
            used = Lesson.objects.filter(quiz=quiz).exclude(pk=getattr(self.instance, 'pk', None))
            if used.exists():
                raise serializers.ValidationError({"quiz": "This quiz is already linked to another lesson."})

        return attrs
