from fastapi.exceptions import RequestValidationError


def invalid_request(location: tuple[str, ...], message: str) -> RequestValidationError:
    """Build the framework error for request checks the generated models cannot express.

    The submitted value is deliberately left out so it never reaches logs or responses.
    """
    return RequestValidationError(
        [{"type": "value_error", "loc": location, "msg": message, "input": None}]
    )
