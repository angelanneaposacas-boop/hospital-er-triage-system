"""
Hospital ER Triage System - Flask backend
Custom data structures:
  * MaxHeap: array-backed binary max heap for severity-based triage.
  * HashTable: separate-chaining hash table for O(1) average patient-ID lookup.
Persistence: JSON file.
Educational/demo application only; do not use for real clinical decisions.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Optional, Any
from pathlib import Path
import json
import threading
from flask import Flask, jsonify, render_template, request

DATA_FILE = Path(__file__).with_name("patients.json")
LOCK = threading.RLock()


@dataclass
class Patient:
    patient_id: str
    name: str
    age: int
    condition: str
    severity: int  # 1 = least urgent, 5 = most urgent
    arrival_order: int

    def to_dict(self):
        return asdict(self)


class HashTable:
    """Custom hash table using separate chaining (no dict for patient storage)."""

    def __init__(self, capacity: int = 17):
        self.capacity = capacity
        self.buckets: list[list[list[Any]]] = [[] for _ in range(capacity)]
        self.size = 0

    def _index(self, key: str) -> int:
        # Polynomial rolling hash
        value = 0
        for char in key:
            value = (value * 31 + ord(char)) % self.capacity
        return value

    def _resize(self):
        old = self.buckets
        self.capacity = self.capacity * 2 + 1
        self.buckets = [[] for _ in range(self.capacity)]
        old_size = self.size
        self.size = 0
        for bucket in old:
            for key, value in bucket:
                self.insert(key, value)
        self.size = old_size

    def insert(self, key: str, value: Patient):
        index = self._index(key)
        bucket = self.buckets[index]
        for entry in bucket:
            if entry[0] == key:
                entry[1] = value
                return
        bucket.append([key, value])
        self.size += 1
        if self.size / self.capacity > 0.75:
            self._resize()

    def get(self, key: str) -> Optional[Patient]:
        for entry in self.buckets[self._index(key)]:
            if entry[0] == key:
                return entry[1]
        return None

    def delete(self, key: str) -> Optional[Patient]:
        bucket = self.buckets[self._index(key)]
        for i, entry in enumerate(bucket):
            if entry[0] == key:
                removed = bucket.pop(i)[1]
                self.size -= 1
                return removed
        return None

    def values(self):
        result = []
        for bucket in self.buckets:
            for entry in bucket:
                result.append(entry[1])
        return result


class MaxHeap:
    """Custom binary max heap; higher severity wins, older arrival breaks ties."""

    def __init__(self):
        self.data: list[Patient] = []

    @staticmethod
    def _higher(a: Patient, b: Patient) -> bool:
        if a.severity != b.severity:
            return a.severity > b.severity
        return a.arrival_order < b.arrival_order

    def _swap(self, i, j):
        self.data[i], self.data[j] = self.data[j], self.data[i]

    def _sift_up(self, index):
        while index > 0:
            parent = (index - 1) // 2
            if not self._higher(self.data[index], self.data[parent]):
                break
            self._swap(index, parent)
            index = parent

    def _sift_down(self, index):
        n = len(self.data)
        while True:
            left, right = 2 * index + 1, 2 * index + 2
            best = index
            if left < n and self._higher(self.data[left], self.data[best]):
                best = left
            if right < n and self._higher(self.data[right], self.data[best]):
                best = right
            if best == index:
                break
            self._swap(index, best)
            index = best

    def push(self, patient: Patient):
        self.data.append(patient)
        self._sift_up(len(self.data) - 1)

    def pop(self) -> Optional[Patient]:
        if not self.data:
            return None
        if len(self.data) == 1:
            return self.data.pop()
        top = self.data[0]
        self.data[0] = self.data.pop()
        self._sift_down(0)
        return top

    def peek(self) -> Optional[Patient]:
        return self.data[0] if self.data else None

    def rebuild(self, patients):
        self.data = []
        for patient in patients:
            self.push(patient)

    def ordered(self):
        # Return a sorted view without mutating the live heap.
        copy = MaxHeap()
        copy.data = self.data.copy()
        result = []
        while copy.data:
            result.append(copy.pop())
        return result


class TriageSystem:
    def __init__(self):
        self.records = HashTable()
        self.queue = MaxHeap()
        self.next_order = 1
        self.load()

    def save(self):
        records = [p.to_dict() for p in self.records.values()]
        temp = DATA_FILE.with_suffix(".tmp")
        temp.write_text(json.dumps(records, indent=2), encoding="utf-8")
        temp.replace(DATA_FILE)

    def load(self):
        if not DATA_FILE.exists():
            return
        try:
            raw = json.loads(DATA_FILE.read_text(encoding="utf-8"))
            patients = []
            for item in raw:
                p = Patient(
                    patient_id=str(item["patient_id"]),
                    name=str(item["name"]),
                    age=int(item["age"]),
                    condition=str(item["condition"]),
                    severity=int(item["severity"]),
                    arrival_order=int(item["arrival_order"]),
                )
                patients.append(p)
                self.records.insert(p.patient_id, p)
                self.next_order = max(self.next_order, p.arrival_order + 1)
            self.queue.rebuild(patients)
        except (json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            raise RuntimeError(f"Could not load patients.json: {exc}") from exc

    def add(self, payload):
        patient_id = str(payload.get("patient_id", "")).strip()
        name = str(payload.get("name", "")).strip()
        condition = str(payload.get("condition", "")).strip()
        if not patient_id or not name or not condition:
            raise ValueError("Patient ID, name, and condition are required.")
        if self.records.get(patient_id):
            raise ValueError("A patient with this ID already exists.")
        try:
            age = int(payload.get("age"))
            severity = int(payload.get("severity"))
        except (TypeError, ValueError):
            raise ValueError("Age and severity must be whole numbers.")
        if not 0 <= age <= 120:
            raise ValueError("Age must be between 0 and 120.")
        if not 1 <= severity <= 5:
            raise ValueError("Severity must be from 1 (low) to 5 (critical).")
        patient = Patient(patient_id, name, age, condition,
                          severity, self.next_order)
        self.next_order += 1
        self.records.insert(patient_id, patient)
        self.queue.push(patient)
        self.save()
        return patient

    def update(self, patient_id, payload):
        old = self.records.get(patient_id)
        if not old:
            raise LookupError("Patient ID was not found.")
        name = str(payload.get("name", old.name)).strip()
        condition = str(payload.get("condition", old.condition)).strip()
        if not name or not condition:
            raise ValueError("Name and condition cannot be blank.")
        try:
            age = int(payload.get("age", old.age))
            severity = int(payload.get("severity", old.severity))
        except (TypeError, ValueError):
            raise ValueError("Age and severity must be whole numbers.")
        if not 0 <= age <= 120:
            raise ValueError("Age must be between 0 and 120.")
        if not 1 <= severity <= 5:
            raise ValueError("Severity must be from 1 to 5.")
        updated = Patient(old.patient_id, name, age,
                          condition, severity, old.arrival_order)
        self.records.insert(patient_id, updated)
        self.queue.rebuild(self.records.values())
        self.save()
        return updated

    def delete(self, patient_id):
        removed = self.records.delete(patient_id)
        if not removed:
            raise LookupError("Patient ID was not found.")
        self.queue.rebuild(self.records.values())
        self.save()
        return removed

    def get(self, patient_id):
        patient = self.records.get(patient_id)
        if not patient:
            raise LookupError("Patient ID was not found.")
        return patient

    def all(self):
        return self.queue.ordered()


app = Flask(__name__)
system = TriageSystem()


@app.get("/")
def home():
    return render_template("index.html")


@app.get("/api/patients")
def list_patients():
    with LOCK:
        patients = system.all()
        return jsonify({"patients": [p.to_dict() for p in patients],
                        "count": len(patients),
                        "next_patient": patients[0].to_dict() if patients else None})


@app.get("/api/patients/<patient_id>")
def search_patient(patient_id):
    with LOCK:
        try:
            return jsonify(system.get(patient_id).to_dict())
        except LookupError as exc:
            return jsonify({"error": str(exc)}), 404


@app.post("/api/patients")
def create_patient():
    with LOCK:
        try:
            patient = system.add(request.get_json(silent=True) or {})
            return jsonify(patient.to_dict()), 201
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400


@app.put("/api/patients/<patient_id>")
def update_patient(patient_id):
    with LOCK:
        try:
            patient = system.update(
                patient_id, request.get_json(silent=True) or {})
            return jsonify(patient.to_dict())
        except LookupError as exc:
            return jsonify({"error": str(exc)}), 404
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400


@app.delete("/api/patients/<patient_id>")
def delete_patient(patient_id):
    with LOCK:
        try:
            patient = system.delete(patient_id)
            return jsonify({"message": f"Patient {patient.patient_id} deleted."})
        except LookupError as exc:
            return jsonify({"error": str(exc)}), 404


@app.post("/api/next")
def admit_next():
    """Remove and return the highest-priority patient from the waiting queue."""
    with LOCK:
        patient = system.queue.pop()
        if not patient:
            return jsonify({"error": "There are no patients waiting."}), 404
        system.records.delete(patient.patient_id)
        system.save()
        return jsonify({"admitted": patient.to_dict(),
                        "message": f"{patient.name} has been admitted for treatment."})


@app.errorhandler(500)
def server_error(_error):
    return jsonify({"error": "An unexpected server error occurred."}), 500


if __name__ == "__main__":
    app.run(debug=True)
