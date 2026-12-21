from .analytics import AISuggestionAcceptView, StatisticsView
from .classes import (
    AssignmentListView,
    ClassroomAssignmentAIGenerateView,
    ClassroomAssignmentCreateView,
    ClassroomAssignmentDeleteView,
    ClassroomAssignmentDetailView,
    ClassroomAssignmentUpdateView,
    ClassroomAssignmentsView,
    ClassroomCreateView,
    ClassroomDetailView,
    ClassroomListView,
    ClassroomMembersView,
    ClassroomSubmissionAIGradeView,
    ClassroomSubmissionDetailView,
)
from .dashboard import DashboardView
from .index import HomeView
from .profile import ProfileView, UpdateDisplayNameView
from .settings import SettingsExportView, SettingsImportView, SettingsView
from .users import (
    UserCreateView,
    UserDeleteView,
    UserListView,
    UserUpdateView,
)

__all__ = [
    "HomeView",
    "DashboardView",
    "ProfileView",
    "UpdateDisplayNameView",
    "SettingsView",
    "SettingsExportView",
    "SettingsImportView",
    "StatisticsView",
    "AISuggestionAcceptView",
    "ClassroomListView",
    "ClassroomCreateView",
    "ClassroomDetailView",
    "ClassroomMembersView",
    "ClassroomAssignmentsView",
    "ClassroomAssignmentCreateView",
    "ClassroomAssignmentAIGenerateView",
    "ClassroomAssignmentUpdateView",
    "ClassroomAssignmentDetailView",
    "ClassroomAssignmentDeleteView",
    "ClassroomSubmissionDetailView",
    "ClassroomSubmissionAIGradeView",
    "AssignmentListView",
    "UserListView",
    "UserCreateView",
    "UserUpdateView",
    "UserDeleteView",
]
