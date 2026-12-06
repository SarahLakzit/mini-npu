"""Small QSA selected-length helper used only by Step 2 tests."""

MAX_COMPLETE_BLOCKS = 512
MAX_INCOMPLETE_TAIL_TOKENS = 3


def selected_tokens(complete_blocks, incomplete_tail_tokens):
    """Return 4 * complete_blocks + incomplete_tail_tokens.

    This calculates a declared test shape. It does not predict which blocks
    a real input would select or how many blocks that input would produce.
    """
    for name, value in (
        ("complete_blocks", complete_blocks),
        ("incomplete_tail_tokens", incomplete_tail_tokens),
    ):
        if not isinstance(value, int) or isinstance(value, bool):
            raise TypeError(f"{name} must be an integer")

    if not 0 <= complete_blocks <= MAX_COMPLETE_BLOCKS:
        raise ValueError("complete_blocks must be between 0 and 512")
    if not 0 <= incomplete_tail_tokens <= MAX_INCOMPLETE_TAIL_TOKENS:
        raise ValueError("incomplete_tail_tokens must be between 0 and 3")

    return 4 * complete_blocks + incomplete_tail_tokens
