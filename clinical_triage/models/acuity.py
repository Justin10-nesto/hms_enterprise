from django.db import models
from django.conf import settings
from .triage_session import TriageSession


class AcuityColor(models.TextChoices):
    RED = 'RED', 'Immediate (Resuscitation / Red)'
    ORANGE = 'ORANGE', 'Very Urgent (Emergent / Orange)'
    YELLOW = 'YELLOW', 'Urgent (Delayed / Yellow)'
    GREEN = 'GREEN', 'Standard Outpatient (Minimal / Green)'
    BLUE = 'BLUE', 'Non-Urgent / Ambulatory (Blue)'


class AcuityTagAssignment(models.Model):
    """
    Emergency and outpatient triage acuity tag.
    Determines queue positioning and clinician alert level.
    """
    triage_session = models.OneToOneField(
        TriageSession,
        on_delete=models.CASCADE,
        related_name='acuity_tag'
    )
    acuity_color = models.CharField(
        max_length=10,
        choices=AcuityColor.choices,
        default=AcuityColor.GREEN,
        db_index=True
    )
    is_override = models.BooleanField(
        default=False,
        help_text="Indicates clinical override of automated EWS acuity tag"
    )
    override_reason = models.TextField(blank=True, null=True)
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )
    assigned_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = [
            models.Case(
                models.When(acuity_color=AcuityColor.RED, then=1),
                models.When(acuity_color=AcuityColor.ORANGE, then=2),
                models.When(acuity_color=AcuityColor.YELLOW, then=3),
                models.When(acuity_color=AcuityColor.GREEN, then=4),
                default=5,
                output_field=models.IntegerField()
            ),
            '-assigned_at'
        ]
        verbose_name = "Acuity Tag Assignment"
        verbose_name_plural = "Acuity Tag Assignments"

    @classmethod
    def assign_from_ews(cls, triage_session: TriageSession, total_ews: int, user=None) -> 'AcuityTagAssignment':
        if total_ews >= 7:
            color = AcuityColor.RED
        elif total_ews >= 5:
            color = AcuityColor.ORANGE
        elif total_ews >= 3:
            color = AcuityColor.YELLOW
        else:
            color = AcuityColor.GREEN

        tag, created = cls.objects.update_or_create(
            triage_session=triage_session,
            defaults={
                'acuity_color': color,
                'is_override': False,
                'assigned_by': user
            }
        )
        return tag

    def __str__(self):
        return f"{self.triage_session.triage_number} - Acuity: {self.get_acuity_color_display()} {'[OVERRIDDEN]' if self.is_override else ''}"
