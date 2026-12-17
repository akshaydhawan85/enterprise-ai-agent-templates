/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        petroleum: {
          50: "#f0f7f4",
          100: "#d9ede3",
          200: "#b5dbc9",
          300: "#85c2a8",
          400: "#57a584",
          500: "#378a68",
          600: "#276e53",
          700: "#205844",
          800: "#1c4737",
          900: "#193b2f",
          950: "#0c211a",
        },
      },
    },
  },
  plugins: [],
};
