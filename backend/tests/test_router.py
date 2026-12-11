import pytest

from app.channels.base import IncomingMessage
from app.router import Route, detect_route, echo_reply


def _msg(kind, **kw) -> IncomingMessage:
    return IncomingMessage(
        channel="whatsapp", sender="2348000000001", kind=kind, message_id="m", **kw
    )


@pytest.mark.parametrize(
    ("msg", "route", "reply"),
    [
        (_msg("document", media_mime="application/pdf"), Route.STATEMENT_PDF, "Got a PDF"),
        (_msg("document", media_filename="opay.PDF"), Route.STATEMENT_PDF, "Got a PDF"),
        (_msg("document", media_mime="text/csv"), Route.STATEMENT_CSV, "Got a CSV file"),
        (
            _msg(
                "document", media_filename="moniepoint.xlsx", media_mime="application/octet-stream"
            ),
            Route.STATEMENT_SHEET,
            "Got an Excel file",
        ),
        (_msg("document", media_mime="image/jpeg"), Route.PHOTO, "Got a photo"),
        (_msg("audio", media_mime="audio/ogg; codecs=opus"), Route.VOICE, "Got a voice note"),
        (_msg("image", media_mime="image/jpeg"), Route.PHOTO, "Got a photo"),
        (_msg("contact"), Route.CONTACT, "Got a contact"),
    ],
)
def test_routes_and_echo(msg: IncomingMessage, route: Route, reply: str) -> None:
    assert detect_route(msg) is route
    assert echo_reply(msg) == reply


def test_other_document() -> None:
    msg = _msg("document", media_mime="application/zip", media_filename="x.zip")
    assert detect_route(msg) is Route.DOCUMENT_OTHER
    assert "PDF, CSV or Excel" in echo_reply(msg)


def test_text_echo_and_truncation() -> None:
    assert (
        echo_reply(_msg("text", text=" Wetin dey finish? "))
        == 'Got your message: "Wetin dey finish?"'
    )
    long = echo_reply(_msg("text", text="x" * 200))
    assert long.endswith('..."') and len(long) < 110


@pytest.mark.parametrize("msg", [_msg("unknown"), _msg("text", text="   ")])
def test_unsupported(msg: IncomingMessage) -> None:
    assert detect_route(msg) is Route.UNSUPPORTED
    assert "can't read" in echo_reply(msg)
