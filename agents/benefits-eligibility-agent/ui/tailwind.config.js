/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        primary: {
          50: '#eff6ff',
          100: '#dbeafe',
          200: '#bfdbfe',
          300: '#93c5fd',
          400: '#60a5fa',
          500: '#1e40af',
          600: '#1e3a8a',
          700: '#1e3163',
          800: '#172554',
          900: '#0f172a',
        },
        success: { 500: '#16a34a', 100: '#dcfce7' },
        warning: { 500: '#ca8a04', 100: '#fefce8' },
        danger: { 500: '#dc2626', 100: '#fef2f2' },
      },
    },
  },
  plugins: [],
};
