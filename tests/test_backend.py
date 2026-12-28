import os
import unittest

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["SECRET_KEY"] = "unit-test-secret-key"

from fastapi import HTTPException

from backend import main
from backend.database import Base, SessionLocal, engine
from backend.models import Job, User
from backend.schemas import JobPatch, UserCreate


class BackendRegressionTests(unittest.TestCase):
    def setUp(self):
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)
        self.db = SessionLocal()

    def tearDown(self):
        self.db.close()

    def register(self, name: str, email: str):
        return main.register_user(
            UserCreate(name=name, email=email, password="valid-password"),
            self.db,
        )

    def test_legacy_jobs_are_assigned_only_to_first_account(self):
        self.db.add_all(
            [
                Job(
                    company_name="Legacy Co",
                    job_title="Engineer",
                    location="Remote",
                    salary=100000,
                    status="Applied",
                ),
                Job(
                    company_name="Old Co",
                    job_title="Designer",
                    location="Remote",
                    salary=90000,
                    status="Interview",
                ),
            ]
        )
        self.db.commit()

        first_account = self.register("First User", "first@example.com")
        second_account = self.register("Second User", "second@example.com")
        first_user = self.db.query(User).filter(User.id == first_account.id).one()
        second_user = self.db.query(User).filter(User.id == second_account.id).one()

        self.assertEqual(
            self.db.query(Job).filter(Job.user_id == first_user.id).count(),
            2,
        )
        self.assertEqual(
            self.db.query(Job).filter(Job.user_id == second_user.id).count(),
            0,
        )

    def test_users_cannot_access_another_users_job(self):
        owner_response = self.register("Owner", "owner@example.com")
        other_response = self.register("Other", "other@example.com")
        owner = self.db.query(User).filter(User.id == owner_response.id).one()
        other = self.db.query(User).filter(User.id == other_response.id).one()
        job = Job(
            company_name="Private Co",
            job_title="Engineer",
            location="Remote",
            salary=100000,
            status="Applied",
            user_id=owner.id,
        )
        self.db.add(job)
        self.db.commit()
        self.db.refresh(job)

        with self.assertRaises(HTTPException) as error:
            main.get_owned_job(self.db, job.id, other)
        self.assertEqual(error.exception.status_code, 404)

    def test_patch_null_does_not_clear_required_job_fields(self):
        user_response = self.register("Owner", "owner@example.com")
        user = self.db.query(User).filter(User.id == user_response.id).one()
        job = Job(
            company_name="Kept Co",
            job_title="Engineer",
            location="Remote",
            salary=100000,
            status="Applied",
            user_id=user.id,
        )
        self.db.add(job)
        self.db.commit()
        self.db.refresh(job)

        updated = main.update_job_partially(
            job.id,
            JobPatch(company_name=None),
            self.db,
            user,
        )

        self.assertEqual(updated.company_name, "Kept Co")

    def test_static_job_routes_are_registered_before_numeric_job_route(self):
        route_paths = [route.path for route in main.app.routes if hasattr(route, "path")]
        detail_route_index = route_paths.index("/jobs/{job_id:int}")

        for static_path in ("/jobs/count", "/jobs/statistics", "/jobs/search"):
            self.assertLess(route_paths.index(static_path), detail_route_index)


if __name__ == "__main__":
    unittest.main()
