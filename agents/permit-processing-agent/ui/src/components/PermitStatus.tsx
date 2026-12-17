import { useState } from "react";

interface StatusResult {
  application_number: string;
  permit_type: string;
  status: string;
  property_address: string;
  submitted_at: string;
  last_update: string;
  next_step: string;
}

export default function PermitStatus() {
  const [searchQuery, setSearchQuery] = useState("");
  const [result, setResult] = useState<StatusResult | null>(null);
  const [searched, setSearched] = useState(false);

  const handleSearch = () => {
    setSearched(true);
    // In production, this would call the API
    if (searchQuery.startsWith("BP-")) {
      setResult({
        application_number: searchQuery,
        permit_type: "Building",
        status: "In Plan Review",
        property_address: "123 Main Street, Anytown, CA 90210",
        submitted_at: "2024-01-15",
        last_update: "2024-01-20",
        next_step: "Structural review in progress. Estimated completion: 5 business days.",
      });
    } else {
      setResult(null);
    }
  };

  return (
    <div>
      <h2 className="text-2xl font-bold text-gov-900 mb-6">Permit Status Lookup</h2>

      <div className="max-w-2xl mx-auto">
        <div className="bg-white rounded-lg shadow p-6 mb-6">
          <p className="text-sm text-gray-600 mb-4">
            Enter your permit application number or property address to check the current status
            of your application.
          </p>
          <div className="flex gap-3">
            <input
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && handleSearch()}
              placeholder="e.g., BP-2024-00123 or 123 Main St"
              className="flex-1 border rounded p-2 text-sm"
            />
            <button onClick={handleSearch} className="px-6 py-2 bg-gov-700 text-white text-sm rounded hover:bg-gov-800">
              Search
            </button>
          </div>
        </div>

        {searched && (
          result ? (
            <div className="bg-white rounded-lg shadow p-6">
              <div className="flex justify-between items-start mb-4">
                <div>
                  <h3 className="text-lg font-bold text-gov-800">{result.application_number}</h3>
                  <p className="text-sm text-gray-500">{result.permit_type} Permit</p>
                </div>
                <span className="px-3 py-1 bg-purple-100 text-purple-700 rounded-full text-sm font-medium">
                  {result.status}
                </span>
              </div>

              <dl className="grid grid-cols-2 gap-4 text-sm">
                <div>
                  <dt className="text-gray-500">Property Address</dt>
                  <dd className="font-medium mt-0.5">{result.property_address}</dd>
                </div>
                <div>
                  <dt className="text-gray-500">Submitted</dt>
                  <dd className="font-medium mt-0.5">{result.submitted_at}</dd>
                </div>
                <div>
                  <dt className="text-gray-500">Last Update</dt>
                  <dd className="font-medium mt-0.5">{result.last_update}</dd>
                </div>
                <div>
                  <dt className="text-gray-500">Next Step</dt>
                  <dd className="font-medium mt-0.5">{result.next_step}</dd>
                </div>
              </dl>
            </div>
          ) : (
            <div className="bg-white rounded-lg shadow p-8 text-center">
              <p className="text-gray-500">No application found matching "{searchQuery}"</p>
              <p className="text-sm text-gray-400 mt-2">Please verify your application number and try again.</p>
            </div>
          )
        )}
      </div>
    </div>
  );
}
