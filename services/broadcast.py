"""Push a message to the active page, queueing WhatsApp messages while no page is connected."""

from appstate import WA_QUEUE_MAX, wa_queue
import appstate
from util.errors import WS_GONE


async def broadcast(message):
    """Push a message to the active page, if there is one. wa_message is queued (capped) if no page is connected
    or the send fails, and replayed in order when the next page connects."""
    if appstate.active_conn:
        try:
            await appstate.active_conn["ws"].send_json(message)
            return
        except WS_GONE:
            pass
    if message.get("type") == "wa_message":
        wa_queue.append(message)
        del wa_queue[:-WA_QUEUE_MAX]
