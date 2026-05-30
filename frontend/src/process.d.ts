// Minimal ambient declaration so TypeScript resolves process.env without
// requiring @types/node.  Next.js replaces NEXT_PUBLIC_* variables at
// build time; this declaration makes the types available in the editor.
declare const process: {
  env: {
    NEXT_PUBLIC_API_URL?: string
  }
}
