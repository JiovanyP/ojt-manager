from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("login/", views.AppLoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("register/", views.register, name="register"),
    path("files/<int:pk>/", views.download_report, name="download_report"),
    # Student pages + JSON API
    path("student/", views.student_dashboard, name="student_dashboard"),
    path("student/reports/", views.student_reports, name="student_reports"),
    path("api/student/summary/", views.api_student_summary),
    path("api/student/clock-in/", views.api_clock_in),
    path("api/student/clock-out/", views.api_clock_out),
    path("api/student/logs/<int:pk>/resubmit/", views.api_resubmit_log),
    path("api/student/reports/", views.api_student_reports),
    # Advisor page + JSON API
    path("advisor/", views.advisor_dashboard, name="advisor_dashboard"),
    path("api/advisor/students/", views.api_advisor_students),
    path("api/advisor/logs/", views.api_advisor_logs),
    path("api/advisor/logs/<int:pk>/review/", views.api_review_log),
    path("api/advisor/reports/", views.api_advisor_reports),
    path("api/advisor/reports/<int:pk>/grade/", views.api_grade_report),
]
