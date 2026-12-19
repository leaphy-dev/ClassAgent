from django.urls import path
from .views import (
    ChatView,
    ConversationDeleteView,
    ConversationListView,
    MessageListView,
    StreamView,
)


app_name="assistant"

urlpatterns = [
        path("", view=ChatView.as_view(), name='chat'),

        path("api/stream/", StreamView.as_view(), name="stream"),
        path("api/conversations/", ConversationListView.as_view(), name="conversations"),
        path(
            "api/conversations/<uuid:conversation_id>/delete/",
            ConversationDeleteView.as_view(),
            name="conversation_delete",
        ),
        path("api/conversations/<uuid:conversation_id>/messages/",
                MessageListView.as_view(),
                name="messages",
        ),
]