"""Project-wide views that do not belong to any single app."""
from django.contrib.auth.decorators import login_not_required
from django.db import DatabaseError, connection
from django.http import JsonResponse


def database_is_available():
    """Run the smallest possible query to prove that PostgreSQL answers."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        return True
    except DatabaseError:
        return False


@login_not_required
def health(request):
    """Docker calls this address regularly to see whether the site works."""
    if database_is_available():
        return JsonResponse({"status": "ok", "database": "ok"})
    return JsonResponse({"status": "error", "database": "unavailable"}, status=503)
