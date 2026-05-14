from pydantic import BaseModel


class AsyncOperationResult(BaseModel):
    """Acknowledgment that an asynchronous OpenStack operation was queued.

    Many OpenStack APIs (Nova lifecycle actions, server delete, volume
    create/delete/extend, volume attach/detach, image import) return
    202 Accepted and hand the work to a backend worker. Receiving this
    object means the API accepted the request, not that the target state
    has been reached.

    For LLM callers: DO NOT poll a get_* tool in a tight loop to confirm.
    The state transition will converge over the next seconds to minutes
    on its own. If confirmation is genuinely required, wait at least 15
    seconds and make a single follow-up call.
    """

    resource_id: str
    operation: str
    accepted: bool = True
    note: str = (
        "OpenStack accepted the operation. State transition is "
        "asynchronous and may take from a few seconds (Nova lifecycle "
        "actions) to several minutes (image import, volume create from "
        "image). Do not poll repeatedly to confirm — trust this "
        "acknowledgment."
    )
