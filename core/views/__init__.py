from .classes import (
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
)
from .dashboard import DashboardView
from .index import HomeView
from .profile import ProfileView, UpdateDisplayNameView
from .settings import SettingsExportView, SettingsImportView, SettingsView
from .student import (
    StudentAssignmentDetailView,
    StudentAssignmentListView,
    StudentClassDetailView,
    StudentClassListView,
)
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
    "ClassroomListView",
    "ClassroomCreateView",
    "ClassroomUpdateView",
    "ClassroomMembersView",
    "ClassroomAssignmentsView",
    "ClassroomAssignmentCreateView",
    "ClassroomAssignmentAIGenerateView",
    "ClassroomAssignmentDetailView",
    "ClassroomAssignmentUpdateView",
    "ClassroomSubmissionDetailView",
    "StudentClassListView",
    "StudentClassDetailView",
    "StudentAssignmentListView",
    "StudentAssignmentDetailView",
    "UserListView",
    "UserCreateView",
    "UserUpdateView",
    "UserDeleteView",
]
