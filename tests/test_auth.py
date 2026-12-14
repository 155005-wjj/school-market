from django.test import Client, TestCase

from accounts.models import Notification, User
from tests.base import PASSWORD, CampusTestCase


class AuthTests(CampusTestCase):
    def test_register_login_logout_and_duplicate(self):
        client = self.client
        payload = {
            "student_no": "20260110", "name": "新同学", "phone": "13912345678",
            "password": PASSWORD, "password_confirm": PASSWORD,
        }
        response = client.post("/auth/register", payload)
        self.assertEqual(response.status_code, 302)
        user = User.objects.get(username="20260110")
        self.assertNotEqual(user.password, PASSWORD)
        self.assertTrue(user.check_password(PASSWORD))
        self.assertEqual(user.role, "user")

        client.post("/auth/logout")
        response = client.get("/auth/profile")
        self.assertEqual(response.status_code, 302)

        response = client.post("/auth/login", {
            "student_no": "20260110", "password": PASSWORD,
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(client.get("/auth/profile").status_code, 200)

        client.post("/auth/logout")
        response = client.post("/auth/register", payload)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "该学号已注册")

    def test_csrf_enforced_and_wrong_password_rejected(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.seller)
        response = csrf_client.post("/products/new", {"title": "无令牌"})
        self.assertEqual(response.status_code, 403)

        response = self.client.post("/auth/login", {
            "student_no": self.buyer.username, "password": "WrongPassword123",
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "学号或密码错误")

    def test_admin_setup_one_time(self):
        User.objects.filter(role="admin").delete()
        response = self.client.get("/auth/setup")
        self.assertEqual(response.status_code, 200)
        response = self.client.post("/auth/setup", {
            "student_no": "admin01", "name": "首位管理员", "phone": "13900000000",
            "password": PASSWORD, "password_confirm": PASSWORD,
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(User.objects.get(username="admin01").role, "admin")
        self.client.post("/auth/logout")
        self.assertEqual(self.client.get("/auth/setup").status_code, 404)

    def test_notification_read_owner_only(self):
        note = Notification.objects.create(user=self.owner, content="测试通知", link="/items/1")
        self.login(self.other)
        self.assertEqual(
            self.client.post(f"/auth/notifications/{note.id}/read").status_code, 404,
        )
        note.refresh_from_db()
        self.assertEqual(note.status, "unread")

        self.login(self.owner)
        response = self.client.post(f"/auth/notifications/{note.id}/read")
        self.assertRedirects(response, "/auth/profile")
        note.refresh_from_db()
        self.assertEqual(note.status, "read")

    def test_home_and_session_cookie(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        response = self.client.post("/auth/login", {
            "student_no": self.buyer.username, "password": PASSWORD,
        })
        self.assertEqual(response.status_code, 302)
        session = response.cookies["sessionid"]
        self.assertTrue(session["httponly"])
        self.assertEqual(session["samesite"], "Lax")
