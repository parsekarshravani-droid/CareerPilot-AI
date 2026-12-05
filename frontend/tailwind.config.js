/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
      },
      colors: {
        navy: {
          950: "#060A14",
          900: "#0A1020",
          850: "#0E1729",
          800: "#121D33",
          700: "#1A2842",
          600: "#243556",
        },
        brand: {
          50: "#F3EEFF",
          100: "#E9DFFF",
          300: "#C4A5FF",
          400: "#A97EFF",
          500: "#8B5CF6",
          600: "#7C3AED",
          700: "#6D28D9",
        },
        sky: {
          400: "#60A5FA",
          500: "#3B82F6",
        },
      },
      boxShadow: {
        glow: "0 0 40px -12px rgba(124, 58, 237, 0.55)",
        panel: "0 24px 60px -32px rgba(2, 6, 23, 0.9)",
      },
      keyframes: {
        "fade-up": {
          "0%": { opacity: "0", transform: "translateY(10px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
        shimmer: {
          "0%": { backgroundPosition: "-500px 0" },
          "100%": { backgroundPosition: "500px 0" },
        },
      },
      animation: {
        "fade-up": "fade-up 0.35s ease-out both",
        shimmer: "shimmer 1.6s linear infinite",
      },
    },
  },
  plugins: [],
};
