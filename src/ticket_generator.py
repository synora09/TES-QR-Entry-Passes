"""Deterministic ticket ID generation with collision detection."""

import hashlib

from src.config import TICKET_HASH_LENGTH, TICKET_NAMESPACE, TICKET_PREFIX
from src.data_processor import Participant, normalize_email


def generate_ticket_id(
    email: str,
    namespace: str = TICKET_NAMESPACE,
    prefix: str = TICKET_PREFIX,
    hash_length: int = TICKET_HASH_LENGTH,
) -> str:
    """
    Generate a deterministic ticket ID from a normalized email and namespace.

    Using SHA-256 ensures the exact same participant email always produces the
    same ticket ID across repeated executions without storing random state.
    """
    normalized = normalize_email(email)
    if not normalized:
        raise ValueError("Cannot generate a ticket ID for an empty email.")
    if hash_length < 1 or hash_length > 64:
        raise ValueError("hash_length must be between 1 and 64.")

    payload = f"{namespace}:{normalized}".encode("utf-8")
    digest = hashlib.sha256(payload).hexdigest()
    short_hash = digest[:hash_length].upper()
    return f"{prefix}-{short_hash}"


def assign_ticket_ids(
    participants: list[Participant],
    namespace: str = TICKET_NAMESPACE,
    prefix: str = TICKET_PREFIX,
    hash_length: int = TICKET_HASH_LENGTH,
) -> dict[str, Participant]:
    """
    Assign deterministic ticket IDs to participants and verify no ID collisions.

    Returns a dictionary mapping ticket_id -> Participant.
    """
    ticket_map: dict[str, Participant] = {}

    for participant in participants:
        ticket_id = generate_ticket_id(
            email=participant.email,
            namespace=namespace,
            prefix=prefix,
            hash_length=hash_length,
        )

        if ticket_id in ticket_map:
            existing = ticket_map[ticket_id]
            if existing.email != participant.email:
                raise ValueError(
                    f"Ticket ID collision detected for '{ticket_id}': "
                    f"'{existing.email}' and '{participant.email}'."
                )
            continue

        ticket_map[ticket_id] = participant

    return ticket_map
