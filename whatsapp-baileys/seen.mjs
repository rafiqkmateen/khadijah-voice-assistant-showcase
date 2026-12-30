// Remembers which WhatsApp messages the bridge has already passed on, so a message that the library hands up twice
// reaches the page once (R-WAB-18, CL-053). A message is known by its chat and its WhatsApp message number.

export function makeSeen(max = 500) {
    const known = new Set();
    // True when this message was already passed on; false (and remembered) when it is new. A message with no number
    // cannot be told apart from another, so it is never reported as a repeat.
    return function isRepeat(chatId, messageId) {
        if (!messageId) return false;
        const key = `${chatId}|${messageId}`;
        if (known.has(key)) return true;
        known.add(key);
        if (known.size > max) known.delete(known.values().next().value);
        return false;
    };
}
