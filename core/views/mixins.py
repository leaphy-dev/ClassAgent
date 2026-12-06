from .utils import ROLE_LABEL


class ManagementContextMixin:
    """Shared context for the custom admin management pages."""

    active_nav = ""

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        params = self.request.GET.copy()
        params.pop("page", None)

        context.update(
            {
                "audience": "admin",
                "role_label": ROLE_LABEL["admin"],
                "active_nav": self.active_nav,
                "querystring": params.urlencode(),
            }
        )
        return context
