from .utils import ROLE_LABEL


class ManagementContextMixin:
    """Shared context for the custom admin management pages."""

    active_nav = ""

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        params = self.request.GET.copy()
        params.pop("page", None)

        audience = "admin" if self.request.user.is_admin else "teacher"
        context.update(
            {
                "audience": audience,
                "role_label": ROLE_LABEL[audience],
                "active_nav": self.active_nav,
                "querystring": params.urlencode(),
            }
        )
        return context
