from fastapi import FastAPI

from src.telegram.modules.warns.api import api_router


def test_warn_operations_have_distinct_openapi_paths() -> None:
    app = FastAPI()
    app.include_router(api_router, prefix="/v1")
    schema = app.openapi()
    paths = schema["paths"]
    user_warns = paths["/v1/chats/{chat_iid}/users/{user_tid}/warns"]
    warn = paths["/v1/chats/{chat_iid}/warns/{warn_iid}"]

    assert set(user_warns) == {"get"}
    assert set(warn) == {"delete"}
    assert "204" in warn["delete"]["responses"]
    for operation, name, expected_type in (
        (user_warns["get"], "user_tid", "integer"),
        (warn["delete"], "warn_iid", "string"),
    ):
        target = next(parameter for parameter in operation["parameters"] if parameter["name"] == name)
        assert target["in"] == "path"
        assert target["required"]
        target_schema = target["schema"]
        if "$ref" in target_schema:
            target_schema = schema["components"]["schemas"][target_schema["$ref"].rsplit("/", 1)[-1]]
        assert target_schema["type"] == expected_type
