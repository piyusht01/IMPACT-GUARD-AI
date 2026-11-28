/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        navy: {
          950: "#050914",
          900: "#0a1120",
          850: "#0f172a",
          800: "#141f35",
          700: "#1e293b",
        },
        electric: {
          500: "#2563eb",
          400: "#3b82f6",
          300: "#60a5fa",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "sans-serif"],
        mono: ["JetBrains Mono", "Fira Code", "Consolas", "monospace"],
      },
    },
  },
  plugins: [],
};
