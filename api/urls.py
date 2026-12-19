from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import AssignmentViewSet, ClassroomViewSet, MeView

router = DefaultRouter()
router.register("classrooms", ClassroomViewSet, basename="classroom")
router.register("assignments", AssignmentViewSet, basename="assignment")

urlpatterns = [
    path("me/", MeView.as_view(), name="me"),
    path("", include(router.urls)),
]
