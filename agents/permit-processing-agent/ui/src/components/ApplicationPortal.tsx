import { useState } from "react";
import type { PermitType, BuildingSubtype, ZoningDistrict } from "../types";
import { useApplications } from "../hooks/useApplications";

const PERMIT_TYPES: PermitType[] = ["building", "electrical", "plumbing", "mechanical", "grading", "sign", "fence", "pool"];
const BUILDING_SUBTYPES: BuildingSubtype[] = ["new_construction", "addition", "remodel", "demolition", "tenant_improvement", "adu"];
const ZONING_DISTRICTS: ZoningDistrict[] = ["R-1", "R-2", "R-3", "R-4", "C-1", "C-2", "C-3", "M-1", "M-2", "PD", "OS", "MU"];

const STEPS = ["Permit Type", "Property Info", "Project Details", "Documents", "Review & Submit"];

export default function ApplicationPortal() {
  const { applications, loading, create } = useApplications();
  const [step, setStep] = useState(0);
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({
    permit_type: "building" as PermitType,
    building_subtype: "" as BuildingSubtype | "",
    property_address: "",
    parcel_number: "",
    zoning_district: "" as ZoningDistrict | "",
    lot_area_sqft: "",
    project_description: "",
    project_valuation: "",
    building_area_sqft: "",
    number_of_stories: "",
    proposed_use: "",
    building_height_ft: "",
  });

  const handleSubmit = async () => {
    await create({
      permit_type: form.permit_type,
      building_subtype: form.building_subtype || undefined,
      property_address: form.property_address,
      parcel_number: form.parcel_number || undefined,
      zoning_district: (form.zoning_district || undefined) as ZoningDistrict | undefined,
      project_description: form.project_description,
      project_valuation: parseFloat(form.project_valuation) || 0,
      building_area_sqft: form.building_area_sqft ? parseFloat(form.building_area_sqft) : undefined,
      number_of_stories: form.number_of_stories ? parseInt(form.number_of_stories) : undefined,
      proposed_use: form.proposed_use || undefined,
    });
    setShowForm(false);
    setStep(0);
  };

  const statusColor: Record<string, string> = {
    draft: "bg-gray-100 text-gray-700",
    submitted: "bg-blue-100 text-blue-700",
    incomplete: "bg-yellow-100 text-yellow-700",
    in_plan_review: "bg-purple-100 text-purple-700",
    corrections_required: "bg-orange-100 text-orange-700",
    approved: "bg-green-100 text-green-700",
    issued: "bg-green-200 text-green-800",
    denied: "bg-red-100 text-red-700",
  };

  if (showForm) {
    return (
      <div>
        <div className="flex items-center justify-between mb-6">
          <h2 className="text-2xl font-bold text-gov-900">New Permit Application</h2>
          <button onClick={() => setShowForm(false)} className="text-sm text-gov-600 hover:text-gov-800">Cancel</button>
        </div>

        {/* Step indicator */}
        <div className="flex gap-2 mb-8">
          {STEPS.map((s, i) => (
            <div key={s} className={`flex-1 text-center py-2 text-xs font-medium rounded ${i === step ? "bg-gov-700 text-white" : i < step ? "bg-gov-200 text-gov-700" : "bg-gray-100 text-gray-400"}`}>
              {s}
            </div>
          ))}
        </div>

        <div className="bg-white rounded-lg shadow p-6 max-w-2xl">
          {step === 0 && (
            <div className="space-y-4">
              <label className="block text-sm font-medium text-gray-700">Permit Type</label>
              <select value={form.permit_type} onChange={(e) => setForm({ ...form, permit_type: e.target.value as PermitType })} className="w-full border rounded p-2">
                {PERMIT_TYPES.map((t) => <option key={t} value={t}>{t.replace("_", " ").toUpperCase()}</option>)}
              </select>
              {form.permit_type === "building" && (
                <>
                  <label className="block text-sm font-medium text-gray-700 mt-4">Building Subtype</label>
                  <select value={form.building_subtype} onChange={(e) => setForm({ ...form, building_subtype: e.target.value as BuildingSubtype })} className="w-full border rounded p-2">
                    <option value="">Select...</option>
                    {BUILDING_SUBTYPES.map((t) => <option key={t} value={t}>{t.replace("_", " ").toUpperCase()}</option>)}
                  </select>
                </>
              )}
            </div>
          )}

          {step === 1 && (
            <div className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-gray-700">Property Address</label>
                <input value={form.property_address} onChange={(e) => setForm({ ...form, property_address: e.target.value })} className="w-full border rounded p-2 mt-1" placeholder="123 Main Street" />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700">Parcel Number</label>
                <input value={form.parcel_number} onChange={(e) => setForm({ ...form, parcel_number: e.target.value })} className="w-full border rounded p-2 mt-1" placeholder="123-456-789" />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700">Zoning District</label>
                <select value={form.zoning_district} onChange={(e) => setForm({ ...form, zoning_district: e.target.value as ZoningDistrict })} className="w-full border rounded p-2 mt-1">
                  <option value="">Select...</option>
                  {ZONING_DISTRICTS.map((z) => <option key={z} value={z}>{z}</option>)}
                </select>
              </div>
            </div>
          )}

          {step === 2 && (
            <div className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-gray-700">Project Description</label>
                <textarea value={form.project_description} onChange={(e) => setForm({ ...form, project_description: e.target.value })} className="w-full border rounded p-2 mt-1" rows={3} placeholder="Describe the scope of work..." />
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700">Project Valuation ($)</label>
                  <input type="number" value={form.project_valuation} onChange={(e) => setForm({ ...form, project_valuation: e.target.value })} className="w-full border rounded p-2 mt-1" />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700">Building Area (sqft)</label>
                  <input type="number" value={form.building_area_sqft} onChange={(e) => setForm({ ...form, building_area_sqft: e.target.value })} className="w-full border rounded p-2 mt-1" />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700">Stories</label>
                  <input type="number" value={form.number_of_stories} onChange={(e) => setForm({ ...form, number_of_stories: e.target.value })} className="w-full border rounded p-2 mt-1" />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700">Proposed Use</label>
                  <input value={form.proposed_use} onChange={(e) => setForm({ ...form, proposed_use: e.target.value })} className="w-full border rounded p-2 mt-1" placeholder="e.g., single_family" />
                </div>
              </div>
            </div>
          )}

          {step === 3 && (
            <div className="space-y-4">
              <p className="text-sm text-gray-600">Upload required documents for your {form.permit_type} permit. Document upload integration would connect to your document management system.</p>
              <div className="border-2 border-dashed border-gray-300 rounded-lg p-8 text-center">
                <p className="text-gray-400">Drag and drop files here or click to browse</p>
                <p className="text-xs text-gray-400 mt-2">Supported formats: PDF, DWG, DXF, JPEG, PNG</p>
              </div>
            </div>
          )}

          {step === 4 && (
            <div className="space-y-4">
              <h3 className="font-medium text-gray-800">Application Summary</h3>
              <dl className="grid grid-cols-2 gap-2 text-sm">
                <dt className="text-gray-500">Permit Type:</dt><dd className="font-medium">{form.permit_type}</dd>
                <dt className="text-gray-500">Address:</dt><dd className="font-medium">{form.property_address}</dd>
                <dt className="text-gray-500">Valuation:</dt><dd className="font-medium">${form.project_valuation || "0"}</dd>
                <dt className="text-gray-500">Description:</dt><dd className="font-medium col-span-2">{form.project_description}</dd>
              </dl>
            </div>
          )}

          <div className="flex justify-between mt-6">
            <button onClick={() => setStep(Math.max(0, step - 1))} disabled={step === 0} className="px-4 py-2 text-sm bg-gray-200 rounded disabled:opacity-50">Previous</button>
            {step < STEPS.length - 1 ? (
              <button onClick={() => setStep(step + 1)} className="px-4 py-2 text-sm bg-gov-700 text-white rounded hover:bg-gov-800">Next</button>
            ) : (
              <button onClick={handleSubmit} className="px-4 py-2 text-sm bg-green-600 text-white rounded hover:bg-green-700">Submit Application</button>
            )}
          </div>
        </div>
      </div>
    );
  }

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-2xl font-bold text-gov-900">Permit Applications</h2>
        <button onClick={() => setShowForm(true)} className="px-4 py-2 bg-gov-700 text-white text-sm rounded hover:bg-gov-800">New Application</button>
      </div>

      {loading ? (
        <p className="text-gray-500">Loading...</p>
      ) : (
        <div className="bg-white rounded-lg shadow overflow-hidden">
          <table className="w-full text-sm">
            <thead className="bg-gov-50 text-gov-700">
              <tr>
                <th className="px-4 py-3 text-left">Application #</th>
                <th className="px-4 py-3 text-left">Type</th>
                <th className="px-4 py-3 text-left">Address</th>
                <th className="px-4 py-3 text-left">Status</th>
                <th className="px-4 py-3 text-left">Valuation</th>
                <th className="px-4 py-3 text-left">Submitted</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {applications.map((app) => (
                <tr key={app.id} className="hover:bg-gray-50">
                  <td className="px-4 py-3 font-mono text-xs">{app.application_number}</td>
                  <td className="px-4 py-3 capitalize">{app.permit_type}</td>
                  <td className="px-4 py-3">{app.property_address}</td>
                  <td className="px-4 py-3">
                    <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${statusColor[app.status] || "bg-gray-100"}`}>
                      {app.status.replace("_", " ")}
                    </span>
                  </td>
                  <td className="px-4 py-3">${app.project_valuation.toLocaleString()}</td>
                  <td className="px-4 py-3 text-gray-500">{app.submitted_at ? new Date(app.submitted_at).toLocaleDateString() : "-"}</td>
                </tr>
              ))}
              {applications.length === 0 && (
                <tr><td colSpan={6} className="px-4 py-8 text-center text-gray-400">No applications found</td></tr>
              )}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
