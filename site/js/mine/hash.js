export const hex = bytes => Array.from(bytes, v => v.toString(16).padStart(2, "0")).join("");
export const sha256 = async bytes => hex(new Uint8Array(await crypto.subtle.digest("SHA-256", bytes)));
