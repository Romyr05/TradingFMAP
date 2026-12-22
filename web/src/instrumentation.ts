// Runs once at server start. Next.js keeps running if this throws, so exit explicitly.
export async function register() {
  // process.exit only exists in the Node.js runtime, not Edge.
  if (process.env.NEXT_RUNTIME === "nodejs") {
    try {
      await import("./env");
    } catch (error) {
      console.error(error);
      process.exit(1);
    }
  }
}
