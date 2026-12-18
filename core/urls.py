from django.urls import path

from .views import (
    ClassroomAssignmentAIGenerateView,
    ClassroomAssignmentCreateView,
    ClassroomAssignmentDetailView,
    ClassroomAssignmentsView,
    ClassroomAssignmentUpdateView,
    ClassroomCreateView,
    ClassroomListView,
    ClassroomMembersView,
    ClassroomSubmissionDetailView,
    ClassroomUpdateView,
    DashboardView,
    HomeView,
    ProfileView,
    SettingsExportView,
    SettingsImportView,
    SettingsView,
    StudentAssignmentDetailView,
    StudentAssignmentListView,
    StudentClassDetailView,
    StudentClassListView,
    UpdateDisplayNameView,
    UserCreateView,
    UserDeleteView,
    UserListView,
    UserUpdateView,
)

app_name = "core"

urlpatterns = [
    # 公共入口与工作台
    path("", HomeView.as_view(), name="home"),
    path("dashboard/", DashboardView.as_view(), name="dashboard"),

    # 账号设置
    path("dashboard/profile/", ProfileView.as_view(), name="profile"),
    path("profile/name/", UpdateDisplayNameView.as_view(), name="update_name"),

    # 系统设置（仅管理员）
    path("dashboard/settings/", SettingsView.as_view(), name="settings"),
    path(
        "dashboard/settings/export/",
        SettingsExportView.as_view(),
        name="settings_export",
    ),
    path(
        "dashboard/settings/import/",
        SettingsImportView.as_view(),
        name="settings_import",
    ),

    # 班级管理（管理员 / 教师）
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
    path(
        "dashboard/classes/<uuid:serial>/assignments/",
        ClassroomAssignmentsView.as_view(),
        name="class_assignments",
    ),
    path(
        "dashboard/classes/<uuid:serial>/assignments/new/",
        ClassroomAssignmentCreateView.as_view(),
        name="class_assignment_create",
    ),
    path(
        "dashboard/classes/<uuid:serial>/assignments/ai-generate/",
        ClassroomAssignmentAIGenerateView.as_view(),
        name="class_assignment_ai_generate",
    ),
    path(
        "dashboard/classes/<uuid:serial>/assignments/<uuid:assignment_serial>/",
        ClassroomAssignmentDetailView.as_view(),
        name="class_assignment_detail",
    ),
    path(
        "dashboard/classes/<uuid:serial>/assignments/<uuid:assignment_serial>/edit/",
        ClassroomAssignmentUpdateView.as_view(),
        name="class_assignment_edit",
    ),
    path(
        "dashboard/classes/<uuid:serial>/assignments/<uuid:assignment_serial>/submissions/<uuid:submission_serial>/",
        ClassroomSubmissionDetailView.as_view(),
        name="class_submission_detail",
    ),

    # 学生端
    path(
        "dashboard/student/classes/",
        StudentClassListView.as_view(),
        name="student_classes",
    ),
    path(
        "dashboard/student/classes/<uuid:serial>/",
        StudentClassDetailView.as_view(),
        name="student_class_detail",
    ),
    path(
        "dashboard/student/assignments/",
        StudentAssignmentListView.as_view(),
        name="student_assignments",
    ),
    path(
        "dashboard/student/assignments/<uuid:assignment_serial>/",
        StudentAssignmentDetailView.as_view(),
        name="student_assignment_detail",
    ),

    # 用户管理（仅管理员）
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
]
