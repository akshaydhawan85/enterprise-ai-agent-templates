import { useState } from 'react';

interface CDIAlert {
  id: string; encounterNumber: string; queryType: string; priority: string;
  condition: string; question: string; status: string; impact: string;
}

const SAMPLE_ALERTS: CDIAlert[] = [
  { id: '1', encounterNumber: 'ENC-2024-001', queryType: 'specificity', priority: 'high',
    condition: 'Heart Failure Type', question: 'Can the type of heart failure be specified (systolic vs diastolic)?',
    status: 'pending', impact: 'CC to MCC upgrade potential; DRG weight increase' },
  { id: '2', encounterNumber: 'ENC-2024-002', queryType: 'specificity', priority: 'high',
    condition: 'Pneumonia Organism', question: 'Can the causative organism be identified from culture results?',
    status: 'pending', impact: 'Specificity improvement; may affect DRG weight' },
  { id: '3', encounterNumber: 'ENC-2024-003', queryType: 'clinical_validation', priority: 'medium',
    condition: 'Acute Kidney Injury', question: 'Clinical indicators suggest possible AKI - can this be confirmed?',
    status: 'pending', impact: 'MCC capture opportunity' },
  { id: '4', encounterNumber: 'ENC-2024-004', queryType: 'specificity', priority: 'low',
    condition: 'Diabetes Complications', question: 'Does the patient have diabetic complications (nephropathy, retinopathy)?',
    status: 'resolved', impact: 'CC capture for specificity' },
];

export default function CDIAlerts() {
  const [alerts, setAlerts] = useState(SAMPLE_ALERTS);
  const [filter, setFilter] = useState<string>('');

  const filtered = alerts.filter((a) => !filter || a.status === filter);
  const pendingCount = alerts.filter((a) => a.status === 'pending').length;

  const resolve = (id: string) => {
    setAlerts((prev) => prev.map((a) => a.id === id ? { ...a, status: 'resolved' } : a));
  };

  const priorityColor = (p: string) => p === 'high' ? 'text-danger-700 bg-danger-50' : p === 'medium' ? 'text-warning-700 bg-warning-50' : 'text-success-700 bg-success-50';

  return (
    <div className="space-y-4">
      <div className="bg-white rounded-xl border border-gray-200 p-4 flex items-center justify-between">
        <div>
          <h2 className="font-semibold text-gray-800">CDI Query Alerts</h2>
          <p className="text-sm text-gray-500">{pendingCount} pending queries requiring physician response</p>
        </div>
        <select value={filter} onChange={(e) => setFilter(e.target.value)} className="px-3 py-1.5 border border-gray-300 rounded-lg text-sm">
          <option value="">All statuses</option>
          <option value="pending">Pending</option>
          <option value="resolved">Resolved</option>
        </select>
      </div>

      <div className="space-y-3">
        {filtered.map((alert) => (
          <div key={alert.id} className={`bg-white rounded-xl border ${alert.status === 'pending' ? 'border-warning-200' : 'border-gray-200'} p-5`}>
            <div className="flex items-start justify-between">
              <div className="flex items-center gap-3">
                <span className={`text-xs px-2 py-0.5 rounded-full font-bold ${priorityColor(alert.priority)}`}>{alert.priority}</span>
                <span className="text-xs bg-gray-100 text-gray-600 px-2 py-0.5 rounded-full capitalize">{alert.queryType.replace('_', ' ')}</span>
                <span className="text-sm font-medium text-gray-700">{alert.encounterNumber}</span>
              </div>
              <span className={`text-xs px-2 py-0.5 rounded-full ${alert.status === 'pending' ? 'bg-warning-50 text-warning-700' : 'bg-success-50 text-success-700'}`}>
                {alert.status}
              </span>
            </div>
            <h4 className="mt-3 font-medium text-gray-800">{alert.condition}</h4>
            <p className="mt-1 text-sm text-gray-600">{alert.question}</p>
            <div className="mt-2 text-xs text-gray-500">Impact: {alert.impact}</div>
            {alert.status === 'pending' && (
              <div className="mt-3 flex gap-2">
                <button onClick={() => resolve(alert.id)} className="px-3 py-1.5 text-xs bg-primary-600 text-white rounded-lg hover:bg-primary-700">Mark Resolved</button>
                <button className="px-3 py-1.5 text-xs border border-gray-300 rounded-lg hover:bg-gray-50">Send to Physician</button>
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
