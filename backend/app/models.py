"""3NF schema: User -> Placement (student<->advisor<->company) -> TimeLog / Submission."""
import uuid

from django.contrib.auth.models import AbstractUser
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import DurationField, ExpressionWrapper, F, Q, Sum
from django.utils import timezone

LOG_DURATION = ExpressionWrapper(F("logs__clock_out") - F("logs__clock_in"), output_field=DurationField())
ROW_DURATION = ExpressionWrapper(F("clock_out") - F("clock_in"), output_field=DurationField())


def td_hours(td):
    """timedelta (or None) -> hours rounded to 2 decimals."""
    return round(td.total_seconds() / 3600, 2) if td else 0.0


class User(AbstractUser):
    STUDENT, ADVISOR = "student", "advisor"
    ROLE_CHOICES = [(STUDENT, "Student Trainee"), (ADVISOR, "Faculty Advisor / Industry Mentor")]
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default=STUDENT, db_index=True)

    @property
    def display_name(self):
        return self.get_full_name() or self.username


class Company(models.Model):
    name = models.CharField(max_length=120, unique=True)

    class Meta:
        verbose_name_plural = "companies"

    def __str__(self):
        return self.name


class PlacementQuerySet(models.QuerySet):
    def with_hours(self):
        """Aggregate approved / pending hours in the database (no Python loops)."""
        done = Q(logs__clock_out__isnull=False)
        return self.annotate(
            approved_td=Sum(LOG_DURATION, filter=done & Q(logs__status="approved")),
            pending_td=Sum(LOG_DURATION, filter=done & Q(logs__status="pending")),
        )


class Placement(models.Model):
    student = models.OneToOneField(User, on_delete=models.CASCADE, related_name="placement",
                                   limit_choices_to={"role": "student"})
    advisor = models.ForeignKey(User, on_delete=models.PROTECT, related_name="advisees",
                                limit_choices_to={"role": "advisor"})
    company = models.ForeignKey(Company, on_delete=models.PROTECT, related_name="placements")
    required_hours = models.PositiveIntegerField(validators=[MinValueValidator(1), MaxValueValidator(2000)])
    start_date = models.DateField()
    end_date = models.DateField()

    objects = PlacementQuerySet.as_manager()

    def __str__(self):
        return f"{self.student} @ {self.company}"

    def _sum(self, status):
        qs = self.logs.filter(status=status, clock_out__isnull=False)
        return td_hours(qs.aggregate(t=Sum(ROW_DURATION))["t"])

    def approved_hours(self):
        return self._sum("approved")

    def pending_hours(self):
        return self._sum("pending")

    def risk(self, approved=None):
        """on_track / behind / at_risk / completed, from approved hours vs. time elapsed."""
        approved = self.approved_hours() if approved is None else approved
        if approved >= self.required_hours:
            return "completed"
        total = max((self.end_date - self.start_date).days, 1)
        elapsed = min(max((timezone.localdate() - self.start_date).days, 0), total)
        expected = self.required_hours * elapsed / total
        if expected <= 0:
            return "on_track"
        ratio = approved / expected
        return "on_track" if ratio >= 0.9 else "behind" if ratio >= 0.6 else "at_risk"


class TimeLog(models.Model):
    PENDING, APPROVED, REJECTED = "pending", "approved", "rejected"
    STATUS_CHOICES = [(PENDING, "Pending"), (APPROVED, "Approved"), (REJECTED, "Rejected")]

    placement = models.ForeignKey(Placement, on_delete=models.CASCADE, related_name="logs")
    date = models.DateField(db_index=True)
    clock_in = models.DateTimeField()
    clock_out = models.DateTimeField(null=True, blank=True)
    tasks = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=PENDING)
    advisor_comment = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="reviewed_logs")
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-date"]
        constraints = [models.UniqueConstraint(fields=["placement", "date"], name="one_log_per_day")]
        indexes = [models.Index(fields=["placement", "status"])]

    @property
    def hours(self):
        return td_hours(self.clock_out - self.clock_in) if self.clock_out else 0.0


def report_path(instance, filename):
    # Random name: never trust the client's filename on disk.
    return f"reports/{instance.placement_id}/{uuid.uuid4().hex}.pdf"


class Submission(models.Model):
    """Weekly PDF report / milestone, graded by the advisor."""
    PENDING, GRADED = "pending", "graded"

    placement = models.ForeignKey(Placement, on_delete=models.CASCADE, related_name="submissions")
    week_number = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(52)])
    title = models.CharField(max_length=120)
    file = models.FileField(upload_to=report_path)
    original_name = models.CharField(max_length=255)
    size_bytes = models.PositiveIntegerField()
    uploaded_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=10, default=PENDING, db_index=True)
    grade = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True,
                                validators=[MinValueValidator(0), MaxValueValidator(100)])
    feedback = models.TextField(blank=True)
    graded_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL,
                                  related_name="graded_submissions")
    graded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["week_number"]
        constraints = [models.UniqueConstraint(fields=["placement", "week_number"], name="one_report_per_week")]
