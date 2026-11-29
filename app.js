const $ = (id) => document.getElementById(id);
let editingId = null;
let toastTimer;

async function api(url, options = {}) {
  const response = await fetch(url, {headers: {'Content-Type':'application/json'}, ...options});
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || 'Request failed.');
  return data;
}
function notify(message) {
  const toast = $('toast'); toast.textContent = message; toast.classList.add('show');
  clearTimeout(toastTimer); toastTimer = setTimeout(() => toast.classList.remove('show'), 2800);
}
function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}
function severityLabel(n) {
  return ({5:'Critical',4:'High',3:'Moderate',2:'Low',1:'Minor'})[n] || 'Unknown';
}
async function refresh() {
  try {
    const data = await api('/api/patients');
    $('count').textContent = data.count;
    $('nextName').textContent = data.next_patient ? data.next_patient.name : '—';
    $('nextSeverity').textContent = data.next_patient ? `Level ${data.next_patient.severity} · ${severityLabel(data.next_patient.severity)}` : 'No patients waiting';
    const rows = $('patientRows');
    if (!data.patients.length) {
      rows.innerHTML = '<tr><td colspan="7" class="empty-cell">No patients in the waiting queue. Add a patient to begin.</td></tr>';
      return;
    }
    rows.innerHTML = data.patients.map((p, index) => `
      <tr>
        <td><span class="severity sev-${p.severity}">#${index+1} · ${p.severity} ${severityLabel(p.severity)}</span></td>
        <td><span class="patient-name">${escapeHtml(p.name)}</span></td>
        <td>${escapeHtml(p.patient_id)}</td><td>${p.age}</td>
        <td>${escapeHtml(p.condition)}</td><td>${p.arrival_order}</td>
        <td><button class="action" onclick="editPatient('${encodeURIComponent(p.patient_id)}')">Edit</button><button class="action delete" onclick="deletePatient('${encodeURIComponent(p.patient_id)}')">Delete</button></td>
      </tr>`).join('');
  } catch (err) { notify(err.message); }
}
$('patientForm').addEventListener('submit', async (event) => {
  event.preventDefault();
  const payload = {patient_id:$('patient_id').value.trim(), name:$('name').value.trim(),
    age:$('age').value, condition:$('condition').value.trim(), severity:$('severity').value};
  try {
    if (editingId) {
      await api(`/api/patients/${encodeURIComponent(editingId)}`, {method:'PUT', body:JSON.stringify(payload)});
      notify('Patient record updated.');
    } else {
      await api('/api/patients', {method:'POST', body:JSON.stringify(payload)});
      notify('Patient added to triage queue.');
    }
    resetForm(); await refresh();
  } catch (err) { notify(err.message); }
});
async function editPatient(encodedId) {
  try {
    const p = await api(`/api/patients/${encodedId}`);
    editingId = p.patient_id;
    $('patient_id').value = p.patient_id; $('patient_id').disabled = true;
    $('name').value = p.name; $('age').value = p.age; $('condition').value = p.condition; $('severity').value = p.severity;
    $('formTitle').textContent = 'Update patient'; $('saveBtn').textContent = 'Save changes';
    $('cancelEdit').classList.remove('hidden'); window.scrollTo({top:0,behavior:'smooth'});
  } catch (err) { notify(err.message); }
}
function resetForm() {
  editingId = null; $('patientForm').reset(); $('patient_id').disabled = false;
  $('severity').value = '3'; $('formTitle').textContent = 'Add a patient';
  $('saveBtn').textContent = 'Add to triage queue'; $('cancelEdit').classList.add('hidden');
}
$('cancelEdit').addEventListener('click', resetForm);
async function deletePatient(encodedId) {
  if (!confirm('Delete this patient record?')) return;
  try { const result = await api(`/api/patients/${encodedId}`, {method:'DELETE'}); notify(result.message); await refresh(); }
  catch (err) { notify(err.message); }
}
$('searchForm').addEventListener('submit', async (event) => {
  event.preventDefault(); const id = $('searchId').value.trim();
  if (!id) { notify('Enter a patient ID to search.'); return; }
  const result = $('searchResult'); result.classList.remove('empty');
  try {
    const p = await api(`/api/patients/${encodeURIComponent(id)}`);
    result.innerHTML = `<div class="result-grid">
      <div><b>PATIENT NAME</b>${escapeHtml(p.name)}</div><div><b>PATIENT ID</b>${escapeHtml(p.patient_id)}</div>
      <div><b>AGE</b>${p.age}</div><div><b>SEVERITY</b>${p.severity} — ${severityLabel(p.severity)}</div>
      <div style="grid-column:1/-1"><b>CONDITION</b>${escapeHtml(p.condition)}</div></div>`;
  } catch (err) { result.textContent = err.message; }
});
$('admitBtn').addEventListener('click', async () => {
  if (!confirm('Admit the highest-priority patient now? This removes them from the waiting queue.')) return;
  try { const result = await api('/api/next', {method:'POST'}); notify(result.message); await refresh(); }
  catch (err) { notify(err.message); }
});
$('refreshBtn').addEventListener('click', refresh);
refresh();
