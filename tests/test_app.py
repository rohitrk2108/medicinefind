"""Integration test suite covering all 15 required MedFind scenarios."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

os.environ["MEDFIND_TESTING_NO_AUTO_APP"] = "1"

from app import create_app
from database.db import db_session, dispose_db
from models.inventory import PharmacyInventory
from models.pharmacy import Pharmacy, PharmacyApprovalLog


class MedFindFullStackTestCase(unittest.TestCase):
    """End-to-end integration tests using an isolated SQLite database."""

    @classmethod
    def setUpClass(cls):
        cls._tmp_dir = tempfile.TemporaryDirectory()
        db_file = os.path.join(cls._tmp_dir.name, "test_medfind.db")
        cls.app = create_app(
            {
                "TESTING": True,
                "SQLALCHEMY_DATABASE_URI": f"sqlite:///{Path(db_file).as_posix()}",
                "SEED_DEMO_DATA": True,
                "WTF_CSRF_ENABLED": True,
            }
        )

    @classmethod
    def tearDownClass(cls):
        dispose_db()
        cls._tmp_dir.cleanup()

    def setUp(self):
        self.client = self.app.test_client()

    def _get_csrf(self) -> str:
        res = self.client.get("/api/csrf-token")
        self.assertEqual(res.status_code, 200)
        return res.get_json()["csrf_token"]

    def _login(self, email: str, password: str):
        csrf = self._get_csrf()
        return self.client.post(
            "/api/login",
            json={"email": email, "password": password},
            headers={"X-CSRF-Token": csrf},
        )

    def _logout(self):
        csrf = self._get_csrf()
        return self.client.post(
            "/api/logout",
            headers={"X-CSRF-Token": csrf},
        )

    # ------------------------------------------------------------------
    # Scenarios 1 & 2: Customer registration, login, and logout
    # ------------------------------------------------------------------
    def test_01_02_customer_register_login_logout(self):
        csrf = self._get_csrf()
        reg_res = self.client.post(
            "/api/register",
            json={
                "role": "customer",
                "full_name": "Rohan Verma",
                "email": "rohan.verma@example.com",
                "phone": "9880011223",
                "password": "StrongPassword@123",
                "confirm_password": "StrongPassword@123",
                "address": "24th Main, HSR Layout",
                "city": "Bengaluru",
                "pincode": "560102",
            },
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(reg_res.status_code, 201)
        self.assertEqual(reg_res.get_json()["user"]["role"], "customer")

        # Duplicate email rejected
        dup_res = self.client.post(
            "/api/register",
            json={
                "role": "customer",
                "full_name": "Rohan Duplicate",
                "email": "rohan.verma@example.com",
                "phone": "9880011224",
                "password": "StrongPassword@123",
                "confirm_password": "StrongPassword@123",
                "address": "Somewhere",
                "city": "Bengaluru",
                "pincode": "560102",
            },
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(dup_res.status_code, 409)

        # Login
        login_res = self._login("rohan.verma@example.com", "StrongPassword@123")
        self.assertEqual(login_res.status_code, 200)
        self.assertEqual(login_res.get_json()["user"]["email"], "rohan.verma@example.com")

        # Authenticated check
        me_res = self.client.get("/api/auth/me")
        self.assertEqual(me_res.status_code, 200)

        # Dashboard renders
        dash_res = self.client.get("/dashboard")
        self.assertEqual(dash_res.status_code, 200)
        self.assertIn(b"Rohan Verma", dash_res.data)

        # Logout
        out_res = self._logout()
        self.assertEqual(out_res.status_code, 200)
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

    # ------------------------------------------------------------------
    # Scenarios 3, 4, 5, 6: Medicine search, unavailable med, cards, contact
    # ------------------------------------------------------------------
    def test_03_04_05_06_medicine_search_and_availability(self):
        # Case-insensitive partial search: dolo -> Dolo 650
        res = self.client.get("/api/inventory/search?q=dolo&lat=12.9784&lng=77.6408")
        self.assertEqual(res.status_code, 200)
        payload = res.get_json()
        self.assertGreaterEqual(payload["total_results"], 2)
        self.assertEqual(
            payload["confirmation_notice"],
            "Please contact the pharmacy to confirm availability before visiting.",
        )

        # Check pharmacy contact & sorting by nearest
        first = payload["results"][0]
        self.assertIn("phone", first["pharmacy"])
        self.assertIn("address", first["pharmacy"])
        self.assertIn("google_maps_url", first["pharmacy"])
        distances = [
            r["pharmacy"]["distance_km"]
            for r in payload["results"]
            if r["pharmacy"]["distance_km"] is not None
        ]
        self.assertEqual(distances, sorted(distances))

        # Generic search: paracetamol
        gen_res = self.client.get("/api/medicines/search?q=paracetamol&autocomplete=1")
        self.assertEqual(gen_res.status_code, 200)
        self.assertGreaterEqual(len(gen_res.get_json()["medicines"]), 2)

        # Price sort & availability filter
        price_res = self.client.get(
            "/api/inventory/search?q=Dolo&availability=In%20Stock&sort_by=price"
        )
        self.assertEqual(price_res.status_code, 200)
        for item in price_res.get_json()["results"]:
            self.assertEqual(item["availability_status"], "In Stock")

        # Scenario 4: Unavailable catalog medicine (Insulin Glargine has 0 stockists)
        unavail_res = self.client.get("/api/inventory/search?q=Insulin%20Glargine")
        self.assertEqual(unavail_res.status_code, 200)
        unavail_data = unavail_res.get_json()
        self.assertEqual(len(unavail_data["medicines"]), 1)
        self.assertEqual(unavail_data["total_results"], 0)

        # Non-existent medicine search
        none_res = self.client.get("/api/inventory/search?q=ZzzNoSuchMedicine999")
        self.assertEqual(none_res.status_code, 200)
        self.assertEqual(none_res.get_json()["total_results"], 0)

    # ------------------------------------------------------------------
    # Scenarios 7, 8, 9, 10, 11: Pharmacy reg -> Admin approval -> Inventory CRUD -> Customer sees stock
    # ------------------------------------------------------------------
    def test_07_08_09_10_11_pharmacy_lifecycle_and_stock_logic(self):
        csrf = self._get_csrf()
        # Scenario 7: Register new pharmacy
        reg_res = self.client.post(
            "/api/register",
            json={
                "role": "pharmacy",
                "full_name": "Neha Kapoor",
                "email": "neha.pharmacy@example.com",
                "phone": "9900112233",
                "password": "PharmPassword@123",
                "confirm_password": "PharmPassword@123",
                "address": "12th Cross, BTM Layout",
                "city": "Bengaluru",
                "pincode": "560076",
                "pharmacy_name": "BTM Health Pharmacy",
                "registration_number": "KA-BLR-TEST-9901",
                "latitude": "12.916600",
                "longitude": "77.610100",
            },
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(reg_res.status_code, 201)
        new_pharm_id = reg_res.get_json()["pharmacy"]["id"]
        self.assertEqual(reg_res.get_json()["pharmacy"]["approval_status"], "pending")

        # Pending pharmacy should NOT appear in public nearby search
        pub_nearby = self.client.get("/api/pharmacies/nearby").get_json()["pharmacies"]
        self.assertNotIn(new_pharm_id, [p["id"] for p in pub_nearby])

        # Pending pharmacy cannot add inventory yet
        self._login("neha.pharmacy@example.com", "PharmPassword@123")
        csrf = self._get_csrf()
        blocked_add = self.client.post(
            "/api/inventory",
            json={"medicine_id": 1, "quantity": 25, "price": "18.00"},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(blocked_add.status_code, 403)
        self._logout()

        # Scenario 8: Admin approves the new pharmacy
        self._login("admin@medfind.demo", "Admin@123")
        csrf = self._get_csrf()
        approve_res = self.client.put(
            f"/api/admin/pharmacies/{new_pharm_id}/approve",
            json={"action": "approved", "remarks": "Verified test license KA-BLR-TEST-9901."},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(approve_res.status_code, 200)
        self.assertEqual(approve_res.get_json()["pharmacy"]["approval_status"], "approved")

        # Verify approval log was created
        logs = (
            db_session.query(PharmacyApprovalLog)
            .filter(PharmacyApprovalLog.pharmacy_id == new_pharm_id)
            .all()
        )
        self.assertEqual(len(logs), 1)
        self.assertEqual(logs[0].action, "approved")
        self._logout()

        # Scenario 9: Approved pharmacy adds Insulin Glargine (med id 15) to inventory
        self._login("neha.pharmacy@example.com", "PharmPassword@123")
        csrf = self._get_csrf()
        add_res = self.client.post(
            "/api/inventory",
            json={"medicine_id": 15, "quantity": 18, "price": "620.00", "confirm_stock": True},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(add_res.status_code, 201)
        inv_item = add_res.get_json()["item"]
        inv_id = inv_item["id"]
        self.assertEqual(inv_item["availability_status"], "In Stock")

        # Duplicate medicine in same pharmacy prevented (409)
        dup_inv = self.client.post(
            "/api/inventory",
            json={"medicine_id": 15, "quantity": 10, "price": "620.00"},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(dup_inv.status_code, 409)

        # Scenario 10: Update quantity to Low Stock (5), Out of Stock (0), and Unconfirmed
        low_res = self.client.put(
            f"/api/inventory/{inv_id}",
            json={"quantity": 5, "price": "615.00", "confirm_stock": True},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(low_res.status_code, 200)
        self.assertEqual(low_res.get_json()["item"]["availability_status"], "Low Stock")

        out_res = self.client.put(
            f"/api/inventory/{inv_id}",
            json={"quantity": 0, "confirm_stock": True},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(out_res.status_code, 200)
        self.assertEqual(out_res.get_json()["item"]["availability_status"], "Out of Stock")

        # Update back to 15 In Stock so customer can see it
        back_res = self.client.put(
            f"/api/inventory/{inv_id}",
            json={"quantity": 15, "price": "610.00", "confirm_stock": True},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(back_res.status_code, 200)
        self.assertEqual(back_res.get_json()["item"]["availability_status"], "In Stock")
        self._logout()

        # Scenario 11: Customer views updated stock
        self._login("aarav.sharma@medfind.demo", "Customer@123")
        search_res = self.client.get("/api/inventory/search?q=Insulin%20Glargine&record_history=1")
        self.assertEqual(search_res.status_code, 200)
        search_data = search_res.get_json()
        self.assertEqual(search_data["total_results"], 1)
        self.assertEqual(search_data["results"][0]["pharmacy"]["id"], new_pharm_id)
        self.assertEqual(search_data["results"][0]["availability_status"], "In Stock")
        self.assertEqual(search_data["results"][0]["quantity"], 15)

        # History recorded
        hist_res = self.client.get("/api/user/history")
        self.assertEqual(hist_res.status_code, 200)
        self.assertIn("Insulin Glargine", [h["search_query"] for h in hist_res.get_json()["history"]])
        self._logout()

    # ------------------------------------------------------------------
    # Scenarios 12 & 13: Nearby pharmacy search & Maps navigation URLs
    # ------------------------------------------------------------------
    def test_12_13_nearby_pharmacies_and_maps(self):
        # GPS coordinates query
        gps_res = self.client.get("/api/pharmacies/nearby?lat=12.9784&lng=77.6408&radius=10")
        self.assertEqual(gps_res.status_code, 200)
        gps_data = gps_res.get_json()
        self.assertGreaterEqual(gps_data["count"], 1)
        for p in gps_data["pharmacies"]:
            self.assertLessEqual(p["distance_km"], 10.0)
            self.assertIn("https://www.google.com/maps/dir/?api=1&destination=", p["google_maps_url"])

        # Manual locality / PIN fallback query
        manual_res = self.client.get("/api/pharmacies/nearby?location=560038")
        self.assertEqual(manual_res.status_code, 200)
        self.assertIsNotNone(manual_res.get_json()["center"])
        self.assertEqual(manual_res.get_json()["pharmacies"][0]["pincode"], "560038")

    # ------------------------------------------------------------------
    # Scenario 14: Unauthorized access prevention & RBAC & CSRF
    # ------------------------------------------------------------------
    def test_14_unauthorized_access_prevention(self):
        # Missing CSRF token rejected
        csrf_fail = self.client.post(
            "/api/login",
            json={"email": "admin@medfind.demo", "password": "Admin@123"},
        )
        self.assertEqual(csrf_fail.status_code, 403)

        # Unauthenticated protected API calls -> 401
        self.assertEqual(self.client.get("/api/user/profile").status_code, 401)
        self.assertEqual(self.client.get("/api/pharmacy/dashboard").status_code, 401)
        self.assertEqual(self.client.get("/api/admin/dashboard").status_code, 401)

        # Self-registering as admin rejected -> 403
        csrf = self._get_csrf()
        admin_reg = self.client.post(
            "/api/register",
            json={
                "role": "admin",
                "full_name": "Evil Admin",
                "email": "evil@example.com",
                "phone": "9999999999",
                "password": "Password@123",
                "confirm_password": "Password@123",
                "address": "Street",
                "city": "City",
                "pincode": "560001",
            },
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(admin_reg.status_code, 403)

        # Customer blocked from Pharmacy and Admin APIs -> 403
        self._login("aarav.sharma@medfind.demo", "Customer@123")
        self.assertEqual(self.client.get("/api/pharmacy/dashboard").status_code, 403)
        self.assertEqual(self.client.get("/api/admin/dashboard").status_code, 403)
        self._logout()

        # Pharmacy 2 cannot modify Pharmacy 1's inventory -> 403
        pharm1_item = (
            db_session.query(PharmacyInventory)
            .filter(PharmacyInventory.pharmacy_id == 1)
            .first()
        )
        self.assertIsNotNone(pharm1_item)
        self._login("wellness.koramangala@medfind.demo", "Pharmacy@123")
        csrf = self._get_csrf()
        cross_edit = self.client.put(
            f"/api/inventory/{pharm1_item.id}",
            json={"quantity": 999},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(cross_edit.status_code, 403)
        cross_del = self.client.delete(
            f"/api/inventory/{pharm1_item.id}",
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(cross_del.status_code, 403)
        self._logout()

    # ------------------------------------------------------------------
    # Scenario 15: Invalid form submission & public pages sanity
    # ------------------------------------------------------------------
    def test_15_invalid_submissions_and_pages(self):
        csrf = self._get_csrf()
        bad_reg = self.client.post(
            "/api/register",
            json={
                "role": "customer",
                "full_name": "A",
                "email": "not-an-email",
                "phone": "12",
                "password": "short",
                "confirm_password": "mismatch",
                "address": "x",
                "city": "y",
                "pincode": "1",
            },
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(bad_reg.status_code, 400)
        self.assertGreaterEqual(len(bad_reg.get_json()["errors"]), 4)

        # Negative inventory quantity rejected
        self._login("apollo.indiranagar@medfind.demo", "Pharmacy@123")
        csrf = self._get_csrf()
        bad_inv = self.client.post(
            "/api/inventory",
            json={"medicine_id": 6, "quantity": -5, "price": "10.00"},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(bad_inv.status_code, 400)
        self._logout()

        # Public pages render cleanly with HTTP 200
        for route in ["/", "/medicines", "/pharmacies", "/login", "/register", "/about", "/contact", "/privacy", "/terms", "/disclaimer"]:
            page = self.client.get(route)
            self.assertEqual(page.status_code, 200, f"Failed page route: {route}")

    def test_16_admin_crud_deactivation_stale_stock_and_stats(self):
        # Verify stale seeded inventory computes 'Availability Not Confirmed'
        inv_res = self.client.get("/api/inventory/search?q=Uprise-D3")
        self.assertEqual(inv_res.status_code, 200)
        items = inv_res.get_json()["results"]
        self.assertTrue(
            any(i["availability_status"] == "Availability Not Confirmed" and i["is_stale"] for i in items)
        )

        # Stats match real DB records
        stats_before = self.client.get("/api/stats").get_json()
        self.assertGreaterEqual(stats_before["medicines_listed"], 15)
        self.assertGreaterEqual(stats_before["registered_pharmacies"], 5)

        # Admin manages catalog medicine, pharmacy verification, and user deactivation
        self._login("admin@medfind.demo", "Admin@123")
        csrf = self._get_csrf()

        adm_dash = self.client.get("/api/admin/dashboard")
        self.assertEqual(adm_dash.status_code, 200)
        self.assertIn("inventory_status", adm_dash.get_json()["charts"])

        # Add catalog medicine
        add_med = self.client.post(
            "/api/admin/medicines",
            json={
                "medicine_name": "Levocetirizine 5mg Tablet",
                "brand_name": "Xyzal 5",
                "generic_name": "Levocetirizine",
                "category": "Antihistamine",
                "description": "Test catalog addition.",
            },
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(add_med.status_code, 201)
        med_id = add_med.get_json()["medicine"]["id"]

        # Edit catalog medicine
        edit_med = self.client.put(
            f"/api/admin/medicines/{med_id}",
            json={
                "medicine_name": "Levocetirizine 5mg Tab",
                "brand_name": "Xyzal 5",
                "generic_name": "Levocetirizine Dihydrochloride",
                "category": "Antihistamine",
                "description": "Updated catalog addition.",
            },
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(edit_med.status_code, 200)

        # Verify stats reflect new medicine
        stats_after = self.client.get("/api/stats").get_json()
        self.assertEqual(stats_after["medicines_listed"], stats_before["medicines_listed"] + 1)

        # Delete test medicine
        del_med = self.client.delete(
            f"/api/admin/medicines/{med_id}",
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(del_med.status_code, 200)

        # Admin edits/verifies pharmacy 6 (or any pharmacy)
        edit_pharm = self.client.put(
            "/api/admin/pharmacies/1",
            json={"is_verified": True, "remarks": "Routine check passed"},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(edit_pharm.status_code, 200)

        # Deactivate customer priya.menon@medfind.demo (user id 9) then reactivate
        deact = self.client.put(
            "/api/admin/users/9/status",
            json={"is_active": False},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(deact.status_code, 200)
        self._logout()

        # Deactivated user cannot login
        blocked_login = self._login("priya.menon@medfind.demo", "Customer@123")
        self.assertEqual(blocked_login.status_code, 403)

        # Reactivate customer
        self._login("admin@medfind.demo", "Admin@123")
        csrf = self._get_csrf()
        react = self.client.put(
            "/api/admin/users/9/status",
            json={"is_active": True},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(react.status_code, 200)
        self._logout()

        # Pharmacy adds brand-new medicine directly & deletes it, plus updates profile
        self._login("apollo.indiranagar@medfind.demo", "Pharmacy@123")
        csrf = self._get_csrf()
        new_inv = self.client.post(
            "/api/inventory",
            json={
                "medicine_name": "Ranitidine Demo Pack",
                "brand_name": "Rantac Demo",
                "generic_name": "Ranitidine",
                "category": "Gastrointestinal",
                "description": "Demo entry",
                "quantity": 12,
                "price": "24.50",
            },
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(new_inv.status_code, 201)
        new_inv_id = new_inv.get_json()["item"]["id"]

        del_inv = self.client.delete(
            f"/api/inventory/{new_inv_id}",
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(del_inv.status_code, 200)

        prof_upd = self.client.put(
            "/api/pharmacy/profile",
            json={
                "pharmacy_name": "MedPlus Care Pharmacy (Demo)",
                "phone": "080-41231001",
                "address": "No. 412, 100 Feet Road, Indiranagar",
                "city": "Bengaluru",
                "pincode": "560038",
                "latitude": "12.978400",
                "longitude": "77.640800",
            },
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(prof_upd.status_code, 200)
        self._logout()


if __name__ == "__main__":
    unittest.main(verbosity=2)
