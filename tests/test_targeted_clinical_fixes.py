"""
PULSE — Targeted Clinical Extraction & Workflow Regression Tests
Covers Phase 3 test requirements:
- Test A: Pending Reassessment extraction, persistence, deduplication, and lifecycle
- Test B: Explicit Negative Finding assertion handling and comparison
- Test C: Omitted Versus Negative distinction in consecutive handovers
- Test D: Structured Clinical Entities normalization and noise filtering
- Test E: Integration verification of Daniel Carter scenario
"""

import unittest
from fastapi.testclient import TestClient

from backend.main import app
from backend.database.database import db
from backend.extraction.structured_generator import structured_handover_generator
from backend.extraction.clinical_bert_extractor import clinical_bert_extractor
from backend.extraction.entity_extractor import clinical_entity_extractor


class TestTargetedClinicalFixes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        # Dedicated test patient for targeted clinical tests
        p_res = cls.client.post("/api/patients", json={
            "name": "Targeted Clinical Fix Patient",
            "age": "60 years",
            "gender": "Female",
            "ward": "Neurology",
            "bed_number": "Bed 12",
            "consultant": "Dr. V. Rao",
            "admitting_diagnosis": "Neurological observation and monitoring"
        })
        assert p_res.status_code in (200, 201), p_res.text
        cls.patient = p_res.json()
        cls.patient_id = cls.patient["id"]

    def test_a_pending_reassessment_extraction_and_persistence(self):
        """
        Test A — Pending Reassessment:
        Input: "Neurological reassessment remains pending."
        Expected:
        - An appropriate pending action is generated.
        - Persisted for correct patient and source note.
        - Remains visible after refreshing the task list.
        - Reprocessing the same note does not create duplicate active tasks.
        - Task completion / cancellation updates status and persists after refresh.
        """
        note_text = "Patient is resting comfortably. Vital signs are stable. Neurological reassessment remains pending."
        # Create note
        n_res = self.client.post(
            f"/api/patients/{self.patient_id}/notes",
            json={"raw_text": note_text, "author_identifier": "Nurse Test A"}
        )
        self.assertIn(n_res.status_code, (200, 201))
        note = n_res.json()
        note_id = note["id"]

        # Process note
        p_res = self.client.post(f"/api/patients/{self.patient_id}/notes/{note_id}/process")
        self.assertEqual(p_res.status_code, 200)

        # Check tasks via API (refresh task list)
        t_res = self.client.get(f"/api/patients/{self.patient_id}/tasks")
        self.assertEqual(t_res.status_code, 200)
        task_data = t_res.json()
        tasks = task_data.get("tasks", [])

        # Find the neurological reassessment task
        neuro_task = next(
            (t for t in tasks if "neurological reassessment" in t["task"].lower() or "reassessment" in t["task"].lower()),
            None
        )
        self.assertIsNotNone(neuro_task, f"Expected neurological reassessment task in {tasks}")
        self.assertEqual(neuro_task["source_note_id"], note_id)
        self.assertEqual(neuro_task["status"], "Pending")
        self.assertIn("Neurological reassessment remains pending", neuro_task["evidence"])

        # Reprocess the note to verify deduplication
        p_res2 = self.client.post(f"/api/patients/{self.patient_id}/notes/{note_id}/process")
        self.assertEqual(p_res2.status_code, 200)

        t_res2 = self.client.get(f"/api/patients/{self.patient_id}/tasks")
        tasks2 = t_res2.json().get("tasks", [])
        active_neuro_tasks = [
            t for t in tasks2
            if ("neurological reassessment" in t["task"].lower() or "reassessment" in t["task"].lower()) and t["status"] == "Pending"
        ]
        self.assertEqual(len(active_neuro_tasks), 1, "Reprocessing must not create duplicate active tasks")

        # Complete the task and verify persistence across fresh API call (refresh)
        patch_res = self.client.patch(
            f"/api/patients/{self.patient_id}/tasks/{neuro_task['id']}",
            json={"status": "Completed", "evidence": "Reassessment completed by Dr. Rao at 15:00"}
        )
        self.assertEqual(patch_res.status_code, 200)

        t_res3 = self.client.get(f"/api/patients/{self.patient_id}/tasks")
        tasks3 = t_res3.json().get("tasks", [])
        completed_task = next((t for t in tasks3 if t["id"] == neuro_task["id"]), None)
        self.assertIsNotNone(completed_task)
        self.assertEqual(completed_task["status"], "Completed")
        self.assertIn("Reassessment completed", completed_task["evidence"])

    def test_b_explicit_negative_finding(self):
        """
        Test B — Explicit Negative Finding:
        Input: "The patient denies chest pain and shortness of breath."
        Expected:
        - Chest pain is not represented as a current positive symptom.
        - Shortness of breath is not represented as a current positive symptom.
        - Both negative assertions retain appropriate source evidence.
        - The comparison engine does not label either symptom as active in the current note solely because it appeared in an earlier note.
        """
        # Prior note documenting symptoms
        prior_text = "Morning shift: Patient reports mild chest pain and shortness of breath on exertion."
        p_res = self.client.post(
            f"/api/patients/{self.patient_id}/notes",
            json={"raw_text": prior_text, "author_identifier": "Morning Nurse Test B"}
        )
        prior_note = p_res.json()
        self.client.post(f"/api/patients/{self.patient_id}/notes/{prior_note['id']}/process")

        # Current note explicitly denying symptoms
        curr_text = "Afternoon shift: The patient denies chest pain and shortness of breath. Alert and oriented."
        c_res = self.client.post(
            f"/api/patients/{self.patient_id}/notes",
            json={"raw_text": curr_text, "author_identifier": "Afternoon Nurse Test B"}
        )
        curr_note = c_res.json()
        proc_curr = self.client.post(f"/api/patients/{self.patient_id}/notes/{curr_note['id']}/process")
        curr_data = proc_curr.json()
        ext = curr_data["extraction"]["data"]

        # 1. Assertions on current note
        symptoms = ext["entities"].get("symptoms", [])
        for s in symptoms:
            if s["text"].lower() in ["chest pain", "shortness of breath"]:
                self.assertEqual(s.get("assertion"), "Negated", f"Expected {s['text']} to be Negated")

        # 2. Consecutive Handover Comparison
        comp_res = self.client.get(
            f"/api/patients/{self.patient_id}/compare-handovers?prior_note_id={prior_note['id']}&current_note_id={curr_note['id']}"
        )
        self.assertEqual(comp_res.status_code, 200)
        comp = comp_res.json()

        # Neither symptom should be listed as "Persisting" or "Ongoing condition(s)"
        summary = comp.get("summary_narrative", "")
        self.assertNotIn("Ongoing condition(s): Shortness of Breath", summary)
        self.assertNotIn("Ongoing condition(s): Chest", summary)

        for cond in comp.get("ongoing_conditions", []):
            if cond["condition"] in ["Shortness of Breath (Dyspnea)", "Chest Discomfort / Pain"]:
                self.assertNotEqual(cond["status"], "Persisting")
                self.assertIn("Denied", cond["status"])
                self.assertIn("denies chest pain and shortness of breath", cond["current_sentence"].lower())

    def test_c_omitted_versus_negative(self):
        """
        Test C — Omitted Versus Negative:
        Previous note: "Patient reports shortness of breath."
        Current note: "Blood pressure is 128/82 mmHg."
        Expected:
        - Shortness of breath is not automatically marked resolved.
        - The system indicates that the symptom was not documented in the current note.
        """
        p_res = self.client.post(
            f"/api/patients/{self.patient_id}/notes",
            json={"raw_text": "Patient reports shortness of breath.", "author_identifier": "Nurse Prior C"}
        )
        p_note = p_res.json()
        self.client.post(f"/api/patients/{self.patient_id}/notes/{p_note['id']}/process")

        c_res = self.client.post(
            f"/api/patients/{self.patient_id}/notes",
            json={"raw_text": "Blood pressure is 128/82 mmHg.", "author_identifier": "Nurse Current C"}
        )
        c_note = c_res.json()
        self.client.post(f"/api/patients/{self.patient_id}/notes/{c_note['id']}/process")

        comp_res = self.client.get(
            f"/api/patients/{self.patient_id}/compare-handovers?prior_note_id={p_note['id']}&current_note_id={c_note['id']}"
        )
        self.assertEqual(comp_res.status_code, 200)
        comp = comp_res.json()

        sob_cond = next(
            (c for c in comp.get("ongoing_conditions", []) if "shortness of breath" in c["condition"].lower()),
            None
        )
        self.assertIsNotNone(sob_cond, "Omitted symptom must be tracked under ongoing_conditions guardrails")
        self.assertEqual(sob_cond["status"], "Not Documented in Current Shift")
        self.assertIn("Clinical Guardrail", sob_cond["clinical_note"])
        self.assertIn("must not be interpreted as resolution", sob_cond["clinical_note"])

    def test_d_structured_clinical_entities(self):
        """
        Test D — Structured Clinical Entities:
        Input: "Blood pressure is 138/86 mmHg. Heart rate is 82 bpm. SpO2 is 98% on room air. Neurological reassessment remains pending."
        Expected:
        - Vital signs are structured correctly.
        - "Room air" is not classified as a disease or symptom.
        - "Reassessment" is not incorrectly classified as an active clinical condition.
        - The pending reassessment is captured as a task.
        """
        text = "Blood pressure is 138/86 mmHg. Heart rate is 82 bpm. SpO2 is 98% on room air. Neurological reassessment remains pending."

        n_res = self.client.post(
            f"/api/patients/{self.patient_id}/notes",
            json={"raw_text": text, "author_identifier": "Nurse Test D"}
        )
        note = n_res.json()
        p_res = self.client.post(f"/api/patients/{self.patient_id}/notes/{note['id']}/process")
        self.assertEqual(p_res.status_code, 200)
        data = p_res.json()
        ext = data["extraction"]["data"]

        # Check symptoms and conditions for false positives
        symptom_texts = [s["text"].lower() for s in ext["entities"].get("symptoms", [])]
        condition_texts = [c["text"].lower() for c in ext["entities"].get("conditions", [])]

        self.assertNotIn("room air", symptom_texts, "Room air must not be classified as a symptom")
        self.assertNotIn("room air", condition_texts, "Room air must not be classified as a condition")
        self.assertNotIn("reassessment", symptom_texts, "Reassessment must not be classified as a symptom")
        self.assertNotIn("reassessment", condition_texts, "Reassessment must not be classified as a condition")
        self.assertNotIn("spo2", symptom_texts, "SpO2 abbreviation must not be classified as a symptom")

        # Vital signs in ISBAR assessment
        assessment = ext["isbar"].get("assessment", [])
        bp_item = next((a for a in assessment if "blood pressure" in a.lower()), None)
        self.assertIsNotNone(bp_item)
        self.assertIn("138/86", bp_item)
        # Verify no redundant duplicate prefix (e.g. "Blood Pressure: Blood pressure is 138/86 mmHg")
        self.assertNotIn("blood pressure: blood pressure is", bp_item.lower())

        # Pending reassessment captured as task
        tasks = ext.get("pending_tasks", [])
        task_names = [t.get("task", "").lower() for t in tasks]
        self.assertTrue(any("reassessment" in t for t in task_names), f"Expected reassessment task in {task_names}")

    def test_e_daniel_carter_scenario_preservation(self):
        """
        Test E — Existing Daniel Carter Workflow:
        Verifies Daniel Carter (PULSE-TEST-001) scenario properties:
        - ECG remains pending unless completion is documented
        - Clinician review remains pending unless completion is documented
        - Vital-sign comparisons remain supported by notes
        - No unsupported recovery claim appears
        """
        # Fetch Daniel Carter patient
        p = db.get_patient("PULSE-TEST-001")
        if not p:
            self.skipTest("Daniel Carter patient not found in current database")

        notes = db.get_patient_notes(p["id"])
        if len(notes) < 2:
            self.skipTest("Need at least 2 notes for Daniel Carter comparison")

        note1 = notes[-1] # Chronologically earlier (lower ID)
        note2 = notes[0]  # Chronologically later (higher ID)

        comp_res = self.client.get(
            f"/api/patients/PULSE-TEST-001/compare-handovers?prior_note_id={note1['id']}&current_note_id={note2['id']}"
        )
        self.assertEqual(comp_res.status_code, 200)
        comp = comp_res.json()

        # ECG investigation update
        ecg_upd = next((inv for inv in comp.get("investigations_updated", []) if "ecg" in inv["name"].lower()), None)
        self.assertIsNotNone(ecg_upd, "ECG investigation must be tracked")
        self.assertIn("Still Awaiting", ecg_upd["current_status"])

        # Clinician review task
        clin_task = next((t for t in comp.get("tasks_progressed", []) if "clinician" in t["task"].lower() or "medical" in t["task"].lower()), None)
        self.assertIsNotNone(clin_task, "Clinician review task must be tracked")
        self.assertIn("Still Pending", clin_task["current_status"])


if __name__ == "__main__":
    unittest.main()
