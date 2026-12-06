from .classes import (
    ClassroomCreateView,
    ClassroomListView,
    ClassroomMembersView,
    ClassroomUpdateView,
)
from .dashboard import DashboardView
from .index import HomeView
from .profile import ProfileView, UpdateDisplayNameView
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
    "ClassroomListView",
    "ClassroomCreateView",
    "ClassroomUpdateView",
    "ClassroomMembersView",
    "UserListView",
    "UserCreateView",
    "UserUpdateView",
    "UserDeleteView",
]
