/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        esg: {
          env: { DEFAULT: "#10b981", light: "#d1fae5", dark: "#065f46" },
          soc: { DEFAULT: "#6366f1", light: "#e0e7ff", dark: "#3730a3" },
          gov: { DEFAULT: "#f59e0b", light: "#fef3c7", dark: "#92400e" },
        },
      },
    },
  },
  plugins: [],
};
