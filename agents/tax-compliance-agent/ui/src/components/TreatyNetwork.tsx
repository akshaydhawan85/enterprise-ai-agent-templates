import { Globe } from "lucide-react";

/* ------------------------------------------------------------------ */
/* 11 bilateral treaties (mirrors backend treaty_network.py)           */
/* ------------------------------------------------------------------ */
interface TreatyRow {
  key: string;
  name: string;
  signed: string;
  inForce: string;
  dividends: string;
  interest: string;
  royalties: string;
  peThreshold: string;
  tiebreaker: string;
}

const TREATIES: TreatyRow[] = [
  { key: "GB-US", name: "US-UK Treaty (2001)", signed: "2001-07-24", inForce: "2003-03-31", dividends: "0%/5%/15%", interest: "0%", royalties: "0%", peThreshold: "12 months (construction)", tiebreaker: "Effective management / mutual agreement" },
  { key: "DE-US", name: "US-Germany Treaty (1989)", signed: "1989-08-29", inForce: "1990-12-21", dividends: "5%/15%", interest: "0%", royalties: "0%", peThreshold: "12 months", tiebreaker: "Effective management" },
  { key: "CA-US", name: "US-Canada Treaty (1980)", signed: "1980-09-26", inForce: "1984-08-16", dividends: "5%/15%", interest: "0%", royalties: "0%", peThreshold: "12m / 183d services", tiebreaker: "Standard OECD" },
  { key: "JP-US", name: "US-Japan Treaty (2003)", signed: "2003-11-06", inForce: "2004-03-30", dividends: "0%/5%/10%", interest: "0%", royalties: "0%", peThreshold: "12m / 183d services", tiebreaker: "Qualified person / competent authority" },
  { key: "SG-US", name: "US-Singapore Treaty (1996)", signed: "1996-11-14", inForce: "1997-01-01", dividends: "5%/15%", interest: "12%", royalties: "5%", peThreshold: "183d construction / services", tiebreaker: "Competent authority" },
  { key: "CN-US", name: "US-China Treaty (1984)", signed: "1984-04-30", inForce: "1986-11-21", dividends: "10%", interest: "10%", royalties: "10%", peThreshold: "6 months", tiebreaker: "Competent authority" },
  { key: "IN-US", name: "US-India Treaty (1989)", signed: "1989-09-12", inForce: "1990-12-18", dividends: "15%/25%", interest: "15%", royalties: "15%", peThreshold: "120d / 90d services", tiebreaker: "Competent authority" },
  { key: "DE-GB", name: "UK-Germany Treaty (2010)", signed: "2010-03-30", inForce: "2010-12-30", dividends: "5%/15%", interest: "0%", royalties: "0%", peThreshold: "12 months", tiebreaker: "Effective management" },
  { key: "GB-SG", name: "UK-Singapore Treaty (1997)", signed: "1997-02-12", inForce: "1997-12-19", dividends: "5%/15%", interest: "5%", royalties: "5%", peThreshold: "Standard", tiebreaker: "Competent authority" },
  { key: "NL-US", name: "US-Netherlands Treaty (1992)", signed: "1992-12-18", inForce: "1994-01-01", dividends: "0%/5%/15%", interest: "0%", royalties: "0%", peThreshold: "Standard", tiebreaker: "Competent authority" },
  { key: "CH-US", name: "US-Switzerland Treaty (1996)", signed: "1996-10-02", inForce: "1998-02-19", dividends: "5%/15%", interest: "0%", royalties: "0%", peThreshold: "Standard", tiebreaker: "Competent authority" },
];

export default function TreatyNetwork() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Treaty Network</h1>
        <p className="mt-1 text-sm text-gray-500">
          11 bilateral tax treaties with WHT rates, PE definitions, and tiebreaker rules.
        </p>
      </div>

      <div className="overflow-hidden rounded-xl border bg-white shadow-sm">
        <div className="flex items-center gap-2 border-b bg-gray-50 px-5 py-3">
          <Globe className="h-4 w-4 text-gray-400" />
          <h2 className="text-sm font-semibold text-gray-700">
            Bilateral Treaty Provisions
          </h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="border-b bg-gray-50 text-xs uppercase tracking-wider text-gray-500">
              <tr>
                <th className="whitespace-nowrap px-4 py-2 text-left">Treaty</th>
                <th className="px-3 py-2 text-left">Signed</th>
                <th className="px-3 py-2 text-left">In Force</th>
                <th className="px-3 py-2 text-left">Dividends WHT</th>
                <th className="px-3 py-2 text-left">Interest WHT</th>
                <th className="px-3 py-2 text-left">Royalties WHT</th>
                <th className="px-3 py-2 text-left">PE Threshold</th>
                <th className="px-3 py-2 text-left">Tiebreaker</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {TREATIES.map((t) => (
                <tr key={t.key} className="transition hover:bg-gray-50">
                  <td className="whitespace-nowrap px-4 py-2.5 font-medium text-gray-900">
                    {t.name}
                  </td>
                  <td className="px-3 py-2.5 text-gray-600">{t.signed}</td>
                  <td className="px-3 py-2.5 text-gray-600">{t.inForce}</td>
                  <td className="px-3 py-2.5">
                    <span className="rounded bg-blue-50 px-2 py-0.5 text-xs font-medium text-blue-700">
                      {t.dividends}
                    </span>
                  </td>
                  <td className="px-3 py-2.5">
                    <span className="rounded bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-700">
                      {t.interest}
                    </span>
                  </td>
                  <td className="px-3 py-2.5">
                    <span className="rounded bg-purple-50 px-2 py-0.5 text-xs font-medium text-purple-700">
                      {t.royalties}
                    </span>
                  </td>
                  <td className="px-3 py-2.5 text-gray-600 text-xs">{t.peThreshold}</td>
                  <td className="px-3 py-2.5 text-gray-600 text-xs">{t.tiebreaker}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="rounded-lg border bg-blue-50 p-4 text-sm text-blue-800">
        <strong>Note:</strong> Treaty rates shown are the reduced WHT rates
        under the applicable bilateral treaty. Statutory domestic rates
        apply in the absence of a treaty. Multiple dividend rates indicate
        tiered structures based on ownership thresholds (e.g., 5% for
        substantial holdings, 15% for portfolio).
      </div>
    </div>
  );
}
