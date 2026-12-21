from django.urls import path

from .views import (
    AISuggestionAcceptView,
    AssignmentListView,
    ClassroomAssignmentAIGenerateView,
    ClassroomAssignmentCreateView,
    ClassroomAssignmentDeleteView,
    ClassroomAssignmentDetailView,
    ClassroomAssignmentsView,
    ClassroomAssignmentUpdateView,
    ClassroomCreateView,
    ClassroomDetailView,
    ClassroomListView,
    ClassroomMembersView,
    ClassroomSubmissionAIGradeView,
    ClassroomSubmissionDetailView,
    DashboardView,
    HomeView,
    ProfileView,
    SettingsExportView,
    SettingsImportView,
    SettingsView,
    StatisticsView,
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

    # 班级列表与班级基本信息（按角色渲染）
    path("dashboard/classes/", ClassroomListView.as_view(), name="classes"),
    path("dashboard/classes/new/", ClassroomCreateView.as_view(), name="class_create"),
    path(
        "dashboard/classes/<uuid:serial>/",
        ClassroomDetailView.as_view(),
        name="class_detail",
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
        "dashboard/classes/<uuid:serial>/assignments/<uuid:assignment_serial>/delete/",
        ClassroomAssignmentDeleteView.as_view(),
        name="class_assignment_delete",
    ),
    path(
        "dashboard/classes/<uuid:serial>/assignments/<uuid:assignment_serial>/submissions/<uuid:submission_serial>/",
        ClassroomSubmissionDetailView.as_view(),
        name="class_submission_detail",
    ),
    path(
        "dashboard/classes/<uuid:serial>/assignments/<uuid:assignment_serial>/submissions/<uuid:submission_serial>/ai-grade/",
        ClassroomSubmissionAIGradeView.as_view(),
        name="class_submission_ai_grade",
    ),

    # 作业列表（按角色渲染）
    path("dashboard/assignments/", AssignmentListView.as_view(), name="assignments"),

    # 统计看板（仅管理员）
    path(
        "dashboard/statistics/",
        StatisticsView.as_view(),
        name="statistics",
    ),
    path(
        "dashboard/ai-suggestions/<uuid:serial>/accept/",
        AISuggestionAcceptView.as_view(),
        name="ai_suggestion_accept",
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
