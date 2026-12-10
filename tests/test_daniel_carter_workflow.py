"""
PULSE — Daniel Carter Synthetic Test Scenario Verification
Automated test suite verifying the end-to-end clinical handover workflow:
1. Patient isolation and demographic profile (Daniel Carter, PULSE-TEST-001)
2. Note 1 creation & Bio_ClinicalBERT extraction (09:00 AM)
3. Note 2 creation & Bio_ClinicalBERT extraction (01:00 PM)
4. What Changed? consecutive handover comparison (Vitals, ECG still pending, ongoing SOB, omitted chest discomfort guardrail)
5. Persistent pending actions lifecycle & deduplication
6. Clinician review submission & unedited original AI archive retention
7. User-facing evaluation tab removal verification
"""

import unittest
import os
import re
from fastapi.testclient import TestClient

from backend.main import app
from backend.database.database import db

class TestDanielCarterWorkflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        
        # Ensure Daniel Carter synthetic test patient exists
        patient = db.get_patient("PULSE-TEST-001")
        if not patient:
            p_dict = db.create_patient({
                "display_id": "PULSE-TEST-001",
                "name": "Daniel Carter",
                "age": "56 years",
                "gender": "Male",
                "ward": "Cardiology",
                "bed_number": "Bed 4",
                "consultant": "Dr. Sarah Hanlen",
                "admitting_diagnosis": "Chest discomfort and shortness of breath (Synthetic evaluation scenario)"
            })
            cls.patient_id = p_dict["display_id"]
            cls.db_patient_id = p_dict["id"]
        else:
            cls.patient_id = patient["display_id"]
            cls.db_patient_id = patient["id"]

        cls.note1_text = (
            "Daniel Carter, 56 years old, in Cardiology, Bed 4, under Dr. Sarah Hanlen. "
            "Patient reports chest discomfort that started this morning, with shortness of breath. "
            "At 09:00 AM, blood pressure was 132/84 mmHg, heart rate 88 bpm, SpO2 96%, "
            "respiratory rate 20/min, and temperature 36.9°C. ECG has been requested and is awaiting completion. "
            "Patient remains under observation. Clinician review is pending. "
            "Please hand over the pending ECG and clinician review to the next shift."
        )

        cls.note2_text = (
            "Daniel Carter, 56 years old, remains in Cardiology, Bed 4, under Dr. Sarah Hanlen. "
            "At 01:00 PM, blood pressure is 128/82 mmHg, heart rate 84 bpm, oxygen saturation 97%, "
            "respiratory rate 18/min, and temperature 36.8°C. The ECG is still awaiting completion. "
            "The patient continues to report mild shortness of breath. Clinician review remains pending. "
            "Continue observation and hand over the outstanding ECG and clinician review to the next shift."
        )

    def test_1_patient_demographics_and_isolation(self):
        """Verify Daniel Carter exists with exact metadata and patient isolation."""
        res = self.client.get(f"/api/patients/{self.patient_id}")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["name"], "Daniel Carter")
        self.assertEqual(data["display_id"], "PULSE-TEST-001")
        self.assertIn("56", data["age"])
        self.assertEqual(data["gender"], "Male")
        self.assertEqual(data["ward"], "Cardiology")
        self.assertEqual(data["bed_number"], "Bed 4")
        self.assertIn("Sarah Hanlen", data["consultant"])

    def test_2_note1_creation_and_ai_extraction(self):
        """Verify Note 1 (09:00 AM) creation, Bio_ClinicalBERT inference, and task syncing."""
        # 1. Create note
        res = self.client.post(
            f"/api/patients/{self.patient_id}/notes",
            json={"raw_text": self.note1_text, "author_identifier": "Morning Shift Nurse (09:00 AM Handover)"}
        )
        self.assertIn(res.status_code, [200, 201])
        note1 = res.json()
        note1_id = note1["id"]
        self.assertEqual(note1["status"], "Draft")

        # 2. Process with AI
        proc_res = self.client.post(f"/api/patients/{self.patient_id}/notes/{note1_id}/process")
        self.assertEqual(proc_res.status_code, 200)
        proc_data = proc_res.json()
        self.assertEqual(proc_data["status"], "Processed")

        extraction = proc_data["extraction"]["data"]
        # Verify Bio_ClinicalBERT was loaded and reported
        meta = extraction.get("model_metadata", {})
        self.assertIn("Bio_ClinicalBERT", meta.get("pipeline", ""))

        # Verify symptoms
        symptoms = [s["text"].lower() for s in extraction["entities"].get("symptoms", [])]
        self.assertTrue(any("chest discomfort" in s for s in symptoms), f"Expected 'chest discomfort' in {symptoms}")
        self.assertTrue(any("shortness of breath" in s for s in symptoms), f"Expected 'shortness of breath' in {symptoms}")

        # Verify deduplicated ECG investigation (exactly 1 ECG entry)
        invs = [i["text"].lower() for i in extraction["entities"].get("investigations", [])]
        ecg_count = sum(1 for i in invs if "ecg" in i)
        self.assertEqual(ecg_count, 1, f"Expected exactly 1 ECG investigation entry, found {ecg_count}")

        # Verify measurements extracted
        meas_texts = [m["text"] for m in extraction["entities"].get("measurements", [])]
        self.assertTrue(any("132/84" in m for m in meas_texts), f"BP 132/84 missing in {meas_texts}")
        self.assertTrue(any("88 bpm" in m for m in meas_texts), f"HR 88 bpm missing in {meas_texts}")
        self.assertTrue(any("96%" in m for m in meas_texts), f"SpO2 96% missing in {meas_texts}")
        self.assertTrue(any("20/min" in m for m in meas_texts), f"RR 20/min missing in {meas_texts}")
        self.assertTrue(any("36.9" in m for m in meas_texts), f"Temp 36.9°C missing in {meas_texts}")

        # Verify persistent pending tasks created
        tasks_res = self.client.get(f"/api/patients/{self.patient_id}/tasks")
        self.assertEqual(tasks_res.status_code, 200)
        tasks = tasks_res.json().get("tasks", [])
        task_names = [t["task"].lower() for t in tasks]
        self.assertTrue(any("ecg" in t for t in task_names), f"ECG task missing from persistent tasks: {task_names}")
        self.assertTrue(any("clinician review" in t or "medical review" in t for t in task_names), f"Clinician review missing: {task_names}")

    def test_3_note2_creation_and_ai_extraction(self):
        """Verify Note 2 (01:00 PM) creation, Bio_ClinicalBERT inference, and status continuity."""
        res = self.client.post(
            f"/api/patients/{self.patient_id}/notes",
            json={"raw_text": self.note2_text, "author_identifier": "Afternoon Shift Nurse (01:00 PM Handover)"}
        )
        self.assertIn(res.status_code, [200, 201])
        note2 = res.json()
        note2_id = note2["id"]

        proc_res = self.client.post(f"/api/patients/{self.patient_id}/notes/{note2_id}/process")
        self.assertEqual(proc_res.status_code, 200)
        proc_data = proc_res.json()
        extraction = proc_data["extraction"]["data"]

        # Verify symptoms
        symptoms = [s["text"].lower() for s in extraction["entities"].get("symptoms", [])]
        self.assertTrue(any("shortness of breath" in s for s in symptoms), f"Expected SOB in {symptoms}")

        # Verify single deduplicated ECG
        invs = [i["text"].lower() for i in extraction["entities"].get("investigations", [])]
        ecg_count = sum(1 for i in invs if "ecg" in i)
        self.assertEqual(ecg_count, 1, f"Expected exactly 1 ECG investigation in Note 2, found {ecg_count}")

        # Verify measurements
        meas_texts = [m["text"] for m in extraction["entities"].get("measurements", [])]
        self.assertTrue(any("128/82" in m for m in meas_texts), f"BP 128/82 missing in {meas_texts}")
        self.assertTrue(any("84 bpm" in m for m in meas_texts), f"HR 84 bpm missing in {meas_texts}")
        self.assertTrue(any("97%" in m for m in meas_texts), f"SpO2 97% missing in {meas_texts}")
        self.assertTrue(any("18/min" in m for m in meas_texts), f"RR 18/min missing in {meas_texts}")
        self.assertTrue(any("36.8" in m for m in meas_texts), f"Temp 36.8°C missing in {meas_texts}")

    def test_4_what_changed_consecutive_comparison(self):
        """Verify What Changed? comparison dynamically detects all 5 vitals deltas, ECG still pending, tasks, and safety guardrails."""
        # Retrieve notes for Daniel Carter and sort chronologically
        notes_res = self.client.get(f"/api/patients/{self.patient_id}/notes")
        notes = sorted(notes_res.json()["notes"], key=lambda x: x["id"])
        self.assertGreaterEqual(len(notes), 2)
        n1 = notes[-2] # 09:00 AM note
        n2 = notes[-1] # 01:00 PM note

        comp_res = self.client.get(f"/api/patients/{self.patient_id}/compare-handovers?prior_note_id={n1['id']}&current_note_id={n2['id']}")
        self.assertEqual(comp_res.status_code, 200)
        comp = comp_res.json()
        self.assertTrue(comp["comparison_available"])

        # 1. Check all 5 Vital Signs changed
        obs = {o["type"]: o for o in comp["observations_changed"]}
        self.assertIn("Blood Pressure", obs)
        self.assertEqual(obs["Blood Pressure"]["prior_value"], "132/84 mmHg")
        self.assertEqual(obs["Blood Pressure"]["current_value"], "128/82 mmHg")
        self.assertEqual(obs["Blood Pressure"]["delta"], "-4/-2 mmHg")
        self.assertIn("Clinical Safety Precaution", obs["Blood Pressure"]["clinical_caution"])

        self.assertIn("Heart Rate (Pulse)", obs)
        self.assertEqual(obs["Heart Rate (Pulse)"]["prior_value"], "88 bpm")
        self.assertEqual(obs["Heart Rate (Pulse)"]["current_value"], "84 bpm")
        self.assertEqual(obs["Heart Rate (Pulse)"]["delta"], "-4 bpm")

        self.assertIn("Oxygen Saturation (SpO2)", obs)
        self.assertEqual(obs["Oxygen Saturation (SpO2)"]["prior_value"], "96%")
        self.assertEqual(obs["Oxygen Saturation (SpO2)"]["current_value"], "97%")
        self.assertEqual(obs["Oxygen Saturation (SpO2)"]["delta"], "+1%")

        self.assertIn("Respiratory Rate", obs)
        self.assertEqual(obs["Respiratory Rate"]["prior_value"], "20/min")
        self.assertEqual(obs["Respiratory Rate"]["current_value"], "18/min")
        self.assertEqual(obs["Respiratory Rate"]["delta"], "-2/min")

        self.assertIn("Core Body Temperature", obs)
        self.assertIn("36.9", obs["Core Body Temperature"]["prior_value"])
        self.assertIn("36.8", obs["Core Body Temperature"]["current_value"])
        self.assertEqual(obs["Core Body Temperature"]["delta"], "-0.1°C")

        # 2. Check ECG still pending (not marked completed!)
        invs = comp["investigations_updated"]
        self.assertGreaterEqual(len(invs), 1)
        ecg_inv = next((i for i in invs if "ecg" in i["name"].lower()), None)
        self.assertIsNotNone(ecg_inv, "Expected ECG status transition card")
        self.assertEqual(ecg_inv["transition"], "Pending → Still Pending (Outstanding)")
        self.assertIn("Still Awaiting", ecg_inv["current_status"])

        # 3. Check Clinician review still pending
        tasks = comp["tasks_progressed"]
        rev_task = next((t for t in tasks if "clinician" in t["task"].lower() or "medical" in t["task"].lower()), None)
        self.assertIsNotNone(rev_task, "Expected Clinician review task progression")
        self.assertIn("Still Pending", rev_task["current_status"])

        # 4. Check Ongoing conditions (SOB is ongoing; Chest discomfort omitted with resolution guardrail)
        ongoing = {c["condition"]: c for c in comp["ongoing_conditions"]}
        self.assertIn("Shortness of Breath (Dyspnea)", ongoing)
        self.assertEqual(ongoing["Shortness of Breath (Dyspnea)"]["status"], "Persisting")

        self.assertIn("Chest Discomfort / Pain", ongoing)
        self.assertEqual(ongoing["Chest Discomfort / Pain"]["status"], "Not Documented in Current Shift")
        self.assertIn("Clinical Guardrail", ongoing["Chest Discomfort / Pain"]["clinical_note"])

        # 5. Check New Directives
        directives = comp["new_directives"]
        self.assertGreaterEqual(len(directives), 1)
        self.assertTrue(any("continue observation" in d["directive"].lower() for d in directives))

    def test_5_clinician_review_audit_integrity(self):
        """Verify clinician review persists and does NOT overwrite original AI extraction archive."""
        notes = sorted(db.get_patient_notes(self.db_patient_id), key=lambda x: x["id"])
        target_note = notes[-1]
        note_id = target_note["id"]

        # Original AI extraction snapshot before review
        self.assertIsNotNone(target_note.get("extraction"))
        orig_pipeline = target_note["extraction"]["data"]["model_metadata"]["pipeline"]

        # Submit clinician review
        review_payload = {
            "reviewer_identifier": "Dr. Sarah Hanlen (Attending Cardiologist)",
            "review_notes": "Verified ECG remains urgent priority for shift handover. Vital stability noted.",
            "reviewed_data": {
                "situation": "56yo Male in Cardiology Bed 4 with stable observations.",
                "background": "Admitted with chest discomfort and dyspnea.",
                "assessment": "Vital signs improved: BP 128/82, HR 84, SpO2 97%. ECG pending.",
                "recommendation": "Chase urgent ECG report and hand over to night shift."
            }
        }
        rev_res = self.client.post(f"/api/patients/{self.patient_id}/notes/{note_id}/review", json=review_payload)
        self.assertEqual(rev_res.status_code, 200)

        # Verify note status is 'Reviewed'
        updated_note = db.get_patient_note(self.db_patient_id, note_id)
        self.assertEqual(updated_note["status"], "Reviewed")

        # Verify review table has record
        review_record = updated_note.get("review")
        self.assertIsNotNone(review_record)
        self.assertEqual(review_record["reviewer_identifier"], "Dr. Sarah Hanlen (Attending Cardiologist)")

        # Verify original AI extraction remains unedited in database
        self.assertEqual(updated_note["extraction"]["data"]["model_metadata"]["pipeline"], orig_pipeline)

    def test_6_evaluation_tab_removal_regression(self):
        """Verify user-facing Evaluation tab is removed from App.jsx navigation and view."""
        app_jsx_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "frontend", "src", "App.jsx"
        )
        with open(app_jsx_path, "r", encoding="utf-8") as f:
            content = f.read()

        # Navigation button for evaluation must NOT exist
        self.assertNotIn("activeTab === 'evaluation'", content)
        self.assertNotIn("<BarChart3 size={16} /> Evaluation", content)
        self.assertNotIn("<ResearchEvaluationPage", content)

if __name__ == "__main__":
    unittest.main()
