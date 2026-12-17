import React, { useState } from 'react';
import { casesApi } from '../api';

interface NaranjoQuestion {
  id: number;
  text: string;
  yesScore: number;
  noScore: number;
  unknownScore: number;
}

const naranjoQuestions: NaranjoQuestion[] = [
  { id: 1, text: 'Are there previous conclusive reports on this reaction?', yesScore: 1, noScore: 0, unknownScore: 0 },
  { id: 2, text: 'Did the adverse event appear after the suspected drug was given?', yesScore: 2, noScore: -1, unknownScore: 0 },
  { id: 3, text: 'Did the adverse reaction improve when the drug was discontinued or a specific antagonist was given?', yesScore: 1, noScore: 0, unknownScore: 0 },
  { id: 4, text: 'Did the adverse reaction reappear when the drug was re-administered?', yesScore: 2, noScore: -1, unknownScore: 0 },
  { id: 5, text: 'Are there alternative causes that could have caused the reaction?', yesScore: -1, noScore: 2, unknownScore: 0 },
  { id: 6, text: 'Did the reaction reappear when a placebo was given?', yesScore: -1, noScore: 1, unknownScore: 0 },
  { id: 7, text: 'Was the drug detected in the blood (or other fluids) in concentrations known to be toxic?', yesScore: 1, noScore: 0, unknownScore: 0 },
  { id: 8, text: 'Was the reaction more severe when the dose was increased, or less severe when the dose was decreased?', yesScore: 1, noScore: 0, unknownScore: 0 },
  { id: 9, text: 'Did the patient have a similar reaction to the same or similar drugs in any previous exposure?', yesScore: 1, noScore: 0, unknownScore: 0 },
  { id: 10, text: 'Was the adverse event confirmed by any objective evidence?', yesScore: 1, noScore: 0, unknownScore: 0 },
];

const whoUmcCategories = [
  { value: 'certain', label: 'Certain', color: 'bg-red-100 text-red-800', description: 'Plausible time relationship, cannot be explained by disease or other drugs, rechallenge positive, event definitive pharmacologically/phenomenologically' },
  { value: 'probable', label: 'Probable/Likely', color: 'bg-orange-100 text-orange-800', description: 'Reasonable time relationship, unlikely attributed to disease or other drugs, clinically reasonable response on withdrawal' },
  { value: 'possible', label: 'Possible', color: 'bg-yellow-100 text-yellow-800', description: 'Reasonable time relationship, could also be explained by disease or other drugs, information on withdrawal may be lacking or unclear' },
  { value: 'unlikely', label: 'Unlikely', color: 'bg-green-100 text-green-800', description: 'Improbable temporal relationship, disease or other drugs provide plausible explanations' },
  { value: 'conditional', label: 'Conditional/Unclassified', color: 'bg-blue-100 text-blue-800', description: 'Event reported, more data needed for proper assessment, additional data being examined' },
  { value: 'unassessable', label: 'Unassessable/Unclassifiable', color: 'bg-gray-100 text-gray-800', description: 'Report suggesting an adverse reaction, cannot be judged because information is insufficient or contradictory' },
];

export default function CausalityWorksheet() {
  const [caseId, setCaseId] = useState('');
  const [drugName, setDrugName] = useState('');
  const [eventName, setEventName] = useState('');
  const [answers, setAnswers] = useState<Record<number, string>>(
    Object.fromEntries(naranjoQuestions.map(q => [q.id, 'unknown']))
  );
  const [whoCategory, setWhoCategory] = useState('');
  const [notes, setNotes] = useState('');
  const [result, setResult] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(false);
  const [aiAssessing, setAiAssessing] = useState(false);

  const calculateNaranjoScore = (): number => {
    return naranjoQuestions.reduce((score, q) => {
      const answer = answers[q.id];
      if (answer === 'yes') return score + q.yesScore;
      if (answer === 'no') return score + q.noScore;
      return score + q.unknownScore;
    }, 0);
  };

  const getNaranjoCategory = (score: number): { label: string; color: string } => {
    if (score >= 9) return { label: 'Definite', color: 'text-red-700 bg-red-100' };
    if (score >= 5) return { label: 'Probable', color: 'text-orange-700 bg-orange-100' };
    if (score >= 1) return { label: 'Possible', color: 'text-yellow-700 bg-yellow-100' };
    return { label: 'Doubtful', color: 'text-green-700 bg-green-100' };
  };

  const handleAIAssess = async () => {
    if (!caseId) return;
    setAiAssessing(true);
    try {
      const res = await casesApi.process({
        case_id: caseId,
        tasks: ['causality_assessment'],
        drug_name: drugName,
        event_name: eventName,
      });
      if (res.data?.causality) {
        setResult(res.data.causality);
      }
    } catch (err) {
      console.error('AI assessment failed:', err);
    }
    setAiAssessing(false);
  };

  const handleSubmit = async () => {
    setLoading(true);
    const naranjoScore = calculateNaranjoScore();
    const naranjoResult = getNaranjoCategory(naranjoScore);
    const assessment = {
      case_id: caseId,
      drug_name: drugName,
      event_name: eventName,
      naranjo_score: naranjoScore,
      naranjo_category: naranjoResult.label.toLowerCase(),
      who_umc_category: whoCategory,
      naranjo_answers: answers,
      assessor_notes: notes,
    };
    setResult(assessment);
    setLoading(false);
  };

  const naranjoScore = calculateNaranjoScore();
  const naranjoResult = getNaranjoCategory(naranjoScore);

  return (
    <div>
      <h2 className="text-2xl font-bold text-gray-800 mb-6">Causality Assessment Worksheet</h2>

      <div className="grid grid-cols-3 gap-6 mb-6">
        <div className="bg-white rounded-xl shadow-sm border p-6">
          <h3 className="text-sm font-semibold text-gray-700 mb-3">Case Information</h3>
          <div className="space-y-3">
            <div>
              <label className="block text-xs font-medium text-gray-500 mb-1">Case ID</label>
              <input type="text" value={caseId} onChange={(e) => setCaseId(e.target.value)}
                className="w-full px-3 py-2 border rounded-lg text-sm" placeholder="Enter case ID" />
            </div>
            <div>
              <label className="block text-xs font-medium text-gray-500 mb-1">Suspect Drug</label>
              <input type="text" value={drugName} onChange={(e) => setDrugName(e.target.value)}
                className="w-full px-3 py-2 border rounded-lg text-sm" placeholder="Drug name" />
            </div>
            <div>
              <label className="block text-xs font-medium text-gray-500 mb-1">Adverse Event</label>
              <input type="text" value={eventName} onChange={(e) => setEventName(e.target.value)}
                className="w-full px-3 py-2 border rounded-lg text-sm" placeholder="Event description" />
            </div>
            <button onClick={handleAIAssess} disabled={!caseId || aiAssessing}
              className="w-full px-3 py-2 bg-purple-600 text-white rounded-lg hover:bg-purple-700 disabled:opacity-50 text-sm font-medium">
              {aiAssessing ? 'AI Assessing...' : 'AI Auto-Assess'}
            </button>
          </div>
        </div>

        <div className="bg-white rounded-xl shadow-sm border p-6">
          <h3 className="text-sm font-semibold text-gray-700 mb-3">Naranjo Score</h3>
          <div className="text-center">
            <div className="text-5xl font-bold text-gray-800 mb-2">{naranjoScore}</div>
            <span className={`inline-block px-3 py-1 rounded-full text-sm font-medium ${naranjoResult.color}`}>
              {naranjoResult.label}
            </span>
          </div>
          <div className="mt-4 text-xs text-gray-500 space-y-1">
            <div className="flex justify-between"><span>Definite</span><span>&gt;= 9</span></div>
            <div className="flex justify-between"><span>Probable</span><span>5 - 8</span></div>
            <div className="flex justify-between"><span>Possible</span><span>1 - 4</span></div>
            <div className="flex justify-between"><span>Doubtful</span><span>&lt;= 0</span></div>
          </div>
        </div>

        <div className="bg-white rounded-xl shadow-sm border p-6">
          <h3 className="text-sm font-semibold text-gray-700 mb-3">WHO-UMC Category</h3>
          <div className="space-y-2">
            {whoUmcCategories.map((cat) => (
              <label key={cat.value} className={`flex items-center p-2 rounded-lg cursor-pointer transition-colors ${whoCategory === cat.value ? cat.color : 'hover:bg-gray-50'}`}>
                <input type="radio" name="who_umc" value={cat.value}
                  checked={whoCategory === cat.value}
                  onChange={(e) => setWhoCategory(e.target.value)}
                  className="mr-2" />
                <div>
                  <div className="text-sm font-medium">{cat.label}</div>
                  <div className="text-xs text-gray-400 leading-tight">{cat.description.substring(0, 60)}...</div>
                </div>
              </label>
            ))}
          </div>
        </div>
      </div>

      <div className="bg-white rounded-xl shadow-sm border p-6 mb-6">
        <h3 className="text-lg font-semibold text-gray-800 mb-4">Naranjo Algorithm Questionnaire</h3>
        <div className="space-y-4">
          {naranjoQuestions.map((q) => (
            <div key={q.id} className="flex items-center justify-between p-3 bg-gray-50 rounded-lg">
              <div className="flex-1 pr-4">
                <span className="text-sm font-medium text-gray-500 mr-2">Q{q.id}.</span>
                <span className="text-sm text-gray-800">{q.text}</span>
              </div>
              <div className="flex gap-2 flex-shrink-0">
                {(['yes', 'no', 'unknown'] as const).map((val) => (
                  <button key={val} onClick={() => setAnswers({ ...answers, [q.id]: val })}
                    className={`px-3 py-1 rounded text-xs font-medium transition-colors ${
                      answers[q.id] === val
                        ? val === 'yes' ? 'bg-green-500 text-white' : val === 'no' ? 'bg-red-500 text-white' : 'bg-gray-500 text-white'
                        : 'bg-white border text-gray-600 hover:bg-gray-100'
                    }`}>
                    {val === 'yes' ? `Yes (+${q.yesScore})` : val === 'no' ? `No (${q.noScore >= 0 ? '+' : ''}${q.noScore})` : 'Unknown (0)'}
                  </button>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="bg-white rounded-xl shadow-sm border p-6 mb-6">
        <h3 className="text-sm font-semibold text-gray-700 mb-2">Assessor Notes</h3>
        <textarea value={notes} onChange={(e) => setNotes(e.target.value)}
          className="w-full px-3 py-2 border rounded-lg h-24 text-sm" placeholder="Additional clinical notes, reasoning, or observations..." />
      </div>

      <div className="flex gap-3">
        <button onClick={handleSubmit} disabled={loading || !drugName || !eventName}
          className="px-6 py-2 bg-pv-600 text-white rounded-lg hover:bg-pv-700 disabled:opacity-50 font-medium">
          {loading ? 'Saving...' : 'Save Assessment'}
        </button>
        <button onClick={() => {
          setAnswers(Object.fromEntries(naranjoQuestions.map(q => [q.id, 'unknown'])));
          setWhoCategory('');
          setNotes('');
          setResult(null);
        }} className="px-6 py-2 bg-gray-200 text-gray-700 rounded-lg hover:bg-gray-300 font-medium">
          Reset
        </button>
      </div>

      {result && (
        <div className="mt-6 bg-green-50 border border-green-200 rounded-xl p-6">
          <h3 className="text-lg font-semibold text-green-800 mb-3">Assessment Result</h3>
          <pre className="text-sm text-green-700 whitespace-pre-wrap">{JSON.stringify(result, null, 2)}</pre>
        </div>
      )}
    </div>
  );
}
