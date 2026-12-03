from fastapi import FastAPI

from sophie_bot.modules.warns.api import api_router


def test_warn_operations_share_an_openapi_path() -> None:
    app = FastAPI()
    app.include_router(api_router)
    paths = app.openapi()["paths"]
    assert {path for path in paths if path.startswith("/warns/{chat_iid}/")} == {"/warns/{chat_iid}/{target_id}"}

    path = paths["/warns/{chat_iid}/{target_id}"]
    assert path["get"]["operationId"] == "get_user_warns_warns__chat_iid___user_tid__get"
    assert path["delete"]["operationId"] == "delete_warn_warns__chat_iid___warn_iid__delete"
    for method, expected_type in (("get", "integer"), ("delete", "string")):
        target = next(parameter for parameter in path[method]["parameters"] if parameter["name"] == "target_id")
        assert target["in"] == "path"
        assert target["required"]
        assert target["schema"]["type"] == expected_type
