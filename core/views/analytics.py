from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views import View
from django.views.generic import TemplateView

from classroom.models import Assignment, Classroom, Submission
from user.models import User
from user.models.enum import UserRole

from ..models import AISuggestionLog
from ..permissions import AdminRequiredMixin, TeacherOrAdminRequiredMixin
from .mixins import ManagementContextMixin


def _rate(accepted, total):
    if not total:
        return "0.0"
    return f"{(accepted / total) * 100:.1f}"


class StatisticsView(
    AdminRequiredMixin,
    ManagementContextMixin,
    TemplateView,
):
    template_name = "management/statistics.html"
    active_nav = "statistics"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        queryset = AISuggestionLog.objects.all()
        total = queryset.count()
        accepted = queryset.filter(accepted=True).count()

        rows = []
        for kind, label in AISuggestionLog.Kind.choices:
            kind_queryset = queryset.filter(kind=kind)
            kind_total = kind_queryset.count()
            kind_accepted = kind_queryset.filter(accepted=True).count()
            rows.append(
                {
                    "kind": kind,
                    "label": label,
                    "total": kind_total,
                    "accepted": kind_accepted,
                    "rate": _rate(kind_accepted, kind_total),
                }
            )

        context.update(
            {
                "page_title": "统计 · ClassAgent",
                "classroom_count": Classroom.objects.count(),
                "assignment_count": Assignment.objects.count(),
                "submission_count": Submission.objects.count(),
                "graded_count": Submission.objects.filter(
                    graded_at__isnull=False
                ).count(),
                "user_count": User.objects.count(),
                "teacher_count": User.objects.filter(
                    role=UserRole.TEACHER
                ).count(),
                "student_count": User.objects.filter(
                    role=UserRole.STUDENT
                ).count(),
                "total_count": total,
                "accepted_count": accepted,
                "pending_count": total - accepted,
                "overall_rate": _rate(accepted, total),
                "rows": rows,
            }
        )
        return context


class AISuggestionAcceptView(TeacherOrAdminRequiredMixin, View):
    def post(self, request, serial):
        suggestion = get_object_or_404(
            AISuggestionLog,
            serial=serial,
            user=request.user,
        )
        if not suggestion.accepted:
            suggestion.accepted = True
            suggestion.accepted_at = timezone.now()
            suggestion.save(
                update_fields=["accepted", "accepted_at"]
            )
        return JsonResponse(
            {
                "accepted": True,
                "serial": str(suggestion.serial),
            }
        )
