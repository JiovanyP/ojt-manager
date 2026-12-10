"""Custom Role-Based Access Control middleware.

* anonymous  -> redirect to /login/ (HTTP 401 JSON for /api/ calls)
* wrong role -> HTTP 403 Forbidden
"""
from django.contrib.auth.views import redirect_to_login
from django.http import JsonResponse
from django.shortcuts import render

PUBLIC_PREFIXES = ("/login/", "/register/", "/static/", "/admin/")
ROLE_RULES = (
    ("/student/", "student"),
    ("/api/student/", "student"),
    ("/advisor/", "advisor"),
    ("/api/advisor/", "advisor"),
)


class RoleAccessMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path
        if not path.startswith(PUBLIC_PREFIXES):
            if not request.user.is_authenticated:
                if path.startswith("/api/"):
                    return JsonResponse({"ok": False, "error": "Authentication required."}, status=401)
                return redirect_to_login(request.get_full_path())
            for prefix, role in ROLE_RULES:
                if path.startswith(prefix) and request.user.role != role:
                    if path.startswith("/api/"):
                        return JsonResponse({"ok": False, "error": "Forbidden."}, status=403)
                    return render(request, "403.html", status=403)
        return self.get_response(request)
