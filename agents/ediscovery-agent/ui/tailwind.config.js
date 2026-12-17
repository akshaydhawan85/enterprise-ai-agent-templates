/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        navy: { 50: "#f0f4f8", 100: "#d9e2ec", 700: "#243b53", 900: "#102a43" },
        legal: { 50: "#fef9f0", 100: "#fde8c8", 500: "#d97706", 700: "#92400e" },
      },
    },
  },
  plugins: [],
};
