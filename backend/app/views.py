import json
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.contrib.auth import login
from django.contrib.auth.views import LoginView
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.text import get_valid_filename
from django.views.decorators.http import require_GET, require_POST

from .forms import LoginForm, ReportUploadForm, StudentRegisterForm
from .models import Placement, Submission, TimeLog, td_hours


# ---------------------------------------------------------------- helpers
def fail(message, status=400, **extra):
    return JsonResponse({"ok": False, "error": message, **extra}, status=status)


def read_json(request):
    try:
        data = json.loads(request.body or b"{}")
        return data if isinstance(data, dict) else None
    except ValueError:
        return None


def hhmm(dt):
    return timezone.localtime(dt).strftime("%H:%M") if dt else None


def log_json(log):
    return {"id": log.id, "date": log.date.isoformat(), "clock_in": hhmm(log.clock_in),
            "clock_out": hhmm(log.clock_out), "hours": log.hours, "tasks": log.tasks,
            "status": log.status, "comment": log.advisor_comment}


def report_json(s, with_student=False):
    d = {"id": s.id, "week": s.week_number, "title": s.title, "file": s.original_name,
         "size_kb": round(s.size_bytes / 1024, 1), "status": s.status,
         "grade": float(s.grade) if s.grade is not None else None, "feedback": s.feedback,
         "uploaded": timezone.localtime(s.uploaded_at).strftime("%Y-%m-%d %H:%M"),
         "url": f"/files/{s.id}/"}
    if with_student:
        d["student"] = s.placement.student.display_name
    return d


def student_api(view):
    """Resolve the logged-in student's placement (role is already enforced by the middleware)."""
    def wrapper(request, *args, **kwargs):
        placement = getattr(request.user, "placement", None)
        if placement is None:
            return fail("You have no OJT placement yet. Ask your advisor / admin.", 404)
        return view(request, placement, *args, **kwargs)
    wrapper.__name__ = view.__name__
    return wrapper


def validate_tasks(raw):
    tasks = (raw or "").strip() if isinstance(raw, str) else ""
    if not 10 <= len(tasks) <= 2000:
        return None, fail("Describe your tasks in 10–2000 characters.", 422, fields={"tasks": ["10–2000 characters required."]})
    return tasks, None


# ---------------------------------------------------------------- auth / pages
class AppLoginView(LoginView):
    template_name = "auth/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True


def register(request):
    if request.user.is_authenticated:
        return redirect("home")
    form = StudentRegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        return redirect("home")
    return render(request, "auth/register.html", {"form": form})


def home(request):
    return redirect("advisor_dashboard" if request.user.role == "advisor" else "student_dashboard")


def student_dashboard(request):
    return render(request, "student/dashboard.html", {"placement": getattr(request.user, "placement", None)})


def student_reports(request):
    return render(request, "student/reports.html", {"placement": getattr(request.user, "placement", None)})


def advisor_dashboard(request):
    return render(request, "advisor/dashboard.html")


@require_GET
def download_report(request, pk):
    sub = get_object_or_404(Submission.objects.select_related("placement"), pk=pk)
    p = sub.placement
    if request.user.id not in (p.student_id, p.advisor_id):  # object-level authorisation
        raise Http404
    return FileResponse(sub.file.open("rb"), as_attachment=True, filename=sub.original_name,
                        content_type="application/pdf")


# ---------------------------------------------------------------- student API
@require_GET
@student_api
def api_student_summary(request, p):
    today = timezone.localdate()
    approved, pending = p.approved_hours(), p.pending_hours()
    days = [today - timedelta(days=i) for i in range(13, -1, -1)]
    recent = {l.date: l for l in p.logs.filter(date__gte=days[0])}
    chart = {"labels": [d.strftime("%b %d") for d in days],
             "approved": [recent[d].hours if d in recent and recent[d].status == "approved" else 0 for d in days],
             "pending": [recent[d].hours if d in recent and recent[d].status == "pending" else 0 for d in days]}
    today_log = p.logs.filter(date=today).first()
    return JsonResponse({
        "ok": True, "company": p.company.name, "advisor": p.advisor.display_name,
        "required": p.required_hours, "approved": approved, "pending": pending,
        "percent": min(100, round(approved / p.required_hours * 100, 1)),
        "risk": p.risk(approved), "today": log_json(today_log) if today_log else None,
        "logs": [log_json(l) for l in p.logs.all()[:20]], "chart": chart,
    })


@require_POST
@student_api
def api_clock_in(request, p):
    today = timezone.localdate()
    if not p.start_date <= today <= p.end_date:
        return fail("Today is outside your OJT period.", 422)
    try:
        with transaction.atomic():
            TimeLog.objects.create(placement=p, date=today, clock_in=timezone.now())
    except IntegrityError:
        return fail("You already have a log for today.", 409)
    return JsonResponse({"ok": True})


@require_POST
@student_api
def api_clock_out(request, p):
    data = read_json(request)
    if data is None:
        return fail("Invalid JSON body.")
    tasks, error = validate_tasks(data.get("tasks"))
    if error:
        return error
    log = p.logs.filter(clock_out__isnull=True).order_by("-date").first()
    if not log:
        return fail("You are not clocked in.", 409)
    log.clock_out, log.tasks, log.status = timezone.now(), tasks, TimeLog.PENDING
    log.save(update_fields=["clock_out", "tasks", "status"])
    return JsonResponse({"ok": True, "hours": log.hours})


@require_POST
@student_api
def api_resubmit_log(request, p, pk):
    log = get_object_or_404(TimeLog, pk=pk, placement=p)
    if log.status != TimeLog.REJECTED:
        return fail("Only rejected logs can be edited.", 409)
    data = read_json(request) or {}
    tasks, error = validate_tasks(data.get("tasks"))
    if error:
        return error
    log.tasks, log.status, log.advisor_comment = tasks, TimeLog.PENDING, ""
    log.save(update_fields=["tasks", "status", "advisor_comment"])
    return JsonResponse({"ok": True})


@student_api
def api_student_reports(request, p):
    if request.method == "GET":
        return JsonResponse({"ok": True, "reports": [report_json(s) for s in p.submissions.all()]})
    if request.method != "POST":
        return fail("Method not allowed.", 405)
    form = ReportUploadForm(request.POST, request.FILES)
    if not form.is_valid():
        return fail("Please fix the highlighted fields.", 422,
                    fields={k: [e for e in v] for k, v in form.errors.items()})
    f = form.cleaned_data["file"]
    try:
        with transaction.atomic():
            sub = Submission.objects.create(
                placement=p, week_number=form.cleaned_data["week_number"], title=form.cleaned_data["title"],
                file=f, original_name=get_valid_filename(f.name)[:255], size_bytes=f.size)
    except IntegrityError:
        return fail("You already submitted a report for that week.", 409,
                    fields={"week_number": ["Already submitted."]})
    return JsonResponse({"ok": True, "report": report_json(sub)}, status=201)


# ---------------------------------------------------------------- advisor API
@require_GET
def api_advisor_students(request):
    qs = Placement.objects.filter(advisor=request.user).select_related("student", "company").with_hours()
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(student__first_name__icontains=q) | Q(student__last_name__icontains=q)
                       | Q(student__username__icontains=q) | Q(company__name__icontains=q))
    wanted = request.GET.get("risk", "")
    rows = []
    for p in qs.order_by("student__last_name"):
        approved = td_hours(p.approved_td)
        risk = p.risk(approved)
        if wanted and risk != wanted:
            continue
        rows.append({"id": p.id, "name": p.student.display_name, "company": p.company.name,
                     "required": p.required_hours, "approved": approved, "pending": td_hours(p.pending_td),
                     "percent": min(100, round(approved / p.required_hours * 100, 1)), "risk": risk})
    return JsonResponse({"ok": True, "students": rows})


@require_GET
def api_advisor_logs(request):
    logs = (TimeLog.objects.filter(placement__advisor=request.user, status="pending", clock_out__isnull=False)
            .select_related("placement__student").order_by("date"))
    return JsonResponse({"ok": True, "logs": [dict(log_json(l), student=l.placement.student.display_name) for l in logs]})


@require_POST
def api_review_log(request, pk):
    log = get_object_or_404(TimeLog, pk=pk, placement__advisor=request.user)  # only YOUR students' logs
    data = read_json(request)
    if data is None:
        return fail("Invalid JSON body.")
    action, comment = data.get("action"), str(data.get("comment", "")).strip()[:1000]
    if action not in ("approve", "reject"):
        return fail("Action must be approve or reject.", 422)
    if action == "reject" and not comment:
        return fail("A comment is required when rejecting.", 422, fields={"comment": ["Required."]})
    if log.status != TimeLog.PENDING or log.clock_out is None:
        return fail("This log is not awaiting review.", 409)
    log.status = TimeLog.APPROVED if action == "approve" else TimeLog.REJECTED
    log.advisor_comment, log.reviewed_by, log.reviewed_at = comment, request.user, timezone.now()
    log.save(update_fields=["status", "advisor_comment", "reviewed_by", "reviewed_at"])
    return JsonResponse({"ok": True})


@require_GET
def api_advisor_reports(request):
    subs = Submission.objects.filter(placement__advisor=request.user).select_related("placement__student")
    return JsonResponse({"ok": True, "reports": [report_json(s, True) for s in subs.order_by("status", "-uploaded_at")]})


@require_POST
def api_grade_report(request, pk):
    sub = get_object_or_404(Submission, pk=pk, placement__advisor=request.user)
    data = read_json(request)
    if data is None:
        return fail("Invalid JSON body.")
    try:
        grade = Decimal(str(data.get("grade")))
    except (InvalidOperation, ValueError):
        return fail("Grade must be a number.", 422, fields={"grade": ["Must be a number."]})
    if not grade.is_finite() or not Decimal(0) <= grade <= Decimal(100):
        return fail("Grade must be between 0 and 100.", 422, fields={"grade": ["0–100 only."]})
    sub.grade, sub.feedback = grade.quantize(Decimal("0.01")), str(data.get("feedback", "")).strip()[:1000]
    sub.status, sub.graded_by, sub.graded_at = Submission.GRADED, request.user, timezone.now()
    sub.save(update_fields=["grade", "feedback", "status", "graded_by", "graded_at"])
    return JsonResponse({"ok": True})
