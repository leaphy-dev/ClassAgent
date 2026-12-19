import uuid

from django.db.models import Count, Prefetch, Q
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from classroom.models import Assignment, Classroom, Submission

from .serializers import (
    AssignmentSerializer,
    ClassroomSerializer,
    UserSerializer,
)


def build_assignment_queryset(request, classroom=None):
    visible_classrooms = Classroom.objects.visible_to(request.user)
    queryset = (
        Assignment.objects
        .filter(classroom__in=visible_classrooms)
        .select_related("classroom", "created_by", "classroom__created_by")
        .prefetch_related("classroom__teachings__teacher")
    )

    if request.user.is_student:
        queryset = queryset.prefetch_related(
            Prefetch(
                "submissions",
                queryset=Submission.objects.filter(student=request.user),
                to_attr="my_submissions",
            )
        )
    else:
        queryset = queryset.annotate(
            submission_count=Count("submissions", distinct=True)
        )

    if classroom is not None:
        queryset = queryset.filter(classroom=classroom)
    else:
        raw_classroom = (request.query_params.get("classroom") or "").strip()
        if raw_classroom:
            try:
                classroom_serial = uuid.UUID(raw_classroom)
            except (TypeError, ValueError) as exc:
                raise ValidationError(
                    {"classroom": "无效的班级编号。"}
                ) from exc
            queryset = queryset.filter(classroom__serial=classroom_serial)

    keyword = (request.query_params.get("q") or "").strip()
    if keyword:
        queryset = queryset.filter(
            Q(title__icontains=keyword)
            | Q(content__icontains=keyword)
            | Q(classroom__name__icontains=keyword)
            | Q(classroom__subject__icontains=keyword)
            | Q(classroom__term__icontains=keyword)
        )

    return queryset.order_by("-created_at")


class MeView(APIView):
    def get(self, request):
        return Response(UserSerializer(request.user).data)


class ClassroomViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ClassroomSerializer
    lookup_field = "serial"

    def get_queryset(self):
        return (
            Classroom.objects
            .visible_to(self.request.user)
            .select_related("created_by")
            .prefetch_related("teachings__teacher")
            .annotate(assignment_count=Count("assignments", distinct=True))
            .order_by("-created_at")
        )

    @action(detail=True, methods=["get"])
    def assignments(self, request, serial=None):
        classroom = self.get_object()
        queryset = build_assignment_queryset(request, classroom=classroom)
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = AssignmentSerializer(
                page,
                many=True,
                context=self.get_serializer_context(),
            )
            return self.get_paginated_response(serializer.data)
        serializer = AssignmentSerializer(
            queryset,
            many=True,
            context=self.get_serializer_context(),
        )
        return Response(serializer.data)


class AssignmentViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AssignmentSerializer
    lookup_field = "serial"

    def get_queryset(self):
        return build_assignment_queryset(self.request)
