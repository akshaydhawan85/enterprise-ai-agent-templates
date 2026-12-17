/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        sidebar: "#1e293b",
        "sidebar-hover": "#334155",
        "sidebar-active": "#475569",
      },
    },
  },
  plugins: [],
};
