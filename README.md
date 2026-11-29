# Hospital ER Triage System

A Python + Flask web application for an academic Data Structures and Algorithms project.

## Rubric alignment
- **Primary non-linear data structures:** custom array-backed binary **MaxHeap** for priority triage and custom **HashTable** with separate chaining for patient ID lookup.
- **Custom implementation:** heap insertion/removal/heapify and hash indexing/chaining/resizing are implemented in `app.py`; Python dictionaries are not used to store patient records.
- **CRUD:** create patient, read/search by ID and view priority queue, update patient, delete patient.
- **Persistence:** records load from and save to `patients.json` (created on first successful add).
- **Error handling:** validates required fields, numeric age/severity, ranges, duplicate IDs, missing records, empty queue, and malformed JSON at startup.
- **Frontend/backend:** responsive HTML/CSS/JavaScript frontend calls Flask JSON API endpoints.

## Requirements
- Python 3.9+
- Flask

## Run
1. Extract the ZIP.
2. Open a terminal in the project folder.
3. Install Flask: `python -m pip install -r requirements.txt`
4. Start: `python app.py`
5. Open `http://127.0.0.1:5000` in your browser.

## Data structure behavior
- Severity is from **1 (least urgent) to 5 (most urgent)**.
- The max heap serves the highest severity first. For equal severity, earlier arrival is served first.
- The hash table maps patient ID to patient record; lookup is O(1) average case.
- Heap insertion/removal is O(log n); viewing all patients in priority order is O(n log n) in this implementation.

## API
- `GET /api/patients` — list priority queue and count
- `GET /api/patients/<patient_id>` — lookup
- `POST /api/patients` — create; JSON body: `patient_id`, `name`, `age`, `condition`, `severity`
- `PUT /api/patients/<patient_id>` — update
- `DELETE /api/patients/<patient_id>` — delete
- `POST /api/next` — admit and remove next patient from waiting queue

## Important
This is an academic demonstration, not a clinically validated triage tool. Real emergency triage must be performed by qualified healthcare professionals using approved protocols. Do not enter real patient information; use fictional sample records only.
