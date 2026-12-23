import js from "@eslint/js"

const miniProgramGlobals = {
  wx: "readonly",
  App: "readonly",
  Page: "readonly",
  Component: "readonly",
  getApp: "readonly",
  getCurrentPages: "readonly",
  setInterval: "readonly",
  clearInterval: "readonly",
  setTimeout: "readonly",
  console: "readonly"
}

const nodeTestGlobals = {
  require: "readonly",
  module: "writable",
  exports: "writable",
  __dirname: "readonly",
  process: "readonly",
  console: "readonly",
  global: "writable",
  setTimeout: "readonly",
  clearTimeout: "readonly",
  Buffer: "readonly"
}

export default [
  { ignores: ["**/node_modules/**", "backend/**", "product/**", "docs/**", "database/**"] },
  js.configs.recommended,
  {
    files: ["frontend/miniprogram/**/*.js"],
    languageOptions: { ecmaVersion: 2022, sourceType: "commonjs", globals: miniProgramGlobals }
  },
  {
    files: ["frontend/tests/**/*.js"],
    languageOptions: { ecmaVersion: 2022, sourceType: "commonjs", globals: nodeTestGlobals }
  }
]
