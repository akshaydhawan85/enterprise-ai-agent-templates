/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        sidebar: "#1e293b",
        "sidebar-hover": "#334155",
        "sidebar-active": "#0f172a",
        clinical: {
          50: "#f0fdf4",
          100: "#dcfce7",
          200: "#bbf7d0",
          500: "#22c55e",
          600: "#16a34a",
          700: "#15803d",
        },
        auth: {
          draft: "#6b7280",
          submitted: "#3b82f6",
          in_review: "#f59e0b",
          approved: "#22c55e",
          denied: "#ef4444",
          appeal: "#8b5cf6",
          expired: "#9ca3af",
          cancelled: "#6b7280",
        },
        urgency: {
          urgent: "#ef4444",
          standard: "#3b82f6",
          retrospective: "#6b7280",
        },
      },
    },
  },
  plugins: [],
};
