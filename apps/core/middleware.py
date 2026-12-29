"""Code that runs on every request."""
from django.utils.cache import add_never_cache_headers


class PrivatePagesMiddleware:
    """
    Tells browsers not to keep copies of a logged-in user's pages.

    Otherwise, on a shared computer, the Back button could still show somebody's
    finances after they logged out.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Remember this first: the logout page itself ends the login.
        was_logged_in = request.user.is_authenticated
        response = self.get_response(request)
        if was_logged_in or request.user.is_authenticated:
            add_never_cache_headers(response)
        return response
