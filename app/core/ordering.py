"""
Réordonnancement d'éléments (leçons d'un module, modules d'un cours) en une seule transaction.
Les contraintes d'unicité (parent, order) imposent un passage par des positions temporaires.
"""
from django.db import transaction
from rest_framework import serializers

TEMP_OFFSET = 100000


class ReorderSerializer(serializers.Serializer):
    ids = serializers.ListField(child=serializers.UUIDField(), allow_empty=False)


@transaction.atomic
def apply_order(queryset, ids):
    """Donne aux éléments de queryset les positions 1..n dans l'ordre de ids (liste complète exigée)."""
    items = {item.pk: item for item in queryset.select_for_update()}
    if len(ids) != len(set(ids)) or set(ids) != set(items):
        raise serializers.ValidationError(
            {'ids': 'Send every item exactly once to change the order.'}
        )
    for position, pk in enumerate(ids, start=1):
        queryset.model.objects.filter(pk=pk).update(order=TEMP_OFFSET + position)
    for position, pk in enumerate(ids, start=1):
        queryset.model.objects.filter(pk=pk).update(order=position)
