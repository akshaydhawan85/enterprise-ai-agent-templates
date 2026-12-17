import React, { useState, useEffect } from 'react';
import { useParams } from 'react-router-dom';
import { casesApi } from '../api';

interface TimelineEvent { date: string; type: string; label: string; detail: string; color: string; }

export default function CaseTimeline() {
  const { id } = useParams<{ id: string }>();
  const [caseData, setCaseData] = useState<Record<string, unknown> | null>(null);
  const [events, setEvents] = useState<TimelineEvent[]>([]);

  useEffect(() => {
    if (id) loadCase(id);
  }, [id]);

  const loadCase = async (caseId: string) => {
    try {
      const res = await casesApi.get(caseId);
      setCaseData(res.data);
      buildTimeline(res.data);
    } catch { setCaseData(null); }
  };

  const buildTimeline = (data: Record<string, unknown>) => {
    const tl: TimelineEvent[] = [];
    const drugs = (data.drugs || []) as Array<Record<string, unknown>>;
    const aes = (data.events || []) as Array<Record<string, unknown>>;

    drugs.forEach((d) => {
      if (d.start_date) tl.push({ date: d.start_date as string, type: 'drug_start', label: `Started ${d.drug_name}`, detail: `${d.dose || ''} ${d.route || ''}`, color: 'bg-blue-500' });
      if (d.end_date) tl.push({ date: d.end_date as string, type: 'drug_end', label: `Stopped ${d.drug_name}`, detail: `Action: ${d.action_taken || 'unknown'}`, color: 'bg-blue-300' });
    });

    aes.forEach((e) => {
      if (e.onset_date) tl.push({ date: e.onset_date as string, type: 'event_onset', label: (e.meddra_pt || e.description) as string, detail: `Outcome: ${e.outcome || 'unknown'}`, color: e.is_serious ? 'bg-red-500' : 'bg-yellow-500' });
      if (e.resolution_date) tl.push({ date: e.resolution_date as string, type: 'event_resolved', label: `Resolved: ${(e.meddra_pt || e.description) as string}`, detail: '', color: 'bg-green-500' });
    });

    if (data.receipt_date) tl.push({ date: data.receipt_date as string, type: 'receipt', label: 'Case Received', detail: `Case #${data.case_number}`, color: 'bg-gray-500' });

    tl.sort((a, b) => new Date(a.date).getTime() - new Date(b.date).getTime());
    setEvents(tl);
  };

  return (
    <div>
      <h2 className="text-2xl font-bold text-gray-800 mb-6">Case Timeline</h2>
      {!caseData ? (
        <div className="bg-white rounded-xl shadow-sm border p-8 text-center">
          <p className="text-gray-500">Select a case to view its timeline, or enter a case ID in the URL.</p>
        </div>
      ) : (
        <div className="bg-white rounded-xl shadow-sm border p-6">
          <h3 className="text-lg font-semibold mb-4">
            {(caseData.case_number as string) || 'Case'} - Drug Exposure & Adverse Event Timeline
          </h3>
          <div className="relative">
            <div className="absolute left-6 top-0 bottom-0 w-0.5 bg-gray-200" />
            {events.length === 0 ? (
              <p className="ml-12 text-gray-400">No timeline events available.</p>
            ) : events.map((evt, idx) => (
              <div key={idx} className="relative flex items-start mb-6 ml-2">
                <div className={`w-3 h-3 rounded-full ${evt.color} ring-4 ring-white z-10 mt-1.5 flex-shrink-0`} style={{ marginLeft: '18px' }} />
                <div className="ml-6">
                  <div className="text-xs text-gray-400">{new Date(evt.date).toLocaleDateString('en-US', { year: 'numeric', month: 'short', day: 'numeric' })}</div>
                  <div className="font-medium text-gray-800">{evt.label}</div>
                  {evt.detail && <div className="text-sm text-gray-500">{evt.detail}</div>}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
