/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        sidebar: "#1e293b",
        "sidebar-hover": "#334155",
        "sidebar-active": "#475569",
        "mat-green": "#16a34a",
        "mat-amber": "#d97706",
        "mat-red": "#dc2626",
        "brand-navy": "#0f172a",
        "brand-slate": "#334155",
        "surface": "#f8fafc",
      },
    },
  },
  plugins: [],
};
