/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        sidebar: "#1e293b",
        "sidebar-hover": "#334155",
        "sidebar-active": "#475569",
        legal: {
          50: "#f0f4ff",
          100: "#dbe4ff",
          200: "#bac8ff",
          600: "#4c6ef5",
          700: "#364fc7",
          800: "#2b3d8f",
          900: "#1e2a6e",
        },
        severity: {
          critical: "#dc2626",
          high: "#ea580c",
          medium: "#d97706",
          low: "#ca8a04",
          informational: "#6b7280",
        },
      },
    },
  },
  plugins: [],
};
