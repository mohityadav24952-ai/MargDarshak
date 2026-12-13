/** One Idempotency-Key per user action, reused on retries of that action (§8.4). */
export function newIdempotencyKey(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) return crypto.randomUUID();
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`;
}

const actionKeys = new Map<string, string>();

/** Same logical action (e.g. "book:<legId>") keeps its key until cleared after success. */
export function keyForAction(action: string): string {
  let k = actionKeys.get(action);
  if (!k) {
    k = newIdempotencyKey();
    actionKeys.set(action, k);
  }
  return k;
}

export function clearActionKey(action: string): void {
  actionKeys.delete(action);
}
