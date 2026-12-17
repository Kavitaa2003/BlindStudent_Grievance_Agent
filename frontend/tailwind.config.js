/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        brand: {
          50: "#eef4ff", 100: "#dbe6ff", 500: "#3358e0", 600: "#2745b8", 700: "#1e3690",
        },
      },
    },
  },
  plugins: [],
};
