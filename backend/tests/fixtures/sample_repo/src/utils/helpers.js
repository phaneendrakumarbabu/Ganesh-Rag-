export function formatTimestamp(date) {
  if (!date) {
    return "";
  }
  return date.toISOString();
}

export function sanitizeInput(text) {
  if (typeof text !== "string") {
    return "";
  }
  return text.trim();
}
