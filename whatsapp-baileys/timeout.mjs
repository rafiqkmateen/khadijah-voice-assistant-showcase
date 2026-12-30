// The time the bridge gives one WhatsApp call, and the helper that holds a call to it (R-WAB-06).
// Its own file, so a test can run the very helper the bridge uses instead of a copy cut out of it.

export const SEND_TIMEOUT_MS = 20000;

// Resolves or rejects as `promise` does, or rejects with "<label> timed out after <ms> ms" first.
export function withTimeout(promise, ms, label) {
    let t;
    const timeout = new Promise((_, rej) => { t = setTimeout(() => rej(new Error(`${label} timed out after ${ms} ms`)), ms); });
    return Promise.race([promise, timeout]).finally(() => clearTimeout(t));
}
