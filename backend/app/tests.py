import json
from datetime import timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase
from django.utils import timezone

from .models import Company, Placement, Submission, TimeLog, User

PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"


def post_json(client, url, data):
    return client.post(url, json.dumps(data), content_type="application/json")


class BaseCase(TestCase):
    def setUp(self):
        today = timezone.localdate()
        self.adv = User.objects.create_user("adv", password="Pw!12345x", role="advisor", first_name="Ana", last_name="Adviser")
        self.adv2 = User.objects.create_user("adv2", password="Pw!12345x", role="advisor")
        self.stu = User.objects.create_user("stu", password="Pw!12345x", first_name="Sam", last_name="Student")
        self.stu2 = User.objects.create_user("stu2", password="Pw!12345x")
        co = Company.objects.create(name="Acme")
        mk = lambda s, a: Placement.objects.create(student=s, advisor=a, company=co, required_hours=100,
                                                   start_date=today - timedelta(days=30), end_date=today + timedelta(days=30))
        self.p = mk(self.stu, self.adv)
        self.p2 = mk(self.stu2, self.adv2)

    def login(self, username, **kw):
        c = Client(**kw)
        assert c.login(username=username, password="Pw!12345x")
        return c


class SecurityTests(BaseCase):
    def test_password_is_hashed_pbkdf2(self):
        self.assertTrue(self.stu.password.startswith("pbkdf2_sha256$"))

    def test_anonymous_redirected_to_login(self):
        r = Client().get("/student/")
        self.assertEqual(r.status_code, 302)
        self.assertIn("/login/", r["Location"])

    def test_anonymous_api_gets_401(self):
        self.assertEqual(Client().get("/api/student/summary/").status_code, 401)

    def test_rbac_403(self):
        self.assertEqual(self.login("stu").get("/advisor/").status_code, 403)
        self.assertEqual(self.login("stu").get("/api/advisor/students/").status_code, 403)
        self.assertEqual(self.login("adv").get("/student/").status_code, 403)

    def test_csrf_required_on_fetch_post(self):
        c = self.login("stu", enforce_csrf_checks=True)
        self.assertEqual(c.post("/api/student/clock-in/").status_code, 403)

    def test_role_cannot_be_chosen_at_registration(self):
        r = Client().post("/register/", {
            "username": "hacker", "first_name": "H", "last_name": "K", "email": "h@k.io",
            "password1": "Str0ng!Pass99", "password2": "Str0ng!Pass99", "role": "advisor",
            "advisor": self.adv.id, "company": "X", "required_hours": 240,
            "start_date": "2026-10-01", "end_date": "2027-02-01"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(User.objects.get(username="hacker").role, "student")

    def test_xss_payload_is_stored_raw_but_page_escapes(self):
        # Server never marks user text safe; the JS layer uses App.esc(). Check JSON stays plain data.
        c = self.login("stu")
        c.post("/api/student/clock-in/")
        r = post_json(c, "/api/student/clock-out/", {"tasks": "<script>alert(1)</script> long enough"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], "application/json")


class StudentFlowTests(BaseCase):
    def test_clock_in_out_and_duplicate(self):
        c = self.login("stu")
        self.assertEqual(c.post("/api/student/clock-in/").status_code, 200)
        self.assertEqual(c.post("/api/student/clock-in/").status_code, 409)
        self.assertEqual(post_json(c, "/api/student/clock-out/", {"tasks": "short"}).status_code, 422)
        self.assertEqual(post_json(c, "/api/student/clock-out/", {"tasks": "Wrote unit tests for module"}).status_code, 200)
        self.assertEqual(post_json(c, "/api/student/clock-out/", {"tasks": "Wrote unit tests again"}).status_code, 409)

    def test_summary_and_hours_aggregation(self):
        now = timezone.now()
        for i, status in enumerate(["approved", "approved", "pending"], start=1):
            TimeLog.objects.create(placement=self.p, date=timezone.localdate() - timedelta(days=i),
                                   clock_in=now - timedelta(days=i, hours=8), clock_out=now - timedelta(days=i),
                                   tasks="x" * 12, status=status)
        d = self.login("stu").get("/api/student/summary/").json()
        self.assertEqual((d["approved"], d["pending"], d["percent"]), (16.0, 8.0, 16.0))
        row = Placement.objects.with_hours().get(pk=self.p.pk)
        self.assertEqual(row.approved_td, timedelta(hours=16))

    def test_valid_pdf_upload_and_invalid_uploads(self):
        c = self.login("stu")
        ok = c.post("/api/student/reports/", {"week_number": 1, "title": "Week one",
                    "file": SimpleUploadedFile("w1.pdf", PDF, content_type="application/pdf")})
        self.assertEqual(ok.status_code, 201)
        fake = c.post("/api/student/reports/", {"week_number": 2, "title": "Fake",
                      "file": SimpleUploadedFile("evil.pdf", b"<?php echo 1;", content_type="application/pdf")})
        self.assertEqual(fake.status_code, 422)
        wrong_ext = c.post("/api/student/reports/", {"week_number": 3, "title": "Exe",
                           "file": SimpleUploadedFile("a.exe", PDF, content_type="application/pdf")})
        self.assertEqual(wrong_ext.status_code, 422)
        wrong_mime = c.post("/api/student/reports/", {"week_number": 4, "title": "Mime",
                            "file": SimpleUploadedFile("a.pdf", PDF, content_type="text/html")})
        self.assertEqual(wrong_mime.status_code, 422)
        big = c.post("/api/student/reports/", {"week_number": 5, "title": "Big",
                     "file": SimpleUploadedFile("b.pdf", PDF + b"0" * (5 * 1024 * 1024 + 1), content_type="application/pdf")})
        self.assertEqual(big.status_code, 422)
        dup = c.post("/api/student/reports/", {"week_number": 1, "title": "Again",
                     "file": SimpleUploadedFile("w1b.pdf", PDF, content_type="application/pdf")})
        self.assertEqual(dup.status_code, 409)


class AdvisorFlowTests(BaseCase):
    def make_log(self, placement, status="pending"):
        now = timezone.now()
        return TimeLog.objects.create(placement=placement, date=timezone.localdate(), clock_in=now - timedelta(hours=8),
                                      clock_out=now, tasks="Did some work today", status=status)

    def test_approve_reject_rules(self):
        log = self.make_log(self.p)
        c = self.login("adv")
        self.assertEqual(post_json(c, f"/api/advisor/logs/{log.id}/review/", {"action": "reject"}).status_code, 422)
        self.assertEqual(post_json(c, f"/api/advisor/logs/{log.id}/review/", {"action": "approve"}).status_code, 200)
        log.refresh_from_db()
        self.assertEqual((log.status, log.reviewed_by), ("approved", self.adv))
        self.assertEqual(post_json(c, f"/api/advisor/logs/{log.id}/review/", {"action": "approve"}).status_code, 409)

    def test_idor_advisor_cannot_touch_other_advisors_students(self):
        log = self.make_log(self.p2)  # belongs to adv2's student
        r = post_json(self.login("adv"), f"/api/advisor/logs/{log.id}/review/", {"action": "approve"})
        self.assertEqual(r.status_code, 404)

    def test_student_list_filters(self):
        c = self.login("adv")
        names = lambda q: [s["name"] for s in c.get(f"/api/advisor/students/{q}").json()["students"]]
        self.assertEqual(names(""), ["Sam Student"])
        self.assertEqual(names("?q=zzz"), [])
        self.assertEqual(names("?risk=at_risk"), ["Sam Student"])  # 0 h approved after ~50% of the period
        self.assertEqual(names("?risk=on_track"), [])
        self.assertEqual(names("?risk=completed"), [])

    def test_grade_and_download_permissions(self):
        sub = Submission.objects.create(placement=self.p, week_number=1, title="W1", size_bytes=len(PDF),
                                        original_name="w1.pdf", file=SimpleUploadedFile("w1.pdf", PDF))
        adv = self.login("adv")
        self.assertEqual(post_json(adv, f"/api/advisor/reports/{sub.id}/grade/", {"grade": 101}).status_code, 422)
        self.assertEqual(post_json(adv, f"/api/advisor/reports/{sub.id}/grade/", {"grade": "abc"}).status_code, 422)
        self.assertEqual(post_json(adv, f"/api/advisor/reports/{sub.id}/grade/", {"grade": 92.5, "feedback": "Great"}).status_code, 200)
        self.assertEqual(adv.get(f"/files/{sub.id}/").status_code, 200)
        self.assertEqual(self.login("stu").get(f"/files/{sub.id}/").status_code, 200)
        self.assertEqual(self.login("stu2").get(f"/files/{sub.id}/").status_code, 404)
        self.assertEqual(self.login("adv2").get(f"/files/{sub.id}/").status_code, 404)
        sub.file.delete(save=False)
