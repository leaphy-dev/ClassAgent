from django.urls import path

from .views import (
    ClassroomCreateView,
    ClassroomListView,
    ClassroomMembersView,
    ClassroomUpdateView,
    DashboardView,
    HomeView,
    ProfileView,
    UpdateDisplayNameView,
    UserCreateView,
    UserDeleteView,
    UserListView,
    UserUpdateView,
)

app_name = "core"

urlpatterns = [
    path("", HomeView.as_view(), name="home"),
    path("dashboard/", DashboardView.as_view(), name="dashboard"),
    path("dashboard/profile/", ProfileView.as_view(), name="profile"),

    path("dashboard/classes/", ClassroomListView.as_view(), name="classes"),
    path("dashboard/classes/new/", ClassroomCreateView.as_view(), name="class_create"),
    path(
        "dashboard/classes/<uuid:serial>/edit/",
        ClassroomUpdateView.as_view(),
        name="class_edit",
    ),
    path(
        "dashboard/classes/<uuid:serial>/members/",
        ClassroomMembersView.as_view(),
        name="class_members",
    ),

    path("dashboard/users/", UserListView.as_view(), name="users"),
    path("dashboard/users/new/", UserCreateView.as_view(), name="user_create"),
    path(
        "dashboard/users/<uuid:pk>/edit/",
        UserUpdateView.as_view(),
        name="user_edit",
    ),
    path(
        "dashboard/users/<uuid:pk>/delete/",
        UserDeleteView.as_view(),
        name="user_delete",
    ),

    path("profile/name/", UpdateDisplayNameView.as_view(), name="update_name"),
]
