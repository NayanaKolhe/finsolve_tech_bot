/** @type {import('tailwindcss').Config} */
module.exports = {
  // "class" strategy: dark mode is toggled by adding class="dark" to <html>
  darkMode: 'class',
  content: [
    './app/**/*.{js,jsx}',
    './components/**/*.{js,jsx}',
  ],
  theme: {
    extend: {},
  },
  plugins: [],
}
